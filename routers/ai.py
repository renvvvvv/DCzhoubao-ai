# -*- coding: utf-8 -*-
"""
AI 解析 API
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import List
from database import get_db
from models import MeetingParseRequest, MeetingParseResponse, AIParseResult, TodoUpdateAI, NewTodoAI
from services.ai_parser import parse_meeting_with_ai, get_ai_config
import sqlite3
import json

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/config")
def get_config():
    """获取当前AI配置（隐藏API Key）"""
    config = get_ai_config()
    return {
        "api_url": config["api_url"],
        "model": config["model"],
        "configured": bool(config["api_key"]),
        "available_models": [
            "MiniMax-M2.7",
            "MiniMax-M2.5",
            "MiniMax-Text-01",
            "abab6.5s-chat",
        ]
    }


@router.post("/parse-meeting", response_model=MeetingParseResponse)
def parse_meeting(request: MeetingParseRequest, db: sqlite3.Connection = Depends(get_db)):
    """
    解析会议纪要，提取待办更新信息
    支持真实AI解析和模拟模式
    """
    # 获取当前未完成待办列表
    cursor = db.cursor()
    cursor.execute("""
        SELECT t.id, t.task_name, u.name as executor_name
        FROM todos t
        LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.status = FALSE
        ORDER BY t.id
    """)
    unfinished = [dict(row) for row in cursor.fetchall()]
    
    config = get_ai_config()
    
    # 如果未配置API Key，返回模拟结果
    if not config["api_key"]:
        mock_result = AIParseResult(
            updates=[
                TodoUpdateAI(
                    todo_id=row["id"],
                    progress_ai="【AI自动识别】根据会议纪要，该任务有进展更新（模拟数据）",
                    status=False
                )
                for row in unfinished[:3]
            ],
            new_todos=[]
        )
        
        if request.auto_apply:
            applied = 0
            for update in mock_result.updates:
                cursor.execute(
                    "UPDATE todos SET progress_ai = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (update.progress_ai, update.todo_id)
                )
                applied += 1
            db.commit()
            
            return MeetingParseResponse(
                success=True,
                message=f"AI解析完成（模拟模式），已自动应用 {applied} 条更新",
                parsed_result=mock_result,
                applied_updates=applied,
                created_todos=0
            )
        
        return MeetingParseResponse(
            success=True,
            message="AI解析完成（模拟模式，未配置AI API）",
            parsed_result=mock_result,
            applied_updates=0,
            created_todos=0
        )
    
    # 调用真实AI API
    ai_result = parse_meeting_with_ai(request.meeting_content, unfinished)
    
    if not ai_result["success"]:
        return MeetingParseResponse(
            success=False,
            message=ai_result["message"],
            applied_updates=0,
            created_todos=0
        )
    
    # 构建解析结果
    updates = []
    for u in ai_result.get("updates", []):
        updates.append(TodoUpdateAI(
            todo_id=u.get("todo_id", 0),
            progress_ai=u.get("progress_ai", ""),
            status=u.get("status", False),
            plan_date=u.get("plan_date")
        ))
    
    new_todos = []
    for t in ai_result.get("new_todos", []):
        new_todos.append(NewTodoAI(
            task_name=t.get("task_name", ""),
            executor_name=t.get("executor_name"),
            plan_date=t.get("plan_date")
        ))
    
    parsed_result = AIParseResult(updates=updates, new_todos=new_todos)
    
    # 自动应用更新
    applied = 0
    created = 0
    
    if request.auto_apply:
        # 更新现有待办
        for update in updates:
            fields = []
            params = []
            
            if update.progress_ai:
                fields.append("progress_ai = ?")
                params.append(update.progress_ai)
            if update.status is not None:
                fields.append("status = ?")
                params.append(update.status)
            if update.plan_date:
                fields.append("plan_date = ?")
                params.append(update.plan_date)
            
            if fields:
                fields.append("updated_at = CURRENT_TIMESTAMP")
                params.append(update.todo_id)
                query = f"UPDATE todos SET {', '.join(fields)} WHERE id = ?"
                cursor.execute(query, params)
                applied += cursor.rowcount
        
        # 创建新待办
        for new_todo in new_todos:
            executor_id = None
            if new_todo.executor_name:
                cursor.execute("SELECT id FROM users WHERE name = ? OR nickname = ?", 
                              (new_todo.executor_name, new_todo.executor_name))
                row = cursor.fetchone()
                if row:
                    executor_id = row["id"]
            
            cursor.execute("""
                INSERT INTO todos (task_name, executor_id, plan_date, create_date, week_number)
                VALUES (?, ?, ?, date('now'), ?)
            """, (new_todo.task_name, executor_id, new_todo.plan_date, None))
            created += 1
        
        db.commit()
    
    summary = ai_result.get("summary", "")
    msg = f"AI解析成功"
    if summary:
        msg += f" | 摘要: {summary[:100]}"
    if request.auto_apply:
        msg += f" | 已应用: 更新{applied}条, 新建{created}条"
    
    return MeetingParseResponse(
        success=True,
        message=msg,
        parsed_result=parsed_result,
        applied_updates=applied,
        created_todos=created
    )


@router.post("/apply-updates")
def apply_ai_updates(
    updates: List[TodoUpdateAI],
    new_todos: List[NewTodoAI] = [],
    db: sqlite3.Connection = Depends(get_db)
):
    """手动应用AI建议的更新"""
    cursor = db.cursor()
    applied = 0
    created = 0
    
    # 更新现有待办
    for update in updates:
        fields = []
        params = []
        
        if update.progress_ai is not None:
            fields.append("progress_ai = ?")
            params.append(update.progress_ai)
        if update.status is not None:
            fields.append("status = ?")
            params.append(update.status)
        if update.plan_date is not None:
            fields.append("plan_date = ?")
            params.append(update.plan_date)
        
        if fields:
            fields.append("updated_at = CURRENT_TIMESTAMP")
            params.append(update.todo_id)
            query = f"UPDATE todos SET {', '.join(fields)} WHERE id = ?"
            cursor.execute(query, params)
            applied += cursor.rowcount
    
    # 创建新待办
    for new_todo in new_todos:
        executor_id = None
        if new_todo.executor_name:
            cursor.execute("SELECT id FROM users WHERE name = ? OR nickname = ?", 
                          (new_todo.executor_name, new_todo.executor_name))
            row = cursor.fetchone()
            if row:
                executor_id = row["id"]
        
        cursor.execute("""
            INSERT INTO todos (task_name, executor_id, plan_date, create_date)
            VALUES (?, ?, ?, date('now'))
        """, (new_todo.task_name, executor_id, new_todo.plan_date))
        created += 1
    
    db.commit()
    
    return {
        "success": True,
        "message": f"应用完成：更新 {applied} 条，新建 {created} 条",
        "applied_updates": applied,
        "created_todos": created
    }


@router.post("/auto-archive")
def auto_archive(week_number: int, db: sqlite3.Connection = Depends(get_db)):
    """
    自动归档指定周的待办
    将 progress_human + progress_ai 合并到 archived_log，并创建归档记录
    """
    cursor = db.cursor()
    
    # 获取该周所有有进展的待办
    cursor.execute("""
        SELECT t.*, u.name as executor_name
        FROM todos t
        LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.week_number = ?
        AND (t.progress_human IS NOT NULL OR t.progress_ai IS NOT NULL)
    """, (week_number,))
    
    rows = cursor.fetchall()
    archived = 0
    
    for row in rows:
        # 构建归档内容
        human_part = row["progress_human"] or ""
        ai_part = row["progress_ai"] or ""
        
        archive_content = f"""【第{week_number}周】
{human_part}

{ai_part}

执行人：{row['executor_name'] or '未分配'}
计划完成：{row['plan_date'] or '未设定'}
来源：DC运维周例会
"""
        
        # 更新待办的归档日志
        existing_log = row["archived_log"] or ""
        new_log = existing_log + "\n\n---\n\n" + archive_content if existing_log else archive_content
        
        cursor.execute(
            "UPDATE todos SET archived_log = ?, progress_human = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_log, row["id"])
        )
        
        # 创建归档记录
        cursor.execute("""
            INSERT INTO archives (todo_id, week_number, human_content, ai_content, 
                                executor_name, plan_date, source_meeting_date)
            VALUES (?, ?, ?, ?, ?, ?, date('now'))
        """, (
            row["id"], week_number, human_part, ai_part,
            row["executor_name"], row["plan_date"]
        ))
        
        archived += 1
    
    db.commit()
    
    return {
        "success": True,
        "message": f"第{week_number}周归档完成，共归档 {archived} 条记录",
        "archived_count": archived
    }

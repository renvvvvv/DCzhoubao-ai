"""
会议纪要管理 API
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from typing import List, Optional
from database import get_db
from models import MeetingRecord, MeetingRecordCreate
import sqlite3
from datetime import datetime
from pathlib import Path

router = APIRouter(prefix="/api/meetings", tags=["meetings"])

# 会议文件存储目录
MEETING_DIR = Path("/app/data/meetings") if Path("/app/data").exists() else Path(__file__).parent.parent / "data" / "meetings"
MEETING_DIR.mkdir(parents=True, exist_ok=True)


@router.get("", response_model=List[MeetingRecord])
def list_meetings(
    year: Optional[int] = None,
    db: sqlite3.Connection = Depends(get_db)
):
    """获取会议纪要列表"""
    cursor = db.cursor()
    query = "SELECT * FROM meeting_records WHERE 1=1"
    params = []
    
    if year:
        query += " AND strftime('%Y', meeting_date) = ?"
        params.append(str(year))
    
    query += " ORDER BY meeting_date DESC"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


@router.get("/{meeting_id}", response_model=MeetingRecord)
def get_meeting(meeting_id: int, db: sqlite3.Connection = Depends(get_db)):
    """获取单条会议纪要"""
    cursor = db.cursor()
    cursor.execute("SELECT * FROM meeting_records WHERE id = ?", (meeting_id,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="会议纪要不存在")
    return dict(row)


@router.post("", response_model=MeetingRecord)
def create_meeting(meeting: MeetingRecordCreate, db: sqlite3.Connection = Depends(get_db)):
    """创建会议纪要记录（文本方式）"""
    cursor = db.cursor()
    
    # 自动计算周数
    week_number = meeting.week_number
    if not week_number and meeting.meeting_date:
        base_date = datetime(2026, 4, 7)
        week_diff = (datetime.combine(meeting.meeting_date, datetime.min.time()) - base_date).days // 7
        week_number = 15 + week_diff
    
    cursor.execute("""
        INSERT INTO meeting_records (meeting_date, week_number, raw_content, ai_summary, file_path)
        VALUES (?, ?, ?, ?, ?)
    """, (meeting.meeting_date, week_number, meeting.raw_content, meeting.ai_summary, meeting.file_path))
    db.commit()
    meeting_id = cursor.lastrowid
    cursor.execute("SELECT * FROM meeting_records WHERE id = ?", (meeting_id,))
    return dict(cursor.fetchone())


@router.post("/upload")
async def upload_meeting_file(
    file: UploadFile = File(...),
    meeting_date: Optional[str] = None,
    db: sqlite3.Connection = Depends(get_db)
):
    """上传会议纪要文件"""
    # 保存文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"meeting_{timestamp}_{file.filename}"
    file_path = MEETING_DIR / filename
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    # 尝试读取文本内容
    text_content = ""
    try:
        text_content = content.decode("utf-8")
    except:
        text_content = "[二进制文件，无法直接读取文本]"
    
    # 解析日期
    from datetime import date
    parsed_date = date.today()
    if meeting_date:
        try:
            parsed_date = datetime.strptime(meeting_date, "%Y-%m-%d").date()
        except:
            pass
    
    # 创建记录
    cursor = db.cursor()
    base_date = datetime(2026, 4, 7)
    week_diff = (datetime.combine(parsed_date, datetime.min.time()) - base_date).days // 7
    week_number = 15 + week_diff
    
    cursor.execute("""
        INSERT INTO meeting_records (meeting_date, week_number, raw_content, file_path)
        VALUES (?, ?, ?, ?)
    """, (parsed_date, week_number, text_content, str(file_path)))
    db.commit()
    meeting_id = cursor.lastrowid
    
    cursor.execute("SELECT * FROM meeting_records WHERE id = ?", (meeting_id,))
    return dict(cursor.fetchone())


from pydantic import BaseModel
from typing import List, Optional

class ParseMinutesRequest(BaseModel):
    raw_content: str

class CreateTodosRequest(BaseModel):
    task_name: str
    executor_id: int
    executor_name: Optional[str] = ""
    plan_date: Optional[str] = None
    source: Optional[str] = "meeting"
    confidence: Optional[str] = "medium"

@router.post("/parse-minutes")
def parse_minutes(req: ParseMinutesRequest, db: sqlite3.Connection = Depends(get_db)):
    """AI解析会议纪要，提取待办事项（简化版：基于关键词提取）"""
    cursor = db.cursor()
    cursor.execute("SELECT id, name FROM users")
    users = {row["name"]: row["id"] for row in cursor.fetchall()}

    import re
    todos_parsed = []
    lines = req.raw_content.split('\n')

    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 简单匹配：查找"负责"、"跟进"、"完成"等关键词，并尝试匹配人名
        for user_name, user_id in users.items():
            if user_name in line:
                # 提取任务描述（简单取包含人名的整句或前后文）
                task_text = line
                # 尝试提取日期
                date_match = re.search(r'(\d{1,2})[月/](\d{1,2})[日号]?', line)
                plan_date = None
                if date_match:
                    month, day = int(date_match.group(1)), int(date_match.group(2))
                    year = 2026
                    from datetime import date as dt_date
                    try:
                        plan_date = dt_date(year, month, day).isoformat()
                    except:
                        pass

                todos_parsed.append({
                    "task_name": task_text[:120],
                    "executor_id": user_id,
                    "executor_name": user_name,
                    "plan_date": plan_date,
                    "source": "meeting",
                    "confidence": "medium"
                })
                break

    return {
        "parsed_count": len(todos_parsed),
        "todos": todos_parsed
    }


@router.post("/{meeting_id}/create-todos")
def create_todos_from_meeting(meeting_id: int, todos_data: List[CreateTodosRequest], db: sqlite3.Connection = Depends(get_db)):
    """根据AI解析结果创建待办"""
    cursor = db.cursor()
    current_week = 15 + (datetime.now() - datetime(2026, 4, 7)).days // 7
    created = []

    for item in todos_data:
        cursor.execute("""
            INSERT INTO todos (task_name, executor_id, status, create_date, plan_date, week_number, source, source_meeting_id, confirmed_by_user)
            VALUES (?, ?, 0, CURRENT_DATE, ?, ?, 'meeting', ?, FALSE)
        """, (item.task_name, item.executor_id, item.plan_date, current_week, meeting_id))
        db.commit()
        todo_id = cursor.lastrowid
        created.append({"id": todo_id, "task_name": item.task_name})

    # 更新 meeting_records 的 ai_parsed_todos
    import json
    cursor.execute("UPDATE meeting_records SET ai_parsed_todos = ? WHERE id = ?",
                   (json.dumps([t.model_dump() for t in todos_data]), meeting_id))
    db.commit()

    return {"created_count": len(created), "todos": created}


@router.delete("/{meeting_id}")
def delete_meeting(meeting_id: int, db: sqlite3.Connection = Depends(get_db)):
    """删除会议纪要"""
    cursor = db.cursor()
    
    # 先获取文件路径
    cursor.execute("SELECT file_path FROM meeting_records WHERE id = ?", (meeting_id,))
    row = cursor.fetchone()
    
    if row and row["file_path"]:
        file_path = Path(row["file_path"])
        if file_path.exists():
            file_path.unlink()
    
    cursor.execute("DELETE FROM meeting_records WHERE id = ?", (meeting_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="会议纪要不存在")
    return {"message": "删除成功"}

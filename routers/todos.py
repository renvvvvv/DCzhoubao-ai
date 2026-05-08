"""
待办管理 API
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from datetime import date, datetime, timedelta
from database import get_db
from models import Todo, TodoCreate, TodoUpdate, TodoWithExecutor, TodoFilter, TodoProgressCreate, TodoPlanDateUpdate
from routers.auth import get_current_user
import sqlite3

router = APIRouter(prefix="/api/todos", tags=["todos"])


def get_week_number(d: date) -> int:
    """根据日期计算周数（以2026-04-07为第15周基准）"""
    base_date = date(2026, 4, 7)
    week_diff = (d - base_date).days // 7
    return 15 + week_diff


def calc_delay_days(plan_date: Optional[date]) -> int:
    """计算延迟天数"""
    if not plan_date:
        return 0
    today = date.today()
    if today > plan_date:
        return (today - plan_date).days
    return 0


@router.get("", response_model=List[TodoWithExecutor])
def list_todos(
    status: Optional[bool] = None,
    executor_id: Optional[int] = None,
    week_number: Optional[int] = None,
    priority: Optional[str] = None,
    has_progress: Optional[bool] = None,
    is_delayed: Optional[bool] = None,
    search: Optional[str] = None,
    create_date_from: Optional[date] = None,
    create_date_to: Optional[date] = None,
    db: sqlite3.Connection = Depends(get_db)
):
    """获取待办列表，支持多种筛选条件"""
    cursor = db.cursor()
    
    query = """
        SELECT t.*, u.name as executor_name 
        FROM todos t 
        LEFT JOIN users u ON t.executor_id = u.id 
        WHERE 1=1
    """
    params = []
    
    if status is not None:
        query += " AND t.status = ?"
        params.append(status)
    if executor_id is not None:
        query += " AND t.executor_id = ?"
        params.append(executor_id)
    if week_number is not None:
        query += " AND t.week_number = ?"
        params.append(week_number)
    if priority is not None:
        query += " AND t.priority = ?"
        params.append(priority)
    if has_progress is not None:
        query += " AND t.has_progress = ?"
        params.append(has_progress)
    today_iso = date.today().isoformat()
    if is_delayed is not None:
        if is_delayed:
            query += " AND julianday(?) > julianday(t.plan_date) AND t.status = 0"
            params.append(today_iso)
        else:
            query += " AND (julianday(?) <= julianday(t.plan_date) OR t.plan_date IS NULL OR t.status = 1)"
            params.append(today_iso)
    if search:
        query += " AND t.task_name LIKE ?"
        params.append(f"%{search}%")
    if create_date_from:
        query += " AND t.create_date >= ?"
        params.append(create_date_from)
    if create_date_to:
        query += " AND t.create_date <= ?"
        params.append(create_date_to)
    
    query += " ORDER BY CASE WHEN julianday(?) > julianday(t.plan_date) THEN CAST(julianday(?) - julianday(t.plan_date) AS INTEGER) ELSE 0 END DESC, t.create_date DESC, t.id DESC"
    params.extend([today_iso, today_iso])
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


@router.get("/stats", response_model=dict)
def get_todo_stats(db: sqlite3.Connection = Depends(get_db)):
    """获取待办统计信息"""
    cursor = db.cursor()
    
    cursor.execute("SELECT COUNT(*) as total FROM todos WHERE status = 0")
    total = cursor.fetchone()["total"]
    
    today_iso = date.today().isoformat()
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0 AND julianday(?) > julianday(plan_date)", (today_iso,))
    delayed = cursor.fetchone()["cnt"]
    
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0 AND has_progress = 1")
    has_progress = cursor.fetchone()["cnt"]
    
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0 AND has_progress = 0")
    no_progress = cursor.fetchone()["cnt"]
    
    return {
        "total": total,
        "delayed": delayed,
        "has_progress": has_progress,
        "no_progress": no_progress
    }


@router.get("/by-executor/{executor_id}", response_model=dict)
def get_todos_by_executor(executor_id: int, week_number: Optional[int] = None, db: sqlite3.Connection = Depends(get_db)):
    """按执行者获取待办全景（用于会议室周报汇报左栏）"""
    cursor = db.cursor()
    today_iso = date.today().isoformat()
    current_week = week_number or get_week_number(date.today())

    # 获取执行者名称
    cursor.execute("SELECT name FROM users WHERE id = ?", (executor_id,))
    row = cursor.fetchone()
    executor_name = row["name"] if row else "未知"

    # 1. 本周新增（该执行者，week_number = current_week）
    cursor.execute("""
        SELECT t.*, u.name as executor_name
        FROM todos t LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.executor_id = ? AND t.week_number = ?
        ORDER BY t.created_at DESC
    """, (executor_id, current_week))
    new_this_week = [dict(r) for r in cursor.fetchall()]

    # 2. 本周完成（该执行者，本周有进展更新且 status=1）
    cursor.execute("""
        SELECT DISTINCT t.*, u.name as executor_name
        FROM todos t
        LEFT JOIN users u ON t.executor_id = u.id
        JOIN todo_progress tp ON t.id = tp.todo_id
        WHERE t.executor_id = ? AND t.status = 1 AND tp.week_number = ?
        ORDER BY t.updated_at DESC
    """, (executor_id, current_week))
    completed_this_week = [dict(r) for r in cursor.fetchall()]

    # 3. 本周有进展（该执行者，本周有进展更新且 status=0）
    cursor.execute("""
        SELECT DISTINCT t.*, u.name as executor_name
        FROM todos t
        LEFT JOIN users u ON t.executor_id = u.id
        JOIN todo_progress tp ON t.id = tp.todo_id
        WHERE t.executor_id = ? AND t.status = 0 AND tp.week_number = ?
          AND t.id NOT IN (
              SELECT DISTINCT todo_id FROM todo_progress
              WHERE week_number = ? AND todo_id IN (
                  SELECT id FROM todos WHERE executor_id = ? AND status = 0
              )
          )
        ORDER BY t.updated_at DESC
    """, (executor_id, current_week, current_week, executor_id))
    # 简化：直接查本周有进展的未完成任务
    cursor.execute("""
        SELECT DISTINCT t.*, u.name as executor_name
        FROM todos t
        LEFT JOIN users u ON t.executor_id = u.id
        JOIN todo_progress tp ON t.id = tp.todo_id
        WHERE t.executor_id = ? AND t.status = 0 AND tp.week_number = ?
        ORDER BY t.updated_at DESC
    """, (executor_id, current_week))
    in_progress_with_update = [dict(r) for r in cursor.fetchall()]

    # 去重：从 in_progress_with_update 中排除 completed_this_week 中的任务
    completed_ids = {t["id"] for t in completed_this_week}
    in_progress_with_update = [t for t in in_progress_with_update if t["id"] not in completed_ids]

    # 4. 延迟中的待办（该执行者，status=0 且延迟）
    cursor.execute("""
        SELECT t.*, u.name as executor_name,
               CAST(julianday(?) - julianday(t.plan_date) AS INTEGER) as delay_days
        FROM todos t LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.executor_id = ? AND t.status = 0 AND julianday(?) > julianday(t.plan_date)
        ORDER BY delay_days DESC
    """, (today_iso, executor_id, today_iso))
    delayed = [dict(r) for r in cursor.fetchall()]

    # 5. 全部在途（该执行者，status=0）
    cursor.execute("""
        SELECT t.*, u.name as executor_name
        FROM todos t LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.executor_id = ? AND t.status = 0
        ORDER BY t.plan_date ASC
    """, (executor_id,))
    all_in_progress = [dict(r) for r in cursor.fetchall()]

    return {
        "executor_id": executor_id,
        "executor_name": executor_name,
        "current_week": current_week,
        "new_this_week": new_this_week,
        "completed_this_week": completed_this_week,
        "in_progress_with_update": in_progress_with_update,
        "delayed": delayed,
        "all_in_progress": all_in_progress
    }


@router.get("/dashboard/overview", response_model=dict)
def get_dashboard_overview(db: sqlite3.Connection = Depends(get_db)):
    """仪表盘综合数据（周会作战室）"""
    cursor = db.cursor()
    current_week = get_week_number(date.today())
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    
    # 1. 基础计数
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0")
    unfinished = cursor.fetchone()["cnt"]
    
    today_iso = today.isoformat()
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0 AND julianday(?) > julianday(plan_date)", (today_iso,))
    delayed = cursor.fetchone()["cnt"]
    
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0 AND plan_date BETWEEN ? AND ?", (today_iso, week_end.isoformat()))
    due_this_week = cursor.fetchone()["cnt"]
    
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE week_number = ?", (current_week,))
    new_this_week = cursor.fetchone()["cnt"]
    
    # 2. 已延迟 TOP 5
    cursor.execute("""
        SELECT t.id, t.task_name, u.name as executor_name,
               CAST(julianday(?) - julianday(t.plan_date) AS INTEGER) as delay_days,
               t.plan_date
        FROM todos t LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.status = 0 AND julianday(?) > julianday(t.plan_date)
        ORDER BY delay_days DESC LIMIT 5
    """, (today_iso, today_iso))
    top_delayed = [dict(row) for row in cursor.fetchall()]
    
    # 3. 本周即将到期
    cursor.execute("""
        SELECT t.id, t.task_name, u.name as executor_name, t.plan_date,
               CAST(julianday(t.plan_date) - julianday(?) AS INTEGER) as days_left
        FROM todos t LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.status = 0 AND t.plan_date >= ? AND t.plan_date <= ?
        ORDER BY t.plan_date ASC LIMIT 5
    """, (today.isoformat(), today.isoformat(), week_end.isoformat()))
    due_soon = [dict(row) for row in cursor.fetchall()]
    
    # 4. 团队负载分布
    cursor.execute("""
        SELECT u.name as executor_name,
               COUNT(CASE WHEN t.status = 0 THEN 1 END) as in_progress,
               COUNT(CASE WHEN t.status = 0 AND julianday(?) > julianday(t.plan_date) THEN 1 END) as delayed
        FROM users u LEFT JOIN todos t ON u.id = t.executor_id
        GROUP BY u.id, u.name
        HAVING in_progress > 0
        ORDER BY in_progress DESC
    """, (today_iso,))
    workload = [dict(row) for row in cursor.fetchall()]
    
    # 5. 周报提交状态
    cursor.execute("SELECT COUNT(*) as cnt FROM users")
    total_users = cursor.fetchone()["cnt"]
    
    cursor.execute("""
        SELECT u.name FROM users u
        WHERE EXISTS (
            SELECT 1 FROM weekly_reports wr
            WHERE wr.user_id = u.id AND wr.week_number = ?
        )
    """, (current_week,))
    submitted = [row["name"] for row in cursor.fetchall()]
    
    cursor.execute("""
        SELECT u.name FROM users u
        WHERE NOT EXISTS (
            SELECT 1 FROM weekly_reports wr
            WHERE wr.user_id = u.id AND wr.week_number = ?
        )
    """, (current_week,))
    missing = [row["name"] for row in cursor.fetchall()]
    
    # 6. 近4周趋势
    trend = []
    for w in range(current_week - 3, current_week + 1):
        cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE week_number = ?", (w,))
        created = cursor.fetchone()["cnt"]
        # 完成数：这一周内有进展更新且当前状态为完成的任务（简化：按create_week统计completed不精确，改用当周有progress_human且status=1）
        cursor.execute("""
            SELECT COUNT(DISTINCT t.id) as cnt FROM todos t
            JOIN todo_progress tp ON t.id = tp.todo_id
            WHERE tp.week_number = ? AND t.status = 1
        """, (w,))
        completed = cursor.fetchone()["cnt"]
        trend.append({"week": w, "created": created, "completed": completed})
    
    return {
        "current_week": current_week,
        "unfinished": unfinished,
        "delayed": delayed,
        "due_this_week": due_this_week,
        "new_this_week": new_this_week,
        "report_submitted": len(submitted),
        "report_total": total_users,
        "top_delayed": top_delayed,
        "due_soon": due_soon,
        "workload": workload,
        "report_status": {"submitted": submitted, "missing": missing},
        "weekly_trend": trend
    }


@router.get("/dashboard/health", response_model=dict)
def get_dashboard_health(db: sqlite3.Connection = Depends(get_db)):
    """仪表盘：团队健康度中心"""
    cursor = db.cursor()
    current_week = get_week_number(date.today())
    
    # 1. 基础计数
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0")
    unfinished = cursor.fetchone()["cnt"]
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 1")
    completed = cursor.fetchone()["cnt"]
    total = unfinished + completed
    
    # 完成率
    completion_rate = round(completed / total * 100, 1) if total > 0 else 0
    
    today_iso = date.today().isoformat()
    # 按时完成率（已完成且 plan_date >= 今天 或 plan_date 为空）
    cursor.execute("""
        SELECT COUNT(*) as cnt FROM todos 
        WHERE status = 1 AND (plan_date IS NULL OR julianday(?) <= julianday(plan_date))
    """, (today_iso,))
    ontime_completed = cursor.fetchone()["cnt"]
    ontime_rate = round(ontime_completed / completed * 100, 1) if completed > 0 else 0
    
    # 2. 周报合规
    cursor.execute("SELECT COUNT(*) as cnt FROM users")
    total_users = cursor.fetchone()["cnt"]
    cursor.execute("SELECT COUNT(DISTINCT user_id) as cnt FROM weekly_reports WHERE week_number = ?", (current_week,))
    report_submitted = cursor.fetchone()["cnt"]
    report_rate = round(report_submitted / total_users * 100, 1) if total_users > 0 else 0
    
    # 3. 负载均衡度（用标准差计算，越均衡分数越高）
    cursor.execute("""
        SELECT u.name, COUNT(CASE WHEN t.status = 0 THEN 1 END) as cnt
        FROM users u LEFT JOIN todos t ON u.id = t.executor_id
        GROUP BY u.id, u.name
    """)
    loads = [row["cnt"] for row in cursor.fetchall() if row["cnt"] is not None]
    avg_load = round(sum(loads) / len(loads), 1) if loads else 0
    if len(loads) > 1 and avg_load > 0:
        variance = sum((x - avg_load) ** 2 for x in loads) / len(loads)
        std = variance ** 0.5
        balance_score = max(0, min(100, 100 - (std / avg_load) * 50))  # 标准差相对于均值的比例
    else:
        balance_score = 100
    
    # 4. 健康度评分（加权）
    health_score = int(
        completion_rate * 0.35 +
        ontime_rate * 0.30 +
        report_rate * 0.20 +
        balance_score * 0.15
    )
    
    # 5. 上周对比
    last_week = current_week - 1
    cursor.execute("""
        SELECT COUNT(DISTINCT user_id) as cnt FROM weekly_reports WHERE week_number = ?
    """, (last_week,))
    last_report = cursor.fetchone()["cnt"]
    last_report_rate = round(last_report / total_users * 100, 1) if total_users > 0 else 0
    
    cursor.execute("""
        SELECT COUNT(DISTINCT t.id) as cnt FROM todos t
        JOIN todo_progress tp ON t.id = tp.todo_id
        WHERE tp.week_number = ? AND t.status = 1
    """, (last_week,))
    last_completed = cursor.fetchone()["cnt"] or 0
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE week_number = ?", (last_week,))
    last_created = cursor.fetchone()["cnt"] or 0
    last_total = unfinished + completed  # 近似，因为总数变化不大
    last_completion_rate = round(last_completed / last_total * 100, 1) if last_total > 0 else 0
    
    # 6. 个人排行榜（本周完成数）
    cursor.execute("""
        SELECT u.name as executor_name, COUNT(t.id) as completed_count
        FROM users u
        JOIN todos t ON u.id = t.executor_id
        JOIN todo_progress tp ON t.id = tp.todo_id
        WHERE tp.week_number = ? AND t.status = 1
        GROUP BY u.id, u.name
        ORDER BY completed_count DESC
        LIMIT 5
    """, (current_week,))
    top_performers = [dict(row) for row in cursor.fetchall()]
    
    # 7. 需要关注名单（过载 + 未交周报）
    cursor.execute("""
        SELECT u.name,
               COUNT(CASE WHEN t.status = 0 THEN 1 END) as in_progress,
               COUNT(CASE WHEN t.status = 0 AND julianday(?) > julianday(t.plan_date) THEN 1 END) as delayed
        FROM users u LEFT JOIN todos t ON u.id = t.executor_id
        GROUP BY u.id, u.name
        HAVING in_progress >= 6
        ORDER BY in_progress DESC
    """, (today_iso,))
    overloaded = [dict(row) for row in cursor.fetchall()]
    
    cursor.execute("""
        SELECT u.name FROM users u
        WHERE NOT EXISTS (
            SELECT 1 FROM weekly_reports wr
            WHERE wr.user_id = u.id AND wr.week_number = ?
        )
    """, (current_week,))
    report_missing = [row["name"] for row in cursor.fetchall()]
    
    # 8. 逾期任务年龄分布
    cursor.execute("""
        SELECT 
            CASE 
                WHEN CAST(julianday(?) - julianday(plan_date) AS INTEGER) <= 7 THEN '1-7天'
                WHEN CAST(julianday(?) - julianday(plan_date) AS INTEGER) <= 30 THEN '8-30天'
                ELSE '>30天'
            END as age_group,
            COUNT(*) as cnt
        FROM todos WHERE status = 0 AND julianday(?) > julianday(plan_date)
        GROUP BY age_group
    """, (today_iso, today_iso, today_iso))
    delay_distribution = {row["age_group"]: row["cnt"] for row in cursor.fetchall()}
    
    # 9. 连续未交周报（查最近4周）
    streaks = []
    cursor.execute("SELECT id, name FROM users")
    for user in cursor.fetchall():
        consecutive_missing = 0
        for w in range(current_week, current_week - 4, -1):
            cursor.execute("SELECT 1 FROM weekly_reports WHERE user_id = ? AND week_number = ?", (user["id"], w))
            if cursor.fetchone():
                break
            consecutive_missing += 1
        if consecutive_missing > 0:
            streaks.append({"name": user["name"], "weeks": consecutive_missing})
    streaks.sort(key=lambda x: x["weeks"], reverse=True)
    
    return {
        "current_week": current_week,
        "health_score": health_score,
        "completion_rate": completion_rate,
        "ontime_rate": ontime_rate,
        "report_rate": report_rate,
        "avg_load": avg_load,
        "balance_score": round(balance_score, 1),
        "vs_last_week": {
            "completion_rate": round(completion_rate - last_completion_rate, 1),
            "report_rate": round(report_rate - last_report_rate, 1),
        },
        "top_performers": top_performers,
        "overloaded": overloaded,
        "report_missing": report_missing,
        "delay_distribution": delay_distribution,
        "report_streaks": streaks[:5]
    }


@router.get("/dashboard/lifecycle", response_model=dict)
def get_dashboard_lifecycle(db: sqlite3.Connection = Depends(get_db)):
    """仪表盘：任务生命周期追踪"""
    cursor = db.cursor()
    current_week = get_week_number(date.today())
    today = date.today()
    
    # 1. 吞吐量
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE week_number = ?", (current_week,))
    created_this_week = cursor.fetchone()["cnt"]
    cursor.execute("""
        SELECT COUNT(DISTINCT t.id) as cnt FROM todos t
        JOIN todo_progress tp ON t.id = tp.todo_id
        WHERE tp.week_number = ? AND t.status = 1
    """, (current_week,))
    completed_this_week = cursor.fetchone()["cnt"] or 0
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 0")
    in_progress = cursor.fetchone()["cnt"]
    burn_rate = round(completed_this_week / created_this_week, 2) if created_this_week > 0 else 0
    
    # 2. 平均周期时间（已完成任务的 create_date → updated_at）
    cursor.execute("""
        SELECT AVG(julianday(updated_at) - julianday(create_date)) as avg_cycle
        FROM todos WHERE status = 1
    """)
    row = cursor.fetchone()
    avg_cycle = round(row["avg_cycle"] or 0, 1)
    
    # 3. 任务来源占比
    cursor.execute("""
        SELECT COALESCE(source, 'manual') as src, COUNT(*) as cnt
        FROM todos GROUP BY src
    """)
    source_distribution = {row["src"]: row["cnt"] for row in cursor.fetchall()}
    
    # 4. 各环节转化率
    cursor.execute("SELECT COUNT(*) as cnt FROM todos")
    total_created = cursor.fetchone()["cnt"]
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE has_progress = 1")
    has_progress = cursor.fetchone()["cnt"]
    cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE status = 1")
    completed = cursor.fetchone()["cnt"]
    funnel = {
        "created": total_created,
        "has_progress": has_progress,
        "completed": completed,
        "progress_rate": round(has_progress / total_created * 100, 1) if total_created > 0 else 0,
        "completion_rate": round(completed / total_created * 100, 1) if total_created > 0 else 0,
    }
    
    # 5. 本周活跃任务（有进展更新）
    cursor.execute("""
        SELECT DISTINCT t.id, t.task_name, u.name as executor_name, tp.progress_text, tp.progress_type, tp.created_at
        FROM todos t
        JOIN todo_progress tp ON t.id = tp.todo_id
        LEFT JOIN users u ON t.executor_id = u.id
        WHERE tp.week_number = ?
        ORDER BY tp.created_at DESC
        LIMIT 10
    """, (current_week,))
    recent_active = [dict(row) for row in cursor.fetchall()]
    
    # 6. 近8周每周吞吐数据（新增 vs 完成）
    burn_data = []
    for w in range(current_week - 7, current_week + 1):
        cursor.execute("SELECT COUNT(*) as cnt FROM todos WHERE week_number = ?", (w,))
        week_created = cursor.fetchone()["cnt"]
        cursor.execute("""
            SELECT COUNT(DISTINCT t.id) as cnt FROM todos t
            JOIN todo_progress tp ON t.id = tp.todo_id
            WHERE tp.week_number = ? AND t.status = 1
        """, (w,))
        week_completed = cursor.fetchone()["cnt"] or 0
        burn_data.append({
            "week": w,
            "created": week_created,
            "completed": week_completed,
            "net": week_created - week_completed
        })
    
    return {
        "current_week": current_week,
        "throughput": {
            "created": created_this_week,
            "completed": completed_this_week,
            "in_progress": in_progress,
            "burn_rate": burn_rate
        },
        "avg_cycle_days": avg_cycle,
        "source_distribution": source_distribution,
        "funnel": funnel,
        "recent_active": recent_active,
        "burn_data": burn_data
    }


@router.get("/heatmap")
def get_heatmap_data(db: sqlite3.Connection = Depends(get_db)):
    import re
    from collections import Counter
    from datetime import datetime, timedelta
    cursor = db.cursor()
    date_counts = Counter()
    cursor.execute("SELECT create_date FROM todos WHERE create_date IS NOT NULL")
    for row in cursor.fetchall():
        if row[0]:
            date_counts[row[0]] += 1
    cursor.execute("SELECT progress_text FROM todo_progress")
    for row in cursor.fetchall():
        text = row[0] or ""
        for m in re.finditer(r"(202\d-\d{2}-\d{2})", text):
            date_counts[m.group(1)] += 1
        for m in re.finditer(r"(\d+)月(\d+)日", text):
            month, day = int(m.group(1)), int(m.group(2))
            year = 2025 if month >= 11 else 2026
            date_counts[f"{year}-{month:02d}-{day:02d}"] += 1
        for m in re.finditer(r"(\d+)/(\d+)", text):
            month, day = int(m.group(1)), int(m.group(2))
            year = 2025 if month >= 11 else 2026
            date_counts[f"{year}-{month:02d}-{day:02d}"] += 1
    valid_counts = {}
    for d, cnt in date_counts.items():
        try:
            dt = datetime.strptime(d, "%Y-%m-%d")
            if datetime(2025, 1, 1) <= dt <= datetime(2026, 12, 31):
                valid_counts[d] = cnt
        except:
            pass
    if valid_counts:
        all_dates = [datetime.strptime(d, "%Y-%m-%d") for d in valid_counts.keys()]
        min_date = min(all_dates)
        max_date = max(all_dates)
        start_date = min_date - timedelta(days=min_date.weekday())
        end_date = max_date + timedelta(days=(6 - max_date.weekday()))
    else:
        today = datetime.now()
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
    weeks = []
    current = start_date
    while current <= end_date:
        week = []
        for i in range(7):
            d = current + timedelta(days=i)
            d_str = d.strftime("%Y-%m-%d")
            week.append({"date": d_str, "count": valid_counts.get(d_str, 0)})
        weeks.append(week)
        current += timedelta(days=7)
    return {
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "total_weeks": len(weeks),
        "max_count": max(valid_counts.values()) if valid_counts else 0,
        "weeks": weeks
    }


@router.get("/pending-confirmation", response_model=List[TodoWithExecutor])
def get_pending_confirmation_todos(
    current_user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db)
):
    """获取当前用户待确认的 AI 生成待办"""
    cursor = db.cursor()
    cursor.execute("""
        SELECT t.*, u.name as executor_name
        FROM todos t
        LEFT JOIN users u ON t.executor_id = u.id
        WHERE t.executor_id = ? AND t.confirmed_by_user = 0 AND t.source = 'meeting'
        ORDER BY t.created_at DESC
    """, (current_user["id"],))
    return [dict(row) for row in cursor.fetchall()]


@router.post("/{todo_id}/confirm")
def confirm_todo(
    todo_id: int,
    current_user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db)
):
    """用户确认 AI 生成的待办"""
    cursor = db.cursor()
    # 验证待办属于当前用户
    cursor.execute("SELECT executor_id FROM todos WHERE id = ?", (todo_id,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="待办不存在")
    if row["executor_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="无权确认此待办")
    cursor.execute("""
        UPDATE todos SET confirmed_by_user = 1, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (todo_id,))
    db.commit()
    return {"message": "待办已确认", "todo_id": todo_id}


@router.get("/{todo_id}", response_model=TodoWithExecutor)
def get_todo(todo_id: int, db: sqlite3.Connection = Depends(get_db)):
    """获取单个待办详情"""
    cursor = db.cursor()
    cursor.execute("""
        SELECT t.*, u.name as executor_name 
        FROM todos t 
        LEFT JOIN users u ON t.executor_id = u.id 
        WHERE t.id = ?
    """, (todo_id,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="待办不存在")
    return dict(row)


@router.post("", response_model=Todo)
def create_todo(todo: TodoCreate, db: sqlite3.Connection = Depends(get_db)):
    """创建新待办"""
    cursor = db.cursor()
    
    # 自动计算周数
    week_number = todo.week_number
    if not week_number and todo.create_date:
        week_number = get_week_number(todo.create_date)
    
    # 计算delay_days
    delay_days = calc_delay_days(todo.plan_date)
    
    cursor.execute("""
        INSERT INTO todos (task_name, executor_id, status, create_date, plan_date, 
                          progress_ai, progress_human, meeting_record_id, week_number,
                          priority, source, delay_days, has_progress)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        todo.task_name, todo.executor_id, todo.status, todo.create_date, todo.plan_date,
        todo.progress_ai, todo.progress_human, todo.meeting_record_id, week_number,
        todo.priority, todo.source, delay_days, False
    ))
    db.commit()
    todo_id = cursor.lastrowid
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    return dict(cursor.fetchone())


@router.put("/{todo_id}", response_model=Todo)
def update_todo(todo_id: int, todo: TodoUpdate, db: sqlite3.Connection = Depends(get_db)):
    """更新待办"""
    cursor = db.cursor()
    
    # 先获取当前数据
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    current = cursor.fetchone()
    if not current:
        raise HTTPException(status_code=404, detail="待办不存在")
    current = dict(current)
    
    # 构建动态更新语句
    fields = []
    params = []
    
    if todo.task_name is not None:
        fields.append("task_name = ?")
        params.append(todo.task_name)
    if todo.executor_id is not None:
        fields.append("executor_id = ?")
        params.append(todo.executor_id)
    if todo.status is not None:
        fields.append("status = ?")
        params.append(todo.status)
    if todo.plan_date is not None:
        fields.append("plan_date = ?")
        params.append(todo.plan_date)
        # 重新计算delay_days
        fields.append("delay_days = ?")
        params.append(calc_delay_days(todo.plan_date))
    if todo.progress_ai is not None:
        fields.append("progress_ai = ?")
        params.append(todo.progress_ai)
    if todo.progress_human is not None:
        old_human = current.get('progress_human') or ''
        new_human = todo.progress_human
        fields.append("progress_human = ?")
        params.append(new_human)
        # 如果有新内容且与旧内容不同，写入历史表
        if new_human and new_human.strip() and new_human.strip() != old_human.strip():
            week_num = get_week_number(date.today())
            cursor.execute("""
                INSERT INTO todo_progress (todo_id, progress_text, progress_type, week_number, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (todo_id, new_human, 'human', week_num, datetime.now().isoformat()))
            fields.append("has_progress = ?")
            params.append(True)
            fields.append("last_progress_date = ?")
            params.append(date.today().isoformat())
    if todo.week_number is not None:
        fields.append("week_number = ?")
        params.append(todo.week_number)
    if todo.priority is not None:
        fields.append("priority = ?")
        params.append(todo.priority)
    if todo.source is not None:
        fields.append("source = ?")
        params.append(todo.source)
    if todo.delay_days is not None:
        fields.append("delay_days = ?")
        params.append(todo.delay_days)
    if todo.last_progress_date is not None:
        fields.append("last_progress_date = ?")
        params.append(todo.last_progress_date)
    if todo.has_progress is not None:
        fields.append("has_progress = ?")
        params.append(todo.has_progress)
    
    if not fields:
        raise HTTPException(status_code=400, detail="没有要更新的字段")
    
    fields.append("updated_at = CURRENT_TIMESTAMP")
    params.append(todo_id)
    
    query = f"UPDATE todos SET {', '.join(fields)} WHERE id = ?"
    cursor.execute(query, params)
    db.commit()
    
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="待办不存在")
    
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    return dict(cursor.fetchone())


@router.delete("/{todo_id}")
def delete_todo(todo_id: int, db: sqlite3.Connection = Depends(get_db)):
    """删除待办"""
    cursor = db.cursor()
    cursor.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="待办不存在")
    return {"message": "删除成功"}


@router.post("/{todo_id}/toggle")
def toggle_todo_status(todo_id: int, db: sqlite3.Connection = Depends(get_db)):
    """切换待办完成状态"""
    cursor = db.cursor()
    cursor.execute("""
        UPDATE todos 
        SET status = NOT status, updated_at = CURRENT_TIMESTAMP 
        WHERE id = ?
    """, (todo_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="待办不存在")
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    return dict(cursor.fetchone())


# ========== 进展历史相关接口 ==========

@router.get("/{todo_id}/progress")
def get_todo_progress(todo_id: int, db: sqlite3.Connection = Depends(get_db)):
    """获取某待办的完整进展历史"""
    cursor = db.cursor()
    
    # 验证待办存在
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    todo = cursor.fetchone()
    if not todo:
        raise HTTPException(status_code=404, detail="待办不存在")
    
    # 获取进展历史
    cursor.execute("""
        SELECT * FROM todo_progress 
        WHERE todo_id = ? 
        ORDER BY created_at DESC
    """, (todo_id,))
    progress_list = [dict(row) for row in cursor.fetchall()]
    
    return {
        "todo": dict(todo),
        "progress_list": progress_list
    }


@router.post("/{todo_id}/progress")
def add_todo_progress(
    todo_id: int, 
    progress: TodoProgressCreate, 
    db: sqlite3.Connection = Depends(get_db)
):
    """添加新的进展记录（同时更新todos主表）"""
    cursor = db.cursor()
    
    # 验证待办存在
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    todo = cursor.fetchone()
    if not todo:
        raise HTTPException(status_code=404, detail="待办不存在")
    
    week_num = get_week_number(date.today())
    now = datetime.now().isoformat()
    
    # 插入进展历史
    cursor.execute("""
        INSERT INTO todo_progress (todo_id, progress_text, progress_type, meeting_record_id, week_number, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (todo_id, progress.progress_text, progress.progress_type, 
          progress.meeting_record_id, week_num, now))
    
    # 更新主表
    cursor.execute("""
        UPDATE todos 
        SET progress_human = ?, has_progress = 1, last_progress_date = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (progress.progress_text, date.today().isoformat(), todo_id))
    
    db.commit()
    
    # 返回完整数据
    cursor.execute("""
        SELECT * FROM todo_progress WHERE todo_id = ? ORDER BY created_at DESC
    """, (todo_id,))
    progress_list = [dict(row) for row in cursor.fetchall()]
    
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    updated_todo = dict(cursor.fetchone())
    
    return {
        "todo": updated_todo,
        "progress_list": progress_list
    }


@router.get("/{todo_id}/timeline")
def get_todo_timeline(todo_id: int, db: sqlite3.Connection = Depends(get_db)):
    """获取甘特图时间轴数据（按周聚合）"""
    cursor = db.cursor()
    
    # 获取待办信息
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    todo = cursor.fetchone()
    if not todo:
        raise HTTPException(status_code=404, detail="待办不存在")
    todo = dict(todo)
    
    # 计算周数
    create_date = todo.get('create_date')
    plan_date = todo.get('plan_date')
    create_week = get_week_number(datetime.strptime(create_date, '%Y-%m-%d').date()) if create_date else get_week_number(date.today())
    plan_week = get_week_number(datetime.strptime(plan_date, '%Y-%m-%d').date()) if plan_date else None
    current_week = get_week_number(date.today())
    
    # 获取进展历史
    cursor.execute("""
        SELECT * FROM todo_progress 
        WHERE todo_id = ? 
        ORDER BY week_number ASC, created_at ASC
    """, (todo_id,))
    progress_list = [dict(row) for row in cursor.fetchall()]
    
    # 按周聚合进展
    week_progress = {}
    for p in progress_list:
        wn = p.get('week_number') or get_week_number(datetime.strptime(p['created_at'][:10], '%Y-%m-%d').date())
        if wn not in week_progress:
            week_progress[wn] = p
    
    # 构建时间轴（从创建周到当前周+2，至少显示6周）
    start_week = min(create_week, current_week - 2)
    end_week = max(current_week + 2, plan_week or current_week, start_week + 5)
    
    weeks = []
    for w in range(start_week, end_week + 1):
        p = week_progress.get(w)
        weeks.append({
            "week_number": w,
            "week_label": f"第{w}周",
            "is_current": w == current_week,
            "is_plan": w == plan_week,
            "has_progress": p is not None,
            "progress_text": p.get('progress_text') if p else None,
            "progress_type": p.get('progress_type') if p else None,
            "created_at": p.get('created_at') if p else None
        })
    
    return {
        "todo_id": todo_id,
        "task_name": todo['task_name'],
        "create_week": create_week,
        "plan_week": plan_week,
        "current_week": current_week,
        "weeks": weeks
    }


@router.put("/{todo_id}/plan-date")
def update_plan_date(
    todo_id: int, 
    data: TodoPlanDateUpdate, 
    db: sqlite3.Connection = Depends(get_db)
):
    """单独更新计划完成时间（重新计算delay_days）"""
    cursor = db.cursor()
    
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    todo = cursor.fetchone()
    if not todo:
        raise HTTPException(status_code=404, detail="待办不存在")
    
    delay_days = calc_delay_days(data.plan_date)
    plan_week = get_week_number(data.plan_date) if data.plan_date else None
    
    cursor.execute("""
        UPDATE todos 
        SET plan_date = ?, delay_days = ?, week_number = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (data.plan_date.isoformat() if data.plan_date else None, delay_days, plan_week, todo_id))
    db.commit()
    
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    return dict(cursor.fetchone())

"""
周报管理 API
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from database import get_db
from models import WeeklyReport, WeeklyReportCreate, WeeklyReportUpdate, WeeklyReportWithUser
import sqlite3

router = APIRouter(prefix="/api/weekly-reports", tags=["weekly-reports"])


@router.get("", response_model=List[WeeklyReportWithUser])
def list_reports(
    user_id: Optional[int] = None,
    week_number: Optional[int] = None,
    year: Optional[int] = None,
    db: sqlite3.Connection = Depends(get_db)
):
    """获取周报列表"""
    cursor = db.cursor()
    
    query = """
        SELECT w.*, u.name as user_name 
        FROM weekly_reports w 
        LEFT JOIN users u ON w.user_id = u.id 
        WHERE 1=1
    """
    params = []
    
    if user_id:
        query += " AND w.user_id = ?"
        params.append(user_id)
    if week_number:
        query += " AND w.week_number = ?"
        params.append(week_number)
    if year:
        query += " AND w.year = ?"
        params.append(year)
    
    query += " ORDER BY w.year DESC, w.week_number DESC, w.created_at DESC"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


@router.get("/{report_id}", response_model=WeeklyReportWithUser)
def get_report(report_id: int, db: sqlite3.Connection = Depends(get_db)):
    """获取单条周报"""
    cursor = db.cursor()
    cursor.execute("""
        SELECT w.*, u.name as user_name 
        FROM weekly_reports w 
        LEFT JOIN users u ON w.user_id = u.id 
        WHERE w.id = ?
    """, (report_id,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="周报不存在")
    return dict(row)


@router.post("", response_model=WeeklyReport)
def create_report(report: WeeklyReportCreate, db: sqlite3.Connection = Depends(get_db)):
    """创建周报"""
    cursor = db.cursor()
    cursor.execute("""
        INSERT INTO weekly_reports (user_id, week_number, year, content, meeting_record_id)
        VALUES (?, ?, ?, ?, ?)
    """, (report.user_id, report.week_number, report.year, report.content, report.meeting_record_id))
    db.commit()
    report_id = cursor.lastrowid
    cursor.execute("SELECT * FROM weekly_reports WHERE id = ?", (report_id,))
    return dict(cursor.fetchone())


@router.put("/{report_id}", response_model=WeeklyReport)
def update_report(report_id: int, report: WeeklyReportUpdate, db: sqlite3.Connection = Depends(get_db)):
    """更新周报"""
    cursor = db.cursor()
    
    fields = []
    params = []
    
    if report.content is not None:
        fields.append("content = ?")
        params.append(report.content)
    if report.week_number is not None:
        fields.append("week_number = ?")
        params.append(report.week_number)
    if report.meeting_record_id is not None:
        fields.append("meeting_record_id = ?")
        params.append(report.meeting_record_id)
    
    if not fields:
        raise HTTPException(status_code=400, detail="没有要更新的字段")
    
    fields.append("updated_at = CURRENT_TIMESTAMP")
    params.append(report_id)
    
    query = f"UPDATE weekly_reports SET {', '.join(fields)} WHERE id = ?"
    cursor.execute(query, params)
    db.commit()
    
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="周报不存在")
    
    cursor.execute("SELECT * FROM weekly_reports WHERE id = ?", (report_id,))
    return dict(cursor.fetchone())


@router.get("/week/{week_number}", response_model=list)
def get_reports_by_week(week_number: int, year: Optional[int] = None, db: sqlite3.Connection = Depends(get_db)):
    """获取某周全量周报（含用户信息，用于会议室）"""
    cursor = db.cursor()
    query = """
        SELECT w.*, u.name as user_name, u.nickname as user_nickname
        FROM weekly_reports w
        LEFT JOIN users u ON w.user_id = u.id
        WHERE w.week_number = ?
    """
    params = [week_number]
    if year:
        query += " AND w.year = ?"
        params.append(year)
    query += " ORDER BY w.created_at DESC"
    cursor.execute(query, params)
    return [dict(row) for row in cursor.fetchall()]


@router.post("/{report_id}/ai-score")
def set_ai_score(report_id: int, score: int, comment: str = "", dimensions: str = "", db: sqlite3.Connection = Depends(get_db)):
    """设置周报AI评分"""
    cursor = db.cursor()
    cursor.execute("""
        UPDATE weekly_reports SET ai_score = ?, ai_comment = ?, ai_dimensions = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (score, comment, dimensions, report_id))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="周报不存在")
    return {"message": "评分已更新"}


@router.delete("/{report_id}")
def delete_report(report_id: int, db: sqlite3.Connection = Depends(get_db)):
    """删除周报"""
    cursor = db.cursor()
    cursor.execute("DELETE FROM weekly_reports WHERE id = ?", (report_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="周报不存在")
    return {"message": "删除成功"}

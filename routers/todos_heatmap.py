"""
热力图数据 API
"""
from fastapi import APIRouter, Depends
from database import get_db
import sqlite3
import re
from collections import Counter
from datetime import datetime, timedelta

router = APIRouter(prefix="/api/todos", tags=["todos"])


@router.get("/heatmap")
def get_heatmap_data(db: sqlite3.Connection = Depends(get_db)):
    """获取GitHub风格热力图数据"""
    cursor = db.cursor()
    date_counts = Counter()
    
    # 从create_date收集
    cursor.execute("SELECT create_date FROM todos WHERE create_date IS NOT NULL")
    for row in cursor.fetchall():
        if row[0]:
            date_counts[row[0]] += 1
    
    # 从progress_text中提取日期
    cursor.execute("SELECT progress_text FROM todo_progress")
    for row in cursor.fetchall():
        text = row[0] or ""
        for m in re.finditer(r"(202\d-\d{2}-\d{2})", text):
            date_counts[m.group(1)] += 1
        for m in re.finditer(r"(\d{1,2})月(\d{1,2})日", text):
            month, day = int(m.group(1)), int(m.group(2))
            year = 2025 if month >= 11 else 2026
            date_counts[f"{year}-{month:02d}-{day:02d}"] += 1
        for m in re.finditer(r"(\d{1,2})/(\d{1,2})", text):
            month, day = int(m.group(1)), int(m.group(2))
            year = 2025 if month >= 11 else 2026
            date_counts[f"{year}-{month:02d}-{day:02d}"] += 1
    
    # 过滤有效日期
    valid_counts = {}
    for d, cnt in date_counts.items():
        try:
            dt = datetime.strptime(d, "%Y-%m-%d")
            if datetime(2025, 1, 1) <= dt <= datetime(2026, 12, 31):
                valid_counts[d] = cnt
        except:
            pass
    
    # 生成周数据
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

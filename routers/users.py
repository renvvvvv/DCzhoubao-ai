"""
用户管理 API
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import List
from database import get_db
from models import User, UserCreate
import sqlite3

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=List[User])
def list_users(db: sqlite3.Connection = Depends(get_db)):
    """获取所有用户列表"""
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users ORDER BY name")
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


@router.get("/{user_id}", response_model=User)
def get_user(user_id: int, db: sqlite3.Connection = Depends(get_db)):
    """获取单个用户"""
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="用户不存在")
    return dict(row)


@router.post("", response_model=User)
def create_user(user: UserCreate, db: sqlite3.Connection = Depends(get_db)):
    """创建新用户"""
    cursor = db.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (ou_id, name, nickname, role) VALUES (?, ?, ?, ?)",
            (user.ou_id, user.name, user.nickname, user.role)
        )
        db.commit()
        user_id = cursor.lastrowid
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        return dict(cursor.fetchone())
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="ou_id已存在")


@router.put("/{user_id}", response_model=User)
def update_user(user_id: int, user: UserCreate, db: sqlite3.Connection = Depends(get_db)):
    """更新用户信息"""
    cursor = db.cursor()
    cursor.execute(
        "UPDATE users SET ou_id = ?, name = ?, nickname = ?, role = ? WHERE id = ?",
        (user.ou_id, user.name, user.nickname, user.role, user_id)
    )
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="用户不存在")
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    return dict(cursor.fetchone())


@router.delete("/{user_id}")
def delete_user(user_id: int, db: sqlite3.Connection = Depends(get_db)):
    """删除用户"""
    cursor = db.cursor()
    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="用户不存在")
    return {"message": "删除成功"}

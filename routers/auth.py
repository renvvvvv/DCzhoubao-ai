"""
认证路由 - 简单 Cookie 登录
"""
import sqlite3
from fastapi import APIRouter, Depends, HTTPException, Response, Request, Form
from passlib.context import CryptContext

from database import get_db
from models import UserRegister

router = APIRouter(prefix="/api/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def get_current_user(request: Request, db: sqlite3.Connection = Depends(get_db)):
    user_id = request.cookies.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="未登录")
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (int(user_id),))
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="用户不存在")
    return dict(row)


def get_current_user_optional(request: Request, db: sqlite3.Connection = Depends(get_db)):
    user_id = request.cookies.get("user_id")
    if not user_id:
        return None
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (int(user_id),))
    row = cursor.fetchone()
    if not row:
        return None
    return dict(row)


@router.post("/register")
def register(response: Response, user: UserRegister, db: sqlite3.Connection = Depends(get_db)):
    """用户注册"""
    cursor = db.cursor()
    cursor.execute("SELECT id, password_hash FROM users WHERE ou_id = ?", (user.ou_id,))
    existing = cursor.fetchone()

    password_hash = get_password_hash(user.password)

    if existing:
        if not existing["password_hash"]:
            cursor.execute(
                "UPDATE users SET name = ?, nickname = ?, password_hash = ? WHERE id = ?",
                (user.name, user.nickname or user.name, password_hash, existing["id"])
            )
            db.commit()
            response.set_cookie(key="user_id", value=str(existing["id"]), httponly=True, path="/")
            return {"id": existing["id"], "ou_id": user.ou_id, "name": user.name, "message": "账号激活成功"}
        else:
            raise HTTPException(status_code=400, detail="账号已存在")

    cursor.execute(
        "INSERT INTO users (ou_id, name, nickname, role, password_hash) VALUES (?, ?, ?, ?, ?)",
        (user.ou_id, user.name, user.nickname or user.name, "member", password_hash)
    )
    db.commit()
    user_id = cursor.lastrowid
    response.set_cookie(key="user_id", value=str(user_id), httponly=True, path="/")
    return {"id": user_id, "ou_id": user.ou_id, "name": user.name, "message": "注册成功"}


@router.post("/login")
def login(
    response: Response,
    username: str = Form(...),
    password: str = Form(...),
    db: sqlite3.Connection = Depends(get_db)
):
    """用户登录 - 验证成功后写 Cookie"""
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users WHERE ou_id = ?", (username,))
    row = cursor.fetchone()

    if not row:
        raise HTTPException(status_code=400, detail="账号或密码错误")

    user = dict(row)
    if not user.get("password_hash"):
        raise HTTPException(status_code=400, detail="账号未设置密码")

    if not verify_password(password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="账号或密码错误")

    response.set_cookie(key="user_id", value=str(user["id"]), httponly=True, path="/")
    return {"message": "登录成功"}


@router.post("/logout")
def logout(response: Response):
    """退出登录 - 清除 Cookie"""
    response.delete_cookie(key="user_id", path="/")
    return {"message": "退出成功"}


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    """获取当前登录用户信息"""
    return {
        "id": current_user["id"],
        "ou_id": current_user["ou_id"],
        "name": current_user["name"],
        "nickname": current_user.get("nickname"),
        "role": current_user.get("role", "member"),
    }

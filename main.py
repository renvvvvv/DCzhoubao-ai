"""
DC运维周例会管理系统 - FastAPI主入口
"""
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from pathlib import Path
import os

from database import init_database, migrate_add_columns
from routers import todos, weekly_reports, meetings, ai, users, auth
from routers.auth import get_current_user_optional

# 子路径配置（用于反向代理子目录部署）
ROOT_PATH = os.environ.get("ROOT_PATH", "")

# 创建应用
app = FastAPI(
    title="DC运维周例会管理系统",
    description="基于SQLite的待办/周报管理系统，支持AI自动解析会议纪要",
    version="1.0.0",
    root_path=ROOT_PATH
)

# 静态文件和模板
BASE_DIR = Path(__file__).parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# 注册路由
app.include_router(todos.router)
app.include_router(weekly_reports.router)
app.include_router(meetings.router)
app.include_router(ai.router)
app.include_router(users.router)
app.include_router(auth.router)


@app.on_event("startup")
def startup_event():
    """应用启动时初始化数据库"""
    init_database()
    migrate_add_columns()


# ===== 流程介绍首页 =====
@app.get("/guide", response_class=HTMLResponse)
def guide_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """首页 - 系统使用流程介绍"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "guide.html", {"user": current_user})


# ===== 公开页面 =====
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """登录页面"""
    if current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/", status_code=302)
    return templates.TemplateResponse(request, "login.html")


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """注册页面"""
    if current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/", status_code=302)
    return templates.TemplateResponse(request, "register.html")


# ===== 受保护页面（需登录） =====
@app.get("/", response_class=HTMLResponse)
def index(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """首页 - 仪表盘"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "index.html", {"user": current_user})


@app.get("/todos", response_class=HTMLResponse)
def todos_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """待办管理页面"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "todos.html", {"user": current_user})


@app.get("/weekly-report", response_class=HTMLResponse)
def weekly_report_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """周报填写页面"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "weekly_report.html", {"user": current_user})


@app.get("/meeting", response_class=HTMLResponse)
def meeting_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """会议纪要页面"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "meeting.html", {"user": current_user})


@app.get("/meeting-room", response_class=HTMLResponse)
def meeting_room_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """会议室页面（周会全流程）"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "meeting_room.html", {"user": current_user})


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, current_user: dict = Depends(get_current_user_optional)):
    """个人中心页面"""
    if not current_user:
        return RedirectResponse(url=f"{ROOT_PATH}/login", status_code=302)
    return templates.TemplateResponse(request, "profile.html", {"user": current_user})


if __name__ == "__main__":
    import uvicorn
    from config import HOST, PORT
    uvicorn.run(app, host=HOST, port=PORT)

"""
Pydantic 数据模型
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime


# ========== User 模型 ==========
class UserBase(BaseModel):
    ou_id: str
    name: str
    nickname: Optional[str] = None
    role: str = "member"


class UserCreate(UserBase):
    password: Optional[str] = None


class UserRegister(BaseModel):
    ou_id: str
    name: str
    password: str
    nickname: Optional[str] = None


class UserLogin(BaseModel):
    ou_id: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class User(UserBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ========== TodoProgress 模型 ==========
class TodoProgressBase(BaseModel):
    todo_id: int
    progress_text: str
    progress_type: str = "human"  # human/ai/meeting
    meeting_record_id: Optional[int] = None


class TodoProgressCreate(TodoProgressBase):
    pass


class TodoProgress(TodoProgressBase):
    id: int
    week_number: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TodoProgressResponse(BaseModel):
    progress_list: List[TodoProgress] = []
    todo: Optional[dict] = None


class TodoTimelineItem(BaseModel):
    week_number: int
    week_label: str
    has_progress: bool
    progress_text: Optional[str] = None
    progress_type: Optional[str] = None
    created_at: Optional[datetime] = None


class TodoTimeline(BaseModel):
    todo_id: int
    task_name: str
    create_week: int
    plan_week: Optional[int] = None
    current_week: int
    weeks: List[TodoTimelineItem] = []


class TodoPlanDateUpdate(BaseModel):
    plan_date: date


# ========== Todo 模型 ==========
class TodoBase(BaseModel):
    task_name: str
    executor_id: Optional[int] = None
    status: bool = False
    create_date: Optional[date] = None
    plan_date: Optional[date] = None
    progress_ai: Optional[str] = None
    progress_human: Optional[str] = None
    meeting_record_id: Optional[int] = None
    week_number: Optional[int] = None
    # 新增字段
    priority: str = "normal"
    source: Optional[str] = None
    delay_days: int = 0
    last_progress_date: Optional[date] = None
    has_progress: bool = False


class TodoCreate(TodoBase):
    pass


class TodoUpdate(BaseModel):
    task_name: Optional[str] = None
    executor_id: Optional[int] = None
    status: Optional[bool] = None
    plan_date: Optional[date] = None
    progress_ai: Optional[str] = None
    progress_human: Optional[str] = None
    week_number: Optional[int] = None
    priority: Optional[str] = None
    source: Optional[str] = None
    delay_days: Optional[int] = None
    last_progress_date: Optional[date] = None
    has_progress: Optional[bool] = None


class Todo(TodoBase):
    id: int
    archived_log: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TodoWithExecutor(Todo):
    executor_name: Optional[str] = None


class TodoWithProgress(TodoWithExecutor):
    progress_list: List[TodoProgress] = []


# ========== Todo 筛选模型 ==========
class TodoFilter(BaseModel):
    status: Optional[bool] = None
    executor_id: Optional[int] = None
    week_number: Optional[int] = None
    priority: Optional[str] = None
    has_progress: Optional[bool] = None
    is_delayed: Optional[bool] = None
    create_date_from: Optional[date] = None
    create_date_to: Optional[date] = None
    search: Optional[str] = None


# ========== Todo 统计模型 ==========
class TodoStats(BaseModel):
    total: int
    completed: int
    in_progress: int
    delayed: int
    has_progress_count: int
    no_progress_count: int


# ========== WeeklyReport 模型 ==========
class WeeklyReportBase(BaseModel):
    user_id: int
    week_number: int
    year: int = Field(default_factory=lambda: datetime.now().year)
    content: str
    meeting_record_id: Optional[int] = None


class WeeklyReportCreate(WeeklyReportBase):
    pass


class WeeklyReportUpdate(BaseModel):
    content: Optional[str] = None
    week_number: Optional[int] = None
    meeting_record_id: Optional[int] = None


class WeeklyReport(WeeklyReportBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WeeklyReportWithUser(WeeklyReport):
    user_name: Optional[str] = None


# ========== MeetingRecord 模型 ==========
class MeetingRecordBase(BaseModel):
    meeting_date: date
    week_number: Optional[int] = None
    raw_content: Optional[str] = None
    ai_summary: Optional[str] = None
    file_path: Optional[str] = None


class MeetingRecordCreate(MeetingRecordBase):
    pass


class MeetingRecord(MeetingRecordBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ========== Archive 模型 ==========
class ArchiveBase(BaseModel):
    todo_id: int
    week_number: int
    human_content: Optional[str] = None
    ai_content: Optional[str] = None
    executor_name: Optional[str] = None
    plan_date: Optional[date] = None
    source_meeting_date: Optional[date] = None


class ArchiveCreate(ArchiveBase):
    pass


class Archive(ArchiveBase):
    id: int
    archived_at: datetime

    class Config:
        from_attributes = True


# ========== AI 解析模型 ==========
class TodoUpdateAI(BaseModel):
    todo_id: int
    progress_ai: Optional[str] = None
    status: Optional[bool] = None
    plan_date: Optional[str] = None


class NewTodoAI(BaseModel):
    task_name: str
    executor_name: Optional[str] = None
    plan_date: Optional[str] = None


class AIParseResult(BaseModel):
    updates: List[TodoUpdateAI] = []
    new_todos: List[NewTodoAI] = []


class MeetingParseRequest(BaseModel):
    meeting_content: str
    auto_apply: bool = False


class MeetingParseResponse(BaseModel):
    success: bool
    message: str
    parsed_result: Optional[AIParseResult] = None
    applied_updates: int = 0
    created_todos: int = 0


# ========== Excel 导入模型 ==========
class ExcelImportResponse(BaseModel):
    success: bool
    message: str
    imported_count: int = 0
    skipped_count: int = 0
    errors: List[str] = []

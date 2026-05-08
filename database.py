"""
数据库连接模块 - SQLite
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "dc_weekly.db"


def get_db_connection():
    """获取数据库连接，启用WAL模式提升并发性能"""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def get_db():
    """FastAPI依赖注入函数，直接返回连接"""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_database():
    """初始化数据库，创建所有表"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # users 表 - 参会人/百夫长
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ou_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            nickname TEXT,
            role TEXT DEFAULT 'member',
            password_hash TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # todos 表 - 待办事项（增强版）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT NOT NULL,
            executor_id INTEGER,
            status BOOLEAN DEFAULT FALSE,
            create_date DATE DEFAULT CURRENT_DATE,
            plan_date DATE,
            progress_ai TEXT,
            progress_human TEXT,
            meeting_record_id INTEGER,
            archived_log TEXT,
            week_number INTEGER,
            priority TEXT DEFAULT 'normal',
            source TEXT,
            delay_days INTEGER DEFAULT 0,
            last_progress_date DATE,
            has_progress BOOLEAN DEFAULT FALSE,
            source_meeting_id INTEGER,
            confirmed_by_user BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (executor_id) REFERENCES users(id)
        )
    """)

    # todo_progress 表 - 进展历史
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS todo_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            todo_id INTEGER NOT NULL,
            progress_text TEXT NOT NULL,
            progress_type TEXT DEFAULT 'human',
            meeting_record_id INTEGER,
            week_number INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (todo_id) REFERENCES todos(id) ON DELETE CASCADE
        )
    """)

    # weekly_reports 表 - 周报
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weekly_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            week_number INTEGER NOT NULL,
            year INTEGER NOT NULL,
            content TEXT NOT NULL,
            meeting_record_id INTEGER,
            ai_score INTEGER,
            ai_comment TEXT,
            ai_dimensions TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # meeting_records 表 - 会议纪要
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS meeting_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            meeting_date DATE NOT NULL,
            week_number INTEGER,
            raw_content TEXT,
            ai_summary TEXT,
            file_path TEXT,
            stage TEXT DEFAULT 'finished',
            participants TEXT,
            ai_parsed_todos TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # archives 表 - 归档记录
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS archives (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            todo_id INTEGER NOT NULL,
            week_number INTEGER NOT NULL,
            human_content TEXT,
            ai_content TEXT,
            executor_name TEXT,
            plan_date DATE,
            source_meeting_date DATE,
            archived_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (todo_id) REFERENCES todos(id)
        )
    """)

    conn.commit()
    conn.close()
    print(f"数据库初始化完成: {DB_PATH}")


def migrate_add_columns():
    """迁移：为现有todos表添加新字段"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 检查并添加新字段
    new_columns = [
        ("priority", "TEXT DEFAULT 'normal'"),
        ("source", "TEXT"),
        ("delay_days", "INTEGER DEFAULT 0"),
        ("last_progress_date", "DATE"),
        ("has_progress", "BOOLEAN DEFAULT FALSE"),
    ]

    for col_name, col_def in new_columns:
        try:
            cursor.execute(f"ALTER TABLE todos ADD COLUMN {col_name} {col_def}")
            print(f"添加字段: {col_name}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e):
                print(f"字段已存在: {col_name}")
            else:
                raise

    # 迁移：users 表添加 password_hash
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        print("添加字段: users.password_hash")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("字段已存在: users.password_hash")
        else:
            raise

    # 迁移：weekly_reports 添加 AI 评分字段
    for col_name, col_def in [
        ("ai_score", "INTEGER"),
        ("ai_comment", "TEXT"),
        ("ai_dimensions", "TEXT"),
    ]:
        try:
            cursor.execute(f"ALTER TABLE weekly_reports ADD COLUMN {col_name} {col_def}")
            print(f"添加字段: weekly_reports.{col_name}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e):
                print(f"字段已存在: weekly_reports.{col_name}")
            else:
                raise

    # 迁移：todos 添加会议来源字段
    for col_name, col_def in [
        ("source_meeting_id", "INTEGER"),
        ("confirmed_by_user", "BOOLEAN DEFAULT TRUE"),
    ]:
        try:
            cursor.execute(f"ALTER TABLE todos ADD COLUMN {col_name} {col_def}")
            print(f"添加字段: todos.{col_name}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e):
                print(f"字段已存在: todos.{col_name}")
            else:
                raise

    # 迁移：meeting_records 添加会议阶段字段
    for col_name, col_def in [
        ("stage", "TEXT DEFAULT 'finished'"),
        ("participants", "TEXT"),
        ("ai_parsed_todos", "TEXT"),
    ]:
        try:
            cursor.execute(f"ALTER TABLE meeting_records ADD COLUMN {col_name} {col_def}")
            print(f"添加字段: meeting_records.{col_name}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e):
                print(f"字段已存在: meeting_records.{col_name}")
            else:
                raise

    conn.commit()
    conn.close()
    print("数据库迁移完成")


if __name__ == "__main__":
    init_database()
    migrate_add_columns()

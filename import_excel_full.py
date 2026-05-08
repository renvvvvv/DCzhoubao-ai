# -*- coding: utf-8 -*-
"""
Excel 全量导入脚本 - 将最新待办记录全量集成到项目数据库
流程：
1. 删除旧 file1/file2/merged 数据及关联 todo_progress
2. 从根目录读取最新两个 Excel 文件
3. 全量导入（无日期过滤）
4. 文件2 的历史周进度拆分到 todo_progress 表
5. 更新 delay_days
"""
import sqlite3
import pandas as pd
import re
from pathlib import Path
from datetime import datetime, date, timedelta

DB_PATH = Path(__file__).parent / "data" / "dc_weekly.db"
PROJECT_ROOT = Path(__file__).parent.parent  # 0428-1 根目录

NAME_TO_OU_ID = {
    "邓昊": "ou_6cbce3311869ab51d67a30ad98a2c0b2",
    "邓昀": "ou_6cbce3311869ab51d67a30ad98a2c0b2",
    "王小康": "ou_a62d162b2dd143b98e4e5208445d1158",
    "艾虎": "ou_3011d2ec161a4c3f8078f73a559703ed",
    "付正全": "ou_a8d3aa7c9f475534c45dc77c215d543d",
    "宫伟达": "ou_4be9d72cbd69471c82e210a62fec5d6e",
    "申金德": "ou_032a56dbd8c87f8391ffac410e37d5af",
    "王金超": "ou_45159a07407a82298023cc1992bf2e8a",
    "王郑建": "ou_c0c5debdf036a878ca5674a6f9dde129",
    "杨晓颖": "ou_ec581f2c29169acc9395039523e6b5ed",
    "张龙": "ou_cde568658087d1eccbcc3c1db2802219",
    "张胥": "ou_86c53fcbc61ae50ae68091f3097f6ba8",
    "赵理": "ou_99844051057f0fbb68bc3fa5db75f3a3",
    "胡安平": "ou_749fc560d4cf4cc5df79263a157cd945",
    "闫昆": "ou_9ebceeaf365bab8d7bf78a7121dbdd3b",
    "张晛": "ou_e8db08e45f402779b0b0f9b4626a72f7",
    "张晫": "ou_e8db08e45f402779b0b0f9b4626a72f7",
    "杨磊": "ou_74badf8bedf7f9f3575868c9e97ef8b2",
    "丁瑞": "ou_90fab834fa335b641effac4ab79bd95d",
    "王子敬": "ou_48f6e3157cf3c319f88d35a7546065ab",
}


def get_db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_user_id_by_name(conn, name):
    cursor = conn.cursor()
    if not name or pd.isna(name):
        return None
    name = str(name).strip()
    for sep in [",", "，", "、"]:
        if sep in name:
            name = name.split(sep)[0].strip()
            break
    ou_id = NAME_TO_OU_ID.get(name)
    if not ou_id:
        cursor.execute("SELECT id, name FROM users WHERE name LIKE ?", (f"%{name}%",))
        row = cursor.fetchone()
        if row:
            return row["id"]
        return None
    cursor.execute("SELECT id FROM users WHERE ou_id = ?", (ou_id,))
    row = cursor.fetchone()
    return row["id"] if row else None


def parse_date(val):
    if pd.isna(val):
        return None
    if isinstance(val, (datetime, date)):
        return val.date() if isinstance(val, datetime) else val
    if isinstance(val, str):
        val = val.strip()
        if not val or val in ["无", "-", "/", "\\", "NaT"]:
            return None
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%Y.%m.%d", "%m月%d日"]:
            try:
                return datetime.strptime(val, fmt).date()
            except ValueError:
                continue
        try:
            return (pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(float(val)))).date()
        except Exception:
            pass
    return None


def parse_status(val):
    if pd.isna(val):
        return False
    val_str = str(val).strip().lower()
    return val_str in ["完成", "已完成", "done", "true", "1", "是", "yes", "完成"] or float(val) == 1.0


def clean_progress(val):
    if pd.isna(val):
        return None
    val = str(val).strip()
    if val.lower() in ['nan', 'none', 'nat', '']:
        return None
    return val


def get_week_number(d: date) -> int:
    """根据日期计算周数（以2026-04-07为第15周基准）"""
    base_date = date(2026, 4, 7)
    week_diff = (d - base_date).days // 7
    return 15 + week_diff


def calc_delay_days(plan_date):
    if not plan_date:
        return 0
    today = date.today()
    if isinstance(plan_date, str):
        plan_date = parse_date(plan_date)
    if today > plan_date:
        return (today - plan_date).days
    return 0


def clear_old_excel_data(conn):
    """删除旧 file1/file2/merged 数据及关联的 todo_progress"""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM todos WHERE source IN ('file1', 'file2', 'merged')"
    )
    todo_ids = [row["id"] for row in cursor.fetchall()]
    if todo_ids:
        placeholders = ",".join("?" * len(todo_ids))
        cursor.execute(f"DELETE FROM todo_progress WHERE todo_id IN ({placeholders})", todo_ids)
        cursor.execute(f"DELETE FROM todos WHERE id IN ({placeholders})", todo_ids)
        print(f"已清理旧数据: 删除 {len(todo_ids)} 条 todos 及其关联 progress")
    else:
        print("没有旧的 file1/file2/merged 数据需要清理")
    conn.commit()


def import_file1(conn):
    """导入 团队周报（form版）_TODO 任务for AI.xlsx"""
    file_path = PROJECT_ROOT / "团队周报（form版）_TODO 任务for AI.xlsx"
    if not file_path.exists():
        raise FileNotFoundError(f"找不到文件1: {file_path}")

    cursor = conn.cursor()
    df = pd.read_excel(file_path)
    print(f"文件1总记录数: {len(df)}")

    imported = 0
    skipped = 0
    todo_id_map = {}  # (task_name, executor_id) -> todo_id

    for idx, row in df.iterrows():
        try:
            task_name = str(row.get("任务名称", "")).strip()
            if not task_name:
                skipped += 1
                continue

            create_date = parse_date(row.get("创建日期"))
            executor_name = str(row.get("任务执行人", "")).strip() if pd.notna(row.get("任务执行人")) else ""
            executor_id = get_user_id_by_name(conn, executor_name)

            plan_date = parse_date(row.get("计划完成时间"))
            status = parse_status(row.get("完成状态"))
            progress_human = clean_progress(row.get("当周进度更新（人）"))
            progress_ai = clean_progress(row.get("当周进度记录（AI）"))
            archived_log = clean_progress(row.get("执行日志（AI自动归档）"))

            week_number = get_week_number(create_date) if create_date else None
            has_progress = bool(progress_human or progress_ai)
            delay_days = calc_delay_days(plan_date) if not status else 0

            cursor.execute(
                """
                INSERT INTO todos (
                    task_name, executor_id, status, create_date, plan_date,
                    progress_ai, progress_human, archived_log,
                    week_number, priority, source, has_progress, delay_days, confirmed_by_user
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (task_name, executor_id, status, create_date, plan_date,
                 progress_ai, progress_human, archived_log,
                 week_number, "normal", "file1", has_progress, delay_days, True)
            )
            todo_id = cursor.lastrowid
            todo_id_map[(task_name, executor_id)] = todo_id
            imported += 1

        except Exception as e:
            print(f"  文件1第{idx+1}行导入失败: {e}")

    conn.commit()
    print(f"文件1导入完成: 导入{imported}条, 跳过{skipped}条")
    return todo_id_map


def import_file2(conn, file1_todo_map):
    """导入 团队周报（form版）_TODO 任务跟进处理.xlsx"""
    file_path = PROJECT_ROOT / "团队周报（form版）_TODO 任务跟进处理.xlsx"
    if not file_path.exists():
        raise FileNotFoundError(f"找不到文件2: {file_path}")

    cursor = conn.cursor()
    df = pd.read_excel(file_path)
    print(f"文件2总记录数: {len(df)}")

    # 识别周进度列（支持中文数字和阿拉伯数字）
    CN_NUM = {'一':1, '二':2, '三':3, '四':4, '五':5, '六':6, '七':7, '八':8, '九':9, '十':10, '十一':11, '十二':12}
    week_cols = []
    for c in df.columns:
        s = str(c)
        m = re.search(r'第([一二三四五六七八九十\d]+)周', s)
        if m and '进度' in s:
            num_str = m.group(1)
            week_num = CN_NUM.get(num_str, int(num_str) if num_str.isdigit() else None)
            if week_num is not None:
                week_cols.append((week_num, c))
    week_cols.sort(key=lambda x: x[0])
    print(f"识别到历史周进度列: {[f'第{w}周' for w, _ in week_cols]}")

    imported = 0
    merged = 0
    skipped = 0

    for idx, row in df.iterrows():
        try:
            task_name = str(row.get("任务名称", "")).strip()
            if not task_name:
                skipped += 1
                continue

            create_date = parse_date(row.get("创建日期"))
            executor_name = str(row.get("任务执行人", "")).strip() if pd.notna(row.get("任务执行人")) else ""
            executor_id = get_user_id_by_name(conn, executor_name)

            plan_date = parse_date(row.get("计划完成时间"))
            status = parse_status(row.get("完成状态"))
            progress_human = clean_progress(row.get("当周进度更新"))

            # 收集所有历史周进度
            base_week = get_week_number(create_date) if create_date else None
            all_progress_records = []
            for week_offset, col in week_cols:
                val = clean_progress(row.get(col))
                if val:
                    all_progress_records.append((week_offset, val))

            # 查找是否已存在（按任务名+执行人匹配）
            existing_id = file1_todo_map.get((task_name, executor_id))

            if existing_id:
                # 合并到已有任务
                cursor.execute(
                    "SELECT progress_human, progress_ai FROM todos WHERE id = ?",
                    (existing_id,)
                )
                existing = cursor.fetchone()
                existing_human = existing["progress_human"] or "" if existing else ""
                existing_ai = existing["progress_ai"] or "" if existing else ""

                # 合并当周进度
                new_human = existing_human
                if progress_human:
                    if existing_human:
                        new_human = existing_human + "\n\n[跟进文件补充]\n" + progress_human
                    else:
                        new_human = progress_human

                # 如果有历史周进度，追加到 progress_human
                if all_progress_records:
                    history_text = "\n\n".join([f"【第{w}周进度】\n{v}" for w, v in all_progress_records])
                    if new_human:
                        new_human = new_human + "\n\n[历史周进度]\n" + history_text
                    else:
                        new_human = history_text

                new_has_progress = bool(new_human or existing_ai)
                new_delay = calc_delay_days(plan_date) if not status else 0

                # 更新主表
                cursor.execute(
                    """UPDATE todos SET 
                        progress_human = ?, has_progress = ?, delay_days = ?, 
                        status = ?, plan_date = ?, source = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?""",
                    (new_human, new_has_progress, new_delay,
                     status, plan_date, "merged", existing_id)
                )

                # 插入 todo_progress 记录
                for week_offset, val in all_progress_records:
                    week_num = base_week + (week_offset - 1) if base_week is not None else None
                    cursor.execute(
                        """INSERT INTO todo_progress 
                            (todo_id, progress_text, progress_type, week_number, created_at)
                            VALUES (?, ?, ?, ?, ?)""",
                        (existing_id, val, "human", week_num,
                         datetime.now().isoformat())
                    )

                merged += 1
            else:
                # 新建任务
                combined_progress = progress_human or ""
                if all_progress_records:
                    history_text = "\n\n".join([f"【第{w}周进度】\n{v}" for w, v in all_progress_records])
                    if combined_progress:
                        combined_progress = combined_progress + "\n\n[历史周进度]\n" + history_text
                    else:
                        combined_progress = history_text

                week_number = get_week_number(create_date) if create_date else None
                has_progress = bool(combined_progress)
                delay_days = calc_delay_days(plan_date) if not status else 0

                cursor.execute(
                    """
                    INSERT INTO todos (
                        task_name, executor_id, status, create_date, plan_date,
                        progress_human, week_number, priority, source, has_progress, delay_days, confirmed_by_user
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (task_name, executor_id, status, create_date, plan_date,
                     combined_progress, week_number, "normal", "file2", has_progress, delay_days, True)
                )
                todo_id = cursor.lastrowid

                # 插入 todo_progress 记录
                for week_offset, val in all_progress_records:
                    week_num = base_week + (week_offset - 1) if base_week is not None else None
                    cursor.execute(
                        """INSERT INTO todo_progress 
                            (todo_id, progress_text, progress_type, week_number, created_at)
                            VALUES (?, ?, ?, ?, ?)""",
                        (todo_id, val, "human", week_num,
                         datetime.now().isoformat())
                    )

                imported += 1

        except Exception as e:
            print(f"  文件2第{idx+1}行导入失败: {e}")

    conn.commit()
    print(f"文件2导入完成: 导入{imported}条, 合并{merged}条, 跳过{skipped}条")
    return imported + merged


def update_delay_days(conn):
    cursor = conn.cursor()
    today = date.today()
    cursor.execute(
        "SELECT id, plan_date, status FROM todos WHERE plan_date IS NOT NULL AND status = 0"
    )
    rows = cursor.fetchall()
    updated = 0
    for row in rows:
        plan_date = row["plan_date"]
        if isinstance(plan_date, str):
            plan_date = parse_date(plan_date)
        if plan_date and isinstance(plan_date, date):
            delay = (today - plan_date).days
            if delay > 0:
                cursor.execute(
                    "UPDATE todos SET delay_days = ? WHERE id = ?",
                    (delay, row["id"])
                )
                updated += 1
    conn.commit()
    print(f"更新延迟天数: {updated}条任务已延迟")


def verify_import(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM todos")
    total = cursor.fetchone()[0]
    cursor.execute("SELECT source, COUNT(*) FROM todos GROUP BY source")
    sources = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM todo_progress")
    progress_count = cursor.fetchone()[0]
    cursor.execute("SELECT MIN(create_date), MAX(create_date) FROM todos")
    date_range = cursor.fetchone()

    print("\n" + "=" * 50)
    print("导入验证报告")
    print("=" * 50)
    print(f"todos 总数: {total}")
    for s, c in sources:
        print(f"  source={s}: {c}条")
    print(f"todo_progress 总数: {progress_count}")
    print(f"任务日期范围: {date_range[0]} ~ {date_range[1]}")
    print("=" * 50)


def main():
    print("=" * 60)
    print("开始全量导入最新Excel数据到SQLite")
    print("=" * 60)

    conn = get_db()

    # 1. 清理旧数据
    clear_old_excel_data(conn)

    # 2. 导入文件1
    file1_map = import_file1(conn)

    # 3. 导入文件2（含合并逻辑）
    file2_count = import_file2(conn, file1_map)

    # 4. 更新延迟天数
    update_delay_days(conn)

    # 5. 验证
    verify_import(conn)

    conn.close()
    print("\n全量导入完成！")


if __name__ == "__main__":
    main()

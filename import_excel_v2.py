"""
Excel 数据导入脚本 v2 - 修复合并逻辑
"""
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime, date

DB_PATH = Path(__file__).parent / "dc_weekly.db"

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
        if not val or val in ["无", "-", "/", "\\"]:
            return None
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%Y.%m.%d", "%m月%d日"]:
            try:
                return datetime.strptime(val, fmt).date()
            except ValueError:
                continue
        try:
            return pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(float(val)))
        except:
            pass
    return None


def parse_status(val):
    if pd.isna(val):
        return False
    val_str = str(val).strip().lower()
    return val_str in ["完成", "已完成", "done", "true", "1", "是", "yes"]


def clean_progress(val):
    """清理进度值，过滤nan"""
    if pd.isna(val):
        return None
    val = str(val).strip()
    if val.lower() in ['nan', 'none', '']:
        return None
    return val


def import_file1():
    """导入文件1"""
    data_dir = Path(__file__).parent / "data"
    file_path = list(data_dir.glob("*TODO*AI*.xlsx"))[0]
    conn = get_db()
    cursor = conn.cursor()
    df = pd.read_excel(file_path)

    print(f"文件1总记录数: {len(df)}")
    cutoff_date = date(2026, 3, 1)
    imported = 0
    skipped = 0

    for idx, row in df.iterrows():
        try:
            task_name = str(row.get("任务名称", "")).strip()
            if not task_name:
                continue

            create_date = parse_date(row.get("创建日期"))
            if create_date and create_date < cutoff_date:
                skipped += 1
                continue

            executor_name = str(row.get("任务执行人", "")).strip()
            executor_id = get_user_id_by_name(conn, executor_name)

            plan_date = parse_date(row.get("计划完成时间"))
            status = parse_status(row.get("完成状态"))
            progress_human = clean_progress(row.get("当周进度更新（人）"))
            progress_ai = clean_progress(row.get("当周进度记录（AI）"))
            archived_log = clean_progress(row.get("执行日志（AI自动归档）"))

            cursor.execute(
                "SELECT id FROM todos WHERE task_name = ? AND executor_id = ? AND create_date = ?",
                (task_name, executor_id, create_date)
            )
            if cursor.fetchone():
                skipped += 1
                continue

            has_progress = bool(progress_human or progress_ai)

            cursor.execute(
                """
                INSERT INTO todos (
                    task_name, executor_id, status, create_date, plan_date,
                    progress_ai, progress_human, archived_log,
                    priority, source, has_progress
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (task_name, executor_id, status, create_date, plan_date,
                 progress_ai, progress_human, archived_log,
                 "normal", "file1", has_progress)
            )
            imported += 1

        except Exception as e:
            print(f"  第{idx+1}行导入失败: {e}")

    conn.commit()
    conn.close()
    print(f"文件1导入完成: 导入{imported}条, 跳过{skipped}条")
    return imported


def import_file2():
    """导入文件2 - 合并到file1"""
    data_dir = Path(__file__).parent / "data"
    file_path = list(data_dir.glob("*跟进处理*.xlsx"))[0]
    conn = get_db()
    cursor = conn.cursor()
    df = pd.read_excel(file_path)

    print(f"文件2总记录数: {len(df)}")
    cutoff_date = date(2026, 3, 1)
    imported = 0
    merged = 0
    skipped = 0

    week_cols = [c for c in df.columns if "周进度" in str(c) or "第一周" in str(c) or "第1周" in str(c)]

    for idx, row in df.iterrows():
        try:
            task_name = str(row.get("任务名称", "")).strip()
            if not task_name:
                continue

            create_date = parse_date(row.get("创建日期"))
            if create_date and create_date < cutoff_date:
                skipped += 1
                continue

            executor_name = str(row.get("任务执行人", "")).strip()
            executor_id = get_user_id_by_name(conn, executor_name)

            plan_date = parse_date(row.get("计划完成时间"))
            status = parse_status(row.get("完成状态"))
            progress_human = clean_progress(row.get("当周进度更新"))

            # 收集所有周进度
            all_progress = []
            for col in week_cols:
                val = clean_progress(row.get(col))
                if val:
                    all_progress.append(f"{col}: {val}")

            combined_progress = progress_human
            if all_progress:
                if combined_progress:
                    combined_progress += "\n" + "\n".join(all_progress)
                else:
                    combined_progress = "\n".join(all_progress)

            # 查找是否已存在（按任务名+执行人匹配）
            cursor.execute(
                "SELECT id, progress_human, progress_ai FROM todos WHERE task_name = ? AND executor_id = ?",
                (task_name, executor_id)
            )
            existing = cursor.fetchone()

            has_progress = bool(combined_progress)

            if existing:
                # 合并进度
                todo_id = existing["id"]
                existing_human = existing["progress_human"] or ""
                existing_ai = existing["progress_ai"] or ""
                
                new_human = existing_human
                if combined_progress:
                    if existing_human:
                        new_human = existing_human + "\n\n[文件2补充]\n" + combined_progress
                    else:
                        new_human = combined_progress
                
                new_has_progress = bool(new_human or existing_ai)
                
                cursor.execute(
                    "UPDATE todos SET progress_human = ?, has_progress = ?, source = ? WHERE id = ?",
                    (new_human, new_has_progress, "merged", todo_id)
                )
                merged += 1
                continue

            cursor.execute(
                """
                INSERT INTO todos (
                    task_name, executor_id, status, create_date, plan_date,
                    progress_human, priority, source, has_progress
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (task_name, executor_id, status, create_date, plan_date,
                 combined_progress, "normal", "file2", has_progress)
            )
            imported += 1

        except Exception as e:
            print(f"  第{idx+1}行导入失败: {e}")

    conn.commit()
    conn.close()
    print(f"文件2导入完成: 导入{imported}条, 合并{merged}条, 跳过{skipped}条")
    return imported


def update_delay_days():
    conn = get_db()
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
    conn.close()
    print(f"更新延迟天数: {updated}条任务已延迟")


def main():
    print("=" * 50)
    print("开始导入Excel数据到SQLite")
    print("=" * 50)
    total = 0
    total += import_file1()
    total += import_file2()
    update_delay_days()
    print("=" * 50)
    print(f"导入完成，总计导入: {total}条")
    print("=" * 50)


if __name__ == "__main__":
    main()

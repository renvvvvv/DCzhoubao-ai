# -*- coding: utf-8 -*-
"""
修复待办任务 executor_id 映射
"""
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import date

DB_PATH = Path(__file__).parent / "data" / "dc_weekly.db"
PROJECT_ROOT = Path(__file__).parent.parent


def parse_date(val):
    if pd.isna(val):
        return None
    if isinstance(val, (pd.Timestamp, date)):
        return val.date() if hasattr(val, 'date') else val
    return None


def get_db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def main():
    conn = get_db()
    cursor = conn.cursor()

    # 加载用户映射 name -> id
    cursor.execute("SELECT id, name FROM users")
    name_to_id = {row["name"]: row["id"] for row in cursor.fetchall()}
    print(f"数据库用户: {len(name_to_id)} 个")

    # 读取两个Excel构建 (task_name, create_date) -> executor_name 映射
    excel_map = {}

    df1 = pd.read_excel(PROJECT_ROOT / "团队周报（form版）_TODO 任务for AI.xlsx")
    for _, row in df1.iterrows():
        task_name = str(row.get("任务名称", "")).strip()
        create_date = parse_date(row.get("创建日期"))
        executor = str(row.get("任务执行人", "")).strip() if pd.notna(row.get("任务执行人")) else ""
        if task_name and executor:
            key = (task_name, str(create_date) if create_date else None)
            excel_map[key] = executor

    df2 = pd.read_excel(PROJECT_ROOT / "团队周报（form版）_TODO 任务跟进处理.xlsx")
    for _, row in df2.iterrows():
        task_name = str(row.get("任务名称", "")).strip()
        create_date = parse_date(row.get("创建日期"))
        executor = str(row.get("任务执行人", "")).strip() if pd.notna(row.get("任务执行人")) else ""
        if task_name and executor:
            key = (task_name, str(create_date) if create_date else None)
            # 文件2可能覆盖文件1的执行人（如果有多个执行人取第一个）
            if key not in excel_map:
                excel_map[key] = executor

    print(f"Excel映射记录: {len(excel_map)} 条")

    # 查找需要修复的任务
    cursor.execute("SELECT id, task_name, create_date, source FROM todos WHERE executor_id IS NULL AND source IN ('file1', 'merged')")
    to_fix = cursor.fetchall()
    print(f"待修复任务: {len(to_fix)} 条")

    fixed = 0
    not_found = 0

    for row in to_fix:
        todo_id = row["id"]
        task_name = row["task_name"]
        create_date = str(row["create_date"]) if row["create_date"] else None
        source = row["source"]

        # 尝试按 task_name + create_date 匹配
        executor_name = excel_map.get((task_name, create_date))

        # 如果未匹配，尝试仅按 task_name 匹配
        if not executor_name:
            candidates = [v for k, v in excel_map.items() if k[0] == task_name]
            if candidates:
                executor_name = candidates[0]

        if executor_name:
            # 处理多个执行人，取第一个
            first_name = executor_name
            for sep in [",", "，", "、"]:
                if sep in first_name:
                    first_name = first_name.split(sep)[0].strip()
                    break

            user_id = name_to_id.get(first_name)
            if user_id:
                cursor.execute("UPDATE todos SET executor_id = ? WHERE id = ?", (user_id, todo_id))
                fixed += 1
            else:
                not_found += 1
                print(f"  未找到用户: {first_name} (task: {task_name[:30]})")
        else:
            not_found += 1

    conn.commit()

    # 验证
    cursor.execute("SELECT COUNT(*) FROM todos WHERE executor_id IS NULL AND source IN ('file1', 'merged')")
    remaining = cursor.fetchone()[0]
    cursor.execute("SELECT source, COUNT(*), COUNT(executor_id) FROM todos WHERE source IN ('file1', 'merged') GROUP BY source")
    stats = cursor.fetchall()

    conn.close()

    print(f"\n修复完成: 成功 {fixed} 条, 未找到 {not_found} 条")
    print(f"剩余未修复: {remaining} 条")
    print("按来源统计:")
    for s, total, with_exec in stats:
        print(f"  {s}: total={total}, with_executor={with_exec}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
周报全量导入脚本 - 将团队周报Excel补充到 weekly_reports 表
"""
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import date, datetime

DB_PATH = Path(__file__).parent / "data" / "dc_weekly.db"
EXCEL_PATH = Path(__file__).parent / "团队周报（form版）_团队周报填写入口_团队整体进展.xlsx"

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
    "吴思园": "ou_???",
    "周仝": "ou_???",
    "韩立超": "ou_???",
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
    # 优先精确匹配数据库中的 name 字段
    cursor.execute("SELECT id FROM users WHERE name = ?", (name,))
    row = cursor.fetchone()
    if row:
        return row["id"]
    # 尝试 LIKE 模糊匹配
    cursor.execute("SELECT id, name FROM users WHERE name LIKE ?", (f"%{name}%",))
    row = cursor.fetchone()
    if row:
        return row["id"]
    return None


def get_week_number(d: date) -> int:
    """根据日期计算周数（以2026-04-07为第15周基准）"""
    base_date = date(2026, 4, 7)
    week_diff = (d - base_date).days // 7
    return 15 + week_diff


def parse_create_date(val):
    if pd.isna(val):
        return None
    if isinstance(val, (datetime, date)):
        dt = val.date() if isinstance(val, datetime) else val
        return dt
    if isinstance(val, str):
        val = val.strip()
        if not val or val.lower() in ["nat", "nan", "none", ""]:
            return None
        for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"]:
            try:
                return datetime.strptime(val, fmt).date()
            except ValueError:
                continue
    return None


def clean_content(val):
    if pd.isna(val):
        return None
    val = str(val).strip()
    if val.lower() in ['nan', 'none', 'nat', '']:
        return None
    return val


def main():
    print("=" * 60)
    print("开始导入周报数据到 weekly_reports 表")
    print("=" * 60)

    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"找不到周报Excel: {EXCEL_PATH}")

    conn = get_db()
    cursor = conn.cursor()

    df = pd.read_excel(EXCEL_PATH)
    print(f"Excel总记录数: {len(df)}")

    # 过滤掉汇报人为空的记录
    df = df[df["汇报人"].notna()].copy()
    print(f"过滤空汇报人后: {len(df)}")

    # 解析日期并计算周数
    df["create_date"] = df["创建日期"].apply(parse_create_date)
    df = df[df["create_date"].notna()].copy()
    df["week_number"] = df["create_date"].apply(get_week_number)
    df["year"] = df["create_date"].apply(lambda d: d.year)

    # 映射用户
    df["user_id"] = df["汇报人"].apply(lambda name: get_user_id_by_name(conn, name))
    unmatched = df[df["user_id"].isna()]
    if len(unmatched) > 0:
        print(f"警告: {len(unmatched)} 条记录无法匹配用户，将跳过")
        print("未匹配汇报人:", unmatched["汇报人"].unique().tolist())
    df = df[df["user_id"].notna()].copy()

    print(f"可导入记录数: {len(df)}")
    print(f"覆盖周数范围: {df['week_number'].min()} ~ {df['week_number'].max()}")
    print(f"覆盖年份: {df['year'].min()} ~ {df['year'].max()}")
    print(f"涉及用户数: {df['user_id'].nunique()}")

    # 按 user_id + week_number + year 分组，合并内容
    grouped = df.groupby(["user_id", "week_number", "year"])

    inserted = 0
    updated = 0
    skipped = 0

    for (user_id, week_number, year), group in grouped:
        # 收集所有非空且不重复的内容
        contents = []
        seen = set()
        for _, row in group.iterrows():
            content = clean_content(row.get("决策或讨论项"))
            if content and content not in seen:
                contents.append(content)
                seen.add(content)

        if not contents:
            skipped += 1
            continue

        combined_content = "\n\n---\n\n".join(contents)

        # 检查是否已存在
        cursor.execute(
            "SELECT id, content FROM weekly_reports WHERE user_id = ? AND week_number = ? AND year = ?",
            (user_id, week_number, year)
        )
        existing = cursor.fetchone()

        if existing:
            # 已有记录，追加内容（去重）
            old_content = existing["content"] or ""
            if combined_content not in old_content:
                new_content = old_content + "\n\n---\n\n[Excel补充]\n\n" + combined_content
                cursor.execute(
                    "UPDATE weekly_reports SET content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (new_content, existing["id"])
                )
                updated += 1
            else:
                skipped += 1
        else:
            # 插入新记录
            cursor.execute(
                """
                INSERT INTO weekly_reports (user_id, week_number, year, content, meeting_record_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (user_id, week_number, year, combined_content, None)
            )
            inserted += 1

    conn.commit()

    # 验证
    cursor.execute("SELECT COUNT(*) FROM weekly_reports")
    total = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM weekly_reports WHERE week_number = 19 AND year = 2026")
    week19 = cursor.fetchone()[0]
    cursor.execute("SELECT MIN(week_number), MAX(week_number) FROM weekly_reports WHERE year = 2026")
    week_range = cursor.fetchone()
    cursor.execute("SELECT MIN(week_number), MAX(week_number) FROM weekly_reports WHERE year = 2025")
    week_range_2025 = cursor.fetchone()

    conn.close()

    print("\n" + "=" * 60)
    print("导入完成")
    print("=" * 60)
    print(f"新增: {inserted} 条")
    print(f"更新: {updated} 条")
    print(f"跳过: {skipped} 条")
    print(f"weekly_reports 总数: {total}")
    print(f"2026年周数范围: {week_range[0]} ~ {week_range[1]}")
    if week_range_2025[0] is not None:
        print(f"2025年周数范围: {week_range_2025[0]} ~ {week_range_2025[1]}")
    print("=" * 60)


if __name__ == "__main__":
    main()

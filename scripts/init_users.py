# -*- coding: utf-8 -*-
"""
导入参会人数据（解决编码问题）
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_db_connection

USERS_DATA = [
    ("ou_6cbce3311869ab51d67a30ad98a2c0b2", "\u9093\u6600", "\u9093\u6600"),
    ("ou_a62d162b2dd143b98e4e5208445d1158", "\u738b\u5c0f\u5eb7", "\u5c0f\u5eb7"),
    ("ou_3011d2ec161a4c3f8078f73a559703ed", "\u827e\u864e", "\u864e\u54e5"),
    ("ou_a8d3aa7c9f475534c45dc77c215d543d", "\u4ed8\u6b63\u5168", "\u5764\u54e5"),
    ("ou_4be9d72cbd69471c82e210a62fec5d6e", "\u5bab\u4f1f\u8fbe", "\u5bab\u8001\u5e08"),
    ("ou_032a56dbd8c87f8391ffac410e37d5af", "\u7533\u91d1\u5fb7", "\u7533\u5de5"),
    ("ou_45159a07407a82298023cc1992bf2e8a", "\u738b\u91d1\u8d85", "\u91d1\u8d85"),
    ("ou_c0c5debdf036a878ca5674a6f9dde129", "\u738b\u90d1\u5efa", "\u90d1\u5efa"),
    ("ou_ec581f2c29169acc9395039523e6b5ed", "\u6768\u6653\u9896", "\u6653\u9896"),
    ("ou_cde568658087d1eccbcc3c1db2802219", "\u5f20\u9f99", "\u9f99\u54e5"),
    ("ou_86c53fcbc61ae50ae68091f3097f6ba8", "\u5f20\u80e5", "\u5f90\u59d0"),
    ("ou_99844051057f0fbb68bc3fa5db75f3a3", "\u8d75\u7406", "\u8d75\u7406"),
    ("ou_749fc560d4cf4cc5df79263a157cd945", "\u80e1\u5b89\u5e73", "\u80e1\u5b89\u5e73"),
    ("ou_9ebceeaf365bab8d7bf78a7121dbdd3b", "\u95eb\u6606", "\u95eb\u6606"),
    ("ou_e8db08e45f402779b0b0f9b4626a72f7", "\u5f20\u665b", "\u5f20\u665b"),
    ("ou_74badf8bedf7f9f3575868c9e97ef8b2", "\u6768\u78ca", "\u6768\u78ca"),
    ("ou_90fab834fa335b641effac4ab79bd95d", "\u4e01\u745e", "\u4e01\u745e"),
    ("ou_48f6e3157cf3c319f88d35a7546065ab", "\u738b\u5b50\u656c", "\u738b\u5b50\u656c"),
]


def init_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    inserted = 0
    for ou_id, name, nickname in USERS_DATA:
        try:
            cursor.execute(
                "INSERT INTO users (ou_id, name, nickname) VALUES (?, ?, ?)",
                (ou_id, name, nickname)
            )
            inserted += 1
        except Exception as e:
            print(f"Skip: {e}")
    
    conn.commit()
    
    # Verify
    cursor.execute("SELECT id, name, nickname FROM users ORDER BY id")
    for row in cursor.fetchall():
        print(f"ID={row['id']}, Name={row['name']}, Nick={row['nickname']}")
    
    conn.close()
    print(f"\nInserted: {inserted} users")


if __name__ == "__main__":
    init_users()

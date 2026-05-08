"""
数据库初始化脚本
- 创建表结构
- 导入参会人数据
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from database import init_database, get_db_connection


# 参会人数据（从原SKILL.md中提取）
USERS_DATA = [
    {"ou_id": "ou_6cbce3311869ab51d67a30ad98a2c0b2", "name": "邓昊", "nickname": "邓昊"},
    {"ou_id": "ou_a62d162b2dd143b98e4e5208445d1158", "name": "王小康", "nickname": "小康"},
    {"ou_id": "ou_3011d2ec161a4c3f8078f73a559703ed", "name": "艾虎", "nickname": "虎哥"},
    {"ou_id": "ou_a8d3aa7c9f475534c45dc77c215d543d", "name": "付正全", "nickname": "坤哥"},
    {"ou_id": "ou_4be9d72cbd69471c82e210a62fec5d6e", "name": "宫伟达", "nickname": "宫老师"},
    {"ou_id": "ou_032a56dbd8c87f8391ffac410e37d5af", "name": "申金德", "nickname": "申工"},
    {"ou_id": "ou_45159a07407a82298023cc1992bf2e8a", "name": "王金超", "nickname": "金超"},
    {"ou_id": "ou_c0c5debdf036a878ca5674a6f9dde129", "name": "王郑建", "nickname": "郑建"},
    {"ou_id": "ou_ec581f2c29169acc9395039523e6b5ed", "name": "杨晓颖", "nickname": "晓颖"},
    {"ou_id": "ou_cde568658087d1eccbcc3c1db2802219", "name": "张龙", "nickname": "龙哥"},
    {"ou_id": "ou_86c53fcbc61ae50ae68091f3097f6ba8", "name": "张胥", "nickname": "徐姐"},
    {"ou_id": "ou_99844051057f0fbb68bc3fa5db75f3a3", "name": "赵理", "nickname": "赵理"},
    {"ou_id": "ou_749fc560d4cf4cc5df79263a157cd945", "name": "胡安平", "nickname": "胡安平"},
    {"ou_id": "ou_9ebceeaf365bab8d7bf78a7121dbdd3b", "name": "闫昆", "nickname": "闫昆"},
    {"ou_id": "ou_e8db08e45f402779b0b0f9b4626a72f7", "name": "张晫", "nickname": "张晫"},
    {"ou_id": "ou_74badf8bedf7f9f3575868c9e97ef8b2", "name": "杨磊", "nickname": "杨磊"},
    {"ou_id": "ou_90fab834fa335b641effac4ab79bd95d", "name": "丁瑞", "nickname": "丁瑞"},
    {"ou_id": "ou_48f6e3157cf3c319f88d35a7546065ab", "name": "王子敬", "nickname": "王子敬"},
]


def init_users():
    """初始化参会人数据"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    inserted = 0
    skipped = 0
    
    for user in USERS_DATA:
        try:
            cursor.execute(
                "INSERT INTO users (ou_id, name, nickname) VALUES (?, ?, ?)",
                (user["ou_id"], user["name"], user["nickname"])
            )
            inserted += 1
        except Exception as e:
            skipped += 1
            print(f"跳过 {user['name']}: {e}")
    
    conn.commit()
    conn.close()
    
    print(f"\n参会人数据导入完成:")
    print(f"  成功导入: {inserted} 人")
    print(f"  跳过: {skipped} 人")


if __name__ == "__main__":
    print("=" * 50)
    print("DC运维周例会系统 - 数据库初始化")
    print("=" * 50)
    
    print("\n[1/2] 创建表结构...")
    init_database()
    
    print("\n[2/2] 导入参会人数据...")
    init_users()
    
    print("\n" + "=" * 50)
    print("初始化完成！")
    print("=" * 50)

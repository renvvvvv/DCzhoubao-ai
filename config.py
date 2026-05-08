"""
应用配置
"""
import os
from pathlib import Path

# 基础路径
BASE_DIR = Path(__file__).parent
# Docker 环境下使用 /app/data，Windows/macOS 开发环境使用项目目录下的 data 文件夹
if os.name == 'nt' or not os.path.exists("/app/data"):
    DATA_DIR = BASE_DIR / "data"
else:
    DATA_DIR = Path("/app/data")
DB_PATH = DATA_DIR / "dc_weekly.db"

# 服务器配置
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

# AI配置
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_API_URL = os.getenv("AI_API_URL", "")
AI_MODEL = os.getenv("AI_MODEL", "MiniMax-M2.7")

# 可用模型列表
AVAILABLE_MODELS = [
    "MiniMax-M2.7",
    "MiniMax-M2.5",
    "MiniMax-Text-01",
    "abab6.5s-chat",
]

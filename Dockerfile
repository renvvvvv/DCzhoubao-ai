# DC运维周例会管理系统 - Docker镜像
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建数据目录（用于持久化SQLite数据库和上传文件）
RUN mkdir -p /app/data/meetings

# 暴露端口（只占用一个外部端口）
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

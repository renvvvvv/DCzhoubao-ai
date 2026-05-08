# DC运维周例会管理系统

基于 SQLite + FastAPI 的待办/周报管理系统，支持 AI 自动解析会议纪要更新待办。

## 功能特性

- ✅ **待办管理**：创建、编辑、删除、勾选完成，支持按周/负责人/状态筛选
- ✅ **周报填写**：各百夫长填写周报，支持按周数查看
- ✅ **会议纪要**：上传会议纪要，AI 自动解析并更新待办进展
- ✅ **自动归档**：每周会后自动归档进展记录到执行日志
- ✅ **容器化部署**：Docker 单容器，只占用一个外部端口

## 快速启动

### 方式一：Docker Compose（推荐）

```bash
# 构建并启动
docker-compose up -d

# 访问 http://localhost:8080
```

### 方式二：本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 初始化数据库（导入参会人数据）
python scripts/init_db.py

# 3. 启动服务
python main.py

# 4. 访问 http://localhost:8000
```

## 数据持久化

数据库和上传文件保存在 `./data` 目录，通过 Docker volume 挂载实现持久化。

## AI 配置

编辑 `docker-compose.yml` 中的环境变量：

```yaml
environment:
  - AI_API_KEY=your_api_key
  - AI_API_URL=https://api.openai.com/v1/chat/completions
  - AI_MODEL=gpt-4
```

## 端口说明

| 服务 | 容器内端口 | 外部映射端口 |
|------|-----------|-------------|
| Web 应用 | 8000 | 8080 |

只占用一个外部端口 `8080`。

## 技术栈

- **后端**：FastAPI + SQLite（WAL模式）
- **前端**：原生 HTML + CSS + JavaScript
- **部署**：Docker + Docker Compose

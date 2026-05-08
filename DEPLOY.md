# DC运维周例会管理系统 - Docker 容器化部署指南

## 一、资源需求

| 资源 | 最低配置 | 推荐配置 |
|------|---------|---------|
| CPU | 0.25 核 | 0.5 核 |
| 内存 | 256 MB | 512 MB |
| 磁盘 | 1 GB | 5 GB |
| 网络 | 出站 443(TCP) | 入站 8080(TCP) |

> 当前项目总大小约 3.6MB，数据库 1.5MB，属于超轻量级应用。

## 二、关键风险提示

| 问题 | 风险描述 | 现状 |
|------|---------|------|
| **数据库卷映射路径错误** | `./dc_weekly.db` 映射到 `/app/dc_weekly.db`，但实际数据库路径为 `/app/data/dc_weekly.db` | ⚠️ 数据持久化失效，容器重启后数据丢失 |
| **API Key 硬编码** | MiniMax 密钥直接写在 `docker-compose.yml` 中 | ⚠️ 敏感信息泄露风险 |
| **无健康检查** | 容器异常无法自动恢复 | ⚠️ 服务中断后无法自愈 |

> 以上问题已在 `docker-compose.prod.yml` 和 `Dockerfile.prod` 中修复。

## 三、部署前准备

### 1. 数据备份（如已有运行实例）

```bash
# 备份 SQLite 数据库（包含 WAL 文件）
cp data/dc_weekly.db data/dc_weekly.db.backup.$(date +%Y%m%d)
cp data/dc_weekly.db-wal data/dc_weekly.db-wal.backup.$(date +%Y%m%d) 2>/dev/null || true
cp data/dc_weekly.db-shm data/dc_weekly.db-shm.backup.$(date +%Y%m%d) 2>/dev/null || true
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入真实的 MiniMax API Key
vi .env
```

`.env` 文件示例：
```env
HOST=0.0.0.0
PORT=8000
AI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
AI_API_URL=https://api.minimax.chat/v1/chat/completions
AI_MODEL=MiniMax-M2.7
```

## 四、生产环境部署步骤

### 步骤 1：停止旧容器（如有）

```bash
docker-compose -f docker-compose.prod.yml down
```

### 步骤 2：构建并启动

```bash
docker-compose -f docker-compose.prod.yml up -d --build
```

### 步骤 3：验证状态

```bash
# 查看容器状态
docker-compose -f docker-compose.prod.yml ps

# 查看日志
docker-compose -f docker-compose.prod.yml logs -f

# 测试健康检查
docker exec dc-weekly-todo python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/')"
```

### 步骤 4：访问服务

浏览器访问 `http://服务器IP:8080`

## 五、Nginx 反向代理配置（推荐）

生产环境建议通过 Nginx 提供 HTTPS 和域名访问，流量路径如下：

```
用户 → Nginx(443) → Docker(8080:8000) → FastAPI
```

在服务器上配置 Nginx：

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## 六、日常运维

### 查看日志
```bash
docker-compose -f docker-compose.prod.yml logs -f --tail=100
```

### 重启服务
```bash
docker-compose -f docker-compose.prod.yml restart
```

### 更新版本（代码更新后）
```bash
docker-compose -f docker-compose.prod.yml down
docker-compose -f docker-compose.prod.yml up -d --build
```

### 数据导出
SQLite 数据库是单文件，直接复制 `data/dc_weekly.db` 即可备份。

## 七、常见问题

| 问题 | 原因 | 解决 |
|------|------|------|
| 容器重启后数据丢失 | 未正确挂载 data 卷 | 确保 `./data:/app/data` 已挂载 |
| AI 解析失败 | API Key 无效或网络不通 | 检查 `.env` 中 API Key，确保服务器能访问 `api.minimax.chat` |
| 端口被占用 | 8080 端口已被其他服务使用 | 修改 `docker-compose.prod.yml` 中的端口映射，如 `"8081:8000"` |
| 权限 denied | 非 root 用户无写权限 | Dockerfile.prod 使用 appuser，确保宿主机 data 目录有写权限 |

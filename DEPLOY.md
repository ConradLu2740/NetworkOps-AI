# NetworkOps AI 部署方案（个人使用）

## 一、部署环境推荐

### 最低配置
| 组件 | 最低要求 | 说明 |
|------|---------|------|
| CPU | 2核 | Embedding模型推理需要CPU |
| 内存 | 4GB | Python后端约2GB，其余服务约1GB |
| 磁盘 | 20GB | 模型缓存+向量数据库+日志 |
| 网络 | 需访问国内LLM API | MiMo/硅基流动/智谱等 |

### 推荐配置
| 组件 | 推荐配置 | 说明 |
|------|---------|------|
| CPU | 4核+ | 流式响应更流畅 |
| 内存 | 8GB | 支持更大知识库 |
| 磁盘 | 50GB SSD | 向量检索更快 |
| 网络 | 稳定宽带 | SSE流式输出 |

### 推荐部署平台
| 平台 | 适用场景 | 月成本 | 说明 |
|------|---------|--------|------|
| 本地电脑 | 开发/日常使用 | 0 | Windows/Mac/Linux均可 |
| 阿里云 ECS | 7x24运行 | ~50元/月 | 2核4G轻量应用服务器 |
| 腾讯云轻量 | 7x24运行 | ~50元/月 | 2核4G |
| 树莓派4B | 极低成本 | 0（已有设备） | 8GB版本可运行，速度较慢 |

---

## 二、Docker 一键部署（推荐）

### 前置条件
- Docker 20.10+
- Docker Compose v2+

### 步骤

```bash
# 1. 克隆项目
git clone <repo-url> networkops-ai
cd networkops-ai

# 2. 配置环境变量
cp backend/python/.env.example backend/python/.env
# 编辑 .env，填入 LLM API Key（至少配置一个）

# 3. 构建并启动
docker compose up -d --build

# 4. 查看状态
docker compose ps
docker compose logs -f python-backend

# 5. 访问
# 前端: http://localhost
# 后端API: http://localhost:8000/docs
```

### 常用管理命令

```bash
# 停止服务
docker compose down

# 重启单个服务
docker compose restart python-backend

# 查看日志
docker compose logs -f python-backend
docker compose logs -f frontend

# 清理并重建
docker compose down -v  # 警告：会删除数据卷
docker compose up -d --build

# 更新代码后重建
docker compose up -d --build python-backend
```

---

## 三、本地开发部署

### Windows（当前环境）

```powershell
# 1. 启动 Python 后端
cd backend\python
pip install -r requirements.txt
$env:HF_ENDPOINT="https://hf-mirror.com"
python -m uvicorn main:app --host 0.0.0.0 --port 8000

# 2. 启动 Go 日志采集器（新终端）
cd backend\go
go run ./cmd/server/main.go

# 3. 启动前端（新终端）
cd frontend
npm install
npm run dev
```

### Linux/Mac

```bash
# 使用启动脚本
bash scripts/start-python.sh &
bash scripts/start-go.sh &
cd frontend && npm run dev
```

---

## 四、LLM API 配置

项目支持多种国内可用的 LLM API，在 `backend/python/.env` 中配置：

### 方案1：小米MiMo（推荐，限时免费）
```
OPENAI_API_KEY=sk-your-key
OPENAI_BASE_URL=https://api.xiaomimimo.com/v1
LLM_MODEL=mimo-v2-flash
```

### 方案2：硅基流动（注册送2000万Tokens）
```
OPENAI_API_KEY=sk-your-key
OPENAI_BASE_URL=https://api.siliconflow.cn/v1
LLM_MODEL=Qwen/Qwen2.5-7B-Instruct
```

### 方案3：智谱AI（GLM-4-Flash免费）
```
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://open.bigmodel.cn/api/paas/v4
LLM_MODEL=glm-4-flash
```

### 方案4：DeepSeek（5000万Tokens免费）
```
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

---

## 五、Embedding 模型说明

默认使用 `shibing624/text2vec-base-chinese`（中文优化），首次启动会自动从 HuggingFace 镜像下载。

如果网络受限，会自动回退到 `sentence-transformers/all-MiniLM-L6-v2`（英文模型，本地缓存已有）。

手动指定模型（在 .env 中修改）：
```
EMBEDDING_MODEL=shibing624/text2vec-base-chinese
```

> 注意：切换模型会自动清除旧向量数据库并重建索引。

---

## 六、数据持久化

### Docker 部署
数据存储在 Docker 命名卷中，`docker compose down` 不会丢失数据：

| 卷名 | 用途 | 挂载路径 |
|------|------|---------|
| app_data | 会话数据、上传文件 | /app/data |
| chroma_data | 向量数据库 | /app/chroma_db |
| app_logs | 应用日志 | /app/logs |
| log_data | 采集的日志 | /app/data/logs |
| knowledge_base | 知识库文档 | /app/knowledge_base |

### 本地部署
数据直接存储在项目目录下：
- `data/` - 会话、上传文件
- `data/vector_db/` - 向量数据库
- `knowledge_base/` - 知识库文档

---

## 七、安全建议

### 1. 启用 API Key 认证
在 `.env` 中设置：
```
API_KEY=your-secure-api-key
```
前端需在设置中填入 API Key。

### 2. 网络安全
- 生产环境不要暴露 8000 端口，仅通过 Nginx（80端口）访问
- 使用防火墙限制访问来源
- 如需公网访问，建议加 Cloudflare Tunnel 或 Nginx HTTPS

### 3. HTTPS 配置（可选）
```nginx
# 在 frontend/nginx.conf 中添加
server {
    listen 443 ssl;
    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;
    # ... 其余配置同 HTTP
}
```

---

## 八、监控与维护

### 健康检查
```bash
# 后端健康状态
curl http://localhost:8000/api/v1/health

# 任务队列状态
curl http://localhost:8000/api/v1/tasks
```

### 日志查看
```bash
# Docker 部署
docker compose logs -f --tail=100 python-backend

# 本地部署
# 日志输出到控制台
```

### 知识库管理
```bash
# 使用 CLI 工具
python cli/networkops.py kb stats     # 查看统计
python cli/networkops.py kb rebuild   # 重建索引
```

### 备份
```bash
# Docker 部署备份
docker compose exec python-backend tar czf /app/backup.tar.gz /app/data /app/chroma_db

# 本地部署备份
tar czf backup.tar.gz data/ chroma_db/ knowledge_base/
```

---

## 九、故障排查

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| 前端显示"服务不可用" | 后端未启动或CORS问题 | 检查后端日志，确认CORS配置 |
| Embedding模型加载失败 | 网络问题 | 系统会自动回退到备用模型 |
| 端口被占用 | 其他程序占用 | 修改 .env 中的 PORT 或关闭占用程序 |
| 向量检索无结果 | 知识库为空 | 上传文档或运行 `kb rebuild` |
| LLM响应慢 | API网络延迟 | 切换到更近的API提供商 |

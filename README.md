# NetworkOps AI - 智能网络运维助手

## 项目简介

NetworkOps AI 是一个面向网络运维场景的智能化系统，结合通信工程专业知识与AI技术，提供：

- **智能文档问答**：基于RAG技术，支持网络设备配置文档的智能检索与问答
- **日志智能分析**：自动识别网络日志中的异常事件，提供根因分析
- **性能监控可视化**：实时展示网络设备性能指标（开发中）
- **运维助手Agent**：多轮对话交互，辅助故障排查（开发中）

## 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                        前端层 (React/Vue)                    │
├─────────────────────────────────────────────────────────────┤
│  Python AI服务 (FastAPI)        │  Go后端服务 (Gin/标准库)    │
│  ├── RAG引擎 (LangChain)        │  ├── 日志采集器             │
│  ├── LLM交互 (OpenAI/本地模型)   │  ├── 日志解析器             │
│  ├── 文档向量化 (ChromaDB)      │  └── 告警处理器             │
│  └── 日志分析模型               │                             │
├─────────────────────────────────────────────────────────────┤
│  数据层: ChromaDB (向量) │ InfluxDB (时序) │ 文件存储        │
└─────────────────────────────────────────────────────────────┘
```

## 项目结构

```
networkops-ai/
├── backend/
│   ├── python/              # AI服务 (Python + FastAPI)
│   │   ├── app/
│   │   │   ├── api/         # API路由 (健康检查、对话、文档、日志)
│   │   │   ├── core/        # 核心模块 (配置、RAG引擎)
│   │   │   ├── models/      # 数据模型 (预留)
│   │   │   └── services/    # 业务逻辑 (预留)
│   │   ├── main.py          # Python服务入口
│   │   └── requirements.txt # Python依赖
│   └── go/                  # 网络数据处理 (Go)
│       ├── cmd/server/      # 服务入口
│       ├── internal/        # 内部模块
│       │   ├── collector/   # 日志采集
│       │   ├── parser/      # 日志解析 (预留)
│       │   ├── alert/       # 告警处理 (预留)
│       │   └── config/      # 配置管理
│       └── pkg/             # 公共包
├── frontend/                # 前端应用 (预留)
├── configs/                 # 配置文件
├── scripts/                 # 启动脚本
├── data/                    # 数据目录
│   ├── logs/                # 日志文件
│   ├── models/              # 模型文件
│   └── vector_db/           # 向量数据库
└── docs/                    # 项目文档
```

## 快速开始

### 环境要求

- **Go** 1.21+
- **Python** 3.9+
- **Git**

### 1. 项目初始化

双击运行 `scripts/setup.bat`，自动完成：
- 创建数据目录
- 初始化Python虚拟环境
- 安装Python依赖
- 初始化Go模块
- 创建环境变量模板

### 2. 配置环境变量

编辑 `backend/python/.env` 文件：

```env
# OpenAI API配置（必须）
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1

# 其他配置保持默认即可
```

> 如果没有OpenAI账号，可以：
> 1. 使用国内兼容API（如DeepSeek、Moonshot等）
> 2. 本地部署开源模型（后续支持）

### 3. 启动服务

**启动Python AI服务：**
```bash
scripts/start-python.bat
```
服务启动后访问：http://localhost:8000/docs

**启动Go后端服务：**
```bash
scripts/start-go.bat
```
服务启动后访问：http://localhost:8080/health

## API接口说明

### Python AI服务 (端口: 8000)

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/health` | GET | 健康检查 |
| `/api/v1/chat` | POST | 智能问答 |
| `/api/v1/documents/upload` | POST | 上传文档 |
| `/api/v1/documents` | GET | 列出文档 |
| `/api/v1/logs/analyze` | POST | 日志分析 |

### Go后端服务 (端口: 8080)

| 接口 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/api/v1/logs` | POST | 上传日志文件 |
| `/api/v1/logs` | GET | 查询日志 |

## 使用示例

### 1. 上传网络设备配置文档

```bash
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -F "file=@cisco_config.txt" \
  -F "description=Cisco路由器配置文档"
```

### 2. 智能问答

```bash
curl -X POST "http://localhost:8000/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "如何配置OSPF路由协议？"
  }'
```

### 3. 日志分析

```bash
curl -X POST "http://localhost:8000/api/v1/logs/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "logs": "2024-01-01 10:00:00 Router1 ERROR Interface GigabitEthernet0/1 down",
    "analysis_type": "anomaly"
  }'
```

## 开发计划

### 第一阶段：基础搭建（1-2个月）
- [x] 项目脚手架搭建
- [x] Go后端基础服务
- [x] Python AI服务基础
- [ ] 前端基础框架
- [ ] 日志采集器完善

### 第二阶段：核心功能（3-4个月）
- [ ] RAG知识库完善
- [ ] 日志异常检测模型
- [ ] 前端Dashboard
- [ ] 设备配置解析器

### 第三阶段：智能Agent（3-4个月）
- [ ] 多轮对话系统
- [ ] 工具调用能力
- [ ] 自动化运维工作流
- [ ] 性能优化

### 第四阶段：完善优化（2个月）
- [ ] 系统测试
- [ ] 文档完善
- [ ] 论文撰写
- [ ] 开源发布

## 学习资源

### 技术栈学习路径

1. **FastAPI**: https://fastapi.tiangolo.com/
2. **LangChain**: https://python.langchain.com/
3. **Go Web开发**: https://gobyexample.com/
4. **RAG技术**: https://www.pinecone.io/learn/retrieval-augmented-generation/

### 网络运维知识

- SNMP协议与网络监控
- Syslog日志格式与解析
- 常见网络设备（Cisco、华为、H3C）配置
- 网络故障排查方法论

## 常见问题

**Q: 没有GPU可以运行吗？**
A: 可以。项目设计为CPU优先，嵌入模型使用轻量级模型（all-MiniLM-L6-v2），推理使用API或本地CPU推理。

**Q: 没有OpenAI API密钥怎么办？**
A: 可以使用国内兼容API（如DeepSeek、Moonshot），或本地部署开源模型（后续支持）。

**Q: 如何获取网络设备日志？**
A: 可以通过Syslog协议接收，或手动上传日志文件。项目提供模拟数据用于开发和测试。

## 贡献指南

欢迎提交Issue和PR！

## 许可证

MIT License

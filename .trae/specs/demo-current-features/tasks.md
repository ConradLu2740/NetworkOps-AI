# Tasks

## P0 — 核心功能演示

- [x] Task 1: 创建演示脚本 `demo_features.py`
  - [x] 1.1 脚本框架：HTTP 客户端封装、彩色输出、分节展示
  - [x] 1.2 健康检查模块：调用 `GET /api/v1/health`，展示服务状态、组件状态、向量文档数
  - [x] 1.3 知识库统计模块：调用 `GET /api/v1/documents/stats`，展示文档数量、向量数、Embedding模型
  - [x] 1.4 知识库语义搜索模块：调用 `GET /api/v1/search`，搜索通信领域关键词，展示检索结果
  - [x] 1.5 RAG 问答模块：调用 `POST /api/v1/chat`，提问通信专业问题，展示回答和引用来源
  - [x] 1.6 Agent 工具调用模块：调用 `POST /api/v1/chat/agent`，触发拓扑查询等工具调用
  - [x] 1.7 日志分析模块：调用 `POST /api/v1/logs/analyze`，提交样例日志进行异常检测
  - [x] 1.8 任务队列模块：调用 `GET /api/v1/tasks`，展示任务队列状态

- [x] Task 2: 执行演示脚本并验证结果
  - [x] 2.1 确保后端服务正在运行（端口 8000）
  - [x] 2.2 执行 `python demo_features.py`
  - [x] 2.3 验证所有功能模块输出正常
  - [x] 2.4 记录演示结果摘要

# Task Dependencies

```
Task 1 (创建脚本) ──→ Task 2 (执行验证)
```
# Tasks - Phase 6: 生产就绪工程化

## P0 - 必须做（阻塞部署）

- [x] Task 1: 代码缺陷修复
  - [x] 1.1 移除 `rag_engine.py` 中与 `hybrid_retriever.py` 重复的 `_keyword_search` 方法（已在重构中解决）
  - [x] 1.2 统一 `rag_engine.py` 中 `_lightweight_rerank` 的分数归一化逻辑（已在重构中解决）
  - [x] 1.3 统一 CLI `--max-tokens` 默认值为 8192（Click CLI 无此参数，argparse 已移除）
  - [x] 1.4 移除 `rag_engine.py` 中 Pydantic V1/V2 混用（已在重构中解决）
  - [x] 1.5 `chat.py` 批量分析的错误消息改为用户友好格式，不暴露内部异常
  - [x] 1.6 `hybrid_retriever.py` Embedding 缓存淘汰改为 LRU 策略（已在重构中解决）

- [x] Task 2: Go模块补全与安全加固
  - [x] 2.1 go.sum - go.mod 无外部依赖，不需要生成
  - [x] 2.2 `collector.go` 的 `handleLogUpload` 添加 `http.MaxBytesReader` 限制请求体为 10MB
  - [x] 2.3 `flushBuffer` 当前设计合理（每次创建新文件用于日志轮转）
  - [x] 2.4 go.sum 不适用（无外部依赖）

- [x] Task 3: Python单元测试（无外部依赖）
  - [x] 3.1 创建 `backend/python/tests/` 目录结构和 `conftest.py`
  - [x] 3.2 `test_drain_parser.py` - DrainParser 模板提取、相似度计算、异常输入（空日志、超长日志）
  - [x] 3.3 `test_reranker.py` - LightweightReranker 重排序逻辑、空输入、单文档
  - [x] 3.4 `test_temporal_anomaly.py` - IQR/Z-Score/CUSUM 各算法的边界条件（空数据、单点、全相同值、正常vs异常）
  - [x] 3.5 `test_network_splitter.py` - 网络文档分割（OSPF/BGP/VLAN文档、空文档、混合文档）
  - [x] 3.6 `test_hybrid_retriever.py` - BM25构建、RRF融合、缓存行为（需要mock embedding）
  - [x] 3.7 `test_session.py` - SQLite会话管理（添加/获取/清除/过期/并发）
  - [x] 3.8 `test_tools.py` - Agent工具函数（mock HTTP调用，测试 query_logs/get_device_config/get_network_topology）
  - [x] 3.9 `test_doc_parser.py` - 文档解析器（TXT/MD格式、空文件、大文件截断）
  - [x] 3.10 运行 `pytest backend/python/tests/ -v` 确保全部通过，137 passed

- [x] Task 4: Docker容器化
  - [x] 4.1 创建 `backend/python/Dockerfile`（多阶段构建，基于 python:3.11-slim）
  - [x] 4.2 创建 `backend/go/Dockerfile`（多阶段构建，基于 golang:1.21-alpine + scratch）
  - [x] 4.3 创建根目录 `docker-compose.yml`（Python服务 + Go采集器 + 环境变量配置）
  - [x] 4.4 创建 `.dockerignore`（排除 .env、__pycache__、.git、chroma_db 等）
  - [ ] 4.5 验证 `docker compose up` 可一键启动，健康检查通过

## P1 - 应该做（提升质量）

- [x] Task 5: Makefile 统一构建命令
  - [x] 5.1 创建根目录 `Makefile`，包含：help / install / test / lint / run-python / run-go / docker / docker-down / clean
  - [ ] 5.2 验证所有 make 命令可正确执行

- [x] Task 6: 配置外部化
  - [x] 6.1 将 `network_splitter.py` 中硬编码的权重/阈值提取到 `config.py` 的 `Settings` 中
  - [x] 6.2 支持通过环境变量覆盖默认权重

- [x] Task 7: CI/CD配置
  - [x] 7.1 创建 `.github/workflows/ci.yml`（Python lint + 单元测试 + Go build + Docker构建）
  - [x] 7.2 添加 ruff 配置到 `pyproject.toml`（替代 flake8）

## P2 - 可以做（锦上添花）

- [x] Task 8: 跨平台启动脚本
  - [x] 8.1 创建 `scripts/start-python.sh`（Linux/macOS）
  - [x] 8.2 创建 `scripts/start-go.sh`（Linux/macOS）
  - [x] 8.3 创建 `scripts/setup.sh`（Linux/macOS 一键安装）

- [x] Task 9: 错误信息美化
  - [x] 9.1 统一 `chat.py` / `logs.py` / `documents.py` 的错误返回格式
  - [x] 9.2 添加错误码枚举（如 E001-E010），便于排查

---

# Task Dependencies

```
Task 1 (代码缺陷修复) ──→ Task 3 (单元测试)
Task 2 (Go模块补全)    ──→ Task 4 (Docker)
Task 4 (Docker)        ──→ Task 7 (CI/CD)
Task 6 (配置外部化)    ──→ Task 3.5 (network_splitter 测试)
Task 5 (Makefile)      ──→ Task 7 (CI/CD)
```

**可并行执行的任务组：**
- 组A: Task 1 + Task 2 + Task 5 + Task 6 + Task 8（互不依赖）
- 组B: Task 3（依赖 Task 1 完成）
- 组C: Task 4（依赖 Task 2 完成）
- 组D: Task 7（依赖 Task 4 + Task 5 完成）
- 组E: Task 9（独立）

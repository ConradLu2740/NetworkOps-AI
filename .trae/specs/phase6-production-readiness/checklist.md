# Checklist - Phase 6: 生产就绪工程化

## P0 - 代码缺陷修复

- [ ] `rag_engine.py` 中不再有重复的 `_keyword_search` 方法
- [ ] `_lightweight_rerank` 正确处理所有分数相同的情况
- [ ] CLI `--max-tokens` 默认值与后端一致（8192）
- [ ] `rag_engine.py` 中 Pydantic 风格统一为 V2
- [ ] `chat.py` 错误消息不暴露内部异常堆栈
- [ ] `hybrid_retriever.py` 缓存使用 LRU 淘汰策略

## P0 - Go模块补全

- [ ] `backend/go/go.sum` 文件存在
- [ ] `handleUpload` 有请求体大小限制（10MB）
- [ ] `storeLogs` 使用持久文件句柄而非每次打开
- [ ] Go代码通过 `go vet` 检查

## P0 - Python单元测试

- [ ] `backend/python/tests/` 目录结构正确（conftest.py + 各测试文件）
- [ ] 所有测试无需 LLM API 或运行中的服务即可执行
- [ ] `pytest backend/python/tests/ -v` 全部通过
- [ ] 测试覆盖率 >= 70%（`pytest --cov=app`）
- [ ] 至少覆盖以下模块：drain_parser, reranker, temporal_anomaly, network_splitter, hybrid_retriever, session, tools, doc_parser

## P0 - Docker容器化

- [ ] `backend/python/Dockerfile` 存在且可构建
- [ ] `backend/go/Dockerfile` 存在且可构建
- [ ] `docker-compose.yml` 可一键启动所有服务
- [ ] `.dockerignore` 存在且排除了敏感文件
- [ ] `docker compose up` 后健康检查端点返回 200

## P1 - Makefile

- [ ] `Makefile` 存在且包含 help/install/test/lint/run/docker 等命令
- [ ] `make help` 显示所有可用命令及说明
- [ ] `make test` 正确运行 pytest

## P1 - 配置外部化

- [ ] `network_splitter.py` 中的权重/阈值从 `config.py` 的 `Settings` 读取
- [ ] 权重可通过环境变量覆盖（如 `NS_WEIGHT_OSPF=1.5`）

## P1 - CI/CD

- [ ] `.github/workflows/ci.yml` 存在
- [ ] Workflow 包含 lint + test + docker build 步骤
- [ ] `pyproject.toml` 中有 ruff 配置

## P2 - 跨平台脚本

- [ ] `scripts/start-python.sh` 存在且可执行
- [ ] `scripts/start-go.sh` 存在且可执行
- [ ] `scripts/setup.sh` 存在且可执行

## P2 - 错误信息美化

- [ ] 所有 API 端点的错误返回格式统一（status + message + code）
- [ ] 有错误码枚举定义

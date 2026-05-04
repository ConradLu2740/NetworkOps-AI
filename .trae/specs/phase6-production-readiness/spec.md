# Phase 6: 生产就绪工程化 Spec

## Why

项目功能开发已完成（阶段一～五），但**工程化程度不足**，无法部署到生产环境。主要差距：无容器化配置、无单元测试、存在代码质量问题、无CI/CD流水线。本阶段目标是将项目从"能跑"提升到"能部署、能维护、能协作"。

## What Changes

### P0 - 必须做（阻塞部署）

- **6.1 Docker容器化**：Python/Go 双服务 Dockerfile + docker-compose 一键编排
- **6.2 Python单元测试**：为核心模块（drain_parser, reranker, temporal_anomaly, hybrid_retriever, session, tools）编写 pytest 单元测试
- **6.3 代码缺陷修复**：修复已知的10+个代码问题（重复代码、错误处理、默认值不一致等）
- **6.4 Go模块补全**：运行 `go mod tidy` 生成 go.sum，添加请求体大小限制

### P1 - 应该做（提升质量）

- **6.5 CI/CD配置**：GitHub Actions workflow（lint + test + build）
- **6.6 Makefile**：统一构建命令（build/test/lint/run/docker）
- **6.7 配置外部化**：将 network_splitter 硬编码权重提取到配置文件

### P2 - 可以做（锦上添花）

- **6.8 性能优化**：Embedding 缓存改为 LRU 淘汰策略
- **6.9 错误信息美化**：统一错误处理，返回用户友好消息
- **6.10 跨平台启动脚本**：补充 Linux/macOS shell 脚本

## Impact

- **Affected specs**: 所有已有功能保持不变，仅工程化层面改进
- **Affected code**:
  - `backend/python/` - 新增 tests/ 目录，修改多个 core 模块
  - `backend/go/` - 修改 collector.go、config.go，新增 go.sum
  - 根目录 - 新增 Dockerfile、docker-compose.yml、Makefile、.github/

## ADDED Requirements

### Requirement: Docker容器化

系统 SHALL 提供一键容器化部署方案。

#### Scenario: 一键启动所有服务
- **WHEN** 用户执行 `docker compose up`
- **THEN** Python服务(8000)、Go采集器(8081)、ChromaDB 全部启动，健康检查通过

#### Scenario: 单独构建镜像
- **WHEN** 用户执行 `docker build -f Dockerfile.python .`
- **THEN** 构建成功，镜像大小 < 1GB

### Requirement: Python单元测试

系统 SHALL 为所有核心模块提供单元测试，覆盖率 >= 70%。

#### Scenario: 无外部依赖运行
- **WHEN** 用户执行 `pytest backend/python/tests/`
- **THEN** 所有测试通过，无需 LLM API 或运行中的服务

#### Scenario: Mock LLM调用
- **WHEN** 测试涉及 LLM 交互
- **THEN** 使用 mock 替代真实 API 调用

### Requirement: CI/CD流水线

系统 SHALL 提供自动化 CI/CD 配置。

#### Scenario: Push触发测试
- **WHEN** 代码推送到 main 分支
- **THEN** 自动运行 lint + 单元测试 + Docker构建

### Requirement: Makefile统一构建

系统 SHALL 提供统一的构建命令入口。

#### Scenario: 常用命令
- **WHEN** 用户执行 `make test` / `make lint` / `make docker` / `make run`
- **THEN** 对应操作正确执行

## MODIFIED Requirements

### Requirement: Go Collector（修改）

Go采集器 SHALL 限制请求体大小，防止内存耗尽。

#### Scenario: 超大请求被拒绝
- **WHEN** 收到超过 10MB 的请求体
- **THEN** 返回 413 Payload Too Large

### Requirement: Session Manager（修改）

会话管理器 SHALL 使用 SQLite 持久化存储（已在阶段五完成，本阶段补充单元测试）。

## REMOVED Requirements

无

## 优先级排序

| 序号 | 任务 | 优先级 | 预估工作量 | 依赖 |
|------|------|--------|-----------|------|
| 6.3 | 代码缺陷修复 | P0 | 小 | 无 |
| 6.4 | Go模块补全 | P0 | 极小 | 无 |
| 6.2 | Python单元测试 | P0 | 中 | 6.3 |
| 6.1 | Docker容器化 | P0 | 中 | 无 |
| 6.7 | 配置外部化 | P1 | 小 | 无 |
| 6.6 | Makefile | P1 | 小 | 无 |
| 6.5 | CI/CD配置 | P1 | 小 | 6.1, 6.2, 6.6 |
| 6.10 | 跨平台启动脚本 | P2 | 极小 | 无 |
| 6.8 | 性能优化 | P2 | 小 | 无 |
| 6.9 | 错误信息美化 | P2 | 小 | 无 |

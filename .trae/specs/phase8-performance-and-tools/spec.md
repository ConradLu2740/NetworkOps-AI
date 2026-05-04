# Phase 8: 性能优化与 Agent 工具扩展

## Why

当前 RAG 引擎的 BM25 + 向量检索是串行执行的，浪费了并发优势；大文件上传时分块处理也是串行的，用户体验差。同时 Agent 工具层只有 3 个工具，缺少网络运维常用的连通性检测和结果缓存能力。本阶段聚焦**检索性能提升**和**Agent 工具实用化**。

## What Changes

### 方向 A — 性能优化
- 将 `HybridRetriever.invoke()` 中的 BM25 检索和向量检索改为 `asyncio.gather` 并行执行
- 将 `RAGEngine.add_documents()` 中的文档分块改为并发处理（`asyncio.to_thread`）
- 实现本地模型加载路径（`USE_LOCAL_MODEL=True` 时使用 `CTransformers` 或 `llama-cpp-python`）

### 方向 B — Agent 工具扩展
- 新增 `ping_device` 工具：通过 subprocess 执行系统 ping 命令检测连通性
- 新增 `traceroute_device` 工具：通过 subprocess 执行 traceroute/tracert 路由追踪
- 新增工具结果 TTL 缓存：避免短时间内重复查询相同目标
- 工具总数从 3 个扩展到 5 个

## Impact

- Affected code:
  - `app/core/hybrid_retriever.py` — `invoke()` 方法并行化
  - `app/core/rag_engine.py` — `add_documents()` 并发化 + `_init_qa_chain()` 本地模型
  - `app/core/tools.py` — 新增 2 个工具 + 缓存层
  - `app/core/config.py` — 新增缓存 TTL 配置项
  - `tests/` — 新增对应测试文件

## ADDED Requirements

### Requirement: 并行混合检索
HybridRetriever SHALL 使用 `asyncio.gather` 并行执行 BM25 和向量检索，然后合并结果。

#### Scenario: 并行检索正常工作
- **WHEN** 用户提交查询
- **THEN** BM25 检索和向量检索同时启动，总耗时接近两者中较慢的那个（而非两者之和）

#### Scenario: 单路检索降级
- **WHEN** BM25 索引未构建时
- **THEN** 仅执行向量检索，不报错

### Requirement: 并发文档分块
RAGEngine.add_documents SHALL 使用线程池并发处理多个文档的分块操作。

#### Scenario: 多文档上传加速
- **WHEN** 用户上传 5 个文档
- **THEN** 分块处理并发执行，总耗时显著低于串行处理

### Requirement: ping 连通性检测工具
Agent SHALL 能够通过 `ping_device` 工具检测目标设备的网络连通性。

#### Scenario: ping 可达设备
- **WHEN** LLM 调用 ping_device(target="8.8.8.8", count=4)
- **THEN** 返回丢包率、平均延迟等统计信息

#### Scenario: ping 不可达设备
- **WHEN** LLM 调用 ping_device(target="192.168.999.1")
- **THEN** 返回超时/不可达的错误信息，不抛出异常

### Requirement: traceroute 路由追踪工具
Agent SHALL 能够通过 `traceroute_device` 工具追踪到目标设备的路由路径。

#### Scenario: traceroute 正常执行
- **WHEN** LLM 调用 traceroute_device(target="8.8.8.8", max_hops=15)
- **THEN** 返回路由跳数列表

### Requirement: 工具结果缓存
工具执行结果 SHALL 支持 TTL 缓存，相同参数的重复调用在缓存有效期内直接返回缓存结果。

#### Scenario: 缓存命中
- **WHEN** 60 秒内连续两次调用 ping_device(target="8.8.8.8")
- **THEN** 第二次调用直接返回缓存结果，耗时接近 0

#### Scenario: 缓存过期
- **WHEN** 缓存 TTL 过期后再次调用
- **THEN** 重新执行工具并更新缓存

## MODIFIED Requirements

### Requirement: 混合检索 invoke 方法
`HybridRetriever.invoke()` 从串行改为并行执行 BM25 和向量检索。

### Requirement: 文档上传 add_documents
`RAGEngine.add_documents()` 从串行分块改为并发分块。

## REMOVED Requirements

无。

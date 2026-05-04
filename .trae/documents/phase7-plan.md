# Phase 7 规划：核心代码质量优化与 API 能力增强

## 背景

Phase 6 完成了生产就绪工程化（Docker/测试/CI-CD/错误码），但代码巡检发现 rag\_engine.py 存在 3 个确定性 Bug，API 层缺少多个有价值的端点，健康检查过于简单。本阶段聚焦**修复阻塞性 Bug + 补全关键 API + 增强可观测性**。

***

## 优先级定义

* **P0** — 确定性 Bug，不修复会直接影响线上行为

* **P1** — API 能力补全，提升系统实用性

* **P2** — 监控与可观测性，运维阶段才需要

***

## P0 — Bug 修复（3 个确定性问题）

### Task 1: `_call_llm_with_retry` 使用阻塞 `time.sleep`

**文件**: [rag\_engine.py L394-410](file:///d:/code/learning/networkops-ai/backend/python/app/core/rag_engine.py#L394-L410)

**问题**: `time.sleep(wait_time)` 在 async 函数中阻塞整个事件循环，导致重试期间所有并发请求挂起。

**修复方案**:

* `import asyncio`，将 `time.sleep(wait_time)` 改为 `await asyncio.sleep(wait_time)`

* 移除 `import time`（不再需要）

* 验证：所有已有的 137 个测试仍然通过

### Task 2: `query_with_tools_stream` 重复调用 LLM

**文件**: [rag\_engine.py L731-736](file:///d:/code/learning/networkops-ai/backend/python/app/core/rag_engine.py#L731-L736)

**问题**: 当 LLM 返回无 tool\_calls 时，代码用 `self.llm.astream(messages)` 重新发送完整消息历史，LLM 会生成一个**全新的回答**（与之前 invoke 的回答不同），造成"流式输出内容与预期不一致"。

**修复方案**:

* 将 `self.llm.astream(messages)` 改为 `self.llm.astream([messages[-1]])` — 只发送最后一条用户消息，让 LLM 流式生成同一个回答

* 或更彻底：将 `response.content` 直接作为 token yield 出去（不重新调用 LLM）

**选择方案**: 直接 yield `response.content`，因为 invoke 已经拿到了完整回答，无需再调一次 LLM：

```python
if not hasattr(response, 'tool_calls') or not response.tool_calls:
    content = response.content if hasattr(response, 'content') else str(response)
    if content:
        yield {"type": "token", "content": content}
    break
```

### Task 3: `query_stream` 流式错误泄露内部异常

**文件**: [rag\_engine.py L439-440](file:///d:/code/learning/networkops-ai/backend/python/app/core/rag_engine.py#L439-L440)

**问题**: 流式错误 yield 中直接暴露 `str(e)`，与 Phase 6 统一的"不暴露内部异常"原则矛盾。

**修复方案**:

* 将 `f"\n\n[错误] LLM调用失败: {e}"` 改为 `"\n\n[错误] LLM调用失败，请稍后重试"`

* 同样修复 `query_with_history_stream` (L491) 和 `query_with_tools_stream` (L728) 中的同类问题

***

## P1 — API 能力补全（3 个新端点）

### Task 4: 知识库搜索 API

**新增**: `GET /api/v1/search?q={query}&top_k={k}`

**说明**: rag\_engine 已有 `search_similar()` 方法，但未暴露为 API。此端点允许直接查看检索结果，不经过 LLM 生成，对调试和知识库质量评估非常有价值。

**实现**:

* 在 `documents.py` 中新增 `@router.get("/search")` 端点

* 调用 `rag_engine.search_similar(query, top_k)`

* 返回 `{"results": [...], "query": "xxx", "count": N}`

### Task 5: 知识库统计 API

**新增**: `GET /api/v1/documents/stats`

**说明**: 查看知识库当前状态（文档数量、向量数量、分块统计），运维必备。

**实现**:

* 在 `documents.py` 中新增 `@router.get("/documents/stats")` 端点

* 统计上传目录文件数、向量库 collection count、BM25 索引大小

### Task 6: 会话历史导出 API

**新增**: `GET /api/v1/chat/sessions/{session_id}/history`

**说明**: 当前只有 `clear_session` 和 `get_session_count`，无法查看具体会话的历史消息。

**实现**:

* 在 `chat.py` 中新增端点

* 调用 `session_manager.get_history(session_id)` 和 `get_formatted_history(session_id)`

* 返回 `{"session_id": "xxx", "messages": [...], "formatted": "...", "count": N}`

***

## P2 — 监控与可观测性（2 个增强）

### Task 7: 增强健康检查

**文件**: [health.py](file:///d:/code/learning/networkops-ai/backend/python/app/api/health.py)

**改进**:

* 返回 RAG 引擎详细状态：embedding 模型名、向量库文档数、Cross-Encoder 是否可用、LLM 是否配置

* 返回 uptime（服务启动时间）

* 版本号从硬编码改为从配置读取

### Task 8: Prometheus 指标端点

**新增**: `GET /api/v1/metrics`

**指标**:

* `networkops_requests_total` — 请求总数（按路径/方法/状态码分组）

* `networkops_request_duration_seconds` — 请求耗时直方图

* `networkops_rag_queries_total` — RAG 查询总数

* `networkops_vector_store_documents` — 向量库文档数

**实现**:

* 使用 `prometheus_client` 库

* 在 `main.py` 中注册中间件自动采集请求指标

* 在 `health.py` 中新增 `/metrics` 端点

***

## 任务依赖与执行顺序

```
Task 1 (time.sleep修复)  ──→ 独立，立即执行
Task 2 (stream重复调用)  ──→ 独立，立即执行
Task 3 (错误信息泄露)    ──→ 独立，立即执行
Task 4 (搜索API)         ──→ 独立
Task 5 (统计API)         ──→ 独立
Task 6 (历史导出API)     ──→ 独立
Task 7 (增强健康检查)    ──→ 独立
Task 8 (Prometheus)      ──→ 依赖 Task 7（共享 health.py）

最后: 运行全部测试验证
```

**可并行执行的任务组**:

* 组A: Task 1 + Task 2 + Task 3（rag\_engine.py Bug 修复，同一文件）

* 组B: Task 4 + Task 5 + Task 6（API 新增，不同文件或同文件不同位置）

* 组C: Task 7 + Task 8（监控增强）

***

## 预期产出

| 产出        | 数量                            |
| --------- | ----------------------------- |
| 修复 Bug    | 3 个                           |
| 新增 API 端点 | 3 个（search / stats / history） |
| 增强 API 端点 | 1 个（health）                   |
| 新增依赖      | 1 个（prometheus\_client，可选）    |
| 测试验证      | 137+ 全部通过                     |


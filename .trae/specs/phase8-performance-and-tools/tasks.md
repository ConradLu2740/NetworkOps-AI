# Tasks

## P0 — 性能优化

- [x] Task 1: HybridRetriever 并行检索
  - [x] 1.1 将 `invoke()` 改为 async，使用 `asyncio.gather` 并行执行 BM25 和向量检索
  - [x] 1.2 使用 `asyncio.to_thread` 包装同步的 BM25 和向量检索调用
  - [x] 1.3 保持 RRF 融合逻辑不变
  - [x] 1.4 更新 `tests/test_hybrid_retriever.py` invoke 测试为 async
  - [x] 1.5 更新 `rag_engine.py` 调用方添加 `await`

- [x] Task 2: RAGEngine 文档分块并发化
  - [x] 2.1 将 `add_documents()` 中的分块循环改为 `asyncio.gather` 并发执行
  - [x] 2.2 每个文档的 `splitter.split_text()` 通过 `asyncio.to_thread` 包装
  - [x] 2.3 保持后续的向量化和存储逻辑不变

## P1 — Agent 工具扩展

- [x] Task 3: 工具结果 TTL 缓存
  - [x] 3.1 在 `tools.py` 中实现 `_ToolCache` 类：基于 dict + TTL 的简单缓存
  - [x] 3.2 缓存 key = `f"{tool_name}:{json.dumps(sorted(arguments.items()))}"` 
  - [x] 3.3 在 `execute_tool()` 入口处检查缓存，命中则直接返回
  - [x] 3.4 在 `config.py` 中新增 `TOOL_CACHE_TTL_SECONDS: int = 60` 配置项
  - [x] 3.5 编写 `tests/test_tool_cache.py` 测试缓存命中、过期、清除
  - [x] 3.6 运行全部测试验证

- [x] Task 4: 新增 ping_device 工具
  - [x] 4.1 在 `tools.py` 中添加 `ping_device` 的 Function Calling 定义
  - [x] 4.2 实现 `_ping_device()`：通过 `asyncio.create_subprocess_exec` 执行系统 ping 命令
  - [x] 4.3 跨平台兼容：Windows 用 `ping -n`，Linux/macOS 用 `ping -c`
  - [x] 4.4 解析 ping 输出，提取丢包率、平均延迟、最小/最大延迟
  - [x] 4.5 输入校验：target 非空，count 范围 1-10，超时 10 秒
  - [x] 4.6 将 `ping_device` 注册到 `tools_map`
  - [x] 4.7 编写 `tests/test_tools.py` 新增 ping 相关测试（mock subprocess）
  - [x] 4.8 运行全部测试验证

- [x] Task 5: 新增 traceroute_device 工具
  - [x] 5.1 在 `tools.py` 中添加 `traceroute_device` 的 Function Calling 定义
  - [x] 5.2 实现 `_traceroute_device()`：通过 `asyncio.create_subprocess_exec` 执行 traceroute/tracert
  - [x] 5.3 跨平台兼容：Windows 用 `tracert -d -h`，Linux/macOS 用 `traceroute -n -m`
  - [x] 5.4 解析输出，提取每一跳的 IP 和延迟
  - [x] 5.5 输入校验：target 非空，max_hops 范围 1-30，超时 30 秒
  - [x] 5.6 将 `traceroute_device` 注册到 `tools_map`
  - [x] 5.7 编写测试（mock subprocess）
  - [x] 5.8 运行全部测试验证

## P2 — 本地模型支持

- [x] Task 6: 本地模型加载路径实现
  - [x] 6.1 在 `requirements.txt` 中添加可选依赖 `ctransformers>=0.2.0`（注释说明可选）
  - [x] 6.2 修改 `_init_qa_chain()`：当 `USE_LOCAL_MODEL=True` 时，使用 `CTransformers` 加载本地 GGUF 模型
  - [x] 6.3 本地模型降级：加载失败时 fallback 到 OpenAI API 并记录警告
  - [x] 6.4 运行全部测试验证

## 最终验证

- [x] Task 7: 全量测试与回归验证
  - [x] 7.1 运行 `python -m pytest tests/ -v` 确保全部通过（158 passed）
  - [x] 7.2 确认新增测试用例覆盖所有新功能

# Task Dependencies

```
Task 1 (并行检索) ──→ 独立，立即执行
Task 2 (并发分块) ──→ 独立，立即执行
Task 3 (缓存层)  ──→ 独立，立即执行
Task 4 (ping工具) ──→ 依赖 Task 3（使用缓存）
Task 5 (traceroute) ──→ 依赖 Task 3（使用缓存）
Task 6 (本地模型) ──→ 独立
Task 7 (全量测试) ──→ 依赖 Task 1-6 全部完成
```

可并行执行：
- 组A: Task 1 + Task 2（不同文件的性能优化）
- 组B: Task 3 + Task 6（缓存层 + 本地模型，无依赖）
- 组C: Task 4 + Task 5（两个新工具，依赖 Task 3 完成后并行）

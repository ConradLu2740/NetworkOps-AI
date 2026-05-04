# Phase 8 Checklist

## 性能优化验证

- [x] HybridRetriever.invoke() 使用 asyncio.gather 并行执行 BM25 和向量检索
- [x] 并行检索的测试用例验证：总耗时 < 两路串行之和
- [x] BM25 索引未构建时，仅向量检索正常工作（降级测试）
- [x] RAGEngine.add_documents() 分块处理使用 asyncio.to_thread 并发
- [x] 多文档上传的分块耗时低于串行处理
- [x] 性能优化后全部 137+ 个已有测试仍然通过（158 passed）

## Agent 工具验证

- [x] _ToolCache 类实现 TTL 缓存，支持 get/set/clear
- [x] 缓存 key 包含工具名和排序后的参数
- [x] config.py 新增 TOOL_CACHE_TTL_SECONDS 配置项
- [x] ping_device 工具定义包含 target 和 count 参数
- [x] ping_device 跨平台实现（Windows ping -n / Linux ping -c）
- [x] ping_device 解析丢包率和延迟统计
- [x] ping_device 输入校验：空 target 拒绝，count 范围 1-10
- [x] ping_device 异常不泄露到用户（统一错误处理）
- [x] traceroute_device 工具定义包含 target 和 max_hops 参数
- [x] traceroute_device 跨平台实现（Windows tracert / Linux traceroute）
- [x] traceroute_device 解析每一跳 IP 和延迟
- [x] 新工具已注册到 tools_map
- [x] 新工具测试用例使用 mock subprocess，不依赖真实网络

## 缓存集成验证

- [x] execute_tool() 入口处检查缓存
- [x] 相同参数的重复调用在 TTL 内返回缓存结果
- [x] 缓存过期后重新执行工具
- [x] 缓存测试覆盖命中、过期、清除场景

## 本地模型验证

- [x] USE_LOCAL_MODEL=True 时尝试加载 CTransformers
- [x] 加载失败时 fallback 到 OpenAI API 并记录 warning
- [x] USE_LOCAL_MODEL=False 时行为不变

## 全局验证

- [x] 全部测试通过（158 passed, 0 failed）
- [x] 无 import 错误、无语法错误
- [x] 新增代码遵循项目风格（无注释、中文文档字符串）

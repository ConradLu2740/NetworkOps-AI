---
alwaysApply: false
description: 开启新任务、遇到新问题时
---
# NetworkOps AI - 项目经验与知识库

> **核心原则：学以致用** —— 开发前查阅，主动应用，而非事后补救。

## 一、已踩过的坑

### LangChain 0.2+ 模块拆分
- 独立包：`langchain_text_splitters`、`langchain_openai`、`langchain_chroma`
- `PromptTemplate.format()` 不能有多余变量，否则 KeyError
- 切换 embedding 模型后**必须清除旧向量数据**（维度不兼容）

### HuggingFace 国内访问
- 设置 `HF_ENDPOINT=https://hf-mirror.com`
- 环境变量用 `os.environ.setdefault()` 而非直接赋值

### ChromaDB
- 删除文档时必须同步清理向量数据，否则"幽灵检索"
- `where` 过滤只支持字符串/数字/布尔，不支持嵌套查询

### FastAPI
- `UploadFile.filename` 可能含路径遍历字符，必须用 `os.path.basename()` 过滤
- 应用状态通过 `app.state.xxx` 传递，不能用模块级变量

### Windows 兼容
- PowerShell 不支持 `&&`，用 `;` 代替
- `curl` 在 PowerShell 中是 `Invoke-WebRequest` 别名

## 二、架构决策

| 决策 | 理由 |
|------|------|
| Python+Go 双语言 | Python 做 AI/ML，Go 做高性能日志采集，REST API 通信 |
| CLI 而非前端 | 运维人员习惯命令行，可脚本化，开发效率高 |
| ChromaDB | 嵌入式，无需额外部署，适合中小规模（<10万文档） |

## 三、开发铁律（从68项缺陷中提炼）

### 安全
1. 项目初始化第一步：`.gitignore` + `.env.example`
2. 用户输入必须校验后再拼入 URL/路径
3. 密钥用环境变量，永远不硬编码

### 并发
4. Go 共享可变状态必须加 `sync.RWMutex`
5. 缓冲区写入失败时**保留数据**，不能清空

### 防御性编程
6. 外部数据用 `.get()` 访问，不假设固定结构
7. 文件读取前检查大小，设置上限
8. 环境变量用 `setdefault` 而非直接赋值

### 测试
9. 测试函数必须相互隔离（try/except）
10. 路径用 `os.path.abspath(__file__)` 而非 `os.getcwd()`
11. 写测试前先检查模块的实际接口签名

### 版本与配置
12. 版本号变更时全局搜索替换
13. 默认值应为安全值（DEBUG=False）
14. 配置路径支持环境变量覆盖

## 四、Agent 架构设计原则

> 智能不是一次生成完美结果的能力，而是通过「推理→行动→观察→修正」的循环不断逼近正确答案。

| 原则 | 应用到本项目 |
|------|-------------|
| 迭代推理 | RAG 加入答案质量自评估和重试 |
| 工具即边界 | AI 执行命令必须有白名单 |
| 按需加载 | 当前 RAG 已在做，可扩展到代码级检索 |
| 安全沙箱 | 工具调用白名单 + 命令执行沙箱 |
| 反馈驱动 | 用户评分→优化检索权重 |

## 五、v2 升级记录（2026-04-29）

### 已完成
- RAG 管道：NetworkDomainSplitter + BM25向量混合检索 + Cross-Encoder重排序
- 日志分析：Drain 模板挖掘 + 时序异常检测 + LLM 增强根因分析
- 可靠性：全局异常处理、限流、LLM 重试、Go 优雅关闭
- 安全加固：68 项缺陷修复（详见 git 记录）

### v2.1 升级记录（2026-04-30）

#### 已完成功能
1. **会话持久化（SQLite）**
   - 使用 `aiosqlite` 替代内存 dict
   - 数据库路径：`data/sessions.db`
   - 支持过期 session 自动清理

2. **流式输出（SSE）**
   - 新增 `/api/v1/chat/stream` 端点
   - 使用 `sse-starlette` 库
   - CLI 支持 `--stream` 参数

3. **知识库自动更新**
   - 使用 `watchfiles` 监听 `knowledge_base/` 目录
   - 5 秒防抖，去重处理
   - 自动重新索引变更文件

4. **用户认证（API Key）**
   - 通过 `X-API-Key` Header 传递
   - 环境变量 `API_KEY` 配置
   - 为空则不启用认证（开发模式）

5. **Go 采集回调**
   - 配置 `callback_url` 和 `api_key`
   - flush 后异步回调 Python 自动分析
   - 不阻塞主流程

6. **Agent 工具层**
   - 工具白名单：`query_logs`、`get_device_config`、`get_network_topology`
   - 支持 Function Calling
   - 新增 `/api/v1/chat/agent` 和 `/api/v1/chat/agent/stream` 端点
   - CLI 支持 `--agent` 参数

#### 新增依赖
```
aiosqlite>=0.19.0
sse-starlette>=1.6.0
watchfiles>=0.21.0
```

#### 新增文件
- `backend/python/app/core/tools.py` - Agent 工具层模块

## 六、模型信息

| 用途 | 当前模型 | 备注 |
|------|----------|------|
| Embedding | all-MiniLM-L6-v2 | 英文模型，已缓存 |
| LLM | 小米 MiMo v2 Flash | 限时免费，推理快 |
| 备选 | Qwen2.5-7B / GLM-4-Flash | 硅基流动/智谱AI |

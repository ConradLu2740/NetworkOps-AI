# NetworkOps AI 前端可视化操作页面规划

## 一、技术选型与理由

| 层面 | 选型 | 理由 |
|------|------|------|
| 框架 | React 18 + TypeScript | 类型安全，生态成熟，与 Vite 配合最佳 |
| 构建 | Vite | 秒级热更新，ESBuild 极速编译，比 Webpack 快 10-100 倍 |
| UI 组件库 | shadcn/ui | 基于 Radix UI + Tailwind，可定制性强，无锁定，支持暗色主题 |
| 样式 | Tailwind CSS | 原子化 CSS，与 shadcn/ui 深度集成，开发效率高 |
| 路由 | React Router v6 | 客户端路由，SPA 标准方案 |
| 状态管理 | React Context + useReducer | 项目规模适中，无需 Zustand/Redux 等重型方案 |
| HTTP 请求 | Fetch API (原生) | 无需 axios 额外依赖，原生支持 SSE |
| 图表 | Recharts | React 生态首选图表库，轻量，声明式 API |

## 二、功能模块与页面规划

### 页面路由结构

```
/               → 仪表盘（Dashboard）— 系统概览 + 快速入口
/chat           → 智能对话 — RAG 问答 + Agent 模式 + SSE 流式
/documents      → 知识库管理 — 文档上传/搜索/管理
/logs           → 日志分析 — 异常检测 + Drain 模板 + 可视化
/monitoring     → 系统监控 — 健康状态 + Prometheus 指标
```

### 页面 1：仪表盘 `/`

**功能：**
- 顶部统计卡片：知识库文档数、向量文档数、活跃会话数、系统状态
- 系统健康状态指示器（绿/黄/红灯）
- 快速入口：一键跳转对话/上传文档/查看日志
- 最近活动摘要

**对接 API：**
- `GET /api/v1/health` — 系统状态 + uptime
- `GET /api/v1/documents/stats` — 知识库统计
- `GET /api/v1/chat/sessions` — 活跃会话数

---

### 页面 2：智能对话 `/chat`

**功能：**
- 左侧：会话列表 + 新建/切换/清除会话
- 右侧：对话区域
  - 消息气泡（用户 / AI 区分样式）
  - **SSE 流式输出**：AI 回答逐字渲染，实时感
  - Agent 模式开关：切换 RAG 问答 ↔ Agent 工具调用
  - 工具调用可视化卡片：展示 ping/traceroute 执行结果
  - 来源引用：展示检索到的知识库文档片段
- 输入框：支持发送、回车提交、Shift+Enter 换行
- 会话导出功能

**对接 API：**
- `POST /api/v1/chat/stream` — RAG 流式问答（SSE）
- `POST /api/v1/chat/agent/stream` — Agent 流式问答（SSE）
- `POST /api/v1/chat` — 普通问答（非流式，备选）
- `POST /api/v1/chat/agent` — Agent 问答（非流式，备选）
- `POST /api/v1/chat/clear` — 清除会话
- `GET /api/v1/chat/sessions` — 会话数量
- `GET /api/v1/chat/sessions/{id}/history` — 导出历史

**SSE 事件流格式：**
```
event: token     → data: {"content": "正在分析..."}
event: tool_call → data: {"tool": "ping_device", "arguments": {...}, "result": {...}}
event: sources   → data: {"sources": [...]}
event: done      → data: {}
event: error     → data: {"code": "E003", "message": "..."}
```

---

### 页面 3：知识库管理 `/documents`

**功能：**
- 文档列表：表格展示文件名、大小、上传时间、状态
- 拖拽上传区域 + 文件选择（支持 .txt/.md/.pdf/.docx）
- 文档删除（带确认弹窗）
- 语义搜索：输入关键词，展示匹配结果 + 相似度分数
- 知识库统计面板：文件数、向量数、BM25 索引数、嵌入模型信息

**对接 API：**
- `GET /api/v1/documents` — 文档列表
- `POST /api/v1/documents/upload` — 上传文档
- `DELETE /api/v1/documents/{filename}` — 删除文档
- `GET /api/v1/search?q=...&top_k=5` — 语义搜索
- `GET /api/v1/documents/stats` — 统计信息

---

### 页面 4：日志分析 `/logs`

**功能：**
- 日志输入区域：大文本框，支持粘贴日志
- 分析类型选择：异常检测 / 概要总结 / 根因分析
- 结果展示区：
  - LLM 分析结果（Markdown 渲染）
  - Drain 模板挖掘结果：表格展示模板 ID、模板内容、匹配次数
  - 时序异常检测：Z-Score 图表（Recharts 折线图）
  - 异常事件列表：时间、严重程度（Critical/High/Medium/Low）、描述
- 批量分析模式：上传日志文件进行批量分析

**对接 API：**
- `POST /api/v1/logs/analyze` — 智能日志分析
- `POST /api/v1/logs/batch-analyze` — 批量分析

**可视化图表：**
- Z-Score 时序图：X 轴为时间窗口，Y 轴为 Z-Score 值，阈值线标红
- 异常严重程度分布：饼图或柱状图
- Drain 模板匹配频率：Top 10 模板柱状图

---

### 页面 5：系统监控 `/monitoring`

**功能：**
- 健康状态卡片：服务状态、运行时间、各组件状态
- 组件状态明细：RAG 引擎、向量数据库、LLM、Go 采集器
- Prometheus 指标展示：
  - 请求总量折线图
  - 请求延迟分布
  - 错误率
- 就绪状态指示（K8s readiness 探针）

**对接 API：**
- `GET /api/v1/health` — 健康检查 + 组件状态
- `GET /api/v1/ready` — 就绪检查
- `GET /api/v1/metrics` — Prometheus 指标（文本格式，前端解析）

---

## 三、项目目录结构

```
frontend/
├── public/                          # 静态资源
│   └── favicon.svg
├── src/
│   ├── components/
│   │   ├── ui/                      # shadcn/ui 组件（Button, Card, Dialog 等）
│   │   ├── layout/
│   │   │   ├── AppLayout.tsx        # 主布局：Sidebar + Header + Content
│   │   │   ├── Sidebar.tsx          # 侧边导航栏
│   │   │   └── Header.tsx           # 顶部栏（主题切换、状态指示）
│   │   ├── chat/
│   │   │   ├── ChatMessage.tsx      # 消息气泡组件
│   │   │   ├── ChatInput.tsx        # 输入框组件
│   │   │   ├── ToolCallCard.tsx     # Agent 工具调用结果卡片
│   │   │   ├── SourceCitation.tsx   # 来源引用展示
│   │   │   └── SessionList.tsx      # 会话列表
│   │   ├── documents/
│   │   │   ├── DocumentTable.tsx    # 文档列表表格
│   │   │   ├── UploadZone.tsx       # 拖拽上传区域
│   │   │   ├── SearchPanel.tsx      # 语义搜索面板
│   │   │   └── StatsPanel.tsx       # 统计信息面板
│   │   ├── logs/
│   │   │   ├── LogInput.tsx         # 日志输入区域
│   │   │   ├── AnalysisResult.tsx   # 分析结果展示
│   │   │   ├── DrainTemplateTable.tsx # Drain 模板表格
│   │   │   ├── AnomalyChart.tsx     # Z-Score 异常图表
│   │   │   └── SeverityBadge.tsx    # 严重程度标签
│   │   └── dashboard/
│   │       ├── StatCard.tsx         # 统计数字卡片
│   │       ├── HealthIndicator.tsx  # 健康状态指示器
│   │       └── QuickActions.tsx     # 快速入口
│   ├── pages/
│   │   ├── Dashboard.tsx            # 仪表盘页面
│   │   ├── Chat.tsx                 # 智能对话页面
│   │   ├── Documents.tsx            # 知识库管理页面
│   │   ├── Logs.tsx                 # 日志分析页面
│   │   └── Monitoring.tsx           # 系统监控页面
│   ├── hooks/
│   │   ├── useChat.ts               # 对话状态管理 + SSE
│   │   ├── useDocuments.ts          # 文档 CRUD
│   │   ├── useLogs.ts               # 日志分析
│   │   ├── useHealth.ts             # 健康监控（轮询）
│   │   └── useTheme.ts              # 暗色/亮色主题
│   ├── lib/
│   │   ├── api.ts                   # API 客户端封装
│   │   ├── sse.ts                   # SSE 连接工具函数
│   │   └── utils.ts                 # 通用工具函数
│   ├── types/
│   │   └── index.ts                 # TypeScript 类型定义
│   ├── App.tsx                      # 路由配置
│   ├── main.tsx                     # 入口文件
│   └── index.css                    # 全局样式 + Tailwind 引入
├── components.json                  # shadcn/ui 配置
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
├── tailwind.config.ts
├── postcss.config.js
├── index.html
├── .env.example                     # VITE_API_BASE_URL=http://localhost:8000
└── .gitignore
```

## 四、核心交互流程

### 4.1 SSE 流式对话流程

```
用户输入问题
    ↓
前端创建 EventSource（或 fetch + ReadableStream）
    ↓
后端 POST /api/v1/chat/stream 返回 SSE 事件流
    ↓
event: token      → 逐字追加到消息气泡（打字机效果）
event: tool_call  → 展示工具调用卡片（ping/traceroute 结果）
event: sources    → 在回答下方展示来源引用
event: done       → 结束流，启用输入框
event: error      → 展示错误提示（使用错误码 E001-E010）
```

### 4.2 文档上传流程

```
拖拽/选择文件
    ↓
前端校验文件类型（.txt/.md/.pdf/.docx）
    ↓
FormData 封装 → POST /api/v1/documents/upload
    ↓
展示上传进度 → 成功后刷新文档列表 + 统计信息
```

### 4.3 健康监控轮询

```
页面加载 → GET /api/v1/health
    ↓
每 30 秒轮询一次（useEffect + setInterval）
    ↓
状态变化时更新指示灯颜色
异常时展示组件故障明细
```

## 五、开发排期规划

### 阶段 1：基础框架搭建（优先级最高）
1. 初始化 Vite + React + TypeScript 项目
2. 安装配置 Tailwind CSS + shadcn/ui
3. 搭建 AppLayout（Sidebar + Header + 路由）
4. 封装 API 客户端 + SSE 工具函数
5. 定义 TypeScript 类型接口

### 阶段 2：智能对话页面（核心功能）
6. 对话页面布局 + 消息气泡组件
7. SSE 流式输出实现（打字机效果）
8. Agent 模式 + 工具调用卡片
9. 会话管理（新建/清除/导出）

### 阶段 3：知识库管理页面
10. 文档列表表格 + 统计面板
11. 拖拽上传组件
12. 文档删除（确认弹窗）
13. 语义搜索面板

### 阶段 4：日志分析页面
14. 日志输入 + 分析类型选择
15. LLM 分析结果渲染（Markdown）
16. Drain 模板表格
17. Z-Score 异常图表（Recharts）

### 阶段 5：仪表盘 + 系统监控
18. 统计卡片 + 健康状态指示器
19. 组件状态明细
20. Prometheus 指标可视化

### 阶段 6：联调与优化
21. 全流程联调测试
22. 响应式适配（移动端兼容）
23. 暗色主题完善
24. Docker 前端构建配置

## 六、风险与对策

| 风险 | 对策 |
|------|------|
| SSE 跨域问题 | 后端 CORS 已配置 localhost:3000，Vite 开发代理配置 proxy |
| shadcn/ui 组件不够用 | shadcn/ui 支持自定义组件，基于 Radix UI 可无限扩展 |
| 图表库学习曲线 | Recharts 声明式 API，上手快，文档完善 |
| 前后端联调效率 | Vite proxy 转发 API 请求，开发时无需单独配置 CORS |

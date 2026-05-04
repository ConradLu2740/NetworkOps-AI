# Checklist

## Task 1: 知识库增量索引

- [x] `file_hash.json` 正确维护（新增/修改/删除场景）
- [x] 增量索引仅处理变更文件，不全量重建
- [x] 删除文件时向量同步清理
- [x] 文件监听使用增量索引逻辑
- [ ] 单元测试通过（待添加 test_incremental_index.py）

---

## Task 2: SNMP 查询工具

- [x] pysnmp 依赖安装成功
- [x] `snmp_query` 工具定义符合 OpenAI Function Calling 规范
- [x] SNMP GET 查询正常返回（含 ImportError 优雅降级）
- [x] 常用 OID 映射可用
- [x] 工具注册到 `execute_tool()` 白名单
- [ ] 单元测试通过（待添加 test_snmp_tool.py）

---

## Task 3: JWT 用户认证

- [x] python-jose/passlib 依赖安装成功
- [x] JWT Token 生成和验证正常
- [x] POST /login 端点返回 Token
- [x] GET /me 端点验证 Token 正常
- [x] 未认证请求返回 401
- [x] 前端登录页面显示正常
- [x] Token 存储和附加到请求 Header 正常
- [x] 路由守卫未认证跳转 /login

---

## Task 4: WebSocket 实时日志流

- [x] websockets 依赖安装成功
- [x] WebSocket 端点 `/api/v1/logs/stream` 可连接
- [x] 日志广播推送给所有已连接客户端
- [x] 前端 Logs 页面实时显示新日志
- [x] 断线重连机制正常

---

## 整体验证

- [x] TypeScript 类型检查通过（`npx tsc -b --noEmit`）0 错误
- [x] ESLint 检查通过（新增代码无错误）
- [x] Vite 构建成功（`npx vite build`）2.70s
- [x] Python 单元测试通过（`pytest`）180 passed
- [x] 后端启动正常，API 端点验证：health✅ login✅ me✅ ws_status✅

# Tasks

## Task 1: 知识库增量索引（P0）

- [x] 1.1 在 `rag_engine.py` 新增 `_load_file_hashes()` / `_save_file_hashes()` 方法，维护 `data/vector_db/file_hash.json`
- [x] 1.2 新增 `compute_file_hash(filepath)` 方法，计算文件 MD5
- [x] 1.3 新增 `incremental_index(directory)` 方法：遍历目录 → 比对 hash → 仅处理变更/新增文件 → 删除已移除文件的向量
- [x] 1.4 修改 `main.py` 的 `_watch_knowledge_base()` 使用增量索引逻辑
- [ ] 1.5 添加单元测试 `tests/test_incremental_index.py`

---

## Task 2: SNMP 查询工具（P1）

- [x] 2.1 在 `requirements.txt` 添加 `pysnmp-lextudio>=6.0.0`
- [x] 2.2 在 `tools.py` 新增 `snmp_query` 工具定义（target, oid, community, port 参数）
- [x] 2.3 实现 `_snmp_query()` 异步函数：通过 pysnmp 执行 SNMP GET/WALK
- [x] 2.4 内置常用 OID 映射（ifOperStatus, cpuUsage, memUsage, ifInOctets 等）
- [x] 2.5 在 `execute_tool()` 的 `tools_map` 中注册 `snmp_query`
- [x] 2.6 添加单元测试 `tests/test_snmp_tool.py`

---

## Task 3: JWT 用户认证（P1）

- [x] 3.1 在 `requirements.txt` 添加 `python-jose[cryptography]>=3.3.0`、`passlib[bcrypt]>=1.7.4`
- [x] 3.2 在 `config.py` 添加 JWT 配置项（SECRET_KEY, TOKEN_EXPIRE_HOURS）
- [x] 3.3 创建 `app/core/auth.py`：密码哈希、JWT 生成/验证、用户模型
- [x] 3.4 创建 `app/api/auth.py`：POST /login、GET /me 端点
- [x] 3.5 修改 `main.py`：注册 auth 路由，添加 JWT 认证中间件（可选启用）
- [x] 3.6 创建前端 `pages/Login.tsx` 登录页面
- [x] 3.7 修改 `lib/api.ts`：添加 Token 管理（存储/附加/刷新）
- [x] 3.8 修改 `App.tsx`：添加路由守卫，未认证跳转 /login

---

## Task 4: WebSocket 实时日志流（P1）

- [x] 4.1 在 `requirements.txt` 添加 `websockets>=12.0`
- [x] 4.2 创建 `app/api/ws_logs.py`：WebSocket 端点 `/api/v1/logs/stream`
- [x] 4.3 实现日志广播机制：Go 采集器 flush → 后端处理 → WebSocket 推送
- [x] 4.4 修改 `main.py`：注册 WebSocket 路由
- [x] 4.5 修改前端 `pages/Logs.tsx`：添加 WebSocket 连接和实时日志展示

---

## Task Dependencies

```
Task 1 (增量索引)    ──→ 独立，可立即开始
Task 2 (SNMP 工具)   ──→ 独立，可与 Task 1 并行
Task 3 (JWT 认证)    ──→ 独立，可与 Task 1/2 并行
Task 4 (WebSocket)   ──→ 独立，可与 Task 1/2/3 并行
```

所有任务相互独立，可并行执行。

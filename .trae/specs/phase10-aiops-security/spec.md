# Phase 10: 智能运维深化 + 安全加固 Spec

## Why
系统核心功能已验证通过（28/28 PASS），Phase 9 会话管理已完成。下一步需要：
1. 知识库增量索引（避免每次全量重建，P0 最高优先）
2. Agent 工具扩展（SNMP 查询，让系统能真正"查询"设备）
3. JWT 用户认证（安全基线，生产部署前提）
4. WebSocket 实时日志流（提升日志分析实时性）

## What Changes

### 10.3 知识库增量索引（P0）
- 维护 `file_hash.json` 记录每个文档的 MD5
- 索引前检查 hash，仅处理变更/新增文件
- 删除文档时同步清理向量（已有逻辑保留）
- 涉及：`backend/python/app/core/rag_engine.py`

### 10.1 SNMP 查询工具（P1）
- 新增 `snmp_query` Agent 工具
- 支持查询：接口状态、CPU/内存使用率、光功率
- 涉及：`backend/python/app/core/tools.py`、`backend/python/requirements.txt`

### 11.1 JWT 用户认证（P1）
- 用户登录获取 JWT Token
- API 请求需携带 Token（中间件验证）
- 前端登录页面 + Token 管理
- 涉及：新建 `backend/python/app/core/auth.py`、`backend/python/app/api/auth.py`、`frontend/src/pages/Login.tsx`

### 10.2 WebSocket 实时日志流（P1）
- 后端 WebSocket 端点推送日志
- 前端 Logs 页面实时更新
- 涉及：新建 `backend/python/app/api/ws_logs.py`、`frontend/src/pages/Logs.tsx`

## Impact
- Affected code:
  - `backend/python/app/core/rag_engine.py` — 增量索引
  - `backend/python/app/core/tools.py` — SNMP 工具
  - `backend/python/app/core/auth.py`（新建）— JWT 认证
  - `backend/python/app/api/auth.py`（新建）— 登录 API
  - `backend/python/app/api/ws_logs.py`（新建）— WebSocket 日志
  - `frontend/src/pages/Login.tsx`（新建）— 登录页面
  - `frontend/src/pages/Logs.tsx` — 实时日志
  - `frontend/src/lib/api.ts` — Token 管理
  - `frontend/src/App.tsx` — 路由守卫
- 新增依赖：`pysnmp-lextudio>=6.0.0`、`python-jose[cryptography]>=3.3.0`、`passlib[bcrypt]>=1.7.4`、`websockets>=12.0`
- 无破坏性变更（向后兼容）

---

## ADDED Requirements

### Requirement: 增量索引
系统 SHALL 维护文档 hash 映射，仅对变更文档重新索引。

#### Scenario: 新增文档
- **WHEN** knowledge_base/ 目录新增文件
- **THEN** 仅索引新增文件，不重建已有向量

#### Scenario: 文档修改
- **WHEN** 已索引文档内容变更（MD5 不同）
- **THEN** 删除旧向量，重新索引该文档

#### Scenario: 文档删除
- **WHEN** 已索引文档被删除
- **THEN** 清理该文档的所有向量块

### Requirement: SNMP 查询工具
系统 SHALL 提供 SNMP 查询 Agent 工具。

#### Scenario: 查询设备接口状态
- **WHEN** Agent 调用 snmp_query(target="192.168.1.1", oid="ifOperStatus")
- **THEN** 返回接口 operational status 列表

#### Scenario: 查询设备 CPU 使用率
- **WHEN** Agent 调用 snmp_query(target="192.168.1.1", oid="cpuUsage")
- **THEN** 返回当前 CPU 使用率百分比

### Requirement: JWT 用户认证
系统 SHALL 提供基于 JWT 的用户认证机制。

#### Scenario: 用户登录
- **WHEN** 用户提交正确的用户名和密码
- **THEN** 返回 JWT Token（有效期 24 小时）

#### Scenario: API 认证
- **WHEN** 请求携带有效 JWT Token
- **THEN** 正常处理请求

#### Scenario: API 未认证
- **WHEN** 请求未携带 Token 或 Token 无效
- **THEN** 返回 401 Unauthorized

### Requirement: WebSocket 实时日志流
系统 SHALL 支持通过 WebSocket 实时推送日志。

#### Scenario: 连接 WebSocket
- **WHEN** 前端连接 ws://localhost:8000/api/v1/logs/stream
- **THEN** 建立 WebSocket 连接，实时接收新日志

#### Scenario: 日志推送
- **WHEN** Go 采集器 flush 新日志到后端
- **THEN** 通过 WebSocket 推送给所有已连接客户端

---

## MODIFIED Requirements

### Requirement: Agent 工具白名单
现有 5 个工具扩展为 6 个，新增 `snmp_query`。

### Requirement: 前端路由
新增 `/login` 路由，未认证用户自动跳转登录页。

---

## REMOVED Requirements
无

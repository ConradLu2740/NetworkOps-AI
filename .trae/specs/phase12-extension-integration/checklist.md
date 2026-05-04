# Checklist

## Task 1: Syslog UDP 接收器

- [x] UDP 1514 端口正确接收 Syslog 消息
- [x] RFC3164 解析正确（优先级/时间戳/主机/标签/内容）
- [x] RFC5424 解析正确（结构化数据）
- [x] WebSocket 实时推送新日志
- [x] GET /syslog/status 返回接收统计
- [x] 单元测试通过（16 cases）

## Task 2: LLDP/CDP 拓扑自动发现

- [x] LLDP TLV 解析正确
- [x] CDP 解析正确
- [x] 拓扑数据正确维护
- [x] Agent 工具 discover_topology 注册成功
- [x] 单元测试通过（13 cases）

## Task 3: ITSM 工单集成

- [x] 工单创建/查询/更新功能正常
- [x] Agent 工具 create_ticket 注册成功
- [x] Agent 工具 query_ticket 注册成功
- [x] 单元测试通过（15 cases）

## Task 4: Ansible 自动化执行

- [x] Playbook 列表查询正常
- [x] 安全约束（白名单/超时/输出截断）生效
- [x] Agent 工具 run_ansible_playbook 注册成功
- [x] 单元测试通过（12 cases）

## 整体验证

- [x] pytest 全部通过（238 passed）
- [x] TypeScript 检查 0 错误
- [x] Vite 构建成功（1.47s）
- [x] 后端启动正常，新 API 端点可访问（13/13 passed）

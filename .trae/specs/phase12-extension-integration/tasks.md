# Tasks

## Task 1: Syslog UDP 接收器（P1）

- [x] 1.1 创建 `app/core/syslog_receiver.py`：UDP DatagramProtocol 解析 RFC3164/RFC5424 Syslog 消息
- [x] 1.2 解析 Syslog 优先级/设施/级别/主机名/标签/内容
- [x] 1.3 集成 `ws_logs.broadcast_log()` 实现 WebSocket 实时推送
- [x] 1.4 修改 `main.py`：启动时开启 Syslog UDP 监听（默认端口 1514，避免需 root 权限）
- [x] 1.5 创建 `app/api/syslog.py`：GET /syslog/status 状态端点、GET /syslog/recent 最近日志
- [x] 1.6 添加单元测试 `tests/test_syslog_receiver.py`

## Task 2: LLDP/CDP 拓扑自动发现（P1）

- [x] 2.1 创建 `app/core/topology_discovery.py`：LLDP TLV 解析器（Chassis ID、Port ID、System Name、Management Address）
- [x] 2.2 实现 CDP 解析（Device ID、Port ID、Platform、Management Address）
- [x] 2.3 维护拓扑数据库（内存字典），支持邻居关系查询
- [x] 2.4 新增 Agent 工具 `discover_topology`：扫描指定设备的 LLDP 邻居
- [x] 2.5 创建 `app/api/topology.py`：GET /topology/discovery 拓扑发现结果
- [x] 2.6 添加单元测试 `tests/test_topology_discovery.py`

## Task 3: ITSM 工单集成（P2）

- [x] 3.1 创建 `app/core/itsm.py`：模拟 ITSM API（创建/查询/更新工单，内存存储）
- [x] 3.2 新增 Agent 工具 `create_ticket`：创建故障工单
- [x] 3.3 新增 Agent 工具 `query_ticket`：查询工单状态
- [x] 3.4 创建 `app/api/itsm.py`：RESTful 工单管理 API
- [x] 3.5 添加单元测试 `tests/test_itsm.py`

## Task 4: Ansible 自动化执行（P2）

- [x] 4.1 创建 `app/core/ansible_runner.py`：封装 ansible-playbook CLI 调用
- [x] 4.2 新增 Agent 工具 `run_ansible_playbook`：执行指定 playbook
- [x] 4.3 安全约束：playbook 白名单目录、超时控制、输出截断
- [x] 4.4 创建 `app/api/ansible.py`：playbook 列表和执行状态查询
- [x] 4.5 添加单元测试 `tests/test_ansible_runner.py`

## Task Dependencies

```
Task 1 (Syslog)     ──→ 独立
Task 2 (LLDP)       ──→ 独立
Task 3 (ITSM)       ──→ 独立
Task 4 (Ansible)    ──→ 独立
```

所有任务相互独立，可并行执行。

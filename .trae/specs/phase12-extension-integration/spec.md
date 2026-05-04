# Phase 12: 扩展与集成

## 目标
实现协议层南向集成（Syslog接收、LLDP拓扑发现）和运维工具集成（ITSM工单、Ansible自动化执行），扩展 Agent 工具链能力。

## 范围
基于项目优先级（P3），本次聚焦 4 个核心任务：

1. **Syslog UDP 接收器** — 接收设备 Syslog 实时日志，通过 WebSocket 推送前端
2. **LLDP/CDP 拓扑自动发现** — 解析 LLDP/CDP 数据，自动构建网络拓扑
3. **ITSM 工单集成** — Agent 可根据故障自动生成工单（含模拟 ITSM 接口）
4. **Ansible 自动化执行** — Agent 工具支持执行 Ansible playbook

## 技术选型
- Syslog: asyncio.DatagramProtocol (UDP 514)
- LLDP: scapy 或手动解析 TLV 结构
- ITSM: FastAPI 模拟 ITSM API + httpx 调用
- Ansible: subprocess 调用 ansible-playbook CLI

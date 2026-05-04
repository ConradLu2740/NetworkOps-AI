# Tasks

## Task 1: 补充 satellite_microwave.txt — ODU/IDU 系统描述

- [x] 1.1 在"四、天线系统"之后插入"五、ODU/IDU 系统"章节
- [x] 1.2 ODU（室外单元）：LNB/功放/上变频器/下变频器功能组成
- [x] 1.3 IDU（室内单元）：Modem/基带处理/用户接口功能组成
- [x] 1.4 ODU/IDU 维护要点与常见故障排查
- [x] 1.5 后续章节编号顺延（原五→六，原六→七）

## Task 2: 补充 communication_protocols.txt — NAT 和 QoS

- [ ] 2.1 在 UDP 之后插入 NAT 知识点（静态NAT/动态NAT/PAT/ALG）
- [ ] 2.2 在 NAT 之后插入 QoS 知识点（DiffServ/DSCP/队列调度/流量整形）
- [ ] 2.3 确保格式风格与现有内容一致

## Task 3: 知识库索引验证（Task 9）

- [x] 3.1 启动后端，确认增量索引自动检测变更文件
- [x] 3.2 CLI `kb stats` 查看文档统计
- [x] 3.3 API 问答测试：5G注册流程、光衰排查、NAT配置
- [x] 3.4 如需则运行 `kb rebuild` 重建索引

## Task Dependencies

```
Task 1 (补卫星) ──→ 独立
Task 2 (补协议) ──→ 独立
Task 3 (验证)   ──→ 依赖 Task 1 + Task 2 完成
```

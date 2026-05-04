# Checklist

## Task 1: satellite_microwave.txt 补全

- [ ] ODU/IDU 章节已插入
- [ ] 内容覆盖 ODU 功能组成（LNB/功放/变频器）
- [ ] 内容覆盖 IDU 功能组成（Modem/基带/接口）
- [ ] 包含维护要点和常见故障
- [ ] 章节编号正确顺延

## Task 2: communication_protocols.txt 补全

- [ ] NAT 知识点已插入（静态/动态/PAT/ALG）
- [ ] QoS 知识点已插入（DiffServ/DSCP/队列调度/流量整形）
- [ ] 格式风格与现有内容一致

## Task 3: 索引验证

- [ ] 后端启动成功，增量索引检测到文件变更
- [ ] CLI kb stats 显示正确的文档数量
- [ ] API 问答返回相关知识库内容
- [ ] 向量数合理增长

## 整体验证

- [ ] pytest 全部通过
- [ ] TypeScript 检查 0 错误
- [ ] Vite 构建成功

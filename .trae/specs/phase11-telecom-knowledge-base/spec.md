# Phase 11: 通信领域知识库补全与索引验证

## 目标
完成通信领域知识库的内容补全，确保所有知识点覆盖完整，并通过索引验证。

## 现状分析
8 个知识库文件已存在，经逐项核查：
- **6 个完全覆盖**（5G核心网、传输网、接入网、光通信、运营商架构、设备维护）
- **2 个需要补充**：
  - `satellite_microwave.txt`：缺少 ODU/IDU 系统描述
  - `communication_protocols.txt`：缺少 NAT 和 QoS 知识点

## Task 1: 补充 satellite_microwave.txt — ODU/IDU 系统
在"四、天线系统"和"五、故障排查"之间插入新章节，描述 ODU（室外单元）和 IDU（室内单元）的功能组成、维护要点。

## Task 2: 补充 communication_protocols.txt — NAT + QoS
在"一、TCP/IP协议栈"的 UDP 之后插入 NAT 和 QoS 独立知识点。

## Task 3: 知识库索引验证
- 启动后端确认增量索引自动处理新/变更文件
- CLI 命令查看文档统计
- API 问答测试验证检索质量

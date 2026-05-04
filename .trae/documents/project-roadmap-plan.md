# Tasks

## P0 — 通信领域核心知识库文档

* [ ] Task 1: 5G 核心网知识库

  * [ ] 1.1 创建 `knowledge_base/5g_core_network.txt`

  * [ ] 1.2 内容覆盖：5G SA/NSA 架构、AMF/SMF/UPF/AUSF/UDM/PCF/NRF 网元功能

  * [ ] 1.3 内容覆盖：N1/N2/N3/N4/N11 接口定义与协议

  * [ ] 1.4 内容覆盖：注册/会话建立/PDU会话管理信令流程

  * [ ] 1.5 内容覆盖：常见故障场景（注册失败、会话建立失败、UPF路径异常）及排查方法

* [ ] Task 2: 传输网知识库

  * [ ] 2.1 创建 `knowledge_base/transport_network.txt`

  * [ ] 2.2 内容覆盖：OTN（光传送网）架构、ODUk/OTUk 帧结构、交叉连接

  * [ ] 2.3 内容覆盖：SDH（同步数字体系）STM-1/4/16/64、MSP 保护、通道开销

  * [ ] 2.4 内容覆盖：DWDM（密集波分复用）原理、EDFA、OADM、ROADM

  * [ ] 2.5 内容覆盖：PTN/IP-RAN 分组传送网、MPLS-TP、PWE3、QoS

  * [ ] 2.6 内容覆盖：传输网常见故障（光路中断、误码、时钟失步）及排查

* [ ] Task 3: 接入网知识库

  * [ ] 3.1 创建 `knowledge_base/access_network.txt`

  * [ ] 3.2 内容覆盖：GPON 架构、OLT/ONU/ONT 功能、GEM Port、T-CONT

  * [ ] 3.3 内容覆盖：XG-PON/XGS-PON 10G PON 技术演进

  * [ ] 3.4 内容覆盖：xDSL（ADSL/VDSL/G.fast）原理、DSLAM、频谱分配

  * [ ] 3.5 内容覆盖：FTTH 组网方案（一级分光/二级分光）、ODN 设计

  * [ ] 3.6 内容覆盖：接入网常见故障（光衰过大、ONU 掉线、速率不达标）及排查

* [ ] Task 4: 光通信与光纤维护知识库

  * [ ] 4.1 创建 `knowledge_base/optical_fiber.txt`

  * [ ] 4.2 内容覆盖：光纤类型（G.652D/G.655/G.657A/G.657B）特性与应用场景

  * [ ] 4.3 内容覆盖：光纤熔接工艺、熔接机操作、熔接损耗标准（<0.05dB）

  * [ ] 4.4 内容覆盖：光纤连接器类型（FC/SC/LC/MPO）、端面清洁、回波损耗

  * [ ] 4.5 内容覆盖：OTDR 测试原理、测试方法、曲线解读、事件点分析

  * [ ] 4.6 内容覆盖：光缆维护（ODF 架管理、光缆标识、抢修流程）

## P1 — 扩展通信领域知识库

* [ ] Task 5: 卫星通信与微波知识库

  * [ ] 5.1 创建 `knowledge_base/satellite_microwave.txt`

  * [ ] 5.2 内容覆盖：卫星通信系统（GEO/LEO/MEO 轨道特点、VSAT、卫星链路预算）

  * [ ] 5.3 内容覆盖：微波通信（频段划分、视距传播、衰落与分集、天线对准）

  * [ ] 5.4 内容覆盖：卫星/微波设备维护（天线系统、ODU/IDU、链路测试）

* [ ] Task 6: 运营商网络架构知识库

  * [ ] 6.1 创建 `knowledge_base/carrier_network_architecture.txt`

  * [ ] 6.2 内容覆盖：运营商网络分层（骨干网/省网/城域网/接入网）

  * [ ] 6.3 内容覆盖：ChinaNet/CN2/CMNET 等运营商骨干网特点

  * [ ] 6.4 内容覆盖：CDN 内容分发网络架构、边缘节点部署

  * [ ] 6.5 内容覆盖：互联互通（网间结算、BGP 互联、IXP）

* [ ] Task 7: 通信协议知识库

  * [ ] 7.1 创建 `knowledge_base/communication_protocols.txt`

  * [ ] 7.2 内容覆盖：TCP/IP 协议栈（IPv4/IPv6、TCP/UDP、NAT、QoS）

  * [ ] 7.3 内容覆盖：路由协议（OSPF/IS-IS/BGP/MPLS）原理与配置要点

  * [ ] 7.4 内容覆盖：移动通信协议（SIP/Diameter/GTP/HTTP2/NAS）信令流程

  * [ ] 7.5 内容覆盖：协议故障排查（抓包分析、信令跟踪、协议一致性检查）

* [ ] Task 8: 通信设备维护规范知识库

  * [ ] 8.1 创建 `knowledge_base/equipment_maintenance.txt`

  * [ ] 8.2 内容覆盖：基站设备维护（BBU/AAU/RRU、天馈系统、电源环境）

  * [ ] 8.3 内容覆盖：传输设备维护（OTN/SDH/PTN 设备巡检、告警处理）

  * [ ] 8.4 内容覆盖：核心网设备维护（NFV 虚拟化、容器化网元、资源监控）

  * [ ] 8.5 内容覆盖：维护规范（巡检清单、备件管理、割接流程、应急预案）

## P2 — 验证与索引

* [ ] Task 9: 知识库索引验证

  * [ ] 9.1 启动后端服务，确认知识库目录监听自动索引新文档

  * [ ] 9.2 运行 CLI `python cli/networkops.py kb stats` 查看文档统计

  * [ ] 9.3 通过 API 测试通信领域问答，验证检索质量

  * [ ] 9.4 如需要，运行 `python cli/networkops.py kb rebuild` 重建索引

# Task Dependencies

```
Task 1 (5G核心网) ──→ 独立
Task 2 (传输网)   ──→ 独立
Task 3 (接入网)   ──→ 独立
Task 4 (光通信)   ──→ 独立
Task 5 (卫星微波) ──→ 独立
Task 6 (运营商架构)──→ 独立
Task 7 (通信协议) ──→ 独立
Task 8 (设备维护) ──→ 独立
Task 9 (验证)     ──→ 依赖 Task 1-8 全部完成
```

可并行执行：

* 组A: Task 1 + Task 2 + Task 3 + Task 4（通信核心技术）

* 组B: Task 5 + Task 6 + Task 7 + Task 8（通信扩展领域）


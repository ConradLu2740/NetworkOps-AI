# 通信专业知识库 Spec

## Why
当前知识库以通用网络运维（Cisco IOS 配置、命令速查、故障 SOP）为主，缺乏通信领域（运营商网络、5G、传输网、接入网、光通信、卫星通信等）的专业知识。用户希望将知识库定位为"通信方面的专业知识"，以支撑通信网络运维场景的智能问答。

## What Changes
- 新增 8 个通信领域知识库文档（.txt 格式，放置于 knowledge_base/）
- 更新现有文档，补充通信专业术语和场景
- 知识库目录监听自动索引新文档（已有功能，无需修改）
- 通过 CLI `kb rebuild` 重建向量索引

## Impact
- Affected code: 无代码改动，仅新增 knowledge_base/*.txt 文档
- Affected specs: RAG 检索质量提升，通信领域问答准确率提高

## ADDED Requirements

### Requirement: 通信专业知识库文档
The system SHALL 提供覆盖通信网络全栈的专业知识文档，供 RAG 引擎索引和检索。

#### Scenario: 5G 核心网故障排查
- **WHEN** 用户询问 5G 核心网 AMF/SMF/UPF 相关问题
- **THEN** RAG 能检索到 5G 核心网架构和故障排查知识

#### Scenario: 传输网 OTN/SDH 问题
- **WHEN** 用户询问传输网相关问题
- **THEN** RAG 能检索到 OTN、SDH、DWDM 等传输技术知识

#### Scenario: 接入网 PON/DSL 问题
- **WHEN** 用户询问接入网相关问题
- **THEN** RAG 能检索到 GPON、XG-PON、xDSL 等接入技术知识

#### Scenario: 光通信与光纤维护
- **WHEN** 用户询问光纤、光缆相关问题
- **THEN** RAG 能检索到光纤类型、熔接、OTDR 测试等知识

#### Scenario: 卫星通信与微波
- **WHEN** 用户询问卫星通信或微波链路问题
- **THEN** RAG 能检索到卫星通信系统、微波链路维护知识

#### Scenario: 运营商网络架构
- **WHEN** 用户询问运营商网络架构相关问题
- **THEN** RAG 能检索到运营商骨干网、城域网、接入网架构知识

#### Scenario: 通信协议与信令
- **WHEN** 用户询问通信协议相关问题
- **THEN** RAG 能检索到 TCP/IP、MPLS、BGP、OSPF、SIP、Diameter 等协议知识

#### Scenario: 通信设备维护规范
- **WHEN** 用户询问通信设备维护相关问题
- **THEN** RAG 能检索到基站、传输设备、核心网设备的维护规范

## Document List

| 文件名 | 内容 | 预估字数 |
|--------|------|---------|
| 5g_core_network.txt | 5G核心网架构（AMF/SMF/UPF/AUSF/UDM/PCF/NRF）、接口（N1/N2/N3/N4/N11）、信令流程、常见故障 | 3000 |
| transport_network.txt | 传输网技术（OTN/SDH/DWDM/PTN/IP-RAN）、设备类型、组网方案、故障排查 | 3000 |
| access_network.txt | 接入网技术（GPON/XG-PON/xDSL/FTTH）、OLT/ONU配置、常见故障 | 2500 |
| optical_fiber.txt | 光纤通信基础、光纤类型（G.652/G.655/G.657）、熔接与连接器、OTDR测试、光缆维护 | 2500 |
| satellite_microwave.txt | 卫星通信系统（GEO/LEO）、微波链路、天线系统、链路预算、维护要点 | 2000 |
| carrier_network_architecture.txt | 运营商网络架构（骨干网/城域网/接入网）、ChinaNet/CN2、CDN、互联互通 | 2500 |
| communication_protocols.txt | 通信协议详解（TCP/IP/MPLS/BGP/OSPF/SIP/Diameter/GTP）、协议栈、信令流程 | 3000 |
| equipment_maintenance.txt | 通信设备维护规范（基站/传输/核心网）、巡检清单、告警处理、备件管理 | 2500 |

# 演示当前功能 Spec

## Why
项目已完成多轮迭代开发（P0-P3 Bug修复、前端优化、RAG三阶段检索、Agent工具层、异步任务队列、通信知识库等），需要通过系统化的功能演示来验证各模块是否正常工作，并为后续迭代提供基线。

## What Changes
- 创建 Python 演示脚本 `demo_features.py`，覆盖所有核心功能模块
- 演示脚本通过 API 调用验证各功能，输出结构化结果
- 覆盖 6 大功能域：健康检查、RAG问答、Agent工具、知识库管理、日志分析、任务队列

## Impact
- Affected code: 新增 `demo_features.py` 演示脚本（演示完成后可删除）
- Affected specs: 无破坏性变更，仅验证现有功能

## ADDED Requirements

### Requirement: 功能演示脚本
系统 SHALL 提供一个自动化演示脚本，覆盖所有核心功能模块，输出可读的演示结果。

#### Scenario: 健康检查与系统状态
- **WHEN** 执行演示脚本
- **THEN** 能获取并展示服务健康状态、组件状态、向量文档数、Embedding模型信息

#### Scenario: RAG 知识库问答
- **WHEN** 提交通信领域专业问题（如"5G核心网AMF的功能是什么"）
- **THEN** 能返回基于知识库的专业回答，并展示引用来源

#### Scenario: Agent 工具调用
- **WHEN** 提交需要工具调用的问题（如"查看网络拓扑"）
- **THEN** 能展示 Agent 调用工具的过程和返回结果

#### Scenario: 知识库管理闭环
- **WHEN** 查询知识库统计信息和语义搜索
- **THEN** 能展示文档数量、向量数量、搜索结果

#### Scenario: 日志智能分析
- **WHEN** 提交样例日志文本进行分析
- **THEN** 能返回异常检测和根因分析结果

#### Scenario: 异步任务队列
- **WHEN** 查询任务列表和任务状态
- **THEN** 能展示任务队列功能正常工作
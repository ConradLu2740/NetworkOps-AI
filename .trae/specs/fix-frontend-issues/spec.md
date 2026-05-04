# 修复前端已知问题 Spec

## Why

前端在开发和测试过程中暴露出多个影响用户体验的问题：SSE 解析器含有调试代码、类型定义不匹配、组件状态显示异常、以及服务启动配置问题。本阶段聚焦**清理生产环境代码**和**修复已知 Bug**。

## What Changes

### 方向 A — 代码清理
- 移除 `sse.ts` 中的 `console.log`/`console.error` 调试日志
- 移除 `Chat.tsx` 中的调试日志
- 恢复 `Chat.tsx` 中误删的 `onToolCall` 回调处理

### 方向 B — Bug 修复
- 修复 `HealthInfo.components` 类型定义与实际 API 返回不匹配
- 修复 `api.ts` 中 `HealthStatus` 类型定义错误
- 确保 `ChatMessage.isLoading` 类型正确定义

### 方向 C — 配置优化
- 确认 Vite `host: '0.0.0.0'` 配置正确，支持 IPv4 访问
- 确保前端 dev server 稳定启动

## Impact

- Affected code:
  - `frontend/src/lib/sse.ts` — 移除调试日志
  - `frontend/src/pages/Chat.tsx` — 移除调试日志，恢复 onToolCall
  - `frontend/src/types/index.ts` — 修复 HealthInfo.components 类型
  - `frontend/src/lib/api.ts` — 修复 HealthStatus 类型
  - `frontend/vite.config.ts` — 确认 host 配置

## ADDED Requirements

### Requirement: 生产环境无调试日志
SSE 连接器和 Chat 组件 SHALL 不包含任何 `console.log`/`console.error` 调试代码。

#### Scenario: 用户正常对话
- **WHEN** 用户发送消息
- **THEN** 浏览器 Console 不应出现 `[SSE]` 或 `[Chat]` 开头的日志

## MODIFIED Requirements

### Requirement: HealthInfo 类型定义
`HealthInfo.components` 从 `Record<string, ComponentStatus>` 改为 `Record<string, string | number | boolean>`，以匹配后端实际返回的扁平键值对格式。

### Requirement: Chat 组件工具调用显示
恢复 `onToolCall` 回调，当 Agent 模式调用工具时，在消息中显示工具调用卡片。

## REMOVED Requirements

无。

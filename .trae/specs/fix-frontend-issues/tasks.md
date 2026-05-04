# Tasks

## P0 — 代码清理

- [x] Task 1: 清理 SSE 调试日志
  - [x] 1.1 移除 `sse.ts` 中所有 `console.log`/`console.error` 调用
  - [x] 1.2 保留错误处理逻辑，仅移除日志输出

- [x] Task 2: 清理 Chat 调试日志
  - [x] 2.1 移除 `Chat.tsx` 中所有 `console.log`/`console.error` 调用
  - [x] 2.2 恢复误删的 `onToolCall` 回调处理

## P1 — 类型修复

- [x] Task 3: 修复 HealthInfo 类型
  - [x] 3.1 修改 `types/index.ts` 中 `HealthInfo.components` 为 `Record<string, string | number | boolean>`
  - [x] 3.2 修改 `lib/api.ts` 中 `HealthStatus` 类型匹配实际返回

- [x] Task 4: 验证类型一致性
  - [x] 4.1 运行 `tsc --noEmit` 确保无类型错误
  - [x] 4.2 检查 Dashboard 和 Monitoring 组件类型使用

## P2 — 验证

- [x] Task 5: 全量测试
  - [x] 5.1 启动前后端服务
  - [x] 5.2 验证前端页面正常加载
  - [x] 5.3 验证智能对话功能正常
  - [x] 5.4 验证浏览器 Console 无调试日志

# Task Dependencies

```
Task 1 (SSE清理) ──→ 独立
Task 2 (Chat清理) ──→ 独立
Task 3 (类型修复) ──→ 独立
Task 4 (类型验证) ──→ 依赖 Task 3
Task 5 (全量测试) ──→ 依赖 Task 1-4
```

可并行执行：
- 组A: Task 1 + Task 2（不同文件的日志清理）
- 组B: Task 3（类型修复）

# Phase 9: 用户体验提升（UX Enhancement）Spec

## Why
系统核心功能已验证通过（28/28 PASS），需要提升日常使用体验，包括会话管理、对话交互优化、前端主题和国际化，让用户更高效地使用系统。

## What Changes
- **会话管理增强**：支持会话重命名、删除、导出为 Markdown，添加常用问题快捷按钮
- **对话体验优化**：Agent 工具调用实时流式展示，引用来源可展开查看原文，回答质量反馈
- **前端主题与国际化**：暗色模式支持，中英文界面切换

## Impact
- Affected code: `frontend/src/pages/Chat.tsx`, `frontend/src/components/layout/Header.tsx`, `frontend/src/hooks/useTheme.ts`, `frontend/src/lib/api.ts`
- New files: `frontend/src/lib/i18n.ts`, `frontend/src/components/chat/QuickActions.tsx`
- No backend changes required (existing API already supports session management)

---

## 架构变更

```
┌─────────────────────────────────────────────────────────┐
│                 Frontend (React/Vite)                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │Session   │  │Chat UX   │  │Theme/i18n│              │
│  │Manager   │  │Enhanced  │  │Switch    │              │
│  └──────────┘  └──────────┘  └──────────┘              │
│                     │                                    │
│              Chat.tsx (主要修改)                          │
└─────────────────────────────────────────────────────────┘
```

## 核心实现细节

### 1. 会话管理增强
- 使用 `localStorage` 存储会话列表（session_id, title, created_at）
- 每个会话支持：重命名、删除、导出为 Markdown
- 快捷按钮组件 `QuickActions` 显示常用问题

### 2. 对话体验优化
- Agent 工具调用过程通过 SSE 实时流式展示（tool_call_start, tool_call_end 事件）
- 引用来源点击展开显示原文上下文
- 回答消息底部添加点赞/点踩按钮，反馈数据记录到 localStorage

### 3. 前端主题与国际化
- Tailwind CSS dark mode：通过 `class` 策略切换
- `useTheme` hook 管理主题状态（light/dark/system）
- `i18n.ts` 轻量国际化方案（JSON翻译文件）

/**
 * 对话历史本地缓存工具
 * 使用 localStorage 持久化对话消息，刷新页面后不丢失
 */

import type { ChatMessage } from "@/types";

const STORAGE_KEY = "networkops_chat_history";
const MAX_SESSIONS = 10;
const MAX_MESSAGES_PER_SESSION = 100;

export interface CachedSession {
  sessionId: string;
  messages: ChatMessage[];
  updatedAt: number;
  title?: string;
}

/**
 * 保存会话消息到 localStorage
 */
export function saveSessionMessages(sessionId: string, messages: ChatMessage[]): void {
  try {
    const sessions = loadAllSessions();
    const existing = sessions.findIndex((s) => s.sessionId === sessionId);

    const trimmed = messages.slice(-MAX_MESSAGES_PER_SESSION);

    if (existing >= 0) {
      sessions[existing].messages = trimmed;
      sessions[existing].updatedAt = Date.now();
    } else {
      sessions.push({ sessionId, messages: trimmed, updatedAt: Date.now() });
    }

    sessions.sort((a, b) => b.updatedAt - a.updatedAt);

    const toSave = sessions.slice(0, MAX_SESSIONS);

    localStorage.setItem(STORAGE_KEY, JSON.stringify(toSave));
  } catch (e) {
    console.warn("保存对话历史失败:", e);
  }
}

/**
 * 加载指定会话的消息
 */
export function loadSessionMessages(sessionId: string): ChatMessage[] {
  try {
    const sessions = loadAllSessions();
    const session = sessions.find((s) => s.sessionId === sessionId);
    return session?.messages || [];
  } catch (e) {
    console.warn("加载对话历史失败:", e);
    return [];
  }
}

/**
 * 加载所有缓存的会话
 */
export function loadAllSessions(): CachedSession[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

/**
 * 删除指定会话的缓存
 */
export function deleteSession(sessionId: string): void {
  try {
    const sessions = loadAllSessions();
    const filtered = sessions.filter((s) => s.sessionId !== sessionId);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(filtered));
  } catch (e) {
    console.warn("删除会话缓存失败:", e);
  }
}

/**
 * 清除所有缓存
 */
export function clearAllSessions(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch (e) {
    console.warn("清除缓存失败:", e);
  }
}

/**
 * 获取最近使用的会话ID
 */
export function getLatestSessionId(): string | null {
  const sessions = loadAllSessions();
  return sessions.length > 0 ? sessions[0].sessionId : null;
}

/**
 * 重命名会话
 * @param sessionId - 会话ID
 * @param newTitle - 新标题
 */
export function renameSession(sessionId: string, newTitle: string): void {
  try {
    const sessions = loadAllSessions();
    const session = sessions.find((s) => s.sessionId === sessionId);
    if (session) {
      session.title = newTitle;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
    }
  } catch (e) {
    console.warn("重命名会话失败:", e);
  }
}

/**
 * 获取会话标题（从第一条用户消息提取）
 * @param messages - 消息列表
 * @returns 会话标题
 */
export function getSessionTitle(messages: ChatMessage[]): string {
  const firstUserMsg = messages.find((m) => m.role === "user");
  if (firstUserMsg?.content) {
    const title = firstUserMsg.content.slice(0, 30);
    return title.length < firstUserMsg.content.length ? title + "..." : title;
  }
  return "新会话";
}

/**
 * NetworkOps AI API 客户端
 * 封装所有与后端 API 的交互
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

const TOKEN_KEY = "networkops_jwt_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function removeToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

interface RequestConfig {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
}

async function request<T>(endpoint: string, config: RequestConfig = {}): Promise<T> {
  const { method = "GET", body, headers = {} } = config;

  const token = getToken();
  const requestHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    ...headers,
  };

  if (token) {
    requestHeaders["Authorization"] = `Bearer ${token}`;
  }

  const apiKey = localStorage.getItem("api_key");
  if (apiKey) {
    requestHeaders["X-API-Key"] = apiKey;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method,
    headers: requestHeaders,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 401) {
    removeToken();
    window.location.href = "/login";
    throw new Error("未认证");
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: "请求失败" }));
    throw new Error(error.message || `HTTP ${response.status}`);
  }

  return response.json();
}

/**
 * 上传文件
 * @param endpoint - API 端点
 * @param formData - FormData 对象
 * @returns 响应数据
 */
async function upload<T>(endpoint: string, formData: FormData): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const apiKey = localStorage.getItem("api_key");
  if (apiKey) {
    headers["X-API-Key"] = apiKey;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (response.status === 401) {
    removeToken();
    window.location.href = "/login";
    throw new Error("未认证");
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: "上传失败" }));
    throw new Error(error.message || `HTTP ${response.status}`);
  }

  return response.json();
}

// ==================== 健康检查 API ====================

export interface HealthStatus {
  status: "healthy" | "degraded" | "unhealthy" | "unknown";
  service: string;
  version: string;
  timestamp: string;
  uptime_seconds: number;
  uptime_human: string;
  components: Record<string, string | number | boolean>;
}

export interface ReadyStatus {
  status: string;
  timestamp: string;
}

export async function getHealth(): Promise<HealthStatus> {
  return request<HealthStatus>("/api/v1/health");
}

export async function getReady(): Promise<ReadyStatus> {
  return request<ReadyStatus>("/api/v1/ready");
}

export async function getMetrics(): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/api/v1/metrics`);
  return response.text();
}

// ==================== 聊天 API ====================

export interface ChatRequest {
  question: string;
  session_id?: string;
  context?: string;
}

export interface ChatResponse {
  answer: string;
  sources: Array<{ content: string; metadata?: Record<string, unknown> }>;
  session_id?: string;
}

export interface ToolCall {
  tool: string;
  arguments: Record<string, unknown>;
  result: unknown;
}

export interface AgentResponse extends ChatResponse {
  tool_calls?: ToolCall[];
}

export async function chat(params: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/api/v1/chat", {
    method: "POST",
    body: params,
  });
}

export async function agentChat(params: ChatRequest & { use_tools?: boolean }): Promise<AgentResponse> {
  return request<AgentResponse>("/api/v1/chat/agent", {
    method: "POST",
    body: params,
  });
}

export async function clearChat(sessionId: string): Promise<{ status: string; message: string }> {
  return request("/api/v1/chat/clear", {
    method: "POST",
    body: { session_id: sessionId },
  });
}

export async function getActiveSessions(): Promise<{ active_sessions: number }> {
  return request("/api/v1/chat/sessions");
}

export async function getChatHistory(sessionId: string): Promise<{
  session_id: string;
  message_count: number;
  messages: Array<{ role: string; content: string; timestamp?: string }>;
  formatted: string;
}> {
  return request(`/api/v1/chat/sessions/${sessionId}/history`);
}

// ==================== 文档 API ====================

export interface DocumentInfo {
  filename: string;
  upload_time: string;
  size: number;
  status: string;
}

export interface DocumentStats {
  upload_files: number;
  upload_total_size_bytes: number;
  vector_documents: number;
  bm25_documents: number;
  embedding_model?: string;
  reranker_type?: string;
}

export interface SearchResult {
  content: string;
  metadata?: Record<string, unknown>;
  score?: number;
}

export async function getDocuments(): Promise<DocumentInfo[]> {
  return request<DocumentInfo[]>("/api/v1/documents");
}

export async function uploadDocument(file: File, description?: string): Promise<{
  status: string;
  message: string;
  document: DocumentInfo;
  chunks_added: number;
}> {
  const formData = new FormData();
  formData.append("file", file);
  if (description) {
    formData.append("description", description);
  }
  return upload("/api/v1/documents/upload", formData);
}

export async function deleteDocument(filename: string): Promise<{
  status: string;
  message: string;
  vectors_deleted: number;
}> {
  return request(`/api/v1/documents/${filename}`, { method: "DELETE" });
}

export async function searchDocuments(query: string, topK: number = 5): Promise<{
  query: string;
  count: number;
  results: SearchResult[];
}> {
  return request(`/api/v1/search?q=${encodeURIComponent(query)}&top_k=${topK}`);
}

export async function getDocumentStats(): Promise<DocumentStats> {
  return request<DocumentStats>("/api/v1/documents/stats");
}

// ==================== 日志 API ====================

export interface LogAnalyzeRequest {
  logs: string;
  analysis_type: "anomaly" | "summary" | "root_cause";
  context?: string;
}

export interface LogAnomaly {
  timestamp?: string;
  severity: string;
  description: string;
  details?: Record<string, unknown>;
}

export interface DrainTemplate {
  template_id: string;
  template: string;
  count?: number;
}

import type { Severity } from "@/types";

export interface TemporalAnomaly {
  timestamp: string;
  z_score: number;
  severity: Severity;
  count: number;
}

export interface LogAnalyzeResponse {
  status: string;
  analysis_type: string;
  result: string;
  anomalies?: LogAnomaly[];
  templates?: DrainTemplate[];
  temporal_anomalies?: TemporalAnomaly[];
  confidence?: number;
}

export interface BatchAnalyzeResponse {
  status: string;
  total_logs: number;
  drain_statistics: Record<string, unknown>;
  templates: DrainTemplate[];
  anomalies: LogAnomaly[];
  anomaly_count: number;
}

export async function analyzeLogs(params: LogAnalyzeRequest): Promise<LogAnalyzeResponse> {
  return request<LogAnalyzeResponse>("/api/v1/logs/analyze", {
    method: "POST",
    body: params,
  });
}

export async function batchAnalyzeLogs(logs: string[]): Promise<BatchAnalyzeResponse> {
  return request<BatchAnalyzeResponse>("/api/v1/logs/batch-analyze", {
    method: "POST",
    body: logs,
  });
}

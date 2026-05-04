/**
 * NetworkOps AI 类型定义
 */

// ==================== 基础类型 ====================

export type Status = "healthy" | "degraded" | "unhealthy" | "unknown";

export interface ApiResponse<T> {
  data?: T;
  error?: {
    code: string;
    message: string;
  };
}

// ==================== 健康检查 ====================

export interface ComponentStatus {
  status: Status;
  message?: string;
}

export interface HealthInfo {
  status: Status;
  service: string;
  version: string;
  timestamp: string;
  uptime_seconds: number;
  uptime_human: string;
  components: Record<string, string | number | boolean>;
}

// ==================== 聊天 ====================

export type MessageRole = "user" | "assistant" | "system" | "tool";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  timestamp: string;
  sources?: SourceDocument[];
  toolCalls?: ToolCallInfo[];
  isLoading?: boolean;
}

export interface SourceDocument {
  content: string;
  metadata?: Record<string, unknown>;
  score?: number;
}

export interface ToolCallInfo {
  tool: string;
  arguments: Record<string, unknown>;
  result: unknown;
}

export interface ChatSession {
  id: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
}

// ==================== 文档 ====================

export interface DocumentItem {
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

// ==================== 日志分析 ====================

export type AnalysisType = "anomaly" | "summary" | "root_cause";

export type Severity = "critical" | "high" | "medium" | "low" | "info";

export interface LogAnomaly {
  timestamp?: string;
  severity: Severity;
  description: string;
  details?: Record<string, unknown>;
}

export interface DrainTemplate {
  template_id: string;
  template: string;
  count?: number;
}

export interface TemporalAnomaly {
  timestamp: string;
  z_score: number;
  severity: Severity;
  count: number;
}

export interface AnalysisResult {
  analysis_type: AnalysisType;
  result: string;
  anomalies?: LogAnomaly[];
  templates?: DrainTemplate[];
  temporal_anomalies?: TemporalAnomaly[];
  confidence?: number;
}

// ==================== 系统监控 ====================

export interface MetricDataPoint {
  timestamp: string;
  value: number;
}

export interface SystemMetrics {
  request_count: MetricDataPoint[];
  request_latency: MetricDataPoint[];
  error_rate: MetricDataPoint[];
}

// ==================== UI 状态 ====================

export type Theme = "light" | "dark" | "system";

export interface AppState {
  theme: Theme;
  sidebarCollapsed: boolean;
  currentSessionId: string | null;
}

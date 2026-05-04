import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  MessageSquare,
  FileText,
  Activity,
  Monitor,
  Clock,
  Database,
  Server,
  Zap,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getHealth, getDocumentStats, getActiveSessions } from "@/lib/api";
import { formatUptime } from "@/lib/utils";
import DashboardSkeleton from "@/components/dashboard/DashboardSkeleton";
import type { HealthInfo, DocumentStats } from "@/types";

export default function Dashboard() {
  const navigate = useNavigate();
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [stats, setStats] = useState<DocumentStats | null>(null);
  const [activeSessions, setActiveSessions] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setError(null);
        const [healthData, statsData, sessionsData] = await Promise.all([
          getHealth(),
          getDocumentStats(),
          getActiveSessions(),
        ]);
        setHealth(healthData);
        setStats(statsData);
        setActiveSessions(sessionsData.active_sessions);
      } catch (err) {
        setError(err instanceof Error ? err.message : "无法连接后端服务");
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return <DashboardSkeleton />;
  }

  if (error && !health) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center space-y-4">
          <Server className="mx-auto h-12 w-12 text-destructive" />
          <p className="text-lg font-medium text-destructive">服务不可用</p>
          <p className="text-sm text-muted-foreground">{error}</p>
          <p className="text-xs text-muted-foreground">请确认后端服务已启动（http://localhost:8000）</p>
        </div>
      </div>
    );
  }

  const statusVariant = {
    healthy: "success",
    degraded: "warning",
    unhealthy: "destructive",
    unknown: "secondary",
  } as const;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">仪表盘</h2>
        <Badge variant={statusVariant[health?.status || "unknown"]}>
          {health?.status === "healthy"
            ? "系统正常"
            : health?.status === "degraded"
            ? "系统降级"
            : health?.status === "unhealthy"
            ? "系统异常"
            : "状态未知"}
        </Badge>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">知识库文档</CardTitle>
            <FileText className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats?.upload_files || 0}</div>
            <p className="text-xs text-muted-foreground">
              {stats?.vector_documents || 0} 个向量文档
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">活跃会话</CardTitle>
            <MessageSquare className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{activeSessions}</div>
            <p className="text-xs text-muted-foreground">当前对话会话数</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">运行时间</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {health?.uptime_human || "未知"}
            </div>
            <p className="text-xs text-muted-foreground">
              {health?.uptime_seconds
                ? formatUptime(health.uptime_seconds)
                : "服务运行时间"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">向量数据库</CardTitle>
            <Database className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {stats?.vector_documents || 0}
            </div>
            <p className="text-xs text-muted-foreground">
              BM25 索引: {stats?.bm25_documents || 0}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-5 w-5" />
              组件状态
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {health?.components &&
                Object.entries(health.components).map(([name, value]) => {
                  let statusLabel: string;
                  let variant: "success" | "warning" | "destructive" | "secondary";

                  if (name === "rag_engine") {
                    statusLabel = value === "initialized" ? "已初始化" : "未初始化";
                    variant = value === "initialized" ? "success" : "destructive";
                  } else if (name === "embedding_model") {
                    statusLabel = value ? String(value).split("/").pop() || "已加载" : "未加载";
                    variant = value ? "success" : "destructive";
                  } else if (name === "vector_documents") {
                    statusLabel = `${value} 个文档`;
                    variant = Number(value) > 0 ? "success" : "warning";
                  } else if (name === "cross_encoder_available") {
                    statusLabel = value ? "可用" : "不可用";
                    variant = value ? "success" : "secondary";
                  } else if (name === "llm_configured") {
                    statusLabel = value ? "已配置" : "未配置";
                    variant = value ? "success" : "destructive";
                  } else {
                    statusLabel = String(value);
                    variant = "secondary";
                  }

                  const displayNames: Record<string, string> = {
                    rag_engine: "RAG 引擎",
                    embedding_model: "Embedding 模型",
                    vector_documents: "向量文档",
                    cross_encoder_available: "Cross-Encoder",
                    llm_configured: "LLM 模型",
                  };

                  return (
                    <div
                      key={name}
                      className="flex items-center justify-between"
                    >
                      <span className="text-sm font-medium">
                        {displayNames[name] || name}
                      </span>
                      <Badge variant={variant}>{statusLabel}</Badge>
                    </div>
                  );
                })}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Zap className="h-5 w-5" />
              快速入口
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3">
              <Button
                variant="outline"
                className="justify-start"
                onClick={() => navigate("/chat")}
              >
                <MessageSquare className="mr-2 h-4 w-4" />
                开始对话
              </Button>
              <Button
                variant="outline"
                className="justify-start"
                onClick={() => navigate("/documents")}
              >
                <FileText className="mr-2 h-4 w-4" />
                上传文档
              </Button>
              <Button
                variant="outline"
                className="justify-start"
                onClick={() => navigate("/logs")}
              >
                <Activity className="mr-2 h-4 w-4" />
                分析日志
              </Button>
              <Button
                variant="outline"
                className="justify-start"
                onClick={() => navigate("/monitoring")}
              >
                <Monitor className="mr-2 h-4 w-4" />
                系统监控
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

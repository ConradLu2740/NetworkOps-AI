import { useState, useEffect } from "react";
import {
  Monitor,
  Server,
  Clock,
  Activity,
  CheckCircle,
  XCircle,
  AlertTriangle,
  RefreshCw,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { ScrollArea } from "@/components/ui/scroll-area";
import { getHealth, getReady, getMetrics } from "@/lib/api";
import type { ReadyStatus } from "@/lib/api";
import { formatUptime } from "@/lib/utils";
import type { HealthInfo } from "@/types";

export default function Monitoring() {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [ready, setReady] = useState<ReadyStatus | null>(null);
  const [metrics, setMetrics] = useState<string>("");
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    try {
      const [healthData, readyData, metricsData] = await Promise.all([
        getHealth(),
        getReady(),
        getMetrics(),
      ]);
      setHealth(healthData);
      setReady(readyData);
      setMetrics(metricsData);
    } catch (error) {
      console.error("获取监控数据失败:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-muted-foreground">加载中...</div>
      </div>
    );
  }

  const statusConfig = {
    healthy: {
      icon: CheckCircle,
      color: "text-green-500",
      bg: "bg-green-500/10",
      label: "正常",
    },
    degraded: {
      icon: AlertTriangle,
      color: "text-yellow-500",
      bg: "bg-yellow-500/10",
      label: "降级",
    },
    unhealthy: {
      icon: XCircle,
      color: "text-red-500",
      bg: "bg-red-500/10",
      label: "异常",
    },
    unknown: {
      icon: AlertTriangle,
      color: "text-gray-500",
      bg: "bg-gray-500/10",
      label: "未知",
    },
  };

  const currentStatus = statusConfig[health?.status || "unknown"];
  const StatusIcon = currentStatus.icon;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">系统监控</h2>
        <Button variant="outline" size="sm" onClick={fetchData}>
          <RefreshCw className="mr-2 h-4 w-4" />
          刷新
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">系统状态</CardTitle>
            <StatusIcon className={`h-4 w-4 ${currentStatus.color}`} />
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${currentStatus.color}`}>
              {currentStatus.label}
            </div>
            <p className="text-xs text-muted-foreground">
              版本: {health?.version || "未知"}
            </p>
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
            <CardTitle className="text-sm font-medium">就绪状态</CardTitle>
            <Server className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <Badge variant={ready?.status === "ready" ? "success" : "destructive"}>
              {ready?.status === "ready" ? "就绪" : "未就绪"}
            </Badge>
            <p className="mt-2 text-xs text-muted-foreground">
              K8s Readiness 探针
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">组件健康</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {health?.components
                ? Object.values(health.components).filter((v) => {
                    if (typeof v === "boolean") return v;
                    if (typeof v === "string") return v === "initialized" || v.includes("/");
                    if (typeof v === "number") return v > 0;
                    return false;
                  }).length
                : 0}
              /{health?.components ? Object.keys(health.components).length : 0}
            </div>
            <p className="text-xs text-muted-foreground">健康组件数</p>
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
            <ScrollArea className="max-h-[400px]">
              <div className="space-y-3">
                {health?.components &&
                  Object.entries(health.components).map(([name, value]) => {
                    let isHealthy: boolean;
                    let statusLabel: string;

                    if (name === "rag_engine") {
                      isHealthy = value === "initialized";
                      statusLabel = isHealthy ? "已初始化" : "未初始化";
                    } else if (name === "embedding_model") {
                      isHealthy = !!value;
                      statusLabel = value ? String(value).split("/").pop() || "已加载" : "未加载";
                    } else if (name === "vector_documents") {
                      isHealthy = Number(value) > 0;
                      statusLabel = `${value} 个文档`;
                    } else if (name === "cross_encoder_available") {
                      isHealthy = !!value;
                      statusLabel = value ? "可用" : "不可用";
                    } else if (name === "llm_configured") {
                      isHealthy = !!value;
                      statusLabel = value ? "已配置" : "未配置";
                    } else {
                      isHealthy = false;
                      statusLabel = String(value);
                    }

                    const displayNames: Record<string, string> = {
                      rag_engine: "RAG 引擎",
                      embedding_model: "Embedding 模型",
                      vector_documents: "向量文档",
                      cross_encoder_available: "Cross-Encoder",
                      llm_configured: "LLM 模型",
                    };

                    const progress = isHealthy ? 100 : 0;

                    return (
                      <div key={name} className="space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-medium">
                            {displayNames[name] || name}
                          </span>
                          <Badge
                            variant={isHealthy ? "success" : "destructive"}
                          >
                            {statusLabel}
                          </Badge>
                        </div>
                        <Progress value={progress} className="h-2" />
                      </div>
                    );
                  })}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Monitor className="h-5 w-5" />
              Prometheus 指标
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ScrollArea className="max-h-[400px]">
              <pre className="whitespace-pre-wrap text-xs font-mono text-muted-foreground">
                {metrics || "暂无指标数据"}
              </pre>
            </ScrollArea>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

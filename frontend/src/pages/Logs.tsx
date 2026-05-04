import { useState, useEffect, useRef } from "react";
import {
  Activity,
  AlertTriangle,
  FileSearch,
  BarChart3,
  Loader2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ScrollArea } from "@/components/ui/scroll-area";
import { analyzeLogs, batchAnalyzeLogs } from "@/lib/api";
import type { LogAnalyzeResponse, BatchAnalyzeResponse, LogAnomaly } from "@/lib/api";
import type { AnalysisType, DrainTemplate, TemporalAnomaly } from "@/types";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";

interface LiveLog {
  timestamp: string;
  level: string;
  message: string;
  source?: string;
}

export default function Logs() {
  const [logs, setLogs] = useState("");
  const [analysisType, setAnalysisType] = useState<AnalysisType>("anomaly");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState<LogAnalyzeResponse | null>(null);
  const [batchResult, setBatchResult] = useState<BatchAnalyzeResponse | null>(null);
  const [activeTab, setActiveTab] = useState("analyze");
  const [liveLogs, setLiveLogs] = useState<LiveLog[]>([]);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/api/v1/logs/stream`;

    const connect = () => {
      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onmessage = (event) => {
          try {
            const log = JSON.parse(event.data);
            if (log.type === "log") {
              setLiveLogs((prev) => [...prev.slice(-99), log]);
            }
          } catch {
            // ignore non-json messages
          }
        };

        ws.onclose = () => {
          setTimeout(connect, 3000);
        };

        ws.onerror = () => {
          ws.close();
        };
      } catch {
        setTimeout(connect, 3000);
      }
    };

    connect();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  const handleAnalyze = async () => {
    if (!logs.trim()) return;
    setIsAnalyzing(true);
    try {
      const response = await analyzeLogs({
        logs: logs.trim(),
        analysis_type: analysisType,
      });
      setResult(response);
    } catch (error) {
      console.error("分析失败:", error);
      alert("分析失败: " + (error as Error).message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleBatchAnalyze = async () => {
    if (!logs.trim()) return;
    setIsAnalyzing(true);
    try {
      const logLines = logs.trim().split("\n").filter(Boolean);
      const response = await batchAnalyzeLogs(logLines);
      setBatchResult(response);
      setActiveTab("batch");
    } catch (error) {
      console.error("批量分析失败:", error);
      alert("批量分析失败: " + (error as Error).message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const getSeverityColor = (severity: string) => {
    switch (severity.toLowerCase()) {
      case "critical":
        return "destructive";
      case "high":
        return "destructive";
      case "medium":
        return "warning";
      case "low":
        return "secondary";
      default:
        return "secondary";
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">日志分析</h2>
        <Badge variant="outline">
          <Activity className="mr-1 h-3 w-3" />
          Drain + LLM
        </Badge>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="h-2 w-2 rounded-full bg-green-500 animate-pulse" />
            <CardTitle className="text-lg">实时日志流</CardTitle>
            <Badge variant="secondary">{liveLogs.length} 条</Badge>
          </div>
        </CardHeader>
        <CardContent>
          <ScrollArea className="h-48">
            {liveLogs.length === 0 ? (
              <p className="text-sm text-muted-foreground">等待日志...</p>
            ) : (
              <div className="space-y-1 font-mono text-xs">
                {liveLogs.map((log, i) => (
                  <div key={i} className="flex gap-2">
                    <span className="text-muted-foreground shrink-0">{log.timestamp}</span>
                    <Badge variant={log.level === "ERROR" ? "destructive" : "secondary"} className="shrink-0">
                      {log.level}
                    </Badge>
                    <span className="truncate">{log.message}</span>
                  </div>
                ))}
              </div>
            )}
          </ScrollArea>
        </CardContent>
      </Card>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList>
          <TabsTrigger value="analyze">智能分析</TabsTrigger>
          <TabsTrigger value="batch">批量分析</TabsTrigger>
          {result && <TabsTrigger value="result">分析结果</TabsTrigger>}
          {batchResult && <TabsTrigger value="batch-result">批量结果</TabsTrigger>}
        </TabsList>

        <TabsContent value="analyze" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileSearch className="h-5 w-5" />
                日志输入
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Textarea
                value={logs}
                onChange={(e) => setLogs(e.target.value)}
                placeholder="粘贴日志内容..."
                className="min-h-[200px] font-mono text-sm"
              />
              <div className="flex items-center gap-4">
                <Select
                  value={analysisType}
                  onValueChange={(v) => setAnalysisType(v as AnalysisType)}
                >
                  <SelectTrigger className="w-[180px]">
                    <SelectValue placeholder="分析类型" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="anomaly">异常检测</SelectItem>
                    <SelectItem value="summary">概要总结</SelectItem>
                    <SelectItem value="root_cause">根因分析</SelectItem>
                  </SelectContent>
                </Select>
                <Button onClick={handleAnalyze} disabled={isAnalyzing || !logs.trim()}>
                  {isAnalyzing ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : (
                    <Activity className="mr-2 h-4 w-4" />
                  )}
                  分析
                </Button>
                <Button
                  variant="outline"
                  onClick={handleBatchAnalyze}
                  disabled={isAnalyzing || !logs.trim()}
                >
                  <BarChart3 className="mr-2 h-4 w-4" />
                  批量分析
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="batch">
          <Card>
            <CardHeader>
              <CardTitle>批量分析模式</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                批量分析将对每行日志进行独立分析，并汇总 Drain 模板挖掘结果。
              </p>
              <Button
                className="mt-4"
                onClick={handleBatchAnalyze}
                disabled={isAnalyzing || !logs.trim()}
              >
                {isAnalyzing ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <BarChart3 className="mr-2 h-4 w-4" />
                )}
                开始批量分析
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        {result && (
          <TabsContent value="result">
            <AnalysisResultView result={result} getSeverityColor={getSeverityColor} />
          </TabsContent>
        )}

        {batchResult && (
          <TabsContent value="batch-result">
            <BatchResultView result={batchResult} getSeverityColor={getSeverityColor} />
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}

function AnalysisResultView({
  result,
  getSeverityColor,
}: {
  result: LogAnalyzeResponse;
  getSeverityColor: (s: string) => string;
}) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>分析结果</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="prose prose-sm max-w-none dark:prose-invert">
            <pre className="whitespace-pre-wrap text-sm">{result.result}</pre>
          </div>
          {result.confidence && (
            <Badge variant="secondary" className="mt-4">
              置信度: {(result.confidence * 100).toFixed(1)}%
            </Badge>
          )}
        </CardContent>
      </Card>

      {result.anomalies && result.anomalies.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5" />
              异常事件 ({result.anomalies.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ScrollArea className="max-h-[300px]">
              <div className="space-y-2">
                {result.anomalies.map((anomaly: LogAnomaly, i: number) => (
                  <div key={i} className="rounded-lg border p-3">
                    <div className="flex items-center justify-between">
                      <Badge variant={getSeverityColor(anomaly.severity) as "default" | "secondary" | "destructive" | "outline" | "success" | "warning"}>
                        {anomaly.severity}
                      </Badge>
                      {anomaly.timestamp && (
                        <span className="text-xs text-muted-foreground">
                          {anomaly.timestamp}
                        </span>
                      )}
                    </div>
                    <p className="mt-2 text-sm">{anomaly.description}</p>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      )}

      {result.templates && result.templates.length > 0 && (
        <DrainTemplatesTable templates={result.templates} />
      )}

      {result.temporal_anomalies && result.temporal_anomalies.length > 0 && (
        <TemporalAnomalyChart data={result.temporal_anomalies} />
      )}
    </div>
  );
}

function BatchResultView({
  result,
  getSeverityColor,
}: {
  result: BatchAnalyzeResponse;
  getSeverityColor: (s: string) => string;
}) {
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">日志总数</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{result.total_logs}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">异常数量</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-destructive">
              {result.anomaly_count}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">模板数量</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{result.templates.length}</div>
          </CardContent>
        </Card>
      </div>

      {result.templates.length > 0 && (
        <DrainTemplatesTable templates={result.templates} />
      )}

      {result.anomalies.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5" />
              异常事件 ({result.anomalies.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ScrollArea className="max-h-[300px]">
              <div className="space-y-2">
                {result.anomalies.map((anomaly: LogAnomaly, i: number) => (
                  <div key={i} className="rounded-lg border p-3">
                    <Badge variant={getSeverityColor(anomaly.severity) as "default" | "secondary" | "destructive" | "outline" | "success" | "warning"}>
                      {anomaly.severity}
                    </Badge>
                    <p className="mt-2 text-sm">{anomaly.description}</p>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function DrainTemplatesTable({ templates }: { templates: DrainTemplate[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileSearch className="h-5 w-5" />
          Drain 模板
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="rounded-md border">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-muted/50">
                <th className="p-2 text-left font-medium">模板 ID</th>
                <th className="p-2 text-left font-medium">模板内容</th>
                <th className="p-2 text-right font-medium">匹配次数</th>
              </tr>
            </thead>
            <tbody>
              {templates.map((template, i) => (
                <tr key={i} className="border-b">
                  <td className="p-2 font-mono text-xs">
                    {template.template_id}
                  </td>
                  <td className="p-2 font-mono text-xs">
                    {template.template}
                  </td>
                  <td className="p-2 text-right">{template.count || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function TemporalAnomalyChart({ data }: { data: TemporalAnomaly[] }) {
  const chartData = data.map((d) => ({
    time: new Date(d.timestamp).toLocaleTimeString("zh-CN"),
    z_score: d.z_score,
    count: d.count,
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5" />
          时序异常检测 (Z-Score)
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="h-[300px]">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="time" />
              <YAxis />
              <Tooltip />
              <ReferenceLine y={3} stroke="red" strokeDasharray="3 3" label="阈值" />
              <Line
                type="monotone"
                dataKey="z_score"
                stroke="hsl(var(--primary))"
                strokeWidth={2}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

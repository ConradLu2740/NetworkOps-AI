import { useState, useRef, useEffect } from "react";
import { Send, Bot, User, Loader2, Wrench, FileText, Trash2, Download, PanelLeftClose, PanelLeft, ThumbsUp, ThumbsDown, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { createSSEConnection } from "@/lib/sse";
import { clearChat, getChatHistory } from "@/lib/api";
import { generateId } from "@/lib/utils";
import {
  saveSessionMessages,
  loadSessionMessages,
  getLatestSessionId,
  deleteSession as deleteCachedSession,
} from "@/lib/chatCache";
import NetworkTopology from "@/components/chat/NetworkTopology";
import { SessionManager } from "@/components/chat/SessionManager";
import { QuickActions } from "@/components/chat/QuickActions";
import type { ChatMessage, SourceDocument, ToolCallInfo } from "@/types";

export default function Chat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isAgentMode, setIsAgentMode] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [showSidebar, setShowSidebar] = useState(true);
  const sessionIdRef = useRef<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const sseRef = useRef<{ abort: () => void } | null>(null);

  useEffect(() => {
    const latestId = getLatestSessionId();
    if (latestId) {
      setSessionId(latestId);
      sessionIdRef.current = latestId;
      const cached = loadSessionMessages(latestId);
      if (cached.length > 0) {
        setMessages(cached);
      }
    }
    return () => {
      sseRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    if (sessionIdRef.current && messages.length > 0) {
      saveSessionMessages(sessionIdRef.current, messages);
    }
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const question = input.trim();

    if (!sessionId) {
      const newId = generateId();
      setSessionId(newId);
      sessionIdRef.current = newId;
    }

    const userMessage: ChatMessage = {
      id: generateId(),
      role: "user",
      content: question,
      timestamp: new Date().toISOString(),
    };

    const assistantId = generateId();

    setMessages((prev) => [
      ...prev,
      userMessage,
      {
        id: assistantId,
        role: "assistant" as const,
        content: "",
        timestamp: new Date().toISOString(),
        sources: [],
        toolCalls: [],
        isLoading: true,
      },
    ]);
    setInput("");
    setIsLoading(true);

    const endpoint = isAgentMode
      ? "/api/v1/chat/agent/stream"
      : "/api/v1/chat/stream";

    sseRef.current = createSSEConnection(
      endpoint,
      {
        question,
        session_id: sessionIdRef.current || undefined,
        use_tools: isAgentMode,
      },
      {
        onToken: (content) => {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId
                ? { ...msg, content: msg.content + content }
                : msg
            )
          );
        },
        onToolCall: (tool, args, result) => {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId
                ? {
                    ...msg,
                    toolCalls: [
                      ...(msg.toolCalls || []),
                      { tool, arguments: args, result },
                    ],
                  }
                : msg
            )
          );
        },
        onSources: (sources) => {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId ? { ...msg, sources } : msg
            )
          );
        },
        onDone: () => {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId
                ? { ...msg, isLoading: false }
                : msg
            )
          );
        },
        onError: (_code, message) => {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId
                ? {
                    ...msg,
                    content: `· ${message}`,
                    isLoading: false,
                  }
                : msg
            )
          );
        },
        onClose: () => {
          setIsLoading(false);
        },
      }
    );
  };

  const handleClear = async () => {
    if (sessionId) {
      try {
        await clearChat(sessionId);
        deleteCachedSession(sessionId);
      } catch (error) {
        console.error("清除会话失败:", error);
      }
    }
    setMessages([]);
    setSessionId(null);
    sessionIdRef.current = null;
  };

  const handleExport = async () => {
    if (!sessionId) return;
    try {
      const history = await getChatHistory(sessionId);
      const blob = new Blob([history.formatted], { type: "text/plain" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `chat-${sessionId}.txt`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error("导出失败:", error);
    }
  };

  const handleSessionSelect = (selectedId: string) => {
    setSessionId(selectedId);
    sessionIdRef.current = selectedId;
    const cached = loadSessionMessages(selectedId);
    setMessages(cached.length > 0 ? cached : []);
  };

  const handleSessionDelete = (deletedId: string) => {
    if (deletedId === sessionId) {
      setSessionId(null);
      sessionIdRef.current = null;
      setMessages([]);
    }
  };

  const handleQuickAction = (question: string) => {
    setInput(question);
  };

  return (
    <div className="flex h-[calc(100vh-8rem)]">
      {showSidebar && (
        <Card className="w-64 shrink-0 mr-4">
          <SessionManager
            currentSessionId={sessionId}
            onSessionSelect={handleSessionSelect}
            onSessionDelete={handleSessionDelete}
          />
        </Card>
      )}

      <div className="flex-1 flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setShowSidebar(!showSidebar)}
            >
              {showSidebar ? (
                <PanelLeftClose className="h-4 w-4" />
              ) : (
                <PanelLeft className="h-4 w-4" />
              )}
            </Button>
            <h2 className="text-2xl font-bold">智能对话</h2>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <Switch
                id="agent-mode"
                checked={isAgentMode}
                onCheckedChange={setIsAgentMode}
              />
              <Label htmlFor="agent-mode">Agent 模式</Label>
            </div>
            <Button variant="outline" size="sm" onClick={handleExport} disabled={!sessionId}>
              <Download className="mr-2 h-4 w-4" />
              导出
            </Button>
            <Button variant="outline" size="sm" onClick={handleClear}>
              <Trash2 className="mr-2 h-4 w-4" />
              清除
            </Button>
          </div>
        </div>

        <Card className="flex-1 flex flex-col">
          <CardContent className="flex-1 overflow-hidden p-0">
            <ScrollArea className="h-full p-4">
              {messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-muted-foreground">
                  <Bot className="mx-auto h-12 w-12 mb-4" />
                  <p className="text-lg font-medium mb-2">开始对话</p>
                  <p className="text-sm mb-6">
                    输入问题，AI 将基于知识库为您提供专业解答
                  </p>
                  <QuickActions onAction={handleQuickAction} />
                </div>
              ) : (
                <div className="space-y-4">
                  {messages.map((message) => (
                    <div
                      key={message.id}
                      className={`flex gap-3 ${
                        message.role === "user" ? "justify-end" : "justify-start"
                      }`}
                    >
                      {message.role === "assistant" && (
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary">
                          <Bot className="h-4 w-4 text-primary-foreground" />
                        </div>
                      )}
                      <div
                        className={`max-w-[70%] space-y-2 ${
                          message.role === "user"
                            ? "bg-primary text-primary-foreground"
                            : "bg-muted"
                        } rounded-lg p-3`}
                      >
                        <p className="whitespace-pre-wrap text-sm">
                          {message.content || (message.isLoading ? "" : "")}
                        </p>
                        {message.isLoading && !message.content && (
                          <div className="flex items-center gap-1">
                            <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground/40 [animation-delay:0ms]" />
                            <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground/40 [animation-delay:150ms]" />
                            <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground/40 [animation-delay:300ms]" />
                          </div>
                        )}
                        {message.toolCalls && message.toolCalls.length > 0 && (
                          <div className="space-y-2">
                            {message.toolCalls.map((tc, i) => (
                              <ToolCallCard key={i} toolCall={tc} />
                            ))}
                          </div>
                        )}
                        {message.sources && message.sources.length > 0 && (
                          <div className="space-y-1">
                            <Separator />
                            <p className="text-xs font-medium text-muted-foreground">
                              来源引用:
                            </p>
                            {message.sources.map((source, i) => (
                              <SourceCard key={i} source={source} index={i} />
                            ))}
                          </div>
                        )}
                        {!message.isLoading && message.role === "assistant" && (
                          <FeedbackButtons messageId={message.id} />
                        )}
                      </div>
                      {message.role === "user" && (
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-secondary">
                          <User className="h-4 w-4 text-secondary-foreground" />
                        </div>
                      )}
                    </div>
                  ))}
                  <div ref={messagesEndRef} />
                </div>
              )}
            </ScrollArea>
          </CardContent>
        </Card>

        <form onSubmit={handleSubmit} className="mt-4 flex gap-2">
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="输入问题..."
            disabled={isLoading}
            className="flex-1"
          />
          <Button type="submit" disabled={isLoading || !input.trim()}>
            {isLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
          </Button>
        </form>
      </div>
    </div>
  );
}

function ToolCallCard({ toolCall }: { toolCall: ToolCallInfo }) {
  const resultObj = toolCall.result && typeof toolCall.result === "object" ? toolCall.result as Record<string, unknown> : null;
  const graphData = resultObj?.graph as { nodes: { id: string; name: string; type: "router" | "switch" | "server" | "firewall" | "unknown"; ip?: string }[]; links: { source: string; target: string; label?: string }[] } | undefined;
  const hasGraph = graphData && graphData.nodes && graphData.nodes.length > 0;

  return (
    <Card className="bg-background/50">
      <CardHeader className="p-2">
        <CardTitle className="flex items-center gap-2 text-xs">
          <Wrench className="h-3 w-3" />
          {toolCall.tool}
        </CardTitle>
      </CardHeader>
      <CardContent className="p-2 pt-0 space-y-2">
        {hasGraph ? (
          <NetworkTopology data={graphData} height={300} />
        ) : null}
        <details className={hasGraph ? "" : ""}>
          <summary className="cursor-pointer text-xs text-muted-foreground">
            {hasGraph ? "查看原始数据" : "展开详情"}
          </summary>
          <pre className="text-xs overflow-auto mt-1 max-h-40">
            {typeof toolCall.result === "string"
              ? toolCall.result
              : JSON.stringify(toolCall.result, null, 2)}
          </pre>
        </details>
      </CardContent>
    </Card>
  );
}

function SourceCard({ source, index }: { source: SourceDocument; index: number }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      className="rounded bg-background/50 p-2 cursor-pointer hover:bg-background/70 transition-colors"
      onClick={() => setExpanded(!expanded)}
    >
      <div className="flex items-center gap-1 text-xs">
        <FileText className="h-3 w-3" />
        <span className="font-medium">来源 {index + 1}</span>
        {source.score && (
          <Badge variant="secondary" className="ml-auto text-xs">
            {(source.score * 100).toFixed(1)}%
          </Badge>
        )}
      </div>
      <p className={`mt-1 text-xs text-muted-foreground ${expanded ? "" : "line-clamp-2"}`}>
        {source.content}
      </p>
      {source.metadata?.source != null && (
        <p className="mt-1 text-xs text-muted-foreground/70">
          文件: {String(source.metadata.source)}
        </p>
      )}
    </div>
  );
}

function FeedbackButtons({ messageId }: { messageId: string }) {
  const [feedback, setFeedback] = useState<"up" | "down" | null>(null);

  const handleFeedback = (type: "up" | "down") => {
    setFeedback(type);
    const feedbacks = JSON.parse(localStorage.getItem("chat_feedbacks") || "{}");
    feedbacks[messageId] = { type, timestamp: Date.now() };
    localStorage.setItem("chat_feedbacks", JSON.stringify(feedbacks));
  };

  return (
    <div className="flex items-center gap-1 mt-2">
      {feedback === null ? (
        <>
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={(e) => {
              e.stopPropagation();
              handleFeedback("up");
            }}
          >
            <ThumbsUp className="h-3 w-3" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={(e) => {
              e.stopPropagation();
              handleFeedback("down");
            }}
          >
            <ThumbsDown className="h-3 w-3" />
          </Button>
        </>
      ) : (
        <div className="flex items-center gap-1 text-xs text-muted-foreground">
          <Check className="h-3 w-3" />
          <span>感谢反馈</span>
        </div>
      )}
    </div>
  );
}

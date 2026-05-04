/**
 * SSE (Server-Sent Events) 工具函数
 * 用于处理流式响应
 */

export interface SSEEvent {
  event: string;
  data: string;
}

export interface SSECallbacks {
  onToken?: (content: string) => void;
  onToolCall?: (tool: string, args: Record<string, unknown>, result: unknown) => void;
  onSources?: (sources: Array<{ content: string; metadata?: Record<string, unknown> }>) => void;
  onDone?: () => void;
  onError?: (code: string, message: string) => void;
  onMessage?: (event: SSEEvent) => void;
  onClose?: () => void;
}

/**
 * 创建 SSE 连接
 * @param endpoint - API 端点
 * @param body - 请求体
 * @param callbacks - 事件回调
 * @returns 控制器对象，包含 abort 方法
 */
export function createSSEConnection(
  endpoint: string,
  body: Record<string, unknown>,
  callbacks: SSECallbacks
): { abort: () => void } {
  const controller = new AbortController();
  let doneFired = false;

  const fireDone = () => {
    if (doneFired) return;
    doneFired = true;
    callbacks.onDone?.();
  };

  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";
  const apiKey = localStorage.getItem("api_key");

  fetch(`${API_BASE_URL}${endpoint}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(apiKey ? { "X-API-Key": apiKey } : {}),
    },
    body: JSON.stringify(body),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const error = await response.json().catch(() => ({ message: "请求失败" }));
        callbacks.onError?.("E001", error.message || `HTTP ${response.status}`);
        return;
      }

      const reader = response.body?.getReader();
      if (!reader) {
        callbacks.onError?.("E001", "无法读取响应流");
        return;
      }
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });

        // 解析 buffer 中所有完整的事件
        const events = parseSSEEvents(buffer);
        buffer = events.remaining;

        for (const ev of events.list) {
          if (ev.event === "done") {
            fireDone();
          } else {
            handleEvent(ev.event, ev.data, callbacks);
          }
        }
      }

      // 处理剩余数据
      const events = parseSSEEvents(buffer);
      for (const ev of events.list) {
        if (ev.event === "done") {
          fireDone();
        } else {
          handleEvent(ev.event, ev.data, callbacks);
        }
      }

      fireDone();
    })
    .catch((err) => {
      if (err.name !== "AbortError") {
        callbacks.onError?.("E001", err.message || "连接失败");
      }
    })
    .finally(() => {
      callbacks.onClose?.();
    });

  return { abort: () => controller.abort() };
}

/**
 * 解析 SSE 文本，提取所有完整事件
 * 返回已解析的事件列表和未完成的剩余文本
 */
function parseSSEEvents(text: string): { list: SSEEvent[]; remaining: string } {
  const events: SSEEvent[] = [];
  // 统一换行符为 \n
  const normalized = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  // SSE 事件以 \n\n 分隔
  const parts = normalized.split("\n\n");
  // 最后一部分可能不完整，保留到 buffer
  const remaining = parts.pop() || "";

  for (const block of parts) {
    const trimmed = block.trim();
    if (!trimmed) continue;

    let eventName = "";
    let eventData = "";

    for (const line of trimmed.split("\n")) {
      const trimmedLine = line.trim();
      if (trimmedLine.startsWith("event:")) {
        eventName = trimmedLine.slice(6).trim();
      } else if (trimmedLine.startsWith("data:")) {
        eventData = trimmedLine.slice(5).trim();
      }
    }

    if (eventName) {
      events.push({ event: eventName, data: eventData });
    }
  }

  return { list: events, remaining };
}

/**
 * 处理 SSE 事件
 * @param event - 事件类型
 * @param data - 事件数据
 * @param callbacks - 回调函数
 */
function handleEvent(event: string, data: string, callbacks: SSECallbacks): void {
  callbacks.onMessage?.({ event, data });

  if (!data) return;

  try {
    const parsed = JSON.parse(data);

    switch (event) {
      case "token":
        callbacks.onToken?.(parsed.content || "");
        break;

      case "tool_call":
        callbacks.onToolCall?.(parsed.tool, parsed.arguments, parsed.result);
        break;

      case "sources":
        callbacks.onSources?.(parsed.sources || []);
        break;

      case "error":
        callbacks.onError?.(parsed.code || "E001", parsed.message || "未知错误");
        break;
    }
  } catch {
    if (event === "token") {
      callbacks.onToken?.(data);
    }
  }
}

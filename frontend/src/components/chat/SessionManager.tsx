import { useState } from "react";
import { MessageSquare, Pencil, Trash2, Check, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  loadAllSessions,
  deleteSession,
  renameSession,
  getSessionTitle,
  loadSessionMessages,
} from "@/lib/chatCache";
import type { CachedSession } from "@/lib/chatCache";

interface SessionManagerProps {
  currentSessionId: string | null;
  onSessionSelect: (sessionId: string) => void;
  onSessionDelete: (sessionId: string) => void;
}

/**
 * 会话管理器组件
 * 显示历史会话列表，支持重命名和删除操作
 */
export function SessionManager({
  currentSessionId,
  onSessionSelect,
  onSessionDelete,
}: SessionManagerProps) {
  const [sessions, setSessions] = useState<CachedSession[]>(() => loadAllSessions());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");

  const refreshSessions = () => {
    const loaded = loadAllSessions();
    setSessions(loaded);
  };

  const handleRename = (sessionId: string) => {
    if (editTitle.trim()) {
      renameSession(sessionId, editTitle.trim());
      setEditingId(null);
      refreshSessions();
    }
  };

  const handleDelete = (sessionId: string) => {
    deleteSession(sessionId);
    onSessionDelete(sessionId);
    refreshSessions();
  };

  const startEdit = (session: CachedSession) => {
    const messages = loadSessionMessages(session.sessionId);
    const title = getSessionTitle(messages);
    setEditTitle(title);
    setEditingId(session.sessionId);
  };

  return (
    <div className="flex flex-col h-full">
      <div className="p-3 border-b">
        <h3 className="text-sm font-semibold">会话历史</h3>
      </div>
      <ScrollArea className="flex-1">
        <div className="p-2 space-y-1">
          {sessions.length === 0 ? (
            <p className="text-xs text-muted-foreground text-center py-4">
              暂无会话记录
            </p>
          ) : (
            sessions.map((session) => {
              const messages = loadSessionMessages(session.sessionId);
              const title = getSessionTitle(messages);
              const isActive = session.sessionId === currentSessionId;

              return (
                <div
                  key={session.sessionId}
                  className={`group flex items-center gap-2 rounded-md px-2 py-1.5 cursor-pointer hover:bg-accent ${
                    isActive ? "bg-accent" : ""
                  }`}
                  onClick={() => onSessionSelect(session.sessionId)}
                >
                  <MessageSquare className="h-4 w-4 shrink-0 text-muted-foreground" />
                  <div className="flex-1 min-w-0">
                    {editingId === session.sessionId ? (
                      <div className="flex items-center gap-1">
                        <Input
                          value={editTitle}
                          onChange={(e) => setEditTitle(e.target.value)}
                          className="h-6 text-xs"
                          onClick={(e) => e.stopPropagation()}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") handleRename(session.sessionId);
                            if (e.key === "Escape") setEditingId(null);
                          }}
                          autoFocus
                        />
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-6 w-6"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleRename(session.sessionId);
                          }}
                        >
                          <Check className="h-3 w-3" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-6 w-6"
                          onClick={(e) => {
                            e.stopPropagation();
                            setEditingId(null);
                          }}
                        >
                          <X className="h-3 w-3" />
                        </Button>
                      </div>
                    ) : (
                      <p className="text-xs truncate">{title}</p>
                    )}
                  </div>
                  {editingId !== session.sessionId && (
                    <div className="hidden group-hover:flex items-center gap-0.5">
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-6 w-6"
                        onClick={(e) => {
                          e.stopPropagation();
                          startEdit(session);
                        }}
                      >
                        <Pencil className="h-3 w-3" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-6 w-6 text-destructive"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDelete(session.sessionId);
                        }}
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </ScrollArea>
    </div>
  );
}

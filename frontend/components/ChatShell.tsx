"use client";

import { useCallback, useEffect, useState } from "react";

import ChatPanel from "@/components/ChatPanel";
import UploadSidebar from "@/components/UploadSidebar";
import { useTheme } from "@/hooks/useTheme";
import {
  getConversations,
  getConversation,
  deleteConversation,
  type Conversation,
} from "@/lib/api";
import type { ChatMessage } from "@/hooks/useChat";

export default function ChatShell() {
  const [sessionId, setSessionId] = useState<string>("");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [initialMessages, setInitialMessages] = useState<ChatMessage[]>([]);
  const [showUpload, setShowUpload] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { theme, toggle: toggleTheme } = useTheme();

  const isDark = theme === "dark";

  const refreshConversations = useCallback(async () => {
    try {
      const convs = await getConversations();
      setConversations(convs);
    } catch {}
  }, []);

  const startNewChat = () => {
    setInitialMessages([]);
    setSessionId(crypto.randomUUID());
    refreshConversations();
  };

  const loadConversation = async (sid: string) => {
    try {
      const detail = await getConversation(sid);
      const msgs: ChatMessage[] = detail.messages.map((m) => ({
        role: m.role as "user" | "assistant",
        content: m.content,
      }));
      setInitialMessages(msgs);
      setSessionId(sid);
      setSidebarOpen(false);
    } catch {}
  };

  const removeConversation = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await deleteConversation(sid);
    if (sid === sessionId) {
      startNewChat();
    }
    refreshConversations();
  };

  useEffect(() => {
    setSessionId(crypto.randomUUID());
    refreshConversations();
  }, []);

  useEffect(() => {
    const interval = setInterval(refreshConversations, 5000);
    return () => clearInterval(interval);
  }, [refreshConversations]);

  return (
    <div className="h-full bg-[var(--bg-primary)]">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div className="fixed inset-0 bg-black/50 z-40 md:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      <div className="h-full mx-auto grid grid-cols-1 md:grid-cols-[272px_1fr]">

        {/* ═══════ Sidebar ═══════ */}
        <aside className={`${sidebarOpen ? "translate-x-0" : "-translate-x-full"} md:translate-x-0 fixed md:relative z-50 w-[272px] h-full transition-transform duration-300 ease-out flex flex-col bg-[var(--bg-secondary)] border-r border-[var(--border)]`}>

          {/* Logo area */}
          <div className="px-4 pt-5 pb-3">
            <div className="flex items-center gap-3 mb-5">
              <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-violet-500 via-purple-500 to-fuchsia-500 flex items-center justify-center glow-pulse shadow-lg shadow-violet-500/20">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="11" width="18" height="10" rx="2" />
                  <circle cx="9" cy="16" r="1" fill="white" />
                  <circle cx="15" cy="16" r="1" fill="white" />
                  <path d="M8 11V7a4 4 0 0 1 8 0v4" />
                  <line x1="12" y1="2" x2="12" y2="3" />
                  <line x1="17" y1="4" x2="18" y2="3" />
                  <line x1="7" y1="4" x2="6" y2="3" />
                </svg>
              </div>
              <div>
                <div className="text-[16px] font-extrabold gradient-text tracking-tight">NOX BOT</div>
                <div className="text-[10px] text-[var(--text-muted)] mt-0.5">Tu asistente personal</div>
              </div>
            </div>

            {/* New chat button */}
            <button
              onClick={startNewChat}
              className="w-full flex items-center gap-2.5 rounded-xl px-4 py-3 text-[13px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] bg-[var(--surface)] hover:bg-[var(--surface-hover)] border border-[var(--border)] hover:border-[var(--border-hover)] transition-all duration-200 group"
            >
              <div className="w-7 h-7 rounded-lg bg-violet-500/10 flex items-center justify-center group-hover:bg-violet-500/20 transition-colors">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className="text-violet-400">
                  <line x1="12" y1="5" x2="12" y2="19" />
                  <line x1="5" y1="12" x2="19" y2="12" />
                </svg>
              </div>
              Nueva conversaci&oacute;n
            </button>
          </div>

          {/* Conversation list */}
          <div className="flex-1 overflow-auto px-3 pb-3">
            {conversations.length > 0 && (
              <div className="mb-3">
                <div className="px-2 py-2 text-[10px] font-semibold text-[var(--text-muted)] uppercase tracking-[0.12em]">
                  Historial
                </div>
                <div className="space-y-0.5">
                  {conversations.map((conv) => (
                    <button
                      key={conv.session_id}
                      onClick={() => loadConversation(conv.session_id)}
                      className={`w-full group flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-left transition-all duration-150 ${
                        conv.session_id === sessionId
                          ? "bg-violet-500/10 text-[var(--text-primary)] border border-violet-500/15"
                          : "text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--text-primary)] border border-transparent"
                      }`}
                    >
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="flex-shrink-0 opacity-40">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                      </svg>
                      <span className="text-[12px] truncate flex-1">{conv.title}</span>
                      <span
                        onClick={(e) => removeConversation(conv.session_id, e)}
                        className="opacity-0 group-hover:opacity-100 flex items-center justify-center w-6 h-6 rounded-lg hover:bg-red-500/10 text-[var(--text-muted)] hover:text-red-400 transition-all flex-shrink-0"
                      >
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M3 6h18" />
                          <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
                          <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                        </svg>
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Upload section */}
            <div>
              <button
                onClick={() => setShowUpload(!showUpload)}
                className="flex items-center gap-2 px-2 py-2 w-full group"
              >
                <div className="text-[10px] font-semibold text-[var(--text-muted)] uppercase tracking-[0.12em]">Documentos</div>
                <svg
                  width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
                  strokeLinecap="round" strokeLinejoin="round"
                  className={`text-[var(--text-muted)] ml-auto transition-transform duration-200 ${showUpload ? "rotate-180" : ""}`}
                >
                  <polyline points="6 9 12 15 18 9" />
                </svg>
              </button>
              <div className={`overflow-hidden transition-all duration-300 ${showUpload ? "max-h-96 opacity-100" : "max-h-0 opacity-0"}`}>
                <div className="pt-1 px-1">
                  <UploadSidebar />
                </div>
              </div>
            </div>
          </div>

          {/* Footer */}
          <div className="px-4 py-3 border-t border-[var(--border)]">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                <span className="text-[10px] text-[var(--text-muted)]">Online &middot; GPT-4o</span>
              </div>
              <button
                onClick={toggleTheme}
                className="w-8 h-8 rounded-lg flex items-center justify-center text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-all duration-200"
                title={isDark ? "Modo claro" : "Modo oscuro"}
              >
                {isDark ? (
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="5" />
                    <line x1="12" y1="1" x2="12" y2="3" />
                    <line x1="12" y1="21" x2="12" y2="23" />
                    <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
                    <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
                    <line x1="1" y1="12" x2="3" y2="12" />
                    <line x1="21" y1="12" x2="23" y2="12" />
                    <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
                    <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
                  </svg>
                ) : (
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                  </svg>
                )}
              </button>
            </div>
          </div>
        </aside>

        {/* ═══════ Chat area ═══════ */}
        <section className="flex flex-col bg-[var(--bg-primary)]">
          {/* Mobile header */}
          <div className="flex md:hidden items-center gap-3 px-4 py-3 border-b border-[var(--border)] bg-[var(--bg-secondary)]">
            <button
              onClick={() => setSidebarOpen(true)}
              className="w-9 h-9 rounded-xl flex items-center justify-center text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-all"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-purple-500 flex items-center justify-center">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="11" width="18" height="10" rx="2" />
                  <circle cx="9" cy="16" r="1" fill="white" />
                  <circle cx="15" cy="16" r="1" fill="white" />
                  <path d="M8 11V7a4 4 0 0 1 8 0v4" />
                </svg>
              </div>
              <span className="text-[14px] font-bold gradient-text">NOX BOT</span>
            </div>
          </div>

          {sessionId ? (
            <ChatPanel
              key={sessionId}
              sessionId={sessionId}
              initialMessages={initialMessages}
            />
          ) : null}
        </section>
      </div>
    </div>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import "highlight.js/styles/github-dark.css";

import { useChat } from "@/hooks/useChat";
import { useVoice } from "@/hooks/useVoice";
import { cx } from "@/lib/cx";

import type { ChatMessage } from "@/hooks/useChat";

const suggestions = [
  { icon: "M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2M9 5a2 2 0 0 0 2 2h2a2 2 0 0 0 2-2M9 5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2", text: "Resume mi documento", emoji: "📄" },
  { icon: "M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z", text: "Busca en internet", emoji: "🌐" },
  { icon: "M8.228 9c.549-1.165 2.03-2 3.772-2 2.21 0 4 1.343 4 3 0 1.4-1.278 2.575-3.006 2.907-.542.104-.994.54-.994 1.093m0 3h.01", text: "Hazme una pregunta", emoji: "💬" },
  { icon: "M12 8v4l3 3m6-3a9 9 0 1 1-18 0 9 9 0 0 1 18 0z", text: "¿Qué hora es?", emoji: "🕐" },
];

/* Robot avatar for the bot */
function BotAvatar({ size = 32 }: { size?: number }) {
  return (
    <div
      className="rounded-xl bg-gradient-to-br from-violet-500 via-purple-500 to-fuchsia-500 flex items-center justify-center flex-shrink-0 shadow-md shadow-violet-500/20"
      style={{ width: size, height: size }}
    >
      <svg width={size * 0.5} height={size * 0.5} viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <rect x="3" y="11" width="18" height="10" rx="2" />
        <circle cx="9" cy="16" r="1" fill="white" />
        <circle cx="15" cy="16" r="1" fill="white" />
        <path d="M8 11V7a4 4 0 0 1 8 0v4" />
      </svg>
    </div>
  );
}

export default function ChatPanel({
  sessionId,
  initialMessages
}: {
  sessionId: string;
  initialMessages?: ChatMessage[];
}) {
  const { messages, send, isLoading, error, toolStatus } = useChat({ sessionId, initialMessages });
  const voice = useVoice();
  const [input, setInput] = useState<string>("");
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [playingIdx, setPlayingIdx] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  const copyToClipboard = async (text: string, idx: number) => {
    await navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    inputRef.current?.focus();
  }, [sessionId]);

  // Auto-resize textarea
  useEffect(() => {
    if (inputRef.current) {
      inputRef.current.style.height = "auto";
      inputRef.current.style.height = Math.min(inputRef.current.scrollHeight, 120) + "px";
    }
  }, [input]);

  const isEmpty = messages.length === 0 && !isLoading;

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const msg = input.trim();
    if (!msg || isLoading) return;
    setInput("");
    await send(msg);
  };

  const handleMicClick = async () => {
    if (voice.isRecording) {
      try {
        const text = await voice.stopRecording();
        if (text.trim()) {
          setInput(text);
          inputRef.current?.focus();
        }
      } catch {}
    } else {
      await voice.startRecording();
    }
  };

  const handlePlayMessage = async (text: string, idx: number) => {
    if (voice.isSpeaking && playingIdx === idx) {
      voice.stopSpeaking();
      setPlayingIdx(null);
    } else {
      setPlayingIdx(idx);
      await voice.speak(text);
      setPlayingIdx(null);
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* Messages */}
      <div className="flex-1 overflow-auto">
        {isEmpty ? (
          <div className="h-full flex flex-col items-center justify-center px-6 animate-fade-in">
            {/* Hero */}
            <div className="relative mb-6">
              <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-violet-500 via-purple-500 to-fuchsia-500 flex items-center justify-center glow-pulse shadow-2xl shadow-violet-500/25">
                <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="11" width="18" height="10" rx="2" />
                  <circle cx="9" cy="16" r="1.2" fill="white" />
                  <circle cx="15" cy="16" r="1.2" fill="white" />
                  <path d="M8 11V7a4 4 0 0 1 8 0v4" />
                  <line x1="12" y1="2" x2="12" y2="3" />
                  <line x1="17" y1="4" x2="18" y2="3" />
                  <line x1="7" y1="4" x2="6" y2="3" />
                </svg>
              </div>
              <div className="absolute -bottom-1.5 -right-1.5 w-6 h-6 rounded-full bg-emerald-400 border-4 border-[var(--bg-primary)] flex items-center justify-center">
                <div className="w-2 h-2 rounded-full bg-white" />
              </div>
            </div>

            <h1 className="text-3xl font-extrabold gradient-text mb-2 tracking-tight">NOX BOT</h1>
            <p className="text-[14px] text-[var(--text-muted)] text-center max-w-md leading-relaxed mb-8">
              ¡Hola! Soy tu asistente personal. Puedo buscar en tus documentos,
              en internet, recordar cosas sobre ti y mucho m&aacute;s.
            </p>

            {/* Suggestion chips */}
            <div className="grid grid-cols-2 gap-2.5 max-w-md w-full">
              {suggestions.map((s, i) => (
                <button
                  key={i}
                  onClick={() => { setInput(s.text); inputRef.current?.focus(); }}
                  className="flex items-center gap-3 rounded-2xl px-4 py-3.5 text-[13px] text-[var(--text-secondary)] hover:text-[var(--text-primary)] bg-[var(--surface)] hover:bg-[var(--surface-hover)] border border-[var(--border)] hover:border-[var(--border-hover)] transition-all duration-200 group text-left"
                >
                  <span className="text-lg">{s.emoji}</span>
                  <span className="leading-tight">{s.text}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 space-y-5">
            {messages.map((m, idx) => {
              const isStreamingEmpty = isLoading && idx === messages.length - 1 && m.role === "assistant" && !m.content;
              if (isStreamingEmpty) return null;
              const isLastStreaming = isLoading && idx === messages.length - 1 && m.role === "assistant";
              return (
              <div
                key={idx}
                className={cx(
                  "animate-slide-up",
                  m.role === "user" ? "flex justify-end" : "flex justify-start gap-3"
                )}
              >
                {m.role === "assistant" && (
                  <div className="mt-0.5">
                    <BotAvatar />
                  </div>
                )}

                <div
                  className={cx(
                    "max-w-[80%] text-[13.5px] leading-[1.75]",
                    m.role === "user"
                      ? "bg-gradient-to-br from-violet-500/20 to-purple-500/10 text-[var(--text-primary)] px-4 py-3 rounded-2xl rounded-br-md border border-violet-500/15 whitespace-pre-wrap"
                      : "text-[var(--text-primary)] pt-0.5 prose prose-sm max-w-none dark:prose-invert prose-headings:text-[var(--text-primary)] prose-p:text-[var(--text-primary)] prose-li:text-[var(--text-primary)] prose-strong:text-[var(--text-primary)]"
                  )}
                >
                  {m.role === "assistant" ? (
                    <div className={isLastStreaming ? "typing-cursor" : ""}>
                      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>
                        {m.content}
                      </ReactMarkdown>
                    </div>
                  ) : (
                    m.content
                  )}

                  {m.role === "assistant" && !isLastStreaming && (
                    <div className="mt-2 flex items-center gap-1 not-prose">
                      <button
                        onClick={() => copyToClipboard(m.content, idx)}
                        className={cx(
                          "flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] transition-all duration-200",
                          copiedIdx === idx
                            ? "text-emerald-500 bg-emerald-500/10"
                            : "text-[var(--text-muted)] hover:text-[var(--text-secondary)] hover:bg-[var(--surface-hover)]"
                        )}
                      >
                        {copiedIdx === idx ? (
                          <>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                              <polyline points="20 6 9 17 4 12" />
                            </svg>
                            Copiado
                          </>
                        ) : (
                          <>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                            </svg>
                            Copiar
                          </>
                        )}
                      </button>
                      <button
                        onClick={() => handlePlayMessage(m.content, idx)}
                        className={cx(
                          "flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] transition-all duration-200",
                          voice.isSpeaking && playingIdx === idx
                            ? "text-violet-400 bg-violet-500/10"
                            : "text-[var(--text-muted)] hover:text-[var(--text-secondary)] hover:bg-[var(--surface-hover)]"
                        )}
                      >
                        {voice.isSpeaking && playingIdx === idx ? (
                          <>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <rect x="6" y="4" width="4" height="16" rx="1" />
                              <rect x="14" y="4" width="4" height="16" rx="1" />
                            </svg>
                            Detener
                          </>
                        ) : (
                          <>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                              <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
                              <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
                            </svg>
                            Escuchar
                          </>
                        )}
                      </button>
                    </div>
                  )}
                </div>

                {m.role === "user" && (
                  <div className="flex-shrink-0 ml-3 mt-0.5">
                    <div className="w-8 h-8 rounded-xl bg-[var(--surface)] border border-[var(--border)] flex items-center justify-center">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-[var(--text-muted)]">
                        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                        <circle cx="12" cy="7" r="4" />
                      </svg>
                    </div>
                  </div>
                )}
              </div>
              );
            })}

            {isLoading && !messages.some((m, i) => i === messages.length - 1 && m.role === "assistant" && m.content) && (
              <div className="flex justify-start gap-3 animate-slide-up">
                <div className="mt-0.5">
                  <BotAvatar />
                </div>
                <div className="glass rounded-2xl px-5 py-4">
                  {toolStatus.length > 0 ? (
                    <div className="flex flex-col gap-1.5">
                      {toolStatus.map((label, i) => (
                        <div key={i} className="flex items-center gap-2 text-[12px] text-violet-400">
                          <svg className="animate-spin w-3.5 h-3.5 flex-shrink-0" viewBox="0 0 24 24">
                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                          </svg>
                          <span>{label}...</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="flex gap-1.5">
                      <span className="thinking-dot w-2 h-2 rounded-full bg-violet-400" />
                      <span className="thinking-dot w-2 h-2 rounded-full bg-violet-400" />
                      <span className="thinking-dot w-2 h-2 rounded-full bg-violet-400" />
                    </div>
                  )}
                </div>
              </div>
            )}

            {error && (
              <div className="flex items-center gap-2.5 text-[13px] text-red-400/90 bg-red-500/5 border border-red-500/10 rounded-2xl px-4 py-3.5 animate-slide-up">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="10" />
                  <line x1="12" y1="8" x2="12" y2="12" />
                  <line x1="12" y1="16" x2="12.01" y2="16" />
                </svg>
                {error}
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* ═══════ Input bar ═══════ */}
      <div className="px-4 sm:px-6 pb-4 pt-2 bg-gradient-to-t from-[var(--bg-primary)] via-[var(--bg-primary)] to-transparent">
        <form
          className="max-w-3xl mx-auto"
          onSubmit={handleSubmit}
        >
          <div className={cx(
            "flex items-end gap-2 rounded-2xl border bg-[var(--bg-secondary)] px-4 py-2 input-ring shadow-lg shadow-black/10 transition-colors duration-200",
            voice.isRecording ? "border-red-400/40 shadow-red-500/10" : "border-[var(--border)]"
          )}>
            {/* Mic button */}
            <button
              type="button"
              onClick={handleMicClick}
              disabled={isLoading || voice.isTranscribing}
              className={cx(
                "flex items-center justify-center w-9 h-9 rounded-xl transition-all duration-200 mb-0.5 flex-shrink-0",
                voice.isRecording
                  ? "bg-red-500/15 text-red-400 hover:bg-red-500/25 animate-pulse"
                  : voice.isTranscribing
                    ? "bg-violet-500/10 text-violet-400 opacity-60"
                    : "text-[var(--text-muted)] hover:text-[var(--text-secondary)] hover:bg-[var(--surface-hover)]"
              )}
              title={voice.isRecording ? "Detener grabación" : "Grabar voz"}
            >
              {voice.isTranscribing ? (
                <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
              ) : voice.isRecording ? (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                  <rect x="6" y="6" width="12" height="12" rx="2" />
                </svg>
              ) : (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                  <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                  <line x1="12" y1="19" x2="12" y2="23" />
                  <line x1="8" y1="23" x2="16" y2="23" />
                </svg>
              )}
            </button>

            <textarea
              ref={inputRef}
              className="flex-1 bg-transparent py-2 text-[14px] text-[var(--text-primary)] placeholder-[var(--text-muted)] outline-none resize-none leading-relaxed"
              placeholder={voice.isRecording ? "Escuchando..." : voice.isTranscribing ? "Transcribiendo..." : "Escribe un mensaje a Nox..."}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSubmit();
                }
              }}
              disabled={voice.isRecording || voice.isTranscribing}
            />

            {/* Send button */}
            <button
              type="submit"
              disabled={isLoading || !input.trim() || voice.isRecording}
              className="flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-r from-violet-500 to-purple-500 text-white disabled:opacity-20 hover:from-violet-400 hover:to-purple-400 active:scale-95 transition-all duration-150 mb-0.5 shadow-md shadow-violet-500/20 flex-shrink-0"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="12" y1="19" x2="12" y2="5" />
                <polyline points="5 12 12 5 19 12" />
              </svg>
            </button>
          </div>

          {/* Voice error */}
          {voice.error && (
            <div className="mt-1.5 text-center text-[11px] text-red-400">
              {voice.error}
            </div>
          )}
          <div className="mt-2 text-center text-[10px] text-[var(--text-muted)]">
            {voice.isRecording ? (
              <span className="text-red-400 animate-pulse">● Grabando... haz clic en el mic para detener</span>
            ) : (
              <>Nox puede cometer errores &middot; Shift+Enter para nueva l&iacute;nea &middot; Mic para hablar</>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}

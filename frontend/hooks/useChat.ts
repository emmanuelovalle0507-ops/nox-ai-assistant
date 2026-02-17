"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { chatStream } from "@/lib/api";

export type ChatMessage = { role: "user" | "assistant"; content: string };

export function useChat({
  sessionId,
  initialMessages
}: {
  sessionId: string;
  initialMessages?: ChatMessage[];
}) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages || []);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string>("");
  const [toolStatus, setToolStatus] = useState<string[]>([]);
  const streamingRef = useRef(false);

  useEffect(() => {
    setMessages(initialMessages || []);
    setError("");
    setIsLoading(false);
    setToolStatus([]);
    streamingRef.current = false;
  }, [sessionId]);

  const send = useCallback(
    async (message: string) => {
      setError("");
      setIsLoading(true);
      setToolStatus([]);
      streamingRef.current = true;

      setMessages((prev) => [...prev, { role: "user", content: message }]);
      setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

      try {
        await chatStream(
          { message, session_id: sessionId },
          (token) => {
            setToolStatus([]);
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === "assistant") {
                updated[updated.length - 1] = {
                  ...last,
                  content: last.content + token,
                };
              }
              return updated;
            });
          },
          () => {
            streamingRef.current = false;
            setIsLoading(false);
            setToolStatus([]);
          },
          (err) => {
            streamingRef.current = false;
            setMessages((prev) => {
              const updated = [...prev];
              if (updated[updated.length - 1]?.role === "assistant" && !updated[updated.length - 1].content) {
                updated.pop();
              }
              return updated;
            });
            setError(err);
            setIsLoading(false);
            setToolStatus([]);
          },
          (tools) => {
            setToolStatus(tools);
          },
        );
      } catch (e: unknown) {
        streamingRef.current = false;
        setError(e instanceof Error ? e.message : "La solicitud falló");
        setIsLoading(false);
        setToolStatus([]);
      }
    },
    [sessionId]
  );

  return { messages, send, isLoading, error, toolStatus };
}

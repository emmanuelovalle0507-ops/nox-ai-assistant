export type ChatRequest = {
  message: string;
  session_id: string;
};

export type ChatResponse = {
  session_id: string;
  answer: string;
  sources: Array<{ source?: string; content_preview?: string }>;
};

export type IngestResponse = {
  filename: string;
  chunks_added: number;
};

function apiBase() {
  return process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

export async function chat(payload: ChatRequest): Promise<ChatResponse> {
  const res = await fetch(`${apiBase()}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  return handle<ChatResponse>(res);
}

export async function chatStream(
  payload: ChatRequest,
  onToken: (token: string) => void,
  onDone: () => void,
  onError: (err: string) => void,
  onToolStatus?: (tools: string[]) => void,
): Promise<void> {
  const res = await fetch(`${apiBase()}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const text = await res.text();
    onError(text || `Request failed (${res.status})`);
    return;
  }

  const reader = res.body?.getReader();
  if (!reader) { onError("No response stream"); return; }

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data: ")) continue;
      try {
        const data = JSON.parse(trimmed.slice(6));
        if (data.token) onToken(data.token);
        if (data.done) onDone();
        if (data.tool_status && onToolStatus) onToolStatus(data.tool_status);
        if (data.error) onError(data.error);
      } catch {}
    }
  }
}

export async function ingestDocument(file: File): Promise<IngestResponse> {
  const fd = new FormData();
  fd.append("file", file);

  const res = await fetch(`${apiBase()}/api/rag/ingest`, {
    method: "POST",
    body: fd
  });

  return handle<IngestResponse>(res);
}

export async function clearDocuments(): Promise<void> {
  await fetch(`${apiBase()}/api/rag/documents`, {
    method: "DELETE"
  });
}

export type Conversation = {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type ConversationDetail = Conversation & {
  messages: Array<{ role: string; content: string; created_at: string }>;
};

export async function getConversations(): Promise<Conversation[]> {
  const res = await fetch(`${apiBase()}/api/conversations`);
  return handle<Conversation[]>(res);
}

export async function getConversation(sessionId: string): Promise<ConversationDetail> {
  const res = await fetch(`${apiBase()}/api/conversations/${sessionId}`);
  return handle<ConversationDetail>(res);
}

export async function deleteConversation(sessionId: string): Promise<void> {
  await fetch(`${apiBase()}/api/conversations/${sessionId}`, {
    method: "DELETE"
  });
}

// ── Voice: Speech-to-Text ──────────────────────────────

export async function speechToText(audioBlob: Blob): Promise<string> {
  const fd = new FormData();
  fd.append("file", audioBlob, "audio.webm");

  const res = await fetch(`${apiBase()}/api/voice/stt`, {
    method: "POST",
    body: fd,
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `STT failed (${res.status})`);
  }

  const data = await res.json();
  return data.text as string;
}

// ── Voice: Text-to-Speech ──────────────────────────────

export async function textToSpeech(text: string, voice: string = "nova"): Promise<Blob> {
  const res = await fetch(`${apiBase()}/api/voice/tts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, voice }),
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `TTS failed (${res.status})`);
  }

  return await res.blob();
}

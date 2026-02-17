"use client";

import { useState } from "react";

import { ingestDocument } from "@/lib/api";

export default function UploadSidebar() {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<string>("");
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [isDragging, setIsDragging] = useState(false);

  const handleFile = (f: File | null) => {
    setFile(f);
    setStatus("");
  };

  return (
    <div className="space-y-3">
      <label
        onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          const f = e.dataTransfer.files?.[0] ?? null;
          if (f) handleFile(f);
        }}
        className={`flex flex-col items-center justify-center gap-2.5 rounded-xl border border-dashed p-5 cursor-pointer transition-all duration-200 ${
          isDragging
            ? "border-violet-400/50 bg-violet-500/5"
            : file
              ? "border-violet-500/30 bg-violet-500/5"
              : "border-[var(--border-hover)] bg-[var(--surface)] hover:border-violet-400/30 hover:bg-[var(--surface-hover)]"
        }`}
      >
        <div className={`w-9 h-9 rounded-lg flex items-center justify-center transition-colors ${
          file ? "bg-violet-500/10" : "bg-[var(--surface-hover)]"
        }`}>
          {file ? (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-violet-400">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <polyline points="16 13 12 17 8 13" />
              <line x1="12" y1="17" x2="12" y2="9" />
            </svg>
          ) : (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="text-[var(--text-muted)]">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
          )}
        </div>
        <div className="text-center">
          <span className={`text-[11px] block ${file ? "text-violet-400 font-medium" : "text-[var(--text-muted)]"}`}>
            {file ? file.name : "Arrastra o selecciona un archivo"}
          </span>
          {!file && (
            <span className="text-[10px] text-[var(--text-muted)] mt-0.5 block opacity-60">PDF, DOCX o TXT</span>
          )}
        </div>
        <input
          type="file"
          accept=".pdf,.txt,.docx"
          className="hidden"
          onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
        />
      </label>

      <button
        className="w-full flex items-center justify-center gap-2 rounded-xl bg-violet-500/15 border border-violet-500/20 px-4 py-2.5 text-[12px] font-medium text-violet-300 hover:bg-violet-500/25 hover:text-violet-200 disabled:opacity-20 disabled:cursor-not-allowed transition-all duration-200"
        disabled={!file || isUploading}
        onClick={async () => {
          if (!file) return;
          setIsUploading(true);
          setStatus("");
          try {
            const res = await ingestDocument(file);
            setStatus(`${res.chunks_added} fragmentos procesados`);
            setFile(null);
          } catch (e: unknown) {
            setStatus(e instanceof Error ? e.message : "Error al procesar");
          } finally {
            setIsUploading(false);
          }
        }}
      >
        {isUploading ? (
          <>
            <svg className="animate-spin h-3.5 w-3.5" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            Procesando...
          </>
        ) : (
          <>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
              <path d="M3 17v2a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-2" />
            </svg>
            Subir y procesar
          </>
        )}
      </button>

      {status && !isUploading && (
        <div className={`flex items-center gap-2 text-[11px] rounded-lg px-3 py-2.5 ${
          status.includes("Error")
            ? "text-red-400 bg-red-400/5 border border-red-400/10"
            : "text-emerald-400 bg-emerald-400/5 border border-emerald-400/10"
        }`}>
          {status.includes("Error") ? (
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10" />
              <line x1="15" y1="9" x2="9" y2="15" />
              <line x1="9" y1="9" x2="15" y2="15" />
            </svg>
          ) : (
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="20 6 9 17 4 12" />
            </svg>
          )}
          {status}
        </div>
      )}
    </div>
  );
}

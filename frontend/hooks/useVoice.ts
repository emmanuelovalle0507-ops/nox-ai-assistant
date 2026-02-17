"use client";

import { useCallback, useRef, useState } from "react";
import { speechToText, textToSpeech } from "@/lib/api";

type VoiceState = "idle" | "recording" | "transcribing" | "speaking";

export function useVoice() {
  const [state, setState] = useState<VoiceState>("idle");
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  // ── Start recording ──
  const startRecording = useCallback(async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

      // Prefer webm, fallback to mp4
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/mp4")
          ? "audio/mp4"
          : "";

      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      chunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.start();
      mediaRecorderRef.current = recorder;
      setState("recording");
    } catch (err) {
      setError("No se pudo acceder al micrófono. Verifica los permisos.");
      console.error("Mic error:", err);
    }
  }, []);

  // ── Stop recording and transcribe ──
  const stopRecording = useCallback((): Promise<string> => {
    return new Promise((resolve, reject) => {
      const recorder = mediaRecorderRef.current;
      if (!recorder || recorder.state === "inactive") {
        reject(new Error("No hay grabación activa"));
        return;
      }

      recorder.onstop = async () => {
        // Stop all tracks to release the mic
        recorder.stream.getTracks().forEach((t) => t.stop());

        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        chunksRef.current = [];

        if (blob.size < 100) {
          setState("idle");
          reject(new Error("Grabación vacía, intenta de nuevo"));
          return;
        }

        setState("transcribing");
        try {
          const text = await speechToText(blob);
          setState("idle");
          resolve(text);
        } catch (err) {
          setState("idle");
          const msg = err instanceof Error ? err.message : "Error al transcribir";
          setError(msg);
          reject(err);
        }
      };

      recorder.stop();
    });
  }, []);

  // ── Cancel recording ──
  const cancelRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stream.getTracks().forEach((t) => t.stop());
      recorder.stop();
    }
    chunksRef.current = [];
    setState("idle");
  }, []);

  // ── Play TTS ──
  const speak = useCallback(async (text: string) => {
    // Stop any current playback
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }

    setError(null);
    setState("speaking");

    try {
      const blob = await textToSpeech(text);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;

      audio.onended = () => {
        URL.revokeObjectURL(url);
        audioRef.current = null;
        setState("idle");
      };

      audio.onerror = () => {
        URL.revokeObjectURL(url);
        audioRef.current = null;
        setState("idle");
        setError("Error al reproducir audio");
      };

      await audio.play();
    } catch (err) {
      setState("idle");
      const msg = err instanceof Error ? err.message : "Error al generar voz";
      setError(msg);
    }
  }, []);

  // ── Stop playback ──
  const stopSpeaking = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setState("idle");
  }, []);

  return {
    state,
    error,
    isRecording: state === "recording",
    isTranscribing: state === "transcribing",
    isSpeaking: state === "speaking",
    startRecording,
    stopRecording,
    cancelRecording,
    speak,
    stopSpeaking,
  };
}

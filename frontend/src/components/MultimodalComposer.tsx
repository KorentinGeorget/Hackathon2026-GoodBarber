"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  FileJson,
  FileText,
  Loader2,
  Mic,
  Camera,
  Paperclip,
  Square,
  UploadCloud,
  X,
} from "lucide-react";
import type { AttachmentItem, DemoPreset } from "@/types/studio";
import { WebcamCaptureModal } from "@/components/WebcamCaptureModal";
import type { CreateSessionPayload } from "@/lib/api";

interface MultimodalComposerProps {
  demos: DemoPreset[];
  isSubmitting: boolean;
  onSubmit: (payload: CreateSessionPayload) => void;
  onIngestOsint: (rawJson: Record<string, unknown>) => void;
}

interface LocalAttachment extends AttachmentItem {
  id: string;
  previewUrl?: string;
  isJsonOsint?: boolean;
  parsedJson?: Record<string, unknown>;
}

const FALLBACK_DEMOS: DemoPreset[] = [
  {
    id: "ajaccio_restaurant",
    name: "A Cantina di u Portu",
    city: "Ajaccio",
    sector: "restaurant",
    badge: "Site + Avis + Contradiction",
    description: "Restaurant corse avec avis clients et conflit d'horaires.",
  },
  {
    id: "corti_boulangerie",
    name: "Forno di a Piazzetta",
    city: "Corte",
    sector: "artisan_commerce",
    badge: "Sans site · Open Data Corsica",
    description: "Boulangerie artisanale enrichie via Open Data Corsica.",
  },
];

function fileToBase64(file: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = typeof reader.result === "string" ? reader.result : "";
      resolve(result.includes(",") ? result.split(",")[1] : result);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

type SpeechRecognitionInstance = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: (event: {
    resultIndex: number;
    results: ArrayLike<{
      isFinal: boolean;
      0: { transcript: string };
    }>;
  }) => void;
  onerror: () => void;
  onend: () => void;
  start: () => void;
  stop: () => void;
};

export function MultimodalComposer({
  demos,
  isSubmitting,
  onSubmit,
  onIngestOsint,
}: MultimodalComposerProps) {
  const [query, setQuery] = useState("");
  const [interimText, setInterimText] = useState("");
  const [attachments, setAttachments] = useState<LocalAttachment[]>([]);
  const [audioClip, setAudioClip] = useState<{
    mime: string;
    base64: string;
    durationSec: number;
  } | null>(null);
  const [isListening, setIsListening] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const [webcamOpen, setWebcamOpen] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const speechRef = useRef<SpeechRecognitionInstance | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordStartRef = useRef<number>(0);
  const dragDepthRef = useRef<number>(0);

  const activeDemos = demos.length > 0 ? demos : FALLBACK_DEMOS;

  const processFiles = useCallback(async (fileList: FileList | File[]) => {
    setLocalError(null);
    const files = Array.from(fileList);
    if (files.length === 0) return;

    const added: LocalAttachment[] = [];

    for (const file of files) {
      if (file.size > 12 * 1024 * 1024) {
        setLocalError(`"${file.name}" dépasse la limite de 12 Mo.`);
        continue;
      }

      const isJson =
        file.name.toLowerCase().endsWith(".json") ||
        file.type === "application/json";

      if (isJson) {
        try {
          const text = await file.text();
          const parsed = JSON.parse(text) as Record<string, unknown>;
          if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
            throw new Error("Objet JSON attendu.");
          }
          const base64 = await fileToBase64(file);
          added.push({
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            filename: file.name,
            mime_type: "application/json",
            base64_data: base64,
            isJsonOsint: true,
            parsedJson: parsed,
          });
        } catch {
          setLocalError(`Impossible de lire le fichier JSON "${file.name}".`);
        }
        continue;
      }

      const base64 = await fileToBase64(file);
      const previewUrl = file.type.startsWith("image/")
        ? URL.createObjectURL(file)
        : undefined;

      added.push({
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        filename: file.name || "piece-jointe",
        mime_type: file.type || "application/octet-stream",
        base64_data: base64,
        previewUrl,
      });
    }

    if (added.length > 0) {
      setAttachments((prev) => [...prev, ...added]);
    }
  }, []);

  // Global window drag & drop
  useEffect(() => {
    const onDragEnter = (e: DragEvent) => {
      e.preventDefault();
      dragDepthRef.current += 1;
      setIsDragging(true);
    };
    const onDragOver = (e: DragEvent) => {
      e.preventDefault();
    };
    const onDragLeave = (e: DragEvent) => {
      e.preventDefault();
      dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
      if (dragDepthRef.current === 0) {
        setIsDragging(false);
      }
    };
    const onDrop = (e: DragEvent) => {
      e.preventDefault();
      dragDepthRef.current = 0;
      setIsDragging(false);
      if (e.dataTransfer?.files?.length) {
        void processFiles(e.dataTransfer.files);
      }
    };

    window.addEventListener("dragenter", onDragEnter);
    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("dragenter", onDragEnter);
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
    };
  }, [processFiles]);

  const handlePaste = (e: React.ClipboardEvent) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    const pastedFiles: File[] = [];
    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (item.kind === "file") {
        const f = item.getAsFile();
        if (f) pastedFiles.push(f);
      }
    }
    if (pastedFiles.length > 0) {
      e.preventDefault();
      void processFiles(pastedFiles);
    }
  };

  const stopVoice = () => {
    speechRef.current?.stop();
    speechRef.current = null;
    if (mediaRecorderRef.current?.state === "recording") {
      mediaRecorderRef.current.stop();
    }
    setIsListening(false);
    setInterimText("");
  };

  const handleToggleVoice = async () => {
    setLocalError(null);
    if (isListening) {
      stopVoice();
      return;
    }

    const w = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;

    if (SpeechRec) {
      try {
        const rec = new SpeechRec();
        rec.lang = "fr-FR";
        rec.continuous = true;
        rec.interimResults = true;

        rec.onresult = (event) => {
          let finalChunk = "";
          let interimChunk = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const res = event.results[i];
            if (res.isFinal) {
              finalChunk += res[0].transcript;
            } else {
              interimChunk += res[0].transcript;
            }
          }
          if (finalChunk.trim()) {
            setQuery((prev) =>
              prev ? `${prev.trim()} ${finalChunk.trim()}` : finalChunk.trim()
            );
          }
          setInterimText(interimChunk);
        };

        rec.onerror = () => {
          setIsListening(false);
          setInterimText("");
        };
        rec.onend = () => {
          setIsListening(false);
          setInterimText("");
        };

        speechRef.current = rec;
        setIsListening(true);
        rec.start();
        return;
      } catch {
        // Fallback to MediaRecorder below
      }
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setLocalError("Le microphone n'est pas disponible dans ce navigateur.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "audio/mp4";
      const recorder = new MediaRecorder(stream, { mimeType });
      const chunks: Blob[] = [];
      recordStartRef.current = Date.now();

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunks.push(ev.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunks, { type: mimeType });
        const base64 = await fileToBase64(blob);
        const durationSec = Math.max(
          1,
          Math.round((Date.now() - recordStartRef.current) / 1000)
        );
        setAudioClip({ mime: mimeType, base64, durationSec });
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsListening(true);
    } catch {
      setLocalError("Accès au microphone refusé.");
    }
  };

  const handleRemoveAttachment = (id: string) => {
    setAttachments((prev) => {
      const target = prev.find((a) => a.id === id);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((a) => a.id !== id);
    });
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (isListening) stopVoice();

    const jsonAttachment = attachments.find(
      (a) => a.isJsonOsint && a.parsedJson
    );
    if (jsonAttachment?.parsedJson) {
      onIngestOsint(jsonAttachment.parsedJson);
      return;
    }

    const fullQuery = [query.trim(), interimText.trim()]
      .filter(Boolean)
      .join(" ");

    if (!fullQuery && attachments.length === 0 && !audioClip) {
      setLocalError(
        "Décrivez votre activité, collez une URL ou déposez un fichier."
      );
      return;
    }

    const payloadAttachments: AttachmentItem[] = attachments.map((a) => ({
      filename: a.filename,
      mime_type: a.mime_type,
      base64_data: a.base64_data,
    }));

    onSubmit({
      query: fullQuery || undefined,
      attachments:
        payloadAttachments.length > 0 ? payloadAttachments : undefined,
      audio_base64: audioClip?.base64,
      audio_mime: audioClip?.mime,
    });
  };

  // Grow the field with its content (capped by max-h, then it scrolls).
  const shownText = interimText ? `${query}${query ? " " : ""}${interimText}` : query;
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
    // Scrollbar only once the field hits its max height (max-h-48 = 192px).
    el.style.overflowY = el.scrollHeight > 192 ? "auto" : "hidden";
  }, [shownText]);

  return (
    <div className="mx-auto w-full max-w-2xl">
      {/* Full-screen Drag & Drop Overlay */}
      <AnimatePresence>
        {isDragging && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-gb-ink/35 p-6 backdrop-blur-md"
          >
            <motion.div
              initial={{ scale: 0.94, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.96, opacity: 0 }}
              className="flex flex-col items-center rounded-3xl border-2 border-dashed border-gb-coral bg-white/95 px-12 py-10 text-center shadow-2xl"
            >
              <UploadCloud className="h-12 w-12 text-gb-coral-text" />
              <p className="mt-3 font-heading text-xl font-bold text-gb-ink">
                Déposez vos fichiers ici
              </p>
              <p className="mt-1 text-sm text-gb-ink-subtle">
                Photos, PDF, audio ou fichier JSON OSINT
              </p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Composer Card (2-row full-width layout) */}
      <form
        onSubmit={handleFormSubmit}
        onPaste={handlePaste}
        className="relative overflow-hidden rounded-[24px] border border-gb-border bg-white shadow-[0_14px_38px_-24px_rgba(28,42,57,0.38)] transition-all duration-200 focus-within:border-gb-coral focus-within:shadow-[0_0_0_4px_rgba(254,108,117,0.14),0_18px_44px_-22px_rgba(28,42,57,0.4)]"
      >
        {/* Attachments & Audio Chips */}
        {(attachments.length > 0 || audioClip) && (
          <div className="flex flex-wrap items-center gap-2 border-b border-gb-border/60 bg-[#FCFAF8] px-4 py-2.5">
            {attachments.map((att) => (
              <div
                key={att.id}
                className={`inline-flex items-center gap-2 rounded-xl border px-2.5 py-1.5 text-xs font-medium ${
                  att.isJsonOsint
                    ? "border-gb-ai/30 bg-gb-ai/10 text-gb-ai"
                    : "border-gb-border bg-white text-gb-ink"
                }`}
              >
                {att.previewUrl ? (
                  <img
                    src={att.previewUrl}
                    alt={att.filename}
                    className="h-6 w-6 rounded-md object-cover"
                  />
                ) : att.isJsonOsint ? (
                  <FileJson className="h-4 w-4 shrink-0" />
                ) : (
                  <FileText className="h-4 w-4 shrink-0 text-gb-primary" />
                )}
                <span className="max-w-[160px] truncate">{att.filename}</span>
                {att.isJsonOsint && (
                  <span className="text-[11px] font-semibold">JSON OSINT</span>
                )}
                <button
                  type="button"
                  onClick={() => handleRemoveAttachment(att.id)}
                  aria-label={`Retirer ${att.filename}`}
                  className="rounded-full p-0.5 text-gb-ink-subtle hover:bg-black/5 hover:text-gb-ink"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}

            {audioClip && (
              <div className="inline-flex items-center gap-2 rounded-xl border border-gb-ai/30 bg-gb-ai/10 px-2.5 py-1.5 text-xs font-medium text-gb-ai">
                <Mic className="h-3.5 w-3.5" />
                <span className="tabular-nums">
                  Note vocale ({audioClip.durationSec}s)
                </span>
                <button
                  type="button"
                  onClick={() => setAudioClip(null)}
                  aria-label="Retirer la note vocale"
                  className="rounded-full p-0.5 hover:bg-black/5"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
          </div>
        )}

        {/* Row 1: Full-width spacious textarea */}
        <div className="px-4 pt-4 pb-2.5">
          <textarea
            ref={textareaRef}
            rows={2}
            value={interimText ? `${query}${query ? " " : ""}${interimText}` : query}
            onChange={(e) => {
              setInterimText("");
              setQuery(e.target.value);
            }}
            onKeyDown={(e) => {
              // Enter sends, Shift+Enter adds a line
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
            disabled={isSubmitting}
            aria-label="Décrivez votre activité"
            placeholder="Nom de votre commerce et ville, lien de votre site, ou ce que vous proposez…"
            className="block max-h-48 min-h-[52px] w-full resize-none overflow-y-hidden bg-transparent text-[15px] leading-6 text-gb-ink placeholder:text-gb-ink-subtle focus:outline-none"
          />
          {isListening && (
            <div className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-gb-ai">
              <span className="inline-flex gap-0.5">
                <span className="h-2.5 w-0.5 animate-pulse rounded-full bg-gb-ai" />
                <span className="h-3.5 w-0.5 animate-pulse rounded-full bg-gb-primary" />
                <span className="h-2 w-0.5 animate-pulse rounded-full bg-gb-ai" />
              </span>
              <span>Écoute en direct (fr-FR)…</span>
            </div>
          )}
        </div>

        {/* Row 2: Action toolbar + Primary CTA */}
        <div className="flex items-center justify-between gap-2 border-t border-gb-border/60 bg-[#FCFAF8]/80 px-3 py-2.5">
          <div className="flex items-center gap-1.5">
            <motion.button
              type="button"
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.97 }}
              onClick={() => {
                // Phones: native camera via capture. Computers: webcam in a modal.
                const isPhone = window.matchMedia("(pointer: coarse)").matches;
                if (!isPhone && "mediaDevices" in navigator) setWebcamOpen(true);
                else cameraInputRef.current?.click();
              }}
              disabled={isSubmitting}
              aria-label="Prendre une photo"
              title="Prendre une photo (devanture, carte de visite, menu…)"
              className="inline-flex h-9 items-center gap-1.5 rounded-full border border-gb-border bg-white px-3 text-xs font-medium text-gb-ink-muted transition-colors duration-150 hover:border-gb-coral/60 hover:text-gb-coral-text disabled:opacity-50"
            >
              <Camera className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Photo</span>
            </motion.button>
            <WebcamCaptureModal
              open={webcamOpen}
              onClose={() => setWebcamOpen(false)}
              onCapture={(file) => void processFiles([file])}
            />
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={(e) => {
                if (e.target.files) void processFiles(e.target.files);
                e.target.value = "";
              }}
              className="hidden"
            />

            <motion.button
              type="button"
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.97 }}
              onClick={() => fileInputRef.current?.click()}
              disabled={isSubmitting}
              aria-label="Joindre un fichier"
              title="Joindre une photo, un PDF de menu ou un JSON OSINT"
              className="inline-flex h-9 items-center gap-1.5 rounded-full border border-gb-border bg-white px-3 text-xs font-medium text-gb-ink-muted transition-colors duration-150 hover:border-gb-coral/60 hover:text-gb-coral-text disabled:opacity-50"
            >
              <Paperclip className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Fichier</span>
            </motion.button>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="image/*,.pdf,.json,application/json,audio/*,.txt"
              onChange={(e) => {
                if (e.target.files) void processFiles(e.target.files);
                e.target.value = "";
              }}
              className="hidden"
            />

            <motion.button
              type="button"
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.97 }}
              onClick={handleToggleVoice}
              disabled={isSubmitting}
              aria-label={isListening ? "Arrêter la dictée" : "Dicter au micro"}
              title={isListening ? "Arrêter la dictée" : "Dicter au micro"}
              className={`inline-flex h-9 items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors duration-150 disabled:opacity-50 ${
                isListening
                  ? "border-gb-alert bg-gb-alert-bg text-gb-alert"
                  : "border-gb-border bg-white text-gb-ink-muted hover:border-gb-coral/60 hover:text-gb-coral-text"
              }`}
            >
              {isListening ? (
                <>
                  <Square className="h-3.5 w-3.5 fill-current" />
                  <span className="hidden sm:inline">Stop</span>
                </>
              ) : (
                <>
                  <Mic className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Micro</span>
                </>
              )}
            </motion.button>
          </div>

          <motion.button
            type="submit"
            aria-label="Créer mon app"
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.97 }}
            disabled={isSubmitting}
            className="gb-btn-primary inline-flex h-10 shrink-0 items-center gap-2 px-5 text-sm font-semibold shadow-sm transition-opacity duration-150 hover:opacity-95 disabled:opacity-60"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Analyse…</span>
              </>
            ) : (
              <>
                <span>Créer mon app</span>
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </motion.button>
        </div>
      </form>

      {localError && (
        <p className="mt-2 text-center text-xs font-medium text-gb-alert">
          {localError}
        </p>
      )}

      {/* 2 Sober Corsican Demo Shortcuts */}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="text-xs text-gb-ink-subtle">Essayer une démo :</span>
        {activeDemos.map((demo) => (
          <motion.button
            key={demo.id}
            type="button"
            whileHover={{ scale: 1.025, y: -1 }}
            whileTap={{ scale: 0.97 }}
            disabled={isSubmitting}
            onClick={() => onSubmit({ demo_id: demo.id })}
            className="inline-flex items-center gap-2 rounded-full border border-gb-border bg-white/90 px-3.5 py-1.5 text-xs font-medium text-gb-ink shadow-xs transition-colors duration-150 hover:border-gb-coral/60 hover:bg-gb-peach-card disabled:opacity-50"
          >
            <span className="font-semibold">{demo.name}</span>
            {demo.city && (
              <span className="text-gb-ink-subtle">· {demo.city}</span>
            )}
          </motion.button>
        ))}
      </div>
    </div>
  );
}

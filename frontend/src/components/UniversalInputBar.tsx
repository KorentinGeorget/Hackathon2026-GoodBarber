"use client";

import React, { useRef, useState } from "react";
import {
  ArrowRight,
  FileJson,
  Loader2,
  Mic,
  Paperclip,
  Sparkles,
  Square,
  X,
} from "lucide-react";
import type { DemoPreset, OsintBundle } from "@/types/studio";
import type { CreateSessionPayload } from "@/lib/api";

interface UniversalInputBarProps {
  demos: DemoPreset[];
  isSubmitting: boolean;
  onSubmit: (payload: CreateSessionPayload) => void;
  onIngestOsint: (bundle: OsintBundle) => void;
}

const FALLBACK_DEMOS: DemoPreset[] = [
  {
    id: "restaurant_ajaccio",
    name: "A Cantina di u Portu",
    city: "Ajaccio",
    sector: "restaurant",
    badge: "Site + Avis + Contradiction",
    description: "Restaurant corse avec site web, avis clients et conflit d'horaires à trancher.",
  },
  {
    id: "boulangerie_corte",
    name: "U Fornu di Corti",
    city: "Corte",
    sector: "artisan_commerce",
    badge: "Sans site web · Open Data Corsica",
    description: "Boulangerie artisanale sans site web, enrichie via INSEE et Open Data Corsica.",
  },
];

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = typeof reader.result === "string" ? reader.result : "";
      const base64 = result.includes(",") ? result.split(",")[1] : result;
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

export function UniversalInputBar({
  demos,
  isSubmitting,
  onSubmit,
  onIngestOsint,
}: UniversalInputBarProps) {
  const [query, setQuery] = useState("");
  const [attachment, setAttachment] = useState<{
    name: string;
    mime: string;
    base64: string;
  } | null>(null);
  const [audioClip, setAudioClip] = useState<{
    mime: string;
    base64: string;
    durationSec: number;
  } | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const jsonInputRef = useRef<HTMLInputElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordStartRef = useRef<number>(0);

  const activeDemos = demos.length > 0 ? demos : FALLBACK_DEMOS;

  const handleToggleRecording = async () => {
    setLocalError(null);
    if (isRecording) {
      mediaRecorderRef.current?.stop();
      setIsRecording(false);
      return;
    }

    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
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

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunks, { type: mimeType });
        const base64 = await blobToBase64(blob);
        const durationSec = Math.max(
          1,
          Math.round((Date.now() - recordStartRef.current) / 1000)
        );
        setAudioClip({ mime: mimeType, base64, durationSec });
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
    } catch {
      setLocalError("Accès au microphone refusé ou indisponible.");
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setLocalError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      setLocalError("Fichier trop volumineux (max 10 Mo).");
      return;
    }
    const base64 = await blobToBase64(file);
    setAttachment({
      name: file.name,
      mime: file.type || "application/octet-stream",
      base64,
    });
    e.target.value = "";
  };

  const handleOsintJsonChange = async (
    e: React.ChangeEvent<HTMLInputElement>
  ) => {
    setLocalError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text) as OsintBundle;
      if (!parsed || typeof parsed !== "object" || !parsed.business_name) {
        throw new Error("JSON OSINT invalide : champ 'business_name' requis.");
      }
      onIngestOsint(parsed);
    } catch (err) {
      setLocalError(
        err instanceof Error ? err.message : "Impossible de lire le JSON OSINT."
      );
    } finally {
      e.target.value = "";
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (!query.trim() && !attachment && !audioClip) {
      setLocalError("Saisissez un nom, une URL, un vocal ou un document.");
      return;
    }
    onSubmit({
      query: query.trim() || undefined,
      attachment_base64: attachment?.base64,
      attachment_mime: attachment?.mime,
      attachment_name: attachment?.name,
      audio_base64: audioClip?.base64,
      audio_mime: audioClip?.mime,
    });
  };

  return (
    <div className="mx-auto w-full max-w-3xl">
      <form
        onSubmit={handleFormSubmit}
        className="gb-card relative overflow-hidden p-2 shadow-lg transition-shadow focus-within:border-gb-primary/60 focus-within:shadow-xl"
      >
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="flex flex-1 items-center gap-2 px-3 py-1.5">
            <Sparkles className="h-5 w-5 shrink-0 text-gb-ai" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              disabled={isSubmitting}
              placeholder="Nom de votre activité, URL du site, ville… (ex: U Fornu di Corti)"
              className="w-full bg-transparent text-sm text-gb-ink placeholder:text-gb-ink-subtle focus:outline-none sm:text-base"
            />
          </div>

          <div className="flex items-center justify-end gap-1.5 px-2 pb-1 sm:pb-0">
            {/* Mic button */}
            <button
              type="button"
              onClick={handleToggleRecording}
              disabled={isSubmitting}
              title={isRecording ? "Arrêter l'enregistrement" : "Dicter au micro"}
              className={`inline-flex h-10 w-10 items-center justify-center rounded-xl border transition ${
                isRecording
                  ? "animate-pulse border-gb-alert bg-gb-alert-bg text-gb-alert"
                  : "border-gb-border bg-gb-canvas text-gb-ink-muted hover:border-gb-primary/40 hover:text-gb-primary"
              }`}
            >
              {isRecording ? (
                <Square className="h-4 w-4 fill-current" />
              ) : (
                <Mic className="h-4 w-4" />
              )}
            </button>

            {/* Photo / PDF upload */}
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isSubmitting}
              title="Ajouter une photo (menu, vitrine) ou un PDF"
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-gb-border bg-gb-canvas text-gb-ink-muted transition hover:border-gb-primary/40 hover:text-gb-primary"
            >
              <Paperclip className="h-4 w-4" />
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*,.pdf"
              onChange={handleFileChange}
              className="hidden"
            />

            {/* Submit CTA */}
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center gap-2 rounded-xl bg-gradient-to-r from-gb-primary to-gb-primary-dark px-5 text-sm font-semibold text-white shadow-sm transition hover:brightness-110 disabled:opacity-60"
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
            </button>
          </div>
        </div>

        {/* Attached badges */}
        {(attachment || audioClip) && (
          <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-gb-border px-3 pt-2">
            {attachment && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-gb-surface-ice px-3 py-1 text-xs font-medium text-gb-primary-dark">
                <Paperclip className="h-3 w-3" />
                {attachment.name}
                <button
                  type="button"
                  onClick={() => setAttachment(null)}
                  className="ml-1 rounded-full p-0.5 hover:bg-white/60"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            )}
            {audioClip && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-gb-ai/10 px-3 py-1 text-xs font-medium text-gb-ai">
                <Mic className="h-3 w-3" />
                Note vocale ({audioClip.durationSec}s)
                <button
                  type="button"
                  onClick={() => setAudioClip(null)}
                  className="ml-1 rounded-full p-0.5 hover:bg-white/60"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            )}
          </div>
        )}
      </form>

      {localError && (
        <p className="mt-2 text-center text-xs font-medium text-gb-alert">
          {localError}
        </p>
      )}

      {/* 1-click Corsican demos + Import OSINT JSON */}
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
        <span className="text-xs font-medium text-gb-ink-subtle">
          Démos corses 1 clic :
        </span>

        {activeDemos.map((demo) => (
          <button
            key={demo.id}
            type="button"
            disabled={isSubmitting}
            onClick={() => onSubmit({ demo_id: demo.id })}
            className="group inline-flex items-center gap-2 rounded-full border border-gb-border bg-white px-3.5 py-1.5 text-xs font-medium text-gb-ink shadow-xs transition hover:border-gb-primary/50 hover:bg-gb-surface-ice-soft disabled:opacity-50"
          >
            <span className="h-2 w-2 rounded-full bg-gb-primary transition-transform group-hover:scale-125" />
            <span className="font-semibold">{demo.name}</span>
            <span className="text-gb-ink-subtle">· {demo.city}</span>
            <span className="hidden rounded-full bg-gb-surface-ice px-2 py-0.5 text-[10px] font-semibold text-gb-primary-dark sm:inline">
              {demo.badge}
            </span>
          </button>
        ))}

        <button
          type="button"
          disabled={isSubmitting}
          onClick={() => jsonInputRef.current?.click()}
          className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-gb-primary/40 bg-gb-surface-ice-soft px-3.5 py-1.5 text-xs font-medium text-gb-primary-dark transition hover:border-gb-primary hover:bg-gb-surface-ice disabled:opacity-50"
        >
          <FileJson className="h-3.5 w-3.5" />
          <span>Importer JSON OSINT</span>
        </button>
        <input
          ref={jsonInputRef}
          type="file"
          accept="application/json,.json"
          onChange={handleOsintJsonChange}
          className="hidden"
        />
      </div>
    </div>
  );
}

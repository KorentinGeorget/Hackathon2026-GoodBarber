"use client";

import React, { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  Bell,
  Briefcase,
  Check,
  Copy,
  Printer,
  QrCode,
  Store,
  X,
} from "lucide-react";
import type { LaunchKit } from "@/types/studio";

interface LaunchKitModalProps {
  open: boolean;
  appName: string;
  launchKit: LaunchKit;
  onClose: () => void;
}

export function LaunchKitModal({
  open,
  appName,
  launchKit,
  onClose,
}: LaunchKitModalProps) {
  const [tab, setTab] = useState<"qr" | "aso" | "push" | "pitch">("qr");
  const [copied, setCopied] = useState(false);

  if (!open) return null;

  const handleCopy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard error
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C2A39]/50 p-4 backdrop-blur-xs">
      <div className="gb-card relative flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden bg-white">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gb-border px-5 py-4">
          <div>
            <h2 className="font-heading text-lg font-bold text-gb-ink">
              Kit de lancement — {appName}
            </h2>
            <p className="text-xs text-gb-ink-subtle">
              Chevalet vitrine QR imprimable, fiche App Store ASO, pushs et
              pitch agence.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-2 text-gb-ink-subtle hover:bg-gb-canvas hover:text-gb-ink"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex flex-wrap gap-1.5 border-b border-gb-border bg-gb-canvas/60 px-5 py-2.5">
          {[
            { id: "qr", label: "Chevalet QR", icon: QrCode },
            { id: "aso", label: "App Store ASO", icon: Store },
            { id: "push", label: `Pushs (${launchKit.push_campaigns.length})`, icon: Bell },
            { id: "pitch", label: "Pitch Agence", icon: Briefcase },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id as typeof tab)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  tab === item.id
                    ? "bg-white text-gb-primary-dark shadow-xs"
                    : "text-gb-ink-subtle hover:text-gb-ink"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5">
          {tab === "qr" && (
            <div className="flex flex-col items-center">
              <div
                id="vitrine-qr-print-area"
                className="flex w-full max-w-sm flex-col items-center rounded-2xl border-2 border-gb-primary bg-white p-6 text-center shadow-sm"
              >
                <span className="rounded-full bg-gb-surface-ice px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-gb-primary-dark">
                  {appName}
                </span>
                <h3 className="mt-3 font-heading text-xl font-extrabold text-gb-ink">
                  {launchKit.vitrine_qr_headline}
                </h3>
                <p className="mt-1 text-xs text-gb-ink-muted">
                  {launchKit.vitrine_qr_subline}
                </p>
                <div className="my-5 rounded-2xl border border-gb-border bg-white p-4">
                  <QRCodeSVG
                    value={launchKit.vitrine_qr_url}
                    size={180}
                    fgColor="#1C2A39"
                    bgColor="#FFFFFF"
                  />
                </div>
                <p className="text-[11px] font-medium text-gb-ink-subtle">
                  Propulsé par GoodBarber · {launchKit.vitrine_qr_url}
                </p>
              </div>

              <button
                type="button"
                onClick={() => window.print()}
                className="mt-5 inline-flex items-center gap-2 gb-btn-primary px-5 py-2.5 text-xs font-semibold  shadow-sm hover:brightness-110"
              >
                <Printer className="h-4 w-4" />
                <span>Imprimer le chevalet vitrine (A5 / PDF)</span>
              </button>
            </div>
          )}

          {tab === "aso" && (
            <div className="space-y-4">
              <div className="rounded-xl border border-gb-border bg-gb-canvas/50 p-4">
                <p className="text-[11px] font-semibold uppercase text-gb-ink-subtle">
                  Titre App Store
                </p>
                <p className="mt-1 font-heading text-base font-bold text-gb-ink">
                  {launchKit.app_store_title}
                </p>
                <p className="mt-3 text-[11px] font-semibold uppercase text-gb-ink-subtle">
                  Sous-titre
                </p>
                <p className="mt-1 text-sm font-medium text-gb-ink-muted">
                  {launchKit.app_store_subtitle}
                </p>
              </div>

              <div className="rounded-xl border border-gb-border bg-white p-4">
                <p className="text-[11px] font-semibold uppercase text-gb-ink-subtle">
                  Description optimisée ASO
                </p>
                <p className="mt-2 whitespace-pre-line text-xs leading-relaxed text-gb-ink-muted">
                  {launchKit.app_store_description}
                </p>
              </div>

              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase text-gb-ink-subtle">
                  Mots-clés ASO
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {launchKit.aso_keywords.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-full bg-gb-surface-ice px-3 py-1 text-xs font-medium text-gb-primary-dark"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}

          {tab === "push" && (
            <div className="grid gap-3 sm:grid-cols-2">
              {launchKit.push_campaigns.map((push, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-gb-border bg-gb-canvas/50 p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-gb-ai/10 px-2 py-0.5 text-[10px] font-semibold text-gb-ai">
                      {push.timing}
                    </span>
                    <span className="text-[10px] text-gb-ink-subtle">
                      {push.target_audience}
                    </span>
                  </div>
                  <p className="mt-2 text-xs font-bold text-gb-ink">
                    {push.title}
                  </p>
                  <p className="mt-1 text-xs text-gb-ink-muted">{push.body}</p>
                </div>
              ))}
            </div>
          )}

          {tab === "pitch" && (
            <div className="space-y-3">
              <div className="rounded-xl border border-gb-border bg-gb-surface-ice-soft p-4">
                <p className="whitespace-pre-line text-xs leading-relaxed text-gb-ink">
                  {launchKit.agency_pitch}
                </p>
              </div>
              <button
                type="button"
                onClick={() => handleCopy(launchKit.agency_pitch)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-gb-border bg-white px-4 py-2 text-xs font-semibold text-gb-ink hover:border-gb-primary"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-gb-success" />
                    <span>Copié</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copier le pitch</span>
                  </>
                )}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

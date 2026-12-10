"use client";

import React, { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  Bell,
  Briefcase,
  Check,
  Copy,
  FileCheck2,
  Printer,
  QrCode,
  Store,
  X,
} from "lucide-react";
import type {
  FactItem,
  LaunchKit,
  OsintBundle,
  TelemetrySummary,
} from "@/types/studio";

interface LaunchKitModalProps {
  open: boolean;
  appName: string;
  launchKit: LaunchKit;
  previewUrl?: string | null;
  telemetry?: TelemetrySummary;
  facts?: FactItem[];
  osintBundle?: OsintBundle | null;
  onClose: () => void;
}

export function LaunchKitModal({
  open,
  appName,
  launchKit,
  previewUrl,
  telemetry,
  facts = [],
  osintBundle,
  onClose,
}: LaunchKitModalProps) {
  const [tab, setTab] = useState<"qr" | "aso" | "push" | "pitch" | "transparency">("qr");
  const [copied, setCopied] = useState(false);

  if (!open) return null;

  const qrTarget = previewUrl || launchKit.vitrine_qr_url;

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
            { id: "transparency", label: "Sources & Coût", icon: FileCheck2 },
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
                    value={qrTarget}
                    size={216}
                    level="L"
                    includeMargin
                    fgColor="#1C2A39"
                    bgColor="#FFFFFF"
                  />
                </div>
                <p className="text-[11px] font-medium text-gb-ink-subtle">
                  Propulsé par GoodBarber · {qrTarget}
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
          {tab === "transparency" && (
            <div className="space-y-4">
              {telemetry && (
                <div className="grid grid-cols-3 gap-3">
                  <div className="rounded-xl border border-gb-border bg-gb-canvas/50 p-3.5">
                    <p className="text-[11px] font-semibold uppercase text-gb-ink-subtle">
                      Temps de génération
                    </p>
                    <p className="mt-1 font-heading text-lg font-bold text-gb-ink">
                      {(telemetry.generation_duration_ms / 1000).toFixed(1).replace(".", ",")} s
                    </p>
                  </div>
                  <div className="rounded-xl border border-gb-border bg-gb-canvas/50 p-3.5">
                    <p className="text-[11px] font-semibold uppercase text-gb-ink-subtle">
                      Tokens (in / out)
                    </p>
                    <p className="mt-1 font-heading text-lg font-bold text-gb-ink">
                      {telemetry.total_input_tokens.toLocaleString("fr-FR")} /{" "}
                      {telemetry.total_output_tokens.toLocaleString("fr-FR")}
                    </p>
                  </div>
                  <div className="rounded-xl border border-gb-border bg-gb-canvas/50 p-3.5">
                    <p className="text-[11px] font-semibold uppercase text-gb-ink-subtle">
                      Coût estimé
                    </p>
                    <p className="mt-1 font-heading text-lg font-bold text-gb-ink">
                      {telemetry.estimated_cost_eur < 0.01
                        ? "< 0,01 €"
                        : `${telemetry.estimated_cost_eur.toFixed(4).replace(".", ",")} €`}
                    </p>
                    <p className="text-[11px] text-gb-ink-subtle">
                      Modèles : {telemetry.models_used.join(", ") || "—"}
                    </p>
                  </div>
                </div>
              )}

              <div className="rounded-xl border border-gb-border bg-white p-4">
                <p className="text-[11px] font-semibold uppercase text-gb-ink-subtle">
                  Traçabilité des données ({facts.length} éléments)
                </p>
                <div className="mt-2.5 divide-y divide-gb-border/60">
                  {facts.map((f) => (
                    <div key={f.id} className="flex items-start justify-between gap-3 py-2 text-xs">
                      <div className="min-w-0 flex-1">
                        <p className="font-semibold text-gb-ink">{f.label}</p>
                        <p className="truncate text-gb-ink-muted">{f.value}</p>
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                          f.origin === "collected"
                            ? "bg-emerald-50 text-emerald-700"
                            : f.origin === "validated"
                              ? "bg-gb-ink/8 text-gb-ink"
                              : "bg-gb-peach-card text-gb-coral-text"
                        }`}
                      >
                        {f.origin === "collected"
                          ? `Collecté · ${f.source}`
                          : f.origin === "validated"
                            ? "Validé client"
                            : "Généré IA"}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  const lines = [
                    `# Synthèse ${appName}`,
                    telemetry
                      ? `- Temps : ${(telemetry.generation_duration_ms / 1000).toFixed(1)} s | Tokens : ${telemetry.total_input_tokens + telemetry.total_output_tokens} | Coût : ~${telemetry.estimated_cost_eur.toFixed(4)} €`
                      : "",
                    osintBundle?.website_url ? `- Site source : ${osintBundle.website_url}` : "",
                    "",
                    "## Données & Origine",
                    ...facts.map((f) => `- **${f.label}** (${f.origin} — ${f.source}) : ${f.value}`),
                  ].filter(Boolean);
                  handleCopy(lines.join("\n"));
                }}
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
                    <span>Copier la synthèse (Markdown)</span>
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

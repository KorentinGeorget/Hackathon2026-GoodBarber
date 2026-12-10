"use client";

import React, { useState } from "react";
import { Plug, ShieldCheck, X } from "lucide-react";
import type { GoodBarberConfig, GoodBarberHost } from "@/types/studio";
import type { GoodBarberConfigPayload } from "@/lib/api";

interface GoodBarberConnectModalProps {
  open: boolean;
  config: GoodBarberConfig;
  isSaving: boolean;
  onSave: (payload: GoodBarberConfigPayload) => void;
  onClose: () => void;
}

export function GoodBarberConnectModal({
  open,
  config,
  isSaving,
  onSave,
  onClose,
}: GoodBarberConnectModalProps) {
  const [webzineId, setWebzineId] = useState(config.webzine_id || "");
  const [apiKey, setApiKey] = useState("");
  const [host, setHost] = useState<GoodBarberHost>(config.host);
  const [dryRun, setDryRun] = useState(config.dry_run);

  if (!open) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSave({
      webzine_id: webzineId.trim() || null,
      api_key: apiKey.trim() || null,
      host,
      dry_run: dryRun,
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C2A39]/50 p-4 backdrop-blur-xs">
      <div className="gb-card w-full max-w-md overflow-hidden bg-white">
        <div className="flex items-center justify-between border-b border-gb-border px-5 py-4">
          <div className="flex items-center gap-2">
            <Plug className="h-4 w-4 text-gb-primary" />
            <h2 className="font-heading text-base font-bold text-gb-ink">
              Connexion GoodBarber Builder API
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-1.5 text-gb-ink-subtle hover:bg-gb-canvas hover:text-gb-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          {/* Dry-Run switch */}
          <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-gb-border bg-gb-surface-ice-soft p-3">
            <input
              type="checkbox"
              checked={dryRun}
              onChange={(e) => setDryRun(e.target.checked)}
              className="mt-0.5 h-4 w-4 accent-gb-primary"
            />
            <div>
              <p className="text-xs font-bold text-gb-ink">
                Mode Simulation (Dry-Run)
              </p>
              <p className="text-[11px] text-gb-ink-subtle">
                Simule tous les appels Builder API v1 &amp; Undo sans clé API
                réelle.
              </p>
            </div>
          </label>

          {/* Host */}
          <div>
            <label className="block text-xs font-semibold text-gb-ink">
              Plateforme GoodBarber
            </label>
            <div className="mt-1.5 grid grid-cols-2 gap-2">
              {(
                [
                  { id: "classic.goodbarber.dev", label: "Classic" },
                  { id: "commerce.goodbarber.dev", label: "eCommerce" },
                ] as const
              ).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setHost(item.id)}
                  className={`rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                    host === item.id
                      ? "border-gb-primary bg-gb-surface-ice text-gb-primary-dark"
                      : "border-gb-border bg-white text-gb-ink-muted"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {/* Webzine ID */}
          <div>
            <label className="block text-xs font-semibold text-gb-ink">
              Webzine ID
            </label>
            <input
              type="text"
              value={webzineId}
              onChange={(e) => setWebzineId(e.target.value)}
              placeholder="ex: 1234567"
              disabled={dryRun}
              className="mt-1 w-full rounded-xl border border-gb-border bg-gb-canvas px-3 py-2 text-xs text-gb-ink focus:border-gb-primary focus:outline-none disabled:opacity-50"
            />
          </div>

          {/* Bearer API Key */}
          <div>
            <label className="block text-xs font-semibold text-gb-ink">
              Clé API Bearer
            </label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="gb_live_••••••••••••"
              disabled={dryRun}
              className="mt-1 w-full rounded-xl border border-gb-border bg-gb-canvas px-3 py-2 text-xs text-gb-ink focus:border-gb-primary focus:outline-none disabled:opacity-50"
            />
          </div>

          <div className="flex items-center gap-2 text-[11px] text-gb-ink-subtle">
            <ShieldCheck className="h-4 w-4 shrink-0 text-gb-success" />
            <span>
              En-tête Authorization transmis uniquement au backend local, avec
              Idempotency-Key et journal Undo.
            </span>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-gb-border px-4 py-2 text-xs font-semibold text-gb-ink-muted hover:bg-gb-canvas"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="gb-btn-primary px-5 py-2 text-xs font-semibold  shadow-sm hover:brightness-110 disabled:opacity-60"
            >
              {isSaving ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

"use client";

import React from "react";
import {
  Activity,
  CheckCircle2,
  Plug,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import type { GoodBarberConfig, SessionPhase } from "@/types/studio";

interface TopBarProps {
  phase: SessionPhase;
  goodbarberConfig: GoodBarberConfig;
  onOpenConnect: () => void;
  onOpenMetrics: () => void;
  onReset: () => void;
}

const PHASE_STEPS: Array<{ key: SessionPhase; label: string; index: number }> = [
  { key: "idle", label: "Accueil", index: 0 },
  { key: "analyzing", label: "Analyse & Validation", index: 1 },
  { key: "studio", label: "Studio", index: 2 },
  { key: "deployed", label: "Déploiement", index: 3 },
];

function phaseToIndex(phase: SessionPhase): number {
  if (phase === "idle") return 0;
  if (phase === "analyzing" || phase === "awaiting_validation") return 1;
  if (phase === "studio") return 2;
  return 3;
}

export function TopBar({
  phase,
  goodbarberConfig,
  onOpenConnect,
  onOpenMetrics,
  onReset,
}: TopBarProps) {
  const activeIdx = phaseToIndex(phase);

  return (
    <header className="sticky top-0 z-40 w-full border-b border-gb-border bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 sm:px-6">
        {/* Brand */}
        <button
          type="button"
          onClick={onReset}
          className="group flex items-center gap-2.5 text-left focus:outline-none"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-gb-primary to-gb-primary-dark text-white shadow-sm transition-transform group-hover:scale-105">
            <Sparkles className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <div className="flex items-center gap-1.5">
              <span className="font-heading text-base font-bold text-gb-ink">
                Atelier GoodBarber
              </span>
              <span className="rounded-full bg-gb-surface-ice px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-gb-primary-dark">
                AI Studio
              </span>
            </div>
            <p className="hidden text-[11px] text-gb-ink-subtle sm:block">
              Université de Corse × GoodBarber
            </p>
          </div>
        </button>

        {/* Phase stepper */}
        {phase !== "idle" && (
          <nav
            aria-label="Progression"
            className="hidden items-center gap-1.5 rounded-full border border-gb-border bg-gb-canvas px-2 py-1 lg:flex"
          >
            {PHASE_STEPS.map((step) => {
              const isDone = activeIdx > step.index;
              const isCurrent = activeIdx === step.index;
              return (
                <div
                  key={step.key}
                  className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                    isCurrent
                      ? "bg-white text-gb-ink shadow-xs"
                      : isDone
                        ? "text-gb-success"
                        : "text-gb-ink-subtle"
                  }`}
                >
                  {isDone ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-gb-success" />
                  ) : (
                    <span
                      className={`h-2 w-2 rounded-full ${
                        isCurrent ? "bg-gb-primary" : "bg-gb-border"
                      }`}
                    />
                  )}
                  <span>{step.label}</span>
                </div>
              );
            })}
          </nav>
        )}

        {/* Right actions */}
        <div className="flex items-center gap-2">
          {phase !== "idle" && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex items-center gap-1.5 rounded-xl border border-gb-border bg-white px-3 py-2 text-xs font-medium text-gb-ink-muted transition hover:border-gb-primary/40 hover:text-gb-ink"
              title="Nouvelle session"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Nouvelle app</span>
            </button>
          )}

          <button
            type="button"
            onClick={onOpenConnect}
            className={`inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
              goodbarberConfig.connected && !goodbarberConfig.dry_run
                ? "border-gb-success/30 bg-gb-success/10 text-gb-success hover:bg-gb-success/15"
                : "border-gb-border bg-gb-surface-ice-soft text-gb-primary-dark hover:border-gb-primary/40"
            }`}
          >
            <Plug className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">
              {goodbarberConfig.connected && !goodbarberConfig.dry_run
                ? `Live · ${goodbarberConfig.webzine_id || "Connecté"}`
                : "GoodBarber · Dry-Run"}
            </span>
          </button>

          <button
            type="button"
            onClick={onOpenMetrics}
            className="inline-flex items-center gap-1.5 rounded-xl border border-gb-border bg-white px-3 py-2 text-xs font-medium text-gb-ink-muted transition hover:border-gb-ai/40 hover:text-gb-ai"
          >
            <Activity className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Métriques</span>
          </button>
        </div>
      </div>
    </header>
  );
}

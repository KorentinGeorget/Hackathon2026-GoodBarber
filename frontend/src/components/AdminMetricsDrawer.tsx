"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  Clock,
  Coins,
  Loader2,
  RefreshCw,
  Sparkles,
  X,
} from "lucide-react";
import { getAdminMetrics } from "@/lib/api";
import type { AdminMetrics } from "@/types/studio";

interface AdminMetricsDrawerProps {
  open: boolean;
  onClose: () => void;
}

export function AdminMetricsDrawer({ open, onClose }: AdminMetricsDrawerProps) {
  const [metrics, setMetrics] = useState<AdminMetrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMetrics = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getAdminMetrics();
      setMetrics(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de charger les métriques."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) {
      void loadMetrics();
    }
  }, [open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#1C2A39]/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-gb-border px-5 py-4">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-gb-ai" />
            <h2 className="font-heading text-base font-bold text-gb-ink">
              Supervision &amp; Coûts IA
            </h2>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={loadMetrics}
              className="rounded-lg p-1.5 text-gb-ink-subtle hover:bg-gb-canvas hover:text-gb-ink"
              title="Actualiser"
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-gb-ink-subtle hover:bg-gb-canvas hover:text-gb-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {loading && !metrics && (
            <div className="flex items-center justify-center py-12 text-xs text-gb-ink-subtle">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-gb-primary" />
              Chargement des métriques…
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-gb-alert/30 bg-gb-alert-bg p-3 text-xs text-gb-alert">
              {error}
            </div>
          )}

          {metrics && (
            <div className="space-y-5">
              {/* KPI Grid */}
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3">
                  <p className="text-[10px] font-semibold uppercase text-gb-ink-subtle">
                    Sessions
                  </p>
                  <p className="mt-1 font-heading text-xl font-bold text-gb-ink">
                    {metrics.total_sessions}
                  </p>
                </div>
                <div className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3">
                  <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
                    <Clock className="h-3 w-3 text-gb-primary" /> Temps moyen
                  </p>
                  <p className="mt-1 font-heading text-xl font-bold text-gb-ink">
                    {(metrics.avg_duration_ms / 1000).toFixed(1)} s
                  </p>
                </div>
                <div className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3">
                  <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
                    <Sparkles className="h-3 w-3 text-gb-ai" /> Tokens cumulés
                  </p>
                  <p className="mt-1 font-heading text-lg font-bold text-gb-ink">
                    {(
                      metrics.total_input_tokens + metrics.total_output_tokens
                    ).toLocaleString("fr-FR")}
                  </p>
                </div>
                <div className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3">
                  <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
                    <Coins className="h-3 w-3 text-gb-success" /> Coût total
                  </p>
                  <p className="mt-1 font-heading text-lg font-bold text-gb-ink">
                    {metrics.total_cost_eur.toFixed(4)} €
                  </p>
                </div>
              </div>

              {/* Recent Operations */}
              <div>
                <h3 className="font-heading text-xs font-bold uppercase tracking-wider text-gb-ink-subtle">
                  Journal GoodBarber ({metrics.recent_operations.length})
                </h3>
                <div className="mt-2 space-y-2">
                  {metrics.recent_operations.map((op) => (
                    <div
                      key={op.operation_id}
                      className="rounded-xl border border-gb-border bg-white p-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-gb-ink">
                          {op.label}
                        </span>
                        <span className="rounded-full bg-gb-surface-ice px-2 py-0.5 text-[10px] font-semibold text-gb-primary-dark">
                          {op.status}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-gb-ink-subtle">
                        {op.detail}
                      </p>
                    </div>
                  ))}
                  {metrics.recent_operations.length === 0 && (
                    <p className="text-xs text-gb-ink-subtle">
                      Aucune opération enregistrée.
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

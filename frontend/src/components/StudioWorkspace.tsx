"use client";

import React, { useRef, useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  Coins,
  Compass,
  Edit3,
  Loader2,
  Mic,
  Palette,
  Radar,
  Rocket,
  Send,
  ShieldCheck,
  Sparkles,
  Sun,
  Snowflake,
  Undo2,
  X,
} from "lucide-react";
import type { FactOrigin, SeasonMode, SessionState } from "@/types/studio";
import type { ChatPayload, ResolvePayload } from "@/lib/api";

interface StudioWorkspaceProps {
  session: SessionState;
  isBusy: boolean;
  onResolve: (payload: ResolvePayload) => void;
  onDeploy: () => void;
  onUndo: (journalId: string) => void;
  onSendChat: (payload: ChatPayload) => void;
  onOpenLaunchKit: () => void;
  onOpenConnect: () => void;
}

const ORIGIN_BADGE: Record<
  FactOrigin,
  { label: string; className: string }
> = {
  collected: {
    label: "Collecté",
    className: "bg-gb-success/10 text-gb-success border-gb-success/25",
  },
  generated: {
    label: "Généré IA",
    className: "bg-gb-ai/10 text-gb-ai border-gb-ai/25",
  },
  validated: {
    label: "Validé client",
    className: "bg-gb-surface-ice text-gb-primary-dark border-gb-primary/30",
  },
};

export function StudioWorkspace({
  session,
  isBusy,
  onResolve,
  onDeploy,
  onUndo,
  onSendChat,
  onOpenLaunchKit,
  onOpenConnect,
}: StudioWorkspaceProps) {
  const [viewMode, setViewMode] = useState<"simple" | "expert">("simple");
  const [editingFactId, setEditingFactId] = useState<string | null>(null);
  const [editingValue, setEditingValue] = useState("");
  const [chatInput, setChatInput] = useState("");
  const [isListening, setIsListening] = useState(false);

  const recognitionRef = useRef<{ stop: () => void } | null>(null);

  const blueprint = session.blueprint;
  if (!blueprint) return null;

  const handleSeasonToggle = (season: SeasonMode) => {
    if (season !== session.active_season) {
      onResolve({ active_season: season });
    }
  };

  const handleSaveFact = (factId: string) => {
    const trimmed = editingValue.trim();
    if (!trimmed) return;
    onResolve({ fact_updates: { [factId]: trimmed } });
    setEditingFactId(null);
  };

  const handleChatSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const msg = chatInput.trim();
    if (!msg) return;
    setChatInput("");
    onSendChat({ message: msg });
  };

  const handleVoiceChat = () => {
    if (isListening) {
      recognitionRef.current?.stop();
      setIsListening(false);
      return;
    }
    const w = window as unknown as {
      SpeechRecognition?: new () => {
        lang: string;
        onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onend: () => void;
        start: () => void;
        stop: () => void;
      };
      webkitSpeechRecognition?: new () => {
        lang: string;
        onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onend: () => void;
        start: () => void;
        stop: () => void;
      };
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = "fr-FR";
    rec.onresult = (e) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setChatInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    rec.onend = () => setIsListening(false);
    recognitionRef.current = rec;
    setIsListening(true);
    rec.start();
  };

  return (
    <div className="space-y-4">
      {/* Header Bar: View Mode + Season Mode + Launch Kit */}
      <div className="gb-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          {/* Simple / Expert toggle */}
          <div className="inline-flex rounded-xl border border-gb-border bg-gb-canvas p-1">
            <button
              type="button"
              onClick={() => setViewMode("simple")}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                viewMode === "simple"
                  ? "bg-white text-gb-ink shadow-xs"
                  : "text-gb-ink-subtle hover:text-gb-ink"
              }`}
            >
              Vue Simple
            </button>
            <button
              type="button"
              onClick={() => setViewMode("expert")}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                viewMode === "expert"
                  ? "bg-white text-gb-primary-dark shadow-xs"
                  : "text-gb-ink-subtle hover:text-gb-ink"
              }`}
            >
              Mode Expert / Agence
            </button>
          </div>

          {/* Season Mode toggle */}
          <div className="inline-flex rounded-xl border border-gb-border bg-gb-canvas p-1">
            <button
              type="button"
              onClick={() => handleSeasonToggle("high")}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                session.active_season === "high"
                  ? "bg-gb-warn-bg text-gb-ink shadow-xs"
                  : "text-gb-ink-subtle hover:text-gb-ink"
              }`}
            >
              <Sun className="h-3.5 w-3.5 text-gb-warn" />
              <span>Haute Saison</span>
            </button>
            <button
              type="button"
              onClick={() => handleSeasonToggle("low")}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                session.active_season === "low"
                  ? "bg-gb-surface-ice text-gb-primary-dark shadow-xs"
                  : "text-gb-ink-subtle hover:text-gb-ink"
              }`}
            >
              <Snowflake className="h-3.5 w-3.5 text-gb-primary" />
              <span>Basse Saison</span>
            </button>
          </div>
        </div>

        <button
          type="button"
          onClick={onOpenLaunchKit}
          className="inline-flex items-center gap-2 rounded-xl border border-gb-primary/30 bg-gb-surface-ice-soft px-3.5 py-2 text-xs font-semibold text-gb-primary-dark transition hover:bg-gb-surface-ice"
        >
          <Sparkles className="h-3.5 w-3.5 text-gb-ai" />
          <span>Kit de lancement</span>
        </button>
      </div>

      {/* Telemetry Strip */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <div className="gb-card px-3.5 py-2.5">
          <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
            <Clock className="h-3 w-3 text-gb-primary" /> Temps
          </p>
          <p className="mt-0.5 font-heading text-sm font-bold text-gb-ink">
            {(session.telemetry.generation_duration_ms / 1000).toFixed(1)} s
          </p>
        </div>
        <div className="gb-card px-3.5 py-2.5">
          <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
            <Sparkles className="h-3 w-3 text-gb-ai" /> Tokens
          </p>
          <p className="mt-0.5 font-heading text-sm font-bold text-gb-ink">
            {(
              session.telemetry.total_input_tokens +
              session.telemetry.total_output_tokens
            ).toLocaleString("fr-FR")}
          </p>
        </div>
        <div className="gb-card px-3.5 py-2.5">
          <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
            <Coins className="h-3 w-3 text-gb-success" /> Coût estimé
          </p>
          <p className="mt-0.5 font-heading text-sm font-bold text-gb-ink">
            {session.telemetry.estimated_cost_eur.toFixed(4)} €
          </p>
        </div>
        <div className="gb-card px-3.5 py-2.5">
          <p className="flex items-center gap-1 text-[10px] font-semibold uppercase text-gb-ink-subtle">
            <ShieldCheck className="h-3 w-3 text-gb-primary-dark" /> Moteur IA
          </p>
          <p className="mt-0.5 font-heading text-sm font-bold text-gb-ink">
            {session.telemetry.gemini_mode === "live"
              ? "Gemini Live"
              : "Mode Démo"}
          </p>
        </div>
      </div>

      {/* Palettes Switcher */}
      <section className="gb-card p-4">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 font-heading text-sm font-bold text-gb-ink">
            <Palette className="h-4 w-4 text-gb-primary" />
            Identité visuelle WCAG
          </h3>
          <span className="text-[11px] text-gb-ink-subtle">
            {blueprint.palettes.length} ambiances
          </span>
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          {blueprint.palettes.map((pal) => {
            const active = pal.id === blueprint.selected_palette_id;
            return (
              <button
                key={pal.id}
                type="button"
                disabled={isBusy}
                onClick={() => onResolve({ selected_palette_id: pal.id })}
                className={`rounded-xl border p-2.5 text-left transition ${
                  active
                    ? "border-gb-primary bg-gb-surface-ice-soft"
                    : "border-gb-border bg-white hover:border-gb-primary/40"
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex gap-1">
                    <span
                      className="h-3.5 w-3.5 rounded-full"
                      style={{ backgroundColor: pal.primary }}
                    />
                    <span
                      className="h-3.5 w-3.5 rounded-full"
                      style={{ backgroundColor: pal.accent }}
                    />
                    <span
                      className="h-3.5 w-3.5 rounded-full"
                      style={{ backgroundColor: pal.text_primary }}
                    />
                  </div>
                  <span className="text-[10px] font-bold text-gb-success">
                    {pal.wcag_level}
                  </span>
                </div>
                <p className="mt-1.5 text-xs font-bold text-gb-ink">
                  {pal.name}
                </p>
              </button>
            );
          })}
        </div>
      </section>

      {/* Facts & Inline Editing (Collecté / Généré IA / Validé client) */}
      <section className="gb-card p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-heading text-sm font-bold text-gb-ink">
            Fiche d&apos;identité &amp; Traçabilité des données
          </h3>
          <div className="flex items-center gap-1.5 text-[10px] font-semibold">
            <span className="rounded-full border border-gb-success/25 bg-gb-success/10 px-2 py-0.5 text-gb-success">
              Collecté
            </span>
            <span className="rounded-full border border-gb-ai/25 bg-gb-ai/10 px-2 py-0.5 text-gb-ai">
              Généré IA
            </span>
            <span className="rounded-full border border-gb-primary/30 bg-gb-surface-ice px-2 py-0.5 text-gb-primary-dark">
              Validé client
            </span>
          </div>
        </div>

        <div className="mt-3 divide-y divide-gb-border">
          {blueprint.facts.map((fact) => {
            const badge = ORIGIN_BADGE[fact.origin] || ORIGIN_BADGE.collected;
            const isEditing = editingFactId === fact.id;
            return (
              <div
                key={fact.id}
                className="flex flex-col gap-2 py-2.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-gb-ink">
                      {fact.label}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.className}`}
                    >
                      {badge.label}
                    </span>
                    {viewMode === "expert" && (
                      <span className="text-[10px] text-gb-ink-subtle">
                        {fact.source} · {Math.round(fact.confidence * 100)}%
                      </span>
                    )}
                  </div>

                  {isEditing ? (
                    <div className="mt-1.5 flex items-center gap-1.5">
                      <input
                        type="text"
                        value={editingValue}
                        onChange={(e) => setEditingValue(e.target.value)}
                        className="flex-1 rounded-lg border border-gb-primary bg-white px-2.5 py-1 text-xs text-gb-ink focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={() => handleSaveFact(fact.id)}
                        className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-gb-success text-white"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingFactId(null)}
                        className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-gb-canvas text-gb-ink-muted"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : (
                    <p className="mt-0.5 text-xs text-gb-ink-muted">
                      {fact.value}
                    </p>
                  )}
                </div>

                {!isEditing && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingFactId(fact.id);
                      setEditingValue(fact.value);
                    }}
                    className="inline-flex items-center gap-1 self-start rounded-lg border border-gb-border px-2.5 py-1 text-[11px] font-medium text-gb-ink-subtle transition hover:border-gb-primary/40 hover:text-gb-primary sm:self-center"
                  >
                    <Edit3 className="h-3 w-3" />
                    <span>Éditer</span>
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Expert / Agency Extra Panels: Open Data Corsica & Competitor Radar */}
      {viewMode === "expert" && (
        <div className="grid gap-4 lg:grid-cols-2">
          {/* Open Data Corsica */}
          <section className="gb-card p-4">
            <h3 className="flex items-center gap-2 font-heading text-sm font-bold text-gb-ink">
              <Compass className="h-4 w-4 text-gb-success" />
              Open Data Corsica (data.corsica)
            </h3>
            <div className="mt-3 space-y-2">
              {blueprint.open_data_highlights.map((item, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3"
                >
                  <span className="rounded-full bg-gb-success/10 px-2 py-0.5 text-[10px] font-semibold text-gb-success">
                    {item.badge}
                  </span>
                  <p className="mt-1 text-xs font-semibold text-gb-ink">
                    {item.dataset}
                  </p>
                  <p className="mt-0.5 text-[11px] text-gb-ink-muted">
                    {item.detail}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* Competitor Radar */}
          <section className="gb-card p-4">
            <h3 className="flex items-center gap-2 font-heading text-sm font-bold text-gb-ink">
              <Radar className="h-4 w-4 text-gb-primary-dark" />
              Radar concurrentiel local
            </h3>
            <div className="mt-3 space-y-2">
              {blueprint.competitor_radar.map((comp) => (
                <div
                  key={comp.name}
                  className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-bold text-gb-ink">{comp.name}</p>
                    <span className="text-[11px] font-semibold text-gb-ink-subtle">
                      {comp.distance_km} km · ★ {comp.rating}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-gb-primary-dark">
                    Opportunité : {comp.gap_opportunity}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {/* Phase 3: GoodBarber Deployment + Journal + Undo */}
      <section className="gb-card border-gb-primary/30 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 font-heading text-sm font-bold text-gb-ink">
              <Rocket className="h-4 w-4 text-gb-primary" />
              Déploiement GoodBarber Builder API v1
            </h3>
            <p className="mt-0.5 text-xs text-gb-ink-subtle">
              Mode actuel :{" "}
              <strong className="text-gb-ink">
                {session.goodbarber_config.dry_run
                  ? "Simulation Dry-Run"
                  : `Live (${session.goodbarber_config.host})`}
              </strong>
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onOpenConnect}
              className="rounded-xl border border-gb-border bg-white px-3 py-2 text-xs font-semibold text-gb-ink-muted hover:border-gb-primary/40 hover:text-gb-ink"
            >
              Configurer
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={onDeploy}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-gb-primary to-gb-primary-dark px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:brightness-110 disabled:opacity-60"
            >
              {isBusy ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Rocket className="h-3.5 w-3.5" />
              )}
              <span>Créer dans GoodBarber</span>
            </button>
          </div>
        </div>

        {/* Operations Journal */}
        {session.deploy_operations.length > 0 && (
          <div className="mt-3 space-y-2 border-t border-gb-border pt-3">
            {session.deploy_operations.map((op) => (
              <div
                key={op.operation_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-gb-canvas px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2">
                  <CheckCircle2
                    className={`h-4 w-4 shrink-0 ${
                      op.status === "completed"
                        ? "text-gb-success"
                        : op.status === "undone"
                          ? "text-gb-ink-subtle"
                          : "text-gb-alert"
                    }`}
                  />
                  <div>
                    <p className="font-semibold text-gb-ink">
                      {op.label}{" "}
                      {op.dry_run && (
                        <span className="ml-1 rounded bg-gb-surface-ice px-1.5 py-0.5 text-[10px] font-medium text-gb-primary-dark">
                          Dry-Run
                        </span>
                      )}
                    </p>
                    <p className="text-[11px] text-gb-ink-subtle">
                      {op.detail} · HTTP {op.http_status}
                    </p>
                  </div>
                </div>

                {op.status === "completed" ? (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => onUndo(op.journal_id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-gb-border bg-white px-2.5 py-1 text-[11px] font-semibold text-gb-ink-muted hover:border-gb-alert hover:text-gb-alert"
                  >
                    <Undo2 className="h-3 w-3" />
                    <span>Annuler (Undo)</span>
                  </button>
                ) : (
                  <span className="text-[11px] font-semibold text-gb-ink-subtle">
                    {op.status === "undone" ? "Annulé" : "Échec"}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* MCP v2 Chat: "Modifier mon app" */}
      <section className="gb-card p-4">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 font-heading text-sm font-bold text-gb-ink">
            <Sparkles className="h-4 w-4 text-gb-ai" />
            Modifier mon app (GoodBarber MCP v2)
          </h3>
          <span className="text-[11px] text-gb-ink-subtle">
            Pilotage texte ou voix
          </span>
        </div>

        {/* History */}
        {session.chat_history.length > 0 && (
          <div className="mt-3 max-h-64 space-y-2.5 overflow-y-auto pr-1">
            {session.chat_history.map((msg) => (
              <div
                key={msg.id}
                className={`rounded-2xl p-3 text-xs ${
                  msg.role === "user"
                    ? "ml-8 bg-gb-surface-ice text-gb-ink"
                    : "mr-8 border border-gb-border bg-gb-canvas/70 text-gb-ink"
                }`}
              >
                <p className="leading-relaxed">{msg.content}</p>

                {msg.proposed_action && (
                  <div className="mt-2.5 rounded-xl border border-gb-border bg-white p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-gb-ink">
                        {msg.proposed_action.summary}
                      </span>
                      {msg.proposed_action.irreversible && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-gb-alert-bg px-2 py-0.5 text-[10px] font-semibold text-gb-alert">
                          <AlertTriangle className="h-3 w-3" />
                          Irréversible
                        </span>
                      )}
                    </div>

                    {msg.proposed_action.status === "pending_confirmation" ? (
                      <div className="mt-2 flex items-center gap-2">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() =>
                            onSendChat({
                              message: "Confirmer l'action",
                              confirm_action_id: msg.proposed_action?.action_id,
                            })
                          }
                          className="rounded-lg bg-gb-primary px-3 py-1 text-[11px] font-semibold text-white hover:bg-gb-primary-dark"
                        >
                          Confirmer
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() =>
                            onSendChat({
                              message: "Annuler l'action",
                              cancel_action_id: msg.proposed_action?.action_id,
                            })
                          }
                          className="rounded-lg border border-gb-border px-3 py-1 text-[11px] font-semibold text-gb-ink-muted hover:bg-gb-canvas"
                        >
                          Annuler
                        </button>
                      </div>
                    ) : (
                      <p className="mt-1 text-[10px] font-semibold text-gb-success">
                        Statut :{" "}
                        {msg.proposed_action.status === "executed"
                          ? "Exécuté"
                          : "Annulé"}
                      </p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleChatSubmit} className="mt-3 flex items-center gap-2">
          <input
            type="text"
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            disabled={isBusy}
            placeholder="Ex: Ajoute une section Événements ou envoie un push d'ouverture…"
            className="flex-1 rounded-xl border border-gb-border bg-gb-canvas px-3.5 py-2 text-xs text-gb-ink placeholder:text-gb-ink-subtle focus:border-gb-primary focus:outline-none"
          />
          <button
            type="button"
            onClick={handleVoiceChat}
            title="Dicter une modification"
            className={`inline-flex h-9 w-9 items-center justify-center rounded-xl border transition ${
              isListening
                ? "animate-pulse border-gb-alert bg-gb-alert-bg text-gb-alert"
                : "border-gb-border bg-white text-gb-ink-muted hover:text-gb-primary"
            }`}
          >
            <Mic className="h-4 w-4" />
          </button>
          <button
            type="submit"
            disabled={isBusy || !chatInput.trim()}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-gb-ink px-3.5 text-xs font-semibold text-white transition hover:bg-gb-primary-dark disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            <span>Envoyer</span>
          </button>
        </form>
      </section>
    </div>
  );
}

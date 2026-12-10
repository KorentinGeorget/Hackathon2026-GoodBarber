"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Check,
  ExternalLink,
  Loader2,
  Mic,
  Pencil,
  Send,
  Square,
  X,
} from "lucide-react";
import type {
  ColorPalette6,
  RegenerateTarget,
  SessionState,
} from "@/types/studio";
import type { ResolvePayload } from "@/lib/api";

interface StepCommonProps {
  session: SessionState;
  isBusy: boolean;
  onResolve: (payload: ResolvePayload) => void;
  onRegenerate: (target: RegenerateTarget, instruction?: string) => void;
}

/* ============================================================================
 * Shared building blocks
 * ========================================================================== */

function PanelShell({
  title,
  subtitle,
  aside,
  children,
}: {
  title: string;
  subtitle?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="no-scrollbar h-full overflow-y-auto">
      <div className="flex flex-col gap-6 pt-10 pb-8 pr-1">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-xl">
            <h2 className="font-heading text-[34px] leading-[1.1] font-extrabold tracking-tight text-gb-ink lg:text-[38px]">
              {title}
            </h2>
            {subtitle && (
              <p className="mt-2 text-base leading-relaxed text-gb-ink-muted">{subtitle}</p>
            )}
          </div>
          {aside}
        </header>
        {children}
      </div>
    </div>
  );
}

function Card({
  className = "",
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={`rounded-2xl border border-gb-border bg-white ${className}`}>
      {children}
    </div>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return <h3 className="text-sm font-semibold text-gb-ink">{children}</h3>;
}

// "Ask for a change" card: free text sent to the AI.
function RequestBar({
  isBusy,
  placeholder,
  onSubmit,
  inputRef,
}: {
  isBusy: boolean;
  placeholder: string;
  onSubmit: (instruction: string) => void;
  inputRef?: React.RefObject<HTMLInputElement | null>;
}) {
  const [text, setText] = useState("");
  return (
    <Card className="p-5">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!text.trim()) return;
          onSubmit(text.trim());
          setText("");
        }}
      >
        <label htmlFor="request-bar" className="text-sm font-semibold text-gb-ink">
          Demander une modification
        </label>
        <div className="mt-3 flex gap-2">
          <input
            id="request-bar"
            ref={inputRef}
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            disabled={isBusy}
            placeholder={placeholder}
            className="min-w-0 flex-1 rounded-xl border border-gb-border bg-[#FCFAF8] px-4 py-2.5 text-[15px] text-gb-ink placeholder:text-gb-ink-subtle focus:border-gb-ink/40 focus:bg-white focus:outline-none"
          />
          <button
            type="submit"
            disabled={isBusy || !text.trim()}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl border border-gb-border bg-white px-5 text-[15px] font-semibold text-gb-ink transition-colors hover:border-gb-ink/40 disabled:opacity-50"
          >
            {isBusy && <Loader2 className="h-4 w-4 animate-spin" />}
            Appliquer
          </button>
        </div>
      </form>
    </Card>
  );
}

/* ============================================================================
 * STEP 1: Analysis
 * ========================================================================== */
export function StepAnalysisPanel({ session }: { session: SessionState }) {
  const steps = session.timeline;
  const name = session.osint_bundle?.business_name;

  return (
    <PanelShell
      title={name ? `Analyse de ${name}` : "Analyse en cours"}
      subtitle="Nous rassemblons vos informations publiques et vérifions chaque source avant de préparer votre app."
    >
      <Card className="divide-y divide-gb-border">
        {steps.map((s) => (
          <div key={s.id} className="flex items-start gap-4 px-5 py-4">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center">
              {s.status === "done" ? (
                <Check className="h-5 w-5 text-gb-success-text" strokeWidth={2.5} />
              ) : s.status === "warning" ? (
                <AlertTriangle className="h-5 w-5 text-gb-warn-text" />
              ) : (
                <Loader2 className="h-5 w-5 animate-spin text-gb-ink-subtle" />
              )}
            </span>
            <div className="min-w-0">
              <p className="text-[15px] font-semibold text-gb-ink">{s.label}</p>
              <p className="mt-0.5 text-sm text-gb-ink-muted">{s.detail}</p>
            </div>
          </div>
        ))}
        {steps.length === 0 && (
          <div className="flex items-center gap-4 px-5 py-4">
            <Loader2 className="h-5 w-5 animate-spin text-gb-ink-subtle" />
            <p className="text-[15px] text-gb-ink-muted">Démarrage de l&apos;analyse…</p>
          </div>
        )}
      </Card>
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 2: Verification
 * ========================================================================== */
export function StepVerificationPanel({
  session,
  isBusy,
  onResolve,
  onRegenerate,
}: StepCommonProps) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [editingFactId, setEditingFactId] = useState<string | null>(null);
  const [editingValue, setEditingValue] = useState("");

  const { contradictions, interview_questions, blueprint } = session;
  const hasQuestions = contradictions.length > 0 || interview_questions.length > 0;

  return (
    <PanelShell
      title="Vos informations"
      subtitle="Voici ce que nous avons trouvé. Corrigez ce qui doit l'être, tout reste modifiable."
    >
      {hasQuestions && (
        <div className="space-y-3">
          <SectionLabel>À confirmer</SectionLabel>
          {contradictions.map((c) => (
            <Card key={c.id} className="p-5">
              <p className="text-[15px] font-semibold text-gb-ink">{c.label}</p>
              <p className="mt-1 text-sm text-gb-ink-muted">{c.description}</p>
              <div role="radiogroup" aria-label={c.label} className="mt-4 grid gap-2.5 sm:grid-cols-2">
                {c.options.map((opt) => {
                  const chosen = c.chosen_option_id === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      role="radio"
                      aria-checked={chosen}
                      disabled={isBusy}
                      onClick={() => onResolve({ contradiction_resolutions: { [c.id]: opt.id } })}
                      className={`flex items-start gap-3 rounded-xl border p-3.5 text-left transition-colors duration-150 disabled:opacity-60 ${
                        chosen
                          ? "border-gb-coral-text bg-[#FFF7F6]"
                          : "border-gb-border hover:border-gb-ink/30"
                      }`}
                    >
                      <Radio checked={chosen} />
                      <span>
                        <span className="block text-[15px] font-semibold text-gb-ink">{opt.value}</span>
                        <span className="mt-0.5 block text-xs text-gb-ink-subtle">{opt.source}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
            </Card>
          ))}

          {interview_questions.map((q) => (
            <Card key={q.id} className="p-5">
              <p className="text-[15px] font-semibold text-gb-ink">{q.question}</p>
              {q.quick_options.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {q.quick_options.map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      disabled={isBusy}
                      onClick={() => onResolve({ interview_answers: { [q.id]: opt } })}
                      className={`rounded-xl border px-3.5 py-2 text-sm transition-colors duration-150 ${
                        q.answer === opt
                          ? "border-gb-coral-text bg-[#FFF7F6] font-semibold text-gb-ink"
                          : "border-gb-border text-gb-ink-muted hover:border-gb-ink/30 hover:text-gb-ink"
                      }`}
                    >
                      {opt}
                    </button>
                  ))}
                </div>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const val = (answers[q.id] ?? q.answer ?? "").trim();
                  if (val) onResolve({ interview_answers: { [q.id]: val } });
                }}
                className="mt-3 flex gap-2"
              >
                <input
                  type="text"
                  value={answers[q.id] ?? q.answer ?? ""}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                  aria-label={q.question}
                  placeholder={q.placeholder}
                  className="min-w-0 flex-1 rounded-xl border border-gb-border bg-[#FCFAF8] px-4 py-2.5 text-sm text-gb-ink focus:border-gb-ink/40 focus:bg-white focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={isBusy}
                  className="rounded-xl border border-gb-border bg-white px-4 text-sm font-semibold text-gb-ink hover:border-gb-ink/40 disabled:opacity-50"
                >
                  {q.answered ? "Modifier" : "Valider"}
                </button>
              </form>
            </Card>
          ))}
        </div>
      )}

      {blueprint && (
        <div className="space-y-3">
          <SectionLabel>Ce qui apparaîtra dans l&apos;app</SectionLabel>
          <Card className="divide-y divide-gb-border">
            <div className="flex items-center gap-3 px-5 py-4">
              <div className="min-w-0 flex-1">
                <p className="text-xs text-gb-ink-subtle">Accroche</p>
                <p className="mt-0.5 text-[15px] text-gb-ink">{blueprint.tagline}</p>
              </div>
              <button
                type="button"
                disabled={isBusy}
                onClick={() => onRegenerate("identity")}
                className="shrink-0 text-sm font-semibold text-gb-coral-text hover:underline disabled:opacity-50"
              >
                {isBusy ? "…" : "Autre proposition"}
              </button>
            </div>
            {blueprint.facts.map((fact) => {
              const isEditing = editingFactId === fact.id;
              return (
                <div key={fact.id} className="flex items-center gap-3 px-5 py-4">
                  <div className="min-w-0 flex-1">
                    <p className="text-xs text-gb-ink-subtle">{fact.label}</p>
                    {isEditing ? (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          if (editingValue.trim()) {
                            onResolve({ fact_updates: { [fact.id]: editingValue.trim() } });
                          }
                          setEditingFactId(null);
                        }}
                        className="mt-1.5 flex items-center gap-1.5"
                      >
                        <input
                          type="text"
                          autoFocus
                          value={editingValue}
                          onChange={(e) => setEditingValue(e.target.value)}
                          aria-label={fact.label}
                          className="min-w-0 flex-1 rounded-lg border border-gb-ink/30 bg-white px-3 py-1.5 text-sm text-gb-ink focus:outline-none"
                        />
                        <IconButton label="Enregistrer" type="submit">
                          <Check className="h-4 w-4" />
                        </IconButton>
                        <IconButton label="Annuler" onClick={() => setEditingFactId(null)}>
                          <X className="h-4 w-4" />
                        </IconButton>
                      </form>
                    ) : (
                      <p className="mt-0.5 text-[15px] text-gb-ink">{fact.value}</p>
                    )}
                  </div>
                  {!isEditing && (
                    <IconButton
                      label={`Modifier ${fact.label}`}
                      onClick={() => {
                        setEditingFactId(fact.id);
                        setEditingValue(fact.value);
                      }}
                    >
                      <Pencil className="h-4 w-4" />
                    </IconButton>
                  )}
                </div>
              );
            })}
          </Card>
        </div>
      )}
    </PanelShell>
  );
}

function Radio({ checked }: { checked: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 ${
        checked ? "border-gb-coral-text" : "border-gb-border"
      }`}
    >
      {checked && <span className="h-2.5 w-2.5 rounded-full bg-gb-coral-text" />}
    </span>
  );
}

function IconButton({
  label,
  onClick,
  type = "button",
  children,
}: {
  label: string;
  onClick?: () => void;
  type?: "button" | "submit";
  children: React.ReactNode;
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      aria-label={label}
      title={label}
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-gb-ink-muted transition-colors hover:bg-[#F1ECE6] hover:text-gb-ink"
    >
      {children}
    </button>
  );
}

/* ============================================================================
 * STEP 3: Visual identity
 * ========================================================================== */
function PaletteCard({
  pal,
  selected,
  disabled,
  onSelect,
}: {
  pal: ColorPalette6;
  selected: boolean;
  disabled: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      disabled={disabled}
      onClick={onSelect}
      className={`overflow-hidden rounded-2xl border-2 bg-white text-left transition-colors duration-150 disabled:opacity-60 ${
        selected ? "border-gb-coral-text" : "border-gb-border hover:border-gb-ink/25"
      }`}
    >
      <div className="flex h-16">
        {[pal.primary, pal.primary_dark, pal.accent, pal.background, pal.text_primary].map((hex, i) => (
          <span key={i} className="flex-1" style={{ backgroundColor: hex }} />
        ))}
      </div>
      <div className="p-4">
        <div className="flex items-start justify-between gap-2">
          <p className="font-heading text-[17px] font-bold text-gb-ink">{pal.name}</p>
          <Radio checked={selected} />
        </div>
        <p className="mt-1 text-sm text-gb-ink-muted">{pal.mood_tagline}</p>
      </div>
    </button>
  );
}

export function StepApproachPanel({ session, isBusy, onResolve, onRegenerate }: StepCommonProps) {
  const saved = session.approach ?? "";
  const [text, setText] = useState(saved);
  const [dirty, setDirty] = useState(false);
  const [tab, setTab] = useState<"consignes" | "couleurs">("consignes");
  const blueprint = session.blueprint;

  // Follow the server text until the user starts editing.
  useEffect(() => {
    if (!dirty) setText(saved);
  }, [saved, dirty]);

  if (!blueprint) return null;

  const activePalette =
    blueprint.palettes.find((p) => p.id === blueprint.selected_palette_id) ?? blueprint.palettes[0];

  const save = () => {
    if (dirty && text.trim()) onResolve({ approach: text.trim() });
    setDirty(false);
  };

  return (
    <PanelShell
      title="Votre approche"
      subtitle="Ajustez les consignes ou choisissez l'ambiance visuelle que l'IA appliquera dans GoodBarber."
      aside={
        <div
          role="tablist"
          aria-label="Vue de l'approche"
          className="inline-flex rounded-full bg-[#F1ECE6] p-1"
        >
          <button
            type="button"
            role="tab"
            aria-selected={tab === "consignes"}
            onClick={() => setTab("consignes")}
            className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors ${
              tab === "consignes"
                ? "bg-white text-gb-ink shadow-xs"
                : "text-gb-ink-muted hover:text-gb-ink"
            }`}
          >
            Consignes
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "couleurs"}
            onClick={() => setTab("couleurs")}
            className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-semibold transition-colors ${
              tab === "couleurs"
                ? "bg-white text-gb-ink shadow-xs"
                : "text-gb-ink-muted hover:text-gb-ink"
            }`}
          >
            {activePalette && (
              <span
                aria-hidden="true"
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: activePalette.primary }}
              />
            )}
            Couleurs &amp; style
          </button>
        </div>
      }
    >
      {tab === "consignes" ? (
        <Card className="p-5">
          <label htmlFor="approach" className="text-sm font-semibold text-gb-ink">
            Consignes pour l&apos;IA
          </label>
          <textarea
            id="approach"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setDirty(true);
            }}
            onBlur={save}
            rows={10}
            className="mt-3 block w-full resize-y rounded-xl border border-gb-border bg-[#FCFAF8] px-4 py-3 text-[15px] leading-relaxed text-gb-ink focus:border-gb-ink/40 focus:bg-white focus:outline-none"
          />
          <div className="mt-3 flex items-center justify-between gap-3">
            <p className="text-sm text-gb-ink-subtle">
              {dirty ? "Modifications non enregistrées" : "Enregistré"}
            </p>
            <button
              type="button"
              disabled={!dirty || isBusy}
              onClick={save}
              className="rounded-xl border border-gb-border bg-white px-4 py-2 text-sm font-semibold text-gb-ink hover:border-gb-ink/40 disabled:opacity-40"
            >
              Enregistrer
            </button>
          </div>
        </Card>
      ) : (
        <div className="space-y-4">
          <div role="radiogroup" aria-label="Ambiance" className="grid gap-4 sm:grid-cols-3">
            {blueprint.palettes.slice(0, 3).map((pal) => (
              <PaletteCard
                key={pal.id}
                pal={pal}
                selected={blueprint.selected_palette_id === pal.id}
                disabled={isBusy}
                onSelect={() => onResolve({ selected_palette_id: pal.id })}
              />
            ))}
          </div>
          <RequestBar
            isBusy={isBusy}
            placeholder="Autres couleurs ? Ex : plus chaleureux, bleu marin…"
            onSubmit={(instruction) => onRegenerate("palettes", instruction)}
          />
        </div>
      )}
    </PanelShell>
  );
}

/* ============================================================================
 * Agent (GoodBarber MCP): live steps, build, chat
 * ========================================================================== */
function BuildMilestones({ session }: { session: SessionState }) {
  const milestones = session.agent_milestones ?? [];
  if (milestones.length === 0) return null;
  return (
    <Card className="divide-y divide-gb-border">
      {milestones.map((ms) => (
        <div key={ms.id} className="flex items-start gap-3.5 px-5 py-3.5">
          <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center">
            {ms.status === "done" ? (
              <Check className="h-4 w-4 text-gb-success-text" strokeWidth={2.5} />
            ) : ms.status === "failed" ? (
              <X className="h-4 w-4 text-gb-alert-text" strokeWidth={2.5} />
            ) : ms.status === "running" ? (
              <Loader2 className="h-4 w-4 animate-spin text-gb-coral-text" />
            ) : (
              <span className="h-2.5 w-2.5 rounded-full border-2 border-gb-border" />
            )}
          </span>
          <div className="min-w-0">
            <p
              className={`text-[15px] font-semibold ${
                ms.status === "pending" ? "text-gb-ink-subtle" : "text-gb-ink"
              }`}
            >
              {ms.label}
            </p>
            {ms.detail && <p className="mt-0.5 text-sm text-gb-ink-muted">{ms.detail}</p>}
          </div>
        </div>
      ))}
    </Card>
  );
}

function AgentSteps({ session }: { session: SessionState }) {
  const steps = session.agent_steps;
  if (steps.length === 0) return null;
  return (
    <details className="rounded-2xl border border-gb-border bg-white">
      <summary className="cursor-pointer select-none px-5 py-3 text-sm font-medium text-gb-ink-muted hover:text-gb-ink">
        Détails techniques
      </summary>
      <div className="no-scrollbar max-h-[220px] divide-y divide-gb-border overflow-y-auto border-t border-gb-border">
        {steps.map((st) => (
          <div key={st.id} className="flex items-start gap-3 px-5 py-2.5">
            <span className="mt-0.5 shrink-0">
              {st.status === "done" ? (
                <Check className="h-3.5 w-3.5 text-gb-success-text" strokeWidth={2.5} />
              ) : st.status === "failed" ? (
                <X className="h-3.5 w-3.5 text-gb-alert-text" strokeWidth={2.5} />
              ) : (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-gb-ink-subtle" />
              )}
            </span>
            <div className="min-w-0">
              <p className="text-xs text-gb-ink-muted">{st.label}</p>
              {st.status === "failed" && st.detail && (
                <p className="mt-0.5 line-clamp-2 text-xs text-gb-ink-subtle">{st.detail}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </details>
  );
}

function PreviewLink({ url }: { url: string | null }) {
  if (!url) return null;
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-2 rounded-full border border-gb-border bg-white px-5 py-3 text-base font-semibold text-gb-ink hover:border-gb-ink/40"
    >
      Voir l&apos;aperçu GoodBarber
      <ExternalLink className="h-4 w-4" />
    </a>
  );
}

function NotConnected() {
  return (
    <Card className="border-gb-warn/60 p-5">
      <p className="text-[15px] font-semibold text-gb-ink">GoodBarber n&apos;est pas connecté sur ce serveur</p>
      <p className="mt-1 text-sm text-gb-ink-muted">
        À faire une seule fois, dans un terminal : <code className="rounded bg-gb-canvas px-1.5 py-0.5">cd backend && uv run python scripts/gb_mcp_login.py</code>
      </p>
    </Card>
  );
}

export function StepBuildPanel({
  session,
  isBusy,
  onBuild,
  onResume,
  onOpenLaunchKit,
}: {
  session: SessionState;
  isBusy: boolean;
  onBuild: () => void;
  onResume: () => void;
  onOpenLaunchKit: () => void;
}) {
  const running = session.agent_status === "running" && session.agent_task === "build";
  const appName = session.goodbarber_config.app_title || "votre app GoodBarber";
  const lastReply = [...session.chat_history].reverse().find((m) => m.role === "assistant");
  const finished = !running && session.app_built;
  const interrupted =
    session.agent_status === "failed" && session.agent_task === "build" && !session.app_built;

  return (
    <PanelShell
      title="Construction"
      subtitle="L'agent travaille directement dans GoodBarber : design, rubriques, contenu et page d'accueil."
    >
      {!session.mcp_connected && <NotConnected />}

      <Card className="p-6">
        <img src="/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
        <p className="mt-3 text-[15px] text-gb-ink-muted">
          L&apos;agent prépare « {appName} » directement dans GoodBarber : visuels, identité,
          navigation, rubriques et page d&apos;accueil.
        </p>
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={isBusy || session.agent_status === "running"}
            onClick={onBuild}
            className="gb-btn-primary inline-flex items-center gap-2 px-6 py-3 text-base font-semibold disabled:opacity-60"
          >
            {running && <Loader2 className="h-4 w-4 animate-spin" />}
            {running ? "Construction en cours…" : session.app_built ? "Tout reconstruire" : "Construire mon app"}
          </button>
          {interrupted && (
            <button
              type="button"
              disabled={isBusy}
              onClick={onResume}
              className="rounded-full border border-gb-border bg-white px-5 py-3 text-base font-semibold text-gb-ink hover:border-gb-ink/40"
            >
              Reprendre là où l&apos;agent s&apos;est arrêté
            </button>
          )}
          {finished && <PreviewLink url={session.preview_url} />}
          {finished && (
            <button
              type="button"
              onClick={onOpenLaunchKit}
              className="rounded-full border border-gb-border bg-white px-5 py-3 text-base font-semibold text-gb-ink hover:border-gb-ink/40"
            >
              Kit de lancement
            </button>
          )}
        </div>
      </Card>

      {interrupted && lastReply && (
        <Card className="border-gb-warn/60 p-5">
          <p className="text-[15px] leading-relaxed text-gb-ink">{lastReply.content}</p>
        </Card>
      )}

      {finished && lastReply && (
        <Card className="p-5">
          <p className="text-[15px] leading-relaxed text-gb-ink">{lastReply.content}</p>
          <p className="mt-3 text-sm text-gb-ink-subtle">
            Le design attend le bouton « Publier » du back-office GoodBarber ; le contenu est déjà en ligne.
          </p>
        </Card>
      )}

      <BuildMilestones session={session} />
      <AgentSteps session={session} />
    </PanelShell>
  );
}

type SpeechRecCtor = new () => {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: (e: {
    resultIndex: number;
    results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }>;
  }) => void;
  onend: () => void;
  start: () => void;
  stop: () => void;
};

export function StepChatPanel({
  session,
  isBusy,
  onSend,
}: {
  session: SessionState;
  isBusy: boolean;
  onSend: (message: string) => void;
}) {
  const [input, setInput] = useState("");
  const [isListening, setIsListening] = useState(false);
  const recRef = useRef<{ stop: () => void } | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const running = session.agent_status === "running";

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [session.chat_history.length, session.agent_steps.length]);

  const handleVoice = () => {
    if (isListening) {
      recRef.current?.stop();
      setIsListening(false);
      return;
    }
    const w = window as unknown as {
      SpeechRecognition?: SpeechRecCtor;
      webkitSpeechRecognition?: SpeechRecCtor;
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = "fr-FR";
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = (e) => {
      let text = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) text += e.results[i][0].transcript;
      }
      if (text.trim()) setInput((prev) => (prev ? `${prev} ${text.trim()}` : text.trim()));
    };
    rec.onend = () => setIsListening(false);
    recRef.current = rec;
    setIsListening(true);
    rec.start();
  };

  return (
    <div className="flex h-full flex-col pt-10 pb-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-xl">
          <h2 className="font-heading text-[34px] leading-[1.1] font-extrabold tracking-tight text-gb-ink lg:text-[38px]">
            Ajustements
          </h2>
          <p className="mt-2 text-base leading-relaxed text-gb-ink-muted">
            Dites ce que vous voulez changer : l&apos;agent le fait directement dans votre app GoodBarber.
          </p>
        </div>
        <PreviewLink url={session.preview_url} />
      </header>

      {!session.mcp_connected && (
        <div className="mt-5">
          <NotConnected />
        </div>
      )}

      <div className="no-scrollbar mt-6 min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
        {session.chat_history.length === 0 && (
          <p className="text-[15px] text-gb-ink-muted">
            Par exemple : « Mets les horaires d&apos;été dans la rubrique Accès », « Passe le menu en
            bleu marin », « Ajoute une rubrique Événements avec le concert du 21 juin ».
          </p>
        )}
        {session.chat_history.map((msg, idx) => {
          const isLastAssistant =
            msg.role === "assistant" && idx === session.chat_history.length - 1;
          return (
            <div
              key={msg.id}
              className={`max-w-[85%] rounded-2xl px-4 py-3 text-[15px] leading-relaxed ${
                msg.role === "user"
                  ? "ml-auto rounded-br-md bg-gb-ink text-white"
                  : "rounded-bl-md border border-gb-border bg-white text-gb-ink"
              }`}
            >
              <p className="whitespace-pre-wrap">{msg.content}</p>
              {isLastAssistant && !running && (
                <div className="mt-2.5 flex flex-wrap items-center gap-3 border-t border-gb-border/70 pt-2 text-xs text-gb-ink-muted">
                  <span className="inline-flex items-center gap-1.5 font-medium text-gb-success-text">
                    <Check className="h-3.5 w-3.5" strokeWidth={2.5} />
                    Appliqué dans GoodBarber
                  </span>
                  {session.preview_url && (
                    <a
                      href={session.preview_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-semibold text-gb-ink hover:underline"
                    >
                      Voir l&apos;aperçu
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              )}
            </div>
          );
        })}
        {running && (
          <div className="inline-flex max-w-[85%] items-center gap-2.5 rounded-2xl rounded-bl-md border border-gb-border bg-white px-4 py-3 text-sm text-gb-ink-muted">
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-gb-coral-text" />
            <span className="truncate">
              {session.agent_steps.length > 0
                ? session.agent_steps[session.agent_steps.length - 1].label
                : "L'agent applique votre demande dans GoodBarber…"}
            </span>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          const msg = input.trim();
          if (!msg || running) return;
          setInput("");
          onSend(msg);
        }}
        className="mt-4 flex items-end gap-2 rounded-2xl border border-gb-border bg-white p-2 focus-within:border-gb-ink/40"
      >
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
          rows={2}
          disabled={isBusy}
          aria-label="Votre demande de modification"
          placeholder="Votre demande…"
          className="min-h-[48px] flex-1 resize-none bg-transparent px-3 py-2 text-[15px] text-gb-ink placeholder:text-gb-ink-subtle focus:outline-none"
        />
        <IconButton label={isListening ? "Arrêter la dictée" : "Dicter au micro"} onClick={handleVoice}>
          {isListening ? <Square className="h-3.5 w-3.5 fill-current text-gb-alert-text" /> : <Mic className="h-4 w-4" />}
        </IconButton>
        <button
          type="submit"
          disabled={isBusy || running || !input.trim()}
          className="inline-flex h-10 items-center gap-2 rounded-xl bg-gb-ink px-4 text-sm font-semibold text-white disabled:opacity-40"
        >
          <Send className="h-4 w-4" /> Envoyer
        </button>
      </form>
    </div>
  );
}

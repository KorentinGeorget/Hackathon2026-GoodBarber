"use client";

import React, { useRef, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  CalendarDays,
  Check,
  ClipboardList,
  Gift,
  Images,
  Layers,
  Loader2,
  MapPin,
  Mic,
  Newspaper,
  Pencil,
  Phone,
  Plug,
  Radar,
  Rocket,
  Send,
  ShieldCheck,
  ShoppingBag,
  Snowflake,
  Sparkles,
  Square,
  Sun,
  Undo2,
  Users,
  WifiOff,
  X,
} from "lucide-react";
import type {
  AppSection,
  ColorPalette6,
  FactOrigin,
  RegenerateTarget,
  SeasonMode,
  SessionState,
} from "@/types/studio";
import type { ChatPayload, ResolvePayload } from "@/lib/api";

interface StepCommonProps {
  session: SessionState;
  isBusy: boolean;
  onResolve: (payload: ResolvePayload) => void;
  onRegenerate: (target: RegenerateTarget, instruction?: string) => void;
}

/* ============================================================================
 * Shared building blocks
 * ========================================================================== */

// Content is vertically centred when it fits, and scrolls inside the panel when it does not.
function PanelShell({
  step,
  title,
  subtitle,
  aside,
  children,
}: {
  step: number;
  title: React.ReactNode;
  subtitle?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="no-scrollbar h-full overflow-y-auto">
      <div className="flex min-h-full flex-col justify-center gap-5 py-4 pr-1">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-xl">
            <p className="text-xs font-semibold tabular-nums text-gb-ink-subtle">
              Étape {step} sur 5
            </p>
            <h2 className="mt-1.5 font-heading text-[30px] leading-[1.12] font-extrabold text-gb-ink lg:text-[34px]">
              {title}
            </h2>
            {subtitle && (
              <p className="mt-2 text-[15px] leading-relaxed text-gb-ink-muted">
                {subtitle}
              </p>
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
    <div className={`rounded-[20px] border border-gb-border bg-white ${className}`}>
      {children}
    </div>
  );
}

function Segmented<T extends string>({
  id,
  label,
  value,
  onChange,
  options,
}: {
  id: string;
  label: string;
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: React.ReactNode }[];
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className="isolate inline-flex rounded-full border border-gb-border bg-white p-1"
    >
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={`relative inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold transition-colors duration-150 ${
              active ? "text-white" : "text-gb-ink-subtle hover:text-gb-ink"
            }`}
          >
            {active && (
              <motion.span
                layoutId={`seg-${id}`}
                transition={{ type: "spring", stiffness: 380, damping: 32 }}
                className="absolute inset-0 -z-10 rounded-full bg-gb-ink"
              />
            )}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

const ORIGIN: Record<FactOrigin, { text: string; cls: string }> = {
  collected: { text: "Collecté", cls: "bg-gb-mint text-gb-success-text" },
  generated: { text: "Rédigé par l'IA", cls: "bg-gb-lavender text-gb-ai" },
  validated: { text: "Validé par vous", cls: "bg-gb-sky text-gb-primary-dark" },
};

function OriginBadge({ origin }: { origin: FactOrigin }) {
  const o = ORIGIN[origin] ?? ORIGIN.collected;
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ${o.cls}`}
    >
      {o.text}
    </span>
  );
}

function Meter({ value, tone }: { value: number; tone: string }) {
  return (
    <div className="h-2 overflow-hidden rounded-full bg-gb-canvas">
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${Math.max(0, Math.min(100, value))}%` }}
        transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
        className="h-full rounded-full"
        style={{ backgroundColor: tone }}
      />
    </div>
  );
}

// Free-text instruction for the AI plus one-click suggestions that submit directly.
function AiPromptBar({
  isBusy,
  placeholder,
  suggestions,
  onSubmit,
  leading,
}: {
  isBusy: boolean;
  placeholder: string;
  suggestions: string[];
  onSubmit: (instruction: string) => void;
  leading?: React.ReactNode;
}) {
  const [prompt, setPrompt] = useState("");
  return (
    <Card className="p-3">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit(prompt);
        }}
        className="flex flex-wrap items-center gap-2"
      >
        {leading}
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gb-lavender">
          <Sparkles className="h-4 w-4 text-gb-ai" />
        </span>
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          disabled={isBusy}
          aria-label="Consigne pour l'IA"
          placeholder={placeholder}
          className="min-w-[180px] flex-1 bg-transparent px-1 py-2 text-sm text-gb-ink placeholder:text-gb-ink-subtle focus:outline-none"
        />
        <button
          type="submit"
          disabled={isBusy}
          className="inline-flex items-center gap-1.5 rounded-full bg-gb-ai px-4 py-2 text-sm font-semibold text-white transition-opacity duration-150 hover:opacity-90 disabled:opacity-50"
        >
          {isBusy ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Sparkles className="h-4 w-4" />
          )}
          Régénérer
        </button>
      </form>
      <div className="mt-2.5 flex flex-wrap gap-1.5 pl-1">
        {suggestions.map((s) => (
          <button
            key={s}
            type="button"
            disabled={isBusy}
            onClick={() => onSubmit(s)}
            className="rounded-full border border-gb-border px-3 py-1 text-xs font-medium text-gb-ink-muted transition-colors duration-150 hover:border-gb-ai/40 hover:bg-gb-lavender hover:text-gb-ai disabled:opacity-50"
          >
            {s}
          </button>
        ))}
      </div>
    </Card>
  );
}

/* ============================================================================
 * STEP 1: Live SSE Analysis
 * ========================================================================== */
export function StepAnalysisPanel({ session }: { session: SessionState }) {
  const reduced = useReducedMotion();
  const steps = session.timeline;
  const ready = Boolean(session.blueprint);
  const name = session.osint_bundle?.business_name;

  return (
    <PanelShell
      step={1}
      title={
        <>
          On prépare{" "}
          <span className="gb-highlight">{name || "votre app"}</span>
        </>
      }
      subtitle="Collecte des sources, contrôle de fiabilité, puis préparation de votre application GoodBarber."
      aside={
        <span
          className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-semibold ${
            ready ? "bg-gb-mint text-gb-success-text" : "bg-gb-sky text-gb-primary-dark"
          }`}
        >
          <span className="relative flex h-2 w-2">
            {!ready && !reduced && (
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-gb-primary opacity-60" />
            )}
            <span
              className={`relative inline-flex h-2 w-2 rounded-full ${
                ready ? "bg-gb-success" : "bg-gb-primary"
              }`}
            />
          </span>
          {ready ? "Analyse terminée" : "En direct"}
        </span>
      }
    >
      <Card className="p-5">
        <ol className="relative space-y-4">
          <span
            aria-hidden="true"
            className="absolute top-3 bottom-3 left-[15px] w-px bg-gb-border"
          />
          {steps.map((s, idx) => (
            <motion.li
              key={s.id}
              initial={reduced ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: idx * 0.05 }}
              className="relative flex items-start gap-3.5"
            >
              <span
                className={`relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
                  s.status === "done"
                    ? "bg-gb-mint"
                    : s.status === "warning"
                      ? "bg-gb-butter"
                      : "bg-white ring-1 ring-gb-border"
                }`}
              >
                {s.status === "done" ? (
                  <Check className="h-4 w-4 text-gb-success-text" strokeWidth={3} />
                ) : s.status === "warning" ? (
                  <AlertTriangle className="h-4 w-4 text-gb-warn-text" />
                ) : (
                  <Loader2 className="h-4 w-4 animate-spin text-gb-primary-dark" />
                )}
              </span>
              <div className="min-w-0 pt-1">
                <p className="text-[15px] font-semibold text-gb-ink">{s.label}</p>
                <p className="mt-0.5 text-sm text-gb-ink-subtle">{s.detail}</p>
              </div>
            </motion.li>
          ))}
          {steps.length === 0 && (
            <li className="relative flex items-center gap-3.5">
              <span className="relative z-10 flex h-8 w-8 items-center justify-center rounded-full bg-white ring-1 ring-gb-border">
                <Loader2 className="h-4 w-4 animate-spin text-gb-primary-dark" />
              </span>
              <p className="text-[15px] text-gb-ink-subtle">Démarrage de l&apos;analyse…</p>
            </li>
          )}
        </ol>
      </Card>

      {session.completeness && session.completeness.categories.length > 0 && (
        <Card className="p-5">
          <div className="flex items-baseline justify-between">
            <p className="text-sm font-semibold text-gb-ink">Ce qu&apos;on a trouvé</p>
            <p className="font-heading text-2xl font-extrabold tabular-nums text-gb-ink">
              {session.completeness.overall_score}%
            </p>
          </div>
          <div className="mt-4 grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {session.completeness.categories.map((c) => (
              <div key={c.category}>
                <div className="mb-1.5 flex justify-between text-xs">
                  <span className="font-medium text-gb-ink-muted">{c.label}</span>
                  <span className="tabular-nums text-gb-ink-subtle">{c.score}%</span>
                </div>
                <Meter value={c.score} tone="#1C2A39" />
              </div>
            ))}
          </div>
        </Card>
      )}

      {ready && (
        <p className="text-sm text-gb-ink-muted">
          Votre app est prête à être vérifiée. Cliquez sur{" "}
          <span className="font-semibold text-gb-ink">Continuer</span>.
        </p>
      )}
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 2: Verification & Data
 * ========================================================================== */
export function StepVerificationPanel({
  session,
  isBusy,
  onResolve,
  onRegenerate,
}: StepCommonProps) {
  const [subTab, setSubTab] = useState<"priority" | "facts">("priority");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [editingFactId, setEditingFactId] = useState<string | null>(null);
  const [editingValue, setEditingValue] = useState("");

  const { completeness, contradictions, interview_questions, blueprint } = session;
  const openCount =
    contradictions.filter((c) => !c.resolved).length +
    interview_questions.filter((q) => !q.answered).length;

  return (
    <PanelShell
      step={2}
      title={
        <>
          Vérifiez <span className="gb-highlight">vos données</span>
        </>
      }
      subtitle="Chaque information garde sa source. Tranchez les désaccords et corrigez ce qui doit l'être."
      aside={
        <Segmented
          id="verify"
          label="Vue"
          value={subTab}
          onChange={setSubTab}
          options={[
            {
              value: "priority",
              label: (
                <>
                  À trancher
                  {openCount > 0 && (
                    <span className="rounded-full bg-gb-coral px-1.5 text-[11px] font-bold text-gb-ink">
                      {openCount}
                    </span>
                  )}
                </>
              ),
            },
            { value: "facts", label: "Infos clés" },
          ]}
        />
      }
    >
      {completeness && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Card className="p-4">
            <p className="text-sm font-medium text-gb-ink-muted">Complétude</p>
            <p className="mt-1 font-heading text-3xl font-extrabold tabular-nums text-gb-ink">
              {completeness.overall_score}%
            </p>
            <div className="mt-3">
              <Meter value={completeness.overall_score} tone="#1C2A39" />
            </div>
          </Card>
          <Card className="p-4">
            <p className="inline-flex items-center gap-1.5 text-sm font-medium text-gb-ink-muted">
              <ShieldCheck className="h-4 w-4 text-gb-success-text" />
              Fiabilité des sources
            </p>
            <p className="mt-1 font-heading text-3xl font-extrabold tabular-nums text-gb-ink">
              {completeness.reliability_score}%
            </p>
            <div className="mt-3">
              <Meter value={completeness.reliability_score} tone="#009872" />
            </div>
          </Card>
        </div>
      )}

      {subTab === "priority" && (
        <div className="space-y-3">
          {contradictions.map((c) => (
            <Card key={c.id} className={`p-5 ${c.resolved ? "" : "border-gb-warn/60"}`}>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-[15px] font-bold text-gb-ink">{c.label}</p>
                  <p className="mt-1 text-sm text-gb-ink-muted">{c.description}</p>
                </div>
                {c.resolved ? (
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-gb-mint px-2.5 py-1 text-xs font-semibold text-gb-success-text">
                    <Check className="h-3.5 w-3.5" strokeWidth={3} /> Tranché
                  </span>
                ) : (
                  <span className="shrink-0 rounded-full bg-gb-butter px-2.5 py-1 text-xs font-semibold text-gb-warn-text">
                    Sources en désaccord
                  </span>
                )}
              </div>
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
                      onClick={() =>
                        onResolve({ contradiction_resolutions: { [c.id]: opt.id } })
                      }
                      className={`relative rounded-2xl border-2 p-3.5 text-left transition-colors duration-150 disabled:opacity-60 ${
                        chosen
                          ? "border-gb-ink bg-gb-canvas"
                          : "border-gb-border hover:border-gb-ink/30"
                      }`}
                    >
                      {chosen && (
                        <span className="absolute top-3 right-3 flex h-5 w-5 items-center justify-center rounded-full bg-gb-ink">
                          <Check className="h-3 w-3 text-white" strokeWidth={3} />
                        </span>
                      )}
                      <p className="pr-6 text-[15px] font-semibold text-gb-ink">{opt.value}</p>
                      <p className="mt-1 text-xs tabular-nums text-gb-ink-subtle">
                        {opt.source} · confiance {Math.round(opt.confidence * 100)}%
                      </p>
                    </button>
                  );
                })}
              </div>
            </Card>
          ))}

          {interview_questions.length > 0 && (
            <Card className="divide-y divide-gb-border">
              {interview_questions.map((q) => (
                <div key={q.id} className="p-5">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-[15px] font-semibold text-gb-ink">{q.question}</p>
                    {q.answered && (
                      <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-gb-mint px-2.5 py-1 text-xs font-semibold text-gb-success-text">
                        <Check className="h-3.5 w-3.5" strokeWidth={3} /> Validé
                      </span>
                    )}
                  </div>
                  {q.quick_options.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {q.quick_options.map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          disabled={isBusy}
                          onClick={() => onResolve({ interview_answers: { [q.id]: opt } })}
                          className={`rounded-full border px-3 py-1.5 text-sm font-medium transition-colors duration-150 ${
                            q.answer === opt
                              ? "border-gb-ink bg-gb-ink text-white"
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
                      onChange={(e) =>
                        setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                      }
                      aria-label={q.question}
                      placeholder={q.placeholder}
                      className="flex-1 rounded-full border border-gb-border bg-gb-canvas px-4 py-2 text-sm text-gb-ink focus:border-gb-ink/40 focus:bg-white focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={isBusy}
                      className="rounded-full bg-gb-ink px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
                    >
                      Valider
                    </button>
                  </form>
                </div>
              ))}
            </Card>
          )}

          {contradictions.length === 0 && interview_questions.length === 0 && (
            <Card className="flex items-center gap-3 bg-gb-mint/40 p-5">
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-gb-mint">
                <Check className="h-4 w-4 text-gb-success-text" strokeWidth={3} />
              </span>
              <p className="text-[15px] text-gb-ink">
                Toutes les sources concordent. Rien à trancher.
              </p>
            </Card>
          )}

          {blueprint && (
            <Card className="flex flex-wrap items-center justify-between gap-3 p-5">
              <div className="min-w-0">
                <p className="text-xs font-semibold text-gb-ink-subtle">Accroche de l&apos;app</p>
                <p className="mt-1 font-heading text-lg font-bold text-gb-ink">
                  « {blueprint.tagline} »
                </p>
              </div>
              <button
                type="button"
                disabled={isBusy}
                onClick={() => onRegenerate("identity")}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-gb-lavender px-4 py-2 text-sm font-semibold text-gb-ai transition-colors duration-150 hover:bg-gb-ai/15 disabled:opacity-50"
              >
                {isBusy ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Sparkles className="h-4 w-4" />
                )}
                Proposer une autre accroche
              </button>
            </Card>
          )}
        </div>
      )}

      {subTab === "facts" && blueprint && (
        <Card className="divide-y divide-gb-border">
          {blueprint.facts.map((fact) => {
            const isEditing = editingFactId === fact.id;
            return (
              <div key={fact.id} className="flex items-center gap-3 px-5 py-3.5">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="text-xs font-semibold text-gb-ink-subtle">{fact.label}</p>
                    <OriginBadge origin={fact.origin} />
                  </div>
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
                        className="flex-1 rounded-full border border-gb-ink/30 bg-white px-3 py-1.5 text-sm text-gb-ink focus:outline-none"
                      />
                      <button
                        type="submit"
                        aria-label="Enregistrer"
                        className="flex h-8 w-8 items-center justify-center rounded-full bg-gb-ink text-white"
                      >
                        <Check className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        aria-label="Annuler"
                        onClick={() => setEditingFactId(null)}
                        className="flex h-8 w-8 items-center justify-center rounded-full bg-gb-canvas text-gb-ink-muted"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </form>
                  ) : (
                    <p className="mt-0.5 text-[15px] text-gb-ink">{fact.value}</p>
                  )}
                  {!isEditing && fact.source && (
                    <p className="mt-0.5 text-xs text-gb-ink-subtle">Source : {fact.source}</p>
                  )}
                </div>
                {!isEditing && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingFactId(fact.id);
                      setEditingValue(fact.value);
                    }}
                    aria-label={`Modifier ${fact.label}`}
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-gb-ink-subtle transition-colors hover:bg-gb-canvas hover:text-gb-ink"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                )}
              </div>
            );
          })}
        </Card>
      )}
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 3: Visual Identity
 * ========================================================================== */
function PaletteCard({
  pal,
  appName,
  selected,
  disabled,
  onSelect,
}: {
  pal: ColorPalette6;
  appName: string;
  selected: boolean;
  disabled: boolean;
  onSelect: () => void;
}) {
  const reduced = useReducedMotion();
  return (
    <motion.button
      type="button"
      role="radio"
      aria-checked={selected}
      whileHover={reduced ? undefined : { y: -3 }}
      disabled={disabled}
      onClick={onSelect}
      className={`relative overflow-hidden rounded-[20px] border-2 bg-white text-left transition-colors duration-150 disabled:opacity-60 ${
        selected ? "border-gb-ink" : "border-gb-border hover:border-gb-ink/30"
      }`}
    >
      {/* Mini app preview in the palette's own colours */}
      <div className="p-3" style={{ backgroundColor: pal.background }}>
        <div className="rounded-xl p-3" style={{ backgroundColor: pal.primary }}>
          <p className="truncate font-heading text-sm font-bold text-white">{appName}</p>
          <span
            className="mt-2 inline-block rounded-full px-2.5 py-0.5 text-[10px] font-semibold"
            style={{ backgroundColor: pal.accent, color: pal.text_primary }}
          >
            Réserver
          </span>
        </div>
        <div className="mt-2 flex gap-1.5">
          {[pal.surface, pal.surface].map((c, i) => (
            <span
              key={i}
              className="h-6 flex-1 rounded-lg"
              style={{ backgroundColor: c, boxShadow: "inset 0 0 0 1px rgba(0,0,0,0.06)" }}
            />
          ))}
        </div>
      </div>
      <div className="p-4">
        <div className="flex gap-1">
          {[pal.primary, pal.primary_dark, pal.accent, pal.background, pal.surface, pal.text_primary].map(
            (hex, i) => (
              <span
                key={i}
                title={hex}
                className="h-4 w-4 rounded-full ring-1 ring-black/10"
                style={{ backgroundColor: hex }}
              />
            )
          )}
        </div>
        <p className="mt-3 font-heading text-[15px] font-bold text-gb-ink">{pal.name}</p>
        <p className="mt-0.5 line-clamp-2 text-xs text-gb-ink-subtle">{pal.mood_tagline}</p>
        <div className="mt-3 flex items-center justify-between border-t border-gb-border pt-3 text-xs tabular-nums">
          <span className="text-gb-ink-subtle">
            <span className="line-through">{pal.wcag_before_ratio.toFixed(1)}</span>
            {" → "}
            <span className="font-bold text-gb-ink">{pal.wcag_after_ratio.toFixed(1)}:1</span>
          </span>
          <span className="rounded-full bg-gb-mint px-2 py-0.5 font-bold text-gb-success-text">
            {pal.wcag_level}
          </span>
        </div>
      </div>
      {selected && (
        <span className="absolute top-2.5 right-2.5 flex h-6 w-6 items-center justify-center rounded-full bg-gb-ink">
          <Check className="h-3.5 w-3.5 text-white" strokeWidth={3} />
        </span>
      )}
    </motion.button>
  );
}

export function StepIdentityPanel({
  session,
  isBusy,
  onResolve,
  onRegenerate,
}: StepCommonProps) {
  const blueprint = session.blueprint;
  if (!blueprint) return null;

  return (
    <PanelShell
      step={3}
      title={
        <>
          Choisissez <span className="gb-highlight">vos couleurs</span>
        </>
      }
      subtitle="Trois ambiances tirées de votre univers, corrigées pour respecter le contraste WCAG 2.1."
      aside={
        <Segmented<SeasonMode>
          id="season"
          label="Saison affichée dans l'aperçu"
          value={session.active_season}
          onChange={(s) => {
            if (s !== session.active_season) onResolve({ active_season: s });
          }}
          options={[
            { value: "high", label: <><Sun className="h-4 w-4" /> Haute saison</> },
            { value: "low", label: <><Snowflake className="h-4 w-4" /> Basse saison</> },
          ]}
        />
      }
    >
      <div role="radiogroup" aria-label="Ambiance" className="grid gap-3 sm:grid-cols-3">
        {blueprint.palettes.slice(0, 3).map((pal) => (
          <PaletteCard
            key={pal.id}
            pal={pal}
            appName={blueprint.app_name}
            selected={blueprint.selected_palette_id === pal.id}
            disabled={isBusy}
            onSelect={() => onResolve({ selected_palette_id: pal.id })}
          />
        ))}
      </div>

      <AiPromptBar
        isBusy={isBusy}
        placeholder="Décrivez l'ambiance voulue…"
        suggestions={["Plus chaleureux", "Bleu marin", "Vert maquis", "Plus sobre"]}
        onSubmit={(instruction) => onRegenerate("palettes", instruction)}
      />
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 4: Architecture & Sections
 * ========================================================================== */
const SECTION_TYPE: Record<string, { label: string; icon: typeof Newspaper; tile: string }> = {
  articles: { label: "Articles", icon: Newspaper, tile: "#DFF6FF" },
  calendar: { label: "Agenda", icon: CalendarDays, tile: "#F6F3FC" },
  map: { label: "Carte", icon: MapPin, tile: "#D1FFF4" },
  form: { label: "Formulaire", icon: ClipboardList, tile: "#FFF2E3" },
  photos: { label: "Photos", icon: Images, tile: "#FFF2BD" },
  loyalty: { label: "Fidélité", icon: Gift, tile: "#FFE9EB" },
  click: { label: "Click & collect", icon: ShoppingBag, tile: "#D1FFF4" },
  contact: { label: "Contact", icon: Phone, tile: "#DFF6FF" },
};
const sectionType = (s: AppSection) =>
  SECTION_TYPE[s.goodbarber_type] ?? { label: s.goodbarber_type, icon: Layers, tile: "#F8FAFC" };

export function StepArchitecturePanel({ session, isBusy, onRegenerate }: StepCommonProps) {
  const [viewMode, setViewMode] = useState<"simple" | "expert">("simple");
  const [expertTab, setExpertTab] = useState<"facts" | "radar" | "personas">("facts");
  const [regenTarget, setRegenTarget] = useState<"sections" | "custom_code">("sections");
  const [localTitles, setLocalTitles] = useState<Record<string, string>>({});
  const [editingSecId, setEditingSecId] = useState<string | null>(null);

  const blueprint = session.blueprint;
  if (!blueprint) return null;

  return (
    <PanelShell
      step={4}
      title={
        <>
          Vos <span className="gb-highlight">rubriques</span> GoodBarber
        </>
      }
      subtitle="Les sections choisies pour votre métier, déjà remplies. Renommez-les ou demandez une variante."
      aside={
        <Segmented
          id="arch"
          label="Mode d'affichage"
          value={viewMode}
          onChange={setViewMode}
          options={[
            { value: "simple", label: "Rubriques" },
            { value: "expert", label: "Mode expert" },
          ]}
        />
      }
    >
      {viewMode === "simple" && (
        <Card className="divide-y divide-gb-border">
          {blueprint.sections.map((sec) => {
            const t = sectionType(sec);
            const Icon = t.icon;
            const displayTitle = localTitles[sec.id] ?? sec.title;
            const isEditing = editingSecId === sec.id;
            return (
              <div key={sec.id} className="flex items-center gap-3.5 px-5 py-3.5">
                <span
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px]"
                  style={{ backgroundColor: t.tile }}
                >
                  <Icon className="h-[18px] w-[18px] text-gb-ink" />
                </span>
                <div className="min-w-0 flex-1">
                  {isEditing ? (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        setEditingSecId(null);
                      }}
                      className="flex items-center gap-1.5"
                    >
                      <input
                        type="text"
                        autoFocus
                        maxLength={32}
                        value={displayTitle}
                        onChange={(e) =>
                          setLocalTitles((prev) => ({ ...prev, [sec.id]: e.target.value }))
                        }
                        aria-label="Titre de la rubrique"
                        className="w-full rounded-full border border-gb-ink/30 bg-white px-3 py-1.5 text-sm font-semibold text-gb-ink focus:outline-none"
                      />
                      <button
                        type="submit"
                        aria-label="Enregistrer"
                        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gb-ink text-white"
                      >
                        <Check className="h-4 w-4" />
                      </button>
                    </form>
                  ) : (
                    <p className="truncate text-[15px] font-semibold text-gb-ink">{displayTitle}</p>
                  )}
                  <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-gb-ink-subtle">
                    <span>{t.label}</span>
                    <span aria-hidden="true">·</span>
                    <span className="tabular-nums">{sec.items.length} élément(s)</span>
                    <OriginBadge origin={sec.origin} />
                    {sec.offline_capable && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-gb-canvas px-2 py-0.5 text-[11px] font-semibold text-gb-ink-muted">
                        <WifiOff className="h-3 w-3" /> Hors-ligne
                      </span>
                    )}
                  </div>
                </div>
                {!isEditing && (
                  <button
                    type="button"
                    onClick={() => setEditingSecId(sec.id)}
                    aria-label={`Renommer ${displayTitle}`}
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-gb-ink-subtle transition-colors hover:bg-gb-canvas hover:text-gb-ink"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                )}
              </div>
            );
          })}
          <div className="flex items-center gap-3.5 bg-gb-lavender/50 px-5 py-3.5">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px] bg-gb-lavender">
              <Sparkles className="h-[18px] w-[18px] text-gb-ai" />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[15px] font-semibold text-gb-ink">
                {blueprint.custom_code_title || "Module sur mesure"}
              </p>
              <p className="mt-0.5 text-xs text-gb-ink-subtle">
                Custom Code · testable dans l&apos;onglet Module de l&apos;aperçu
              </p>
            </div>
          </div>
        </Card>
      )}

      {viewMode === "expert" && (
        <Card className="p-5">
          <Segmented
            id="expert"
            label="Analyse experte"
            value={expertTab}
            onChange={setExpertTab}
            options={[
              { value: "facts", label: <><ShieldCheck className="h-4 w-4" /> Traçabilité</> },
              { value: "radar", label: <><Radar className="h-4 w-4" /> Concurrents</> },
              { value: "personas", label: <><Users className="h-4 w-4" /> Personas</> },
            ]}
          />

          {expertTab === "facts" && (
            <div className="mt-4 divide-y divide-gb-border">
              {blueprint.facts.map((f) => (
                <div key={f.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                  <span className="min-w-0 truncate text-gb-ink">
                    <span className="text-gb-ink-subtle">{f.label} :</span> {f.value}
                  </span>
                  <OriginBadge origin={f.origin} />
                </div>
              ))}
            </div>
          )}

          {expertTab === "radar" && (
            <div className="mt-4 divide-y divide-gb-border">
              {blueprint.competitor_radar.map((comp) => (
                <div key={comp.name} className="flex items-start justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="text-[15px] font-semibold text-gb-ink">{comp.name}</p>
                    <p className="mt-0.5 text-sm text-gb-ink-muted">{comp.gap_opportunity}</p>
                  </div>
                  <span className="shrink-0 text-xs font-semibold tabular-nums text-gb-ink-subtle">
                    {comp.distance_km} km · ★ {comp.rating}
                  </span>
                </div>
              ))}
            </div>
          )}

          {expertTab === "personas" && (
            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              {blueprint.personas_qa.map((p) => (
                <div key={p.persona_name} className="rounded-2xl bg-gb-canvas p-4">
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-sm font-bold text-gb-ink">{p.persona_name}</p>
                    <span className="font-heading text-lg font-extrabold tabular-nums text-gb-ink">
                      {p.score}
                    </span>
                  </div>
                  <p className="text-xs text-gb-ink-subtle">{p.role}</p>
                  <p className="mt-2 line-clamp-3 text-xs text-gb-ink-muted">{p.fix_applied}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      <AiPromptBar
        isBusy={isBusy}
        placeholder={
          regenTarget === "sections"
            ? "Ex : ajoute une rubrique Réservation…"
            : "Ex : un calculateur de devis…"
        }
        suggestions={
          regenTarget === "sections"
            ? ["Ajoute une rubrique Réservation", "Ajoute un programme de fidélité", "Moins de rubriques"]
            : ["Un menu du jour interactif", "Un quiz pour les clients", "Un simulateur de prix"]
        }
        onSubmit={(instruction) => onRegenerate(regenTarget, instruction)}
        leading={
          <select
            value={regenTarget}
            onChange={(e) => setRegenTarget(e.target.value as "sections" | "custom_code")}
            aria-label="Que régénérer"
            className="rounded-full border border-gb-border bg-gb-canvas px-3 py-2 text-sm font-semibold text-gb-ink focus:outline-none"
          >
            <option value="sections">Rubriques</option>
            <option value="custom_code">Module sur mesure</option>
          </select>
        }
      />
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 5: GoodBarber Deployment & AI Copilot
 * ========================================================================== */
interface StepDeployPanelProps {
  session: SessionState;
  isBusy: boolean;
  onDeploy: () => void;
  onUndo: (journalId: string) => void;
  onSendChat: (payload: ChatPayload) => void;
  onOpenLaunchKit: () => void;
  onOpenConnect: () => void;
  onOpenMetrics: () => void;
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

export function StepDeployPanel({
  session,
  isBusy,
  onDeploy,
  onUndo,
  onSendChat,
  onOpenLaunchKit,
  onOpenConnect,
  onOpenMetrics,
}: StepDeployPanelProps) {
  const [tab, setTab] = useState<"deploy" | "mcp">("deploy");
  const [chatInput, setChatInput] = useState("");
  const [isListening, setIsListening] = useState(false);
  const recRef = useRef<{ stop: () => void } | null>(null);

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
      if (text.trim()) {
        setChatInput((prev) => (prev ? `${prev} ${text.trim()}` : text.trim()));
      }
    };
    rec.onend = () => setIsListening(false);
    recRef.current = rec;
    setIsListening(true);
    rec.start();
  };

  const cfg = session.goodbarber_config;
  const live = cfg.connected && !cfg.dry_run;
  const ops = session.deploy_operations;
  const okCount = ops.filter((o) => o.status === "completed").length;
  const failCount = ops.filter((o) => o.status === "failed").length;
  const undoneCount = ops.filter((o) => o.status === "undone").length;

  return (
    <PanelShell
      step={5}
      title={
        <>
          Publiez dans <span className="gb-highlight">GoodBarber</span>
        </>
      }
      subtitle="Un clic crée votre app dans le back-office. Chaque opération est tracée et annulable."
      aside={
        <Segmented
          id="deploy"
          label="Action"
          value={tab}
          onChange={setTab}
          options={[
            { value: "deploy", label: <><Rocket className="h-4 w-4" /> Publier</> },
            { value: "mcp", label: <><Sparkles className="h-4 w-4" /> Modifier par IA</> },
          ]}
        />
      }
    >
      {tab === "deploy" && (
        <div className="space-y-3">
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                <img src="/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${
                    live ? "bg-gb-mint text-gb-success-text" : "bg-gb-butter text-gb-warn-text"
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${live ? "bg-gb-success" : "bg-gb-warn"}`} />
                  {live ? `Connecté · ${cfg.host}` : "Simulation (aucun envoi)"}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={onOpenLaunchKit}
                  className="inline-flex items-center gap-1.5 rounded-full border border-gb-border px-4 py-2 text-sm font-semibold text-gb-ink transition-colors hover:border-gb-ink/30"
                >
                  <Sparkles className="h-4 w-4 text-gb-ai" />
                  Kit de lancement
                </button>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={onDeploy}
                  className="gb-btn-primary inline-flex items-center gap-2 px-5 py-2 text-sm font-semibold disabled:opacity-60"
                >
                  {isBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Rocket className="h-4 w-4" />}
                  {ops.length > 0 ? "Relancer la création" : "Créer dans GoodBarber"}
                </button>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-4 border-t border-gb-border pt-3 text-sm">
              <button
                type="button"
                onClick={onOpenConnect}
                className="inline-flex items-center gap-1.5 font-medium text-gb-primary-dark hover:underline"
              >
                <Plug className="h-4 w-4" /> Paramètres de connexion
              </button>
              <button
                type="button"
                onClick={onOpenMetrics}
                className="inline-flex items-center gap-1.5 font-medium text-gb-ink-subtle hover:text-gb-ink hover:underline"
              >
                <Activity className="h-4 w-4" /> Métriques et coût IA
              </button>
            </div>
          </Card>

          <Card>
            <div className="flex items-center justify-between border-b border-gb-border px-5 py-3">
              <p className="text-sm font-semibold text-gb-ink">Journal des opérations</p>
              {ops.length > 0 && (
                <p className="text-xs tabular-nums text-gb-ink-subtle">
                  {okCount} réussie(s) · {failCount} échec(s) · {undoneCount} annulée(s)
                </p>
              )}
            </div>
            <div className="divide-y divide-gb-border">
              {ops.map((op) => (
                <div key={op.operation_id} className="flex items-start gap-3 px-5 py-3.5">
                  <span
                    className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                      op.status === "completed"
                        ? "bg-gb-mint"
                        : op.status === "failed"
                          ? "bg-gb-alert-bg"
                          : "bg-gb-canvas"
                    }`}
                  >
                    {op.status === "completed" ? (
                      <Check className="h-3.5 w-3.5 text-gb-success-text" strokeWidth={3} />
                    ) : op.status === "failed" ? (
                      <X className="h-3.5 w-3.5 text-gb-alert-text" strokeWidth={3} />
                    ) : (
                      <Undo2 className="h-3.5 w-3.5 text-gb-ink-subtle" />
                    )}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-gb-ink">{op.label}</p>
                    <p
                      className={`mt-0.5 line-clamp-2 text-xs ${
                        op.status === "failed" ? "text-gb-alert-text" : "text-gb-ink-subtle"
                      }`}
                    >
                      {op.detail}
                    </p>
                  </div>
                  {op.status === "completed" ? (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => onUndo(op.journal_id)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-full border border-gb-border px-3 py-1 text-xs font-semibold text-gb-ink-muted transition-colors hover:border-gb-alert hover:text-gb-alert-text disabled:opacity-50"
                    >
                      <Undo2 className="h-3 w-3" /> Annuler
                    </button>
                  ) : (
                    <span className="shrink-0 text-xs font-medium text-gb-ink-subtle">
                      {op.status === "undone" ? "Annulée" : `HTTP ${op.http_status}`}
                    </span>
                  )}
                </div>
              ))}
              {ops.length === 0 && (
                <p className="px-5 py-4 text-sm text-gb-ink-subtle">
                  Rien n&apos;a encore été envoyé. « Créer dans GoodBarber » applique la palette puis crée
                  chaque rubrique, une opération à la fois.
                </p>
              )}
            </div>
          </Card>
        </div>
      )}

      {tab === "mcp" && (
        <Card className="flex flex-col gap-4 p-5">
          <div className="no-scrollbar max-h-[320px] space-y-3 overflow-y-auto">
            {session.chat_history.map((msg) => (
              <div
                key={msg.id}
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "ml-auto rounded-br-md bg-gb-ink text-white"
                    : "rounded-bl-md bg-gb-canvas text-gb-ink"
                }`}
              >
                <p>{msg.content}</p>
                {msg.proposed_action && (
                  <div className="mt-3 rounded-xl border border-gb-border bg-white p-3 text-gb-ink">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold">{msg.proposed_action.summary}</span>
                      {msg.proposed_action.irreversible && (
                        <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-gb-alert-bg px-2 py-0.5 text-[11px] font-semibold text-gb-alert-text">
                          <AlertTriangle className="h-3 w-3" /> Irréversible
                        </span>
                      )}
                    </div>
                    {msg.proposed_action.status === "pending_confirmation" ? (
                      <div className="mt-2.5 flex gap-2">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() =>
                            onSendChat({
                              message: "Confirmer l'action",
                              confirm_action_id: msg.proposed_action?.action_id,
                            })
                          }
                          className="rounded-full bg-gb-ink px-4 py-1.5 text-xs font-semibold text-white"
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
                          className="rounded-full border border-gb-border px-4 py-1.5 text-xs font-semibold text-gb-ink-muted"
                        >
                          Annuler
                        </button>
                      </div>
                    ) : (
                      <p className="mt-1.5 text-xs font-semibold text-gb-success-text">
                        {msg.proposed_action.status === "executed" ? "Exécuté" : "Annulé"}
                      </p>
                    )}
                  </div>
                )}
              </div>
            ))}
            {session.chat_history.length === 0 && (
              <div className="space-y-2">
                <p className="text-sm text-gb-ink-subtle">
                  Demandez une modification en français, à l&apos;écrit ou à la voix :
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {["Ajoute une section Événements", "Publie l'application maintenant"].map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setChatInput(s)}
                      className="rounded-full border border-gb-border px-3 py-1 text-xs font-medium text-gb-ink-muted hover:border-gb-ink/30 hover:text-gb-ink"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const msg = chatInput.trim();
              if (!msg) return;
              setChatInput("");
              onSendChat({ message: msg });
            }}
            className="flex items-center gap-2 rounded-full border border-gb-border bg-gb-canvas p-1.5 pl-4 focus-within:border-gb-ink/30 focus-within:bg-white"
          >
            <input
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              disabled={isBusy}
              aria-label="Message pour modifier l'app"
              placeholder="Ex : ajoute une rubrique Promotions…"
              className="flex-1 bg-transparent text-sm text-gb-ink placeholder:text-gb-ink-subtle focus:outline-none"
            />
            <button
              type="button"
              onClick={handleVoice}
              aria-label={isListening ? "Arrêter la dictée" : "Dicter au micro"}
              className={`flex h-9 w-9 items-center justify-center rounded-full transition-colors duration-150 ${
                isListening ? "bg-gb-alert-bg text-gb-alert-text" : "text-gb-ink-muted hover:bg-white hover:text-gb-ink"
              }`}
            >
              {isListening ? <Square className="h-3.5 w-3.5 fill-current" /> : <Mic className="h-4 w-4" />}
            </button>
            <button
              type="submit"
              disabled={isBusy || !chatInput.trim()}
              className="inline-flex h-9 items-center gap-1.5 rounded-full bg-gb-ink px-4 text-sm font-semibold text-white disabled:opacity-40"
            >
              <Send className="h-3.5 w-3.5" /> Envoyer
            </button>
          </form>
        </Card>
      )}
    </PanelShell>
  );
}

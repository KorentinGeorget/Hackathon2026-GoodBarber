"use client";

import React, { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  CalendarPlus,
  Check,
  Clock,
  ExternalLink,
  Loader2,
  Mic,
  Palette,
  Pencil,
  RotateCw,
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
  title: React.ReactNode;
  subtitle?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  const reduced = useReducedMotion();
  // Title, then each block, rise in one after the other when the step opens.
  const rise = (i: number) =>
    reduced
      ? {}
      : {
          initial: { opacity: 0, y: 22 },
          animate: { opacity: 1, y: 0 },
          transition: { duration: 0.55, delay: 0.05 + i * 0.08, ease: [0.22, 1, 0.36, 1] as const },
        };
  return (
    <div className="no-scrollbar h-full overflow-y-auto">
      <div className="flex flex-col gap-7 pt-12 pb-48 pr-1">
        <motion.header {...rise(0)} className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl">
            <h2 className="font-heading text-[34px] leading-[1.15] font-bold tracking-tight text-gb-ink lg:text-[38px]">
              {title}
            </h2>
            {subtitle && (
              <p className="mt-4 text-[18px] leading-relaxed text-gb-ink">{subtitle}</p>
            )}
          </div>
          {aside}
        </motion.header>
        {React.Children.toArray(children).map((child, i) => (
          // toArray keys stay tied to each block's place, so blocks that appear later don't reshuffle.
          <motion.div key={React.isValidElement(child) && child.key != null ? child.key : i} {...rise(i + 1)}>
            {child}
          </motion.div>
        ))}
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
    <div
      className={`rounded-[20px] ${className.includes("bg-") ? "" : "border border-gb-line bg-white"} ${className}`}
    >
      {children}
    </div>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return <h3 className="font-heading text-lg font-bold text-gb-ink">{children}</h3>;
}

// One word of a title in GoodBarber coral.
function Hl({ children }: { children: React.ReactNode }) {
  return <span className="gb-highlight">{children}</span>;
}

// Rows that slide in one after the other.
function Reveal({ i, children, className = "" }: { i: number; children: React.ReactNode; className?: string }) {
  const reduced = useReducedMotion();
  return (
    <motion.div
      initial={reduced ? false : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: Math.min(i, 8) * 0.05, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/* ============================================================================
 * STEP 1: Analysis
 * ========================================================================== */
export function StepAnalysisPanel({
  session,
  notifyEnabled = false,
  onRequestNotify,
  onChooseCompany,
}: {
  session: SessionState;
  notifyEnabled?: boolean;
  onRequestNotify?: () => Promise<string | null> | void;
  onChooseCompany?: (index: number | null) => void;
}) {
  const steps = session.timeline;
  const name = session.osint_bundle?.business_name;
  const choosing = session.phase === "awaiting_choice";
  const stillRunning = !choosing && (session.phase === "analyzing" || !session.blueprint);
  const candidates = session.company_candidates ?? [];

  return (
    <PanelShell
      title={
        name ? (
          <>
            Analyse de <Hl>{name}</Hl>
          </>
        ) : (
          <>
            Analyse <Hl>en cours</Hl>
          </>
        )
      }
      subtitle="Nous rassemblons vos informations publiques et vérifions chaque source avant de préparer votre app."
    >
      <div className="space-y-3">
        {steps.map((s, i) => (
          <Reveal key={s.id} i={i}>
            <div
              className={`flex items-center gap-4 rounded-[20px] px-5 py-4 transition-colors duration-300 ${
                s.status === "done" ? "bg-gb-peach-card" : "border border-gb-line bg-white"
              }`}
            >
              <span
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
                  s.status === "done"
                    ? "bg-gb-coral text-white"
                    : s.status === "warning"
                      ? "bg-gb-warn-bg text-gb-warn-text"
                      : "bg-gb-peach-card text-gb-coral-text"
                }`}
              >
                {s.status === "done" ? (
                  <Check className="h-4.5 w-4.5" strokeWidth={3} />
                ) : s.status === "warning" ? (
                  <AlertTriangle className="h-4.5 w-4.5" />
                ) : (
                  <Loader2 className="h-4.5 w-4.5 animate-spin" />
                )}
              </span>
              <div className="min-w-0">
                <p className="text-[16px] font-semibold text-gb-ink">{s.label}</p>
                <p className="mt-0.5 text-sm text-gb-ink-muted">{s.detail}</p>
              </div>
            </div>
          </Reveal>
        ))}
        {steps.length === 0 && (
          <div className="flex items-center gap-4 rounded-[20px] border border-gb-line bg-white px-5 py-4">
            <Loader2 className="h-5 w-5 animate-spin text-gb-coral-text" />
            <p className="text-[15px] text-gb-ink-muted">Démarrage de l&apos;analyse…</p>
          </div>
        )}
      </div>

      {choosing && candidates.length > 0 && (
        <div className="mt-4 rounded-[20px] border border-gb-line bg-white p-5">
          <p className="text-[16px] font-semibold text-gb-ink">
            {candidates.length > 1 ? "Laquelle est la vôtre ?" : "Est-ce bien la vôtre ?"}
          </p>
          <p className="mt-0.5 text-sm text-gb-ink-muted">
            {candidates.length > 1
              ? "Plusieurs structures portent ce nom au registre officiel. Choisissez la vôtre : l'app sera faite avec ses vraies informations."
              : "Voici la structure trouvée au registre officiel. Confirmez-la pour que la recherche vise la bonne ville."}
          </p>
          <div className="mt-3 grid gap-2">
            {candidates.map((c, i) => (
              <button
                key={`${c.siren}-${c.city}`}
                type="button"
                onClick={() => onChooseCompany?.(i)}
                className="flex items-center justify-between gap-3 rounded-2xl border border-gb-line px-4 py-3 text-left transition-colors hover:border-gb-coral hover:bg-gb-peach-card"
              >
                <span className="font-semibold text-gb-ink">{c.name}</span>
                <span className="shrink-0 text-sm text-gb-ink-muted">
                  {c.city}
                  {c.postal_code ? ` (${c.postal_code})` : ""}
                </span>
              </button>
            ))}
            <button
              type="button"
              onClick={() => onChooseCompany?.(null)}
              className="mt-1 text-left text-sm font-semibold text-gb-coral-text hover:underline"
            >
              {candidates.length > 1 ? "Aucune de celles-ci" : "Ce n'est pas elle"} : chercher avec mon texte
            </button>
          </div>
        </div>
      )}

      {stillRunning && (
        <AsyncNotifyBanner notifyEnabled={notifyEnabled} onRequestNotify={onRequestNotify} />
      )}
    </PanelShell>
  );
}

function AsyncNotifyBanner({
  notifyEnabled,
  onRequestNotify,
}: {
  notifyEnabled: boolean;
  onRequestNotify?: () => Promise<string | null> | void;
}) {
  const [notifyMessage, setNotifyMessage] = useState<string | null>(null);
  const requestNotify = async () => {
    const result = await onRequestNotify?.();
    setNotifyMessage(typeof result === "string" ? result : null);
  };
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-[20px] border border-gb-line bg-white px-5 py-3.5 text-sm text-gb-ink-muted">
      <p className="min-w-0 flex-1">
        Nous travaillons en arrière-plan : vous pouvez changer d&apos;onglet et faire autre chose (laissez simplement cet onglet ouvert) — nous vous préviendrons dès que c&apos;est prêt.
      </p>
      {onRequestNotify && (
        <button
          type="button"
          onClick={requestNotify}
          disabled={notifyEnabled}
          className="shrink-0 text-xs font-semibold text-gb-coral-text hover:underline disabled:text-gb-ink-subtle disabled:no-underline"
        >
          {notifyEnabled ? "✓ Notification activée" : "Me prévenir"}
        </button>
      )}
      {notifyMessage && !notifyEnabled && (
        <p role="status" className="w-full text-xs font-medium text-gb-warn-text">
          {notifyMessage}
        </p>
      )}
    </div>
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
  const logoInputRef = useRef<HTMLInputElement>(null);

  const handleLogoFile = (file: File | undefined) => {
    if (!file || file.size > 5 * 1024 * 1024) return;
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = typeof reader.result === "string" ? reader.result : "";
      const match = dataUrl.match(/^data:([^;]+);base64,(.+)$/);
      if (!match) return;
      onResolve({ logo_mime_type: match[1], logo_base64: match[2] });
    };
    reader.readAsDataURL(file);
  };

  const { contradictions, interview_questions, blueprint } = session;
  const hasQuestions = contradictions.length > 0 || interview_questions.length > 0;

  return (
    <PanelShell
      title={
        <>
          Vérifiez vos <Hl>informations</Hl>
        </>
      }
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
                      className={`flex items-start gap-3 rounded-2xl border-2 p-4 text-left transition-all duration-200 disabled:opacity-60 ${
                        chosen
                          ? "border-gb-coral bg-white shadow-[0_10px_24px_-14px_rgba(254,108,117,0.6)]"
                          : "border-transparent bg-gb-peach-card hover:-translate-y-0.5"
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
                      className={`rounded-full border-[1.5px] px-4 py-2 text-[15px] font-medium transition-colors duration-150 ${
                        q.answer === opt
                          ? "border-gb-ink bg-gb-ink text-white"
                          : "border-gb-line bg-white text-gb-ink hover:border-gb-ink"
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
                  className="gb-field min-w-0 flex-1 px-4 py-3 text-[15px]"
                />
                <button
                  type="submit"
                  disabled={isBusy}
                  className="gb-btn-outline px-5 text-[15px] font-medium disabled:opacity-50"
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
          <Card className="divide-y divide-gb-line">
            <div className="flex items-center gap-3 px-5 py-4">
              <div className="min-w-0 flex-1">
                <p className="text-[13px] text-gb-ink-subtle">Logo</p>
                {session.osint_bundle?.logo_url ? (
                  <div className="mt-1.5 flex items-center gap-3">
                    <img
                      src={session.osint_bundle.logo_url}
                      alt={`Logo ${blueprint.app_name}`}
                      className="h-10 max-w-[140px] rounded-lg border border-gb-line bg-white px-2 py-1 object-contain"
                    />
                  </div>
                ) : (
                  <p className="mt-0.5 text-[15px] text-gb-ink-muted">Aucun logo importé</p>
                )}
              </div>
              <input
                ref={logoInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp,image/svg+xml"
                className="hidden"
                onChange={(e) => {
                  handleLogoFile(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                disabled={isBusy}
                onClick={() => logoInputRef.current?.click()}
                className="shrink-0 text-sm font-semibold text-gb-coral-text hover:underline disabled:opacity-50"
              >
                {session.osint_bundle?.logo_url ? "Changer" : "Importer un logo"}
              </button>
            </div>
            <div className="flex items-center gap-3 px-5 py-4">
              <div className="min-w-0 flex-1">
                <p className="text-[13px] text-gb-ink-subtle">
                  Accroche <span className="text-[#9AA3B2]">· Proposition</span>
                </p>
                <p className="mt-0.5 text-[16px] font-medium text-gb-ink">{blueprint.tagline}</p>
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
                    <p className="text-[13px] text-gb-ink-subtle">
                      {fact.label}
                      {fact.origin === "collected" && fact.source ? (
                        <span className="text-[#9AA3B2]"> · {fact.source}</span>
                      ) : fact.origin === "validated" ? (
                        <span className="text-[#9AA3B2]"> · Modifié</span>
                      ) : fact.origin === "generated" ? (
                        <span className="text-[#9AA3B2]"> · Suggestion</span>
                      ) : null}
                    </p>
                    {isEditing ? (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          if (editingValue.trim() && editingValue.trim() !== fact.value) {
                            onResolve({ fact_updates: { [fact.id]: editingValue.trim() } });
                          }
                          setEditingFactId(null);
                        }}
                        className="mt-2"
                      >
                        <textarea
                          autoFocus
                          value={editingValue}
                          onChange={(e) => setEditingValue(e.target.value)}
                          onFocus={(e) => e.currentTarget.setSelectionRange(e.currentTarget.value.length, e.currentTarget.value.length)}
                          onKeyDown={(e) => {
                            if (e.key === "Escape") setEditingFactId(null);
                            if (e.key === "Enter" && !e.shiftKey) {
                              e.preventDefault();
                              e.currentTarget.form?.requestSubmit();
                            }
                          }}
                          aria-label={fact.label}
                          rows={Math.min(6, Math.max(1, Math.ceil(editingValue.length / 60)))}
                          className="gb-field block w-full resize-none px-4 py-3 text-[16px] leading-relaxed"
                        />
                        <div className="mt-2 flex items-center gap-2">
                          <button type="submit" disabled={isBusy} className="gb-btn-primary h-9 px-4 text-sm font-semibold disabled:opacity-50">
                            Enregistrer
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingFactId(null)}
                            className="h-9 rounded-full px-3 text-sm font-medium text-gb-ink-muted hover:text-gb-ink"
                          >
                            Annuler
                          </button>
                          <span className="ml-auto hidden text-xs text-[#9AA3B2] sm:inline">Entrée pour enregistrer · Échap pour annuler</span>
                        </div>
                      </form>
                    ) : (
                      <p className="mt-0.5 text-[16px] font-medium text-gb-ink">{fact.value}</p>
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
        checked ? "border-gb-coral bg-gb-coral" : "border-[#D8CCC1] bg-white"
      }`}
    >
      {checked && <Check className="h-3 w-3 text-white" strokeWidth={3.5} />}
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
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-gb-ink-muted transition-colors hover:bg-gb-peach-card hover:text-gb-coral-text"
    >
      {children}
    </button>
  );
}

/* ============================================================================
 * STEP 3: Approach (style first, then the brief the agent follows)
 * ========================================================================== */

const fmtRatio = (r: number) => `${r.toFixed(1).replace(".", ",")}:1`;

// Ink or white label, whichever reads on that swatch.
function labelOn(hex: string) {
  const h = hex.replace("#", "");
  if (h.length < 6) return "#1C2A39";
  const [r, g, b] = [0, 2, 4].map((k) => parseInt(h.slice(k, k + 2), 16) / 255);
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return lum > 0.6 ? "#1C2A39" : "#FFFFFF";
}

// Counts up to the corrected contrast ratio when the card appears.
function CountUp({ to }: { to: number }) {
  const reduced = useReducedMotion();
  const [v, setV] = useState(reduced ? to : 1);
  useEffect(() => {
    if (reduced) {
      setV(to);
      return;
    }
    let raf = 0;
    const t0 = performance.now();
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / 900);
      setV(1 + (to - 1) * (1 - Math.pow(1 - k, 3)));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [to, reduced]);
  return <>{fmtRatio(v)}</>;
}

// A palette as a strip of its six colours: hover a colour to widen it and read its code.
function PaletteCard({
  pal,
  index,
  selected,
  disabled,
  onSelect,
}: {
  pal: ColorPalette6;
  index: number;
  selected: boolean;
  disabled: boolean;
  onSelect: () => void;
}) {
  const reduced = useReducedMotion();
  const swatches = [
    { hex: pal.primary, w: 3 },
    { hex: pal.primary_dark, w: 3 },
    { hex: pal.accent, w: 3 },
    { hex: pal.background, w: 1.5 },
    { hex: pal.surface, w: 1.5 },
    { hex: pal.text_primary, w: 1.5 },
  ];
  return (
    <motion.button
      type="button"
      role="radio"
      aria-checked={selected}
      disabled={disabled}
      onClick={onSelect}
      initial={reduced ? false : { opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, delay: index * 0.08, ease: [0.22, 1, 0.36, 1] }}
      className={`group relative flex flex-col overflow-hidden rounded-[22px] border-2 bg-white text-left transition-[transform,box-shadow,border-color] duration-300 disabled:opacity-60 ${
        selected
          ? "border-gb-coral shadow-[0_22px_44px_-26px_rgba(254,108,117,0.85)]"
          : "border-[#F1E6DC] hover:-translate-y-1 hover:shadow-[0_22px_44px_-30px_rgba(28,42,57,0.45)]"
      }`}
    >
      <span className="gb-stripes flex h-[112px] w-full">
        {swatches.map((sw, k) => (
          <motion.span
            key={k}
            initial={reduced ? false : { scaleY: 0 }}
            animate={{ scaleY: 1 }}
            transition={{ duration: 0.5, delay: index * 0.08 + 0.1 + k * 0.05, ease: [0.22, 1, 0.36, 1] }}
            className="gb-stripe relative flex origin-top items-end justify-center pb-2"
            style={{ backgroundColor: sw.hex, ["--w" as string]: sw.w }}
          >
            <span
              className="gb-stripe-code font-mono text-[10px] font-semibold tracking-wide uppercase"
              style={{ color: labelOn(sw.hex) }}
            >
              {sw.hex.replace("#", "")}
            </span>
          </motion.span>
        ))}
      </span>

      <span className="flex flex-1 flex-col px-5 pt-4 pb-4">
        <span className="flex items-start justify-between gap-3">
          <span className="font-heading text-[19px] leading-tight font-bold text-gb-ink">{pal.name}</span>
          <span
            aria-hidden="true"
            className={`mt-0.5 flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-full border-2 transition-colors duration-200 ${
              selected ? "border-gb-coral" : "border-[#CFC4BA] group-hover:border-gb-ink/50"
            }`}
          >
            <motion.span
              initial={false}
              animate={{ scale: selected ? 1 : 0 }}
              transition={{ type: "spring", stiffness: 520, damping: 24 }}
              className="h-2.5 w-2.5 rounded-full bg-gb-coral"
            />
          </span>
        </span>
        <span className="mt-2 text-[15px] leading-snug text-gb-ink-muted">{pal.mood_tagline}</span>

        <span className="mt-auto flex items-center justify-between border-t border-[#F1E6DC] pt-3.5 text-[14px]">
          <span className="inline-flex items-center gap-1.5 tabular-nums">
            <span className="text-gb-ink-subtle">{fmtRatio(pal.wcag_before_ratio)}</span>
            <ArrowRight className="h-3.5 w-3.5 text-gb-ink-subtle" />
            <span className="font-bold text-gb-ink">
              <CountUp to={pal.wcag_after_ratio} />
            </span>
          </span>
          <span className="font-semibold text-gb-success-text">WCAG {pal.wcag_level}</span>
        </span>
      </span>
    </motion.button>
  );
}

export function StepApproachPanel({ session, isBusy, onResolve, onRegenerate }: StepCommonProps) {
  const saved = session.approach ?? "";
  const [text, setText] = useState(saved);
  const [dirty, setDirty] = useState(false);
  const [colorIdea, setColorIdea] = useState("");
  const blueprint = session.blueprint;

  // Follow the server text until the user starts editing.
  useEffect(() => {
    if (!dirty) setText(saved);
  }, [saved, dirty]);

  if (!blueprint) return null;

  const save = () => {
    if (dirty && text.trim()) onResolve({ approach: text.trim() });
    setDirty(false);
  };

  return (
    <PanelShell
      title={
        <>
          Votre <Hl>approche</Hl>
        </>
      }
      subtitle="Choisissez les couleurs de votre app, puis dites comment la construire. Tout reste modifiable."
    >
      {/* 1. Style */}
      <section aria-labelledby="style-title">
        <h3 id="style-title" className="font-heading text-[22px] font-bold text-gb-ink">
          Choisissez un style
        </h3>
        <div role="radiogroup" aria-labelledby="style-title" className="mt-5 grid gap-5 sm:grid-cols-3">
          {blueprint.palettes.slice(0, 3).map((pal, k) => (
            <PaletteCard
              key={pal.id}
              pal={pal}
              index={k}
              selected={blueprint.selected_palette_id === pal.id}
              disabled={isBusy}
              onSelect={() => onResolve({ selected_palette_id: pal.id })}
            />
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!colorIdea.trim()) return;
            onRegenerate("palettes", colorIdea.trim());
            setColorIdea("");
          }}
          className="mt-6 flex items-center gap-2 rounded-[18px] border-[1.5px] border-[#F1E6DC] bg-white p-2 pl-5 transition-[border-color,box-shadow] duration-150 focus-within:border-gb-coral focus-within:shadow-[0_0_0_4px_rgba(254,108,117,0.14)]"
        >
          <input
            id="color-idea"
            type="text"
            value={colorIdea}
            onChange={(e) => setColorIdea(e.target.value)}
            disabled={isBusy}
            aria-label="Décrivez d'autres couleurs"
            placeholder="Ex : plus solaire et chaleureux, bleu marine, vert maquis…"
            className="min-w-0 flex-1 bg-transparent py-2 text-[15px] text-gb-ink placeholder:text-[#8C97A8] focus:outline-none"
          />
          <button
            type="submit"
            disabled={isBusy || !colorIdea.trim()}
            className="gb-btn-primary group/regen inline-flex h-12 shrink-0 items-center gap-2 px-6 text-[16px] font-semibold disabled:opacity-50"
          >
            {isBusy ? (
              <Loader2 className="h-4.5 w-4.5 animate-spin" />
            ) : (
              <RotateCw className="h-4.5 w-4.5 transition-transform duration-500 group-hover/regen:rotate-180" />
            )}
            Régénérer
          </button>
        </form>
        <p className="mt-3 text-sm text-gb-ink-muted">
          Chaque ambiance est corrigée pour rester lisible en extérieur, même en plein soleil.
        </p>
      </section>

      <hr className="border-gb-line" />

      {/* 2. Brief */}
      <section aria-labelledby="brief-title">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h3 id="brief-title" className="font-heading text-[22px] font-bold text-gb-ink">
            Comment construire votre app
          </h3>
          <span className="inline-flex items-center gap-1.5 text-sm text-gb-ink-subtle" aria-live="polite">
            {dirty ? (
              <>
                Modifications non enregistrées ·
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={save}
                  className="font-semibold text-gb-coral-text hover:underline"
                >
                  Enregistrer
                </button>
              </>
            ) : (
              <>
                <Check className="h-4 w-4 text-gb-coral-text" strokeWidth={3} /> Enregistré
              </>
            )}
          </span>
        </div>
        <p className="mt-1.5 text-[15px] text-gb-ink-muted">
          Rubriques, ton, ce qu&apos;il faut mettre en avant : l&apos;agent GoodBarber suit ce texte. Réécrivez-le à votre façon.
        </p>
        <textarea
          id="approach"
          aria-labelledby="brief-title"
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setDirty(true);
          }}
          onBlur={save}
          rows={14}
          className="gb-field mt-4 block w-full resize-y px-5 py-4 text-[15px] leading-[1.7]"
        />
      </section>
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
    <Card className="divide-y divide-gb-line">
      {milestones.map((ms) => (
        <div key={ms.id} className="flex items-start gap-3.5 px-5 py-3.5">
          <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center">
            {ms.status === "done" ? (
              <Check className="h-4 w-4 text-gb-coral-text" strokeWidth={3} />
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
    <details className="group/log rounded-[20px] border border-gb-line bg-white">
      <summary className="cursor-pointer select-none px-5 py-3 text-sm font-medium text-gb-ink-muted hover:text-gb-ink">
        Détails techniques
      </summary>
      <div className="no-scrollbar max-h-[220px] divide-y divide-gb-line overflow-y-auto border-t border-gb-line">
        {steps.map((st) => (
          <div key={st.id} className="flex items-start gap-3 px-5 py-2.5">
            <span className="mt-0.5 shrink-0">
              {st.status === "done" ? (
                <Check className="h-3.5 w-3.5 text-gb-coral-text" strokeWidth={3} />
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
      className="gb-btn-outline inline-flex items-center gap-2 px-5 py-3 text-base font-medium"
    >
      Voir l&apos;aperçu GoodBarber
      <ExternalLink className="h-4 w-4" />
    </a>
  );
}

function NotConnected() {
  return (
    <Card className="flex items-start gap-3 bg-gb-warn-bg p-5">
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-gb-warn-text" />
      <div>
      <p className="text-[15px] font-semibold text-gb-ink">GoodBarber n&apos;est pas connecté sur ce serveur</p>
      <p className="mt-1 text-sm text-gb-ink-muted">
        À faire une seule fois, dans un terminal : <code className="rounded bg-gb-canvas px-1.5 py-0.5">cd backend && uv run python scripts/gb_mcp_login.py</code>
      </p>
      </div>
    </Card>
  );
}

export function StepBuildPanel({
  session,
  isBusy,
  onBuild,
  onResume,
  onOpenLaunchKit,
  notifyEnabled = false,
  onRequestNotify,
}: {
  session: SessionState;
  isBusy: boolean;
  onBuild: () => void;
  onResume: () => void;
  onOpenLaunchKit: () => void;
  notifyEnabled?: boolean;
  onRequestNotify?: () => Promise<string | null> | void;
}) {
  const running = session.agent_status === "running" && session.agent_task === "build";
  const appName = session.blueprint?.app_name || session.goodbarber_config.app_title || "votre app GoodBarber";
  const lastReply = [...session.chat_history].reverse().find((m) => m.role === "assistant");
  const finished = !running && session.app_built;
  const interrupted =
    session.agent_status === "failed" && session.agent_task === "build" && !session.app_built;

  return (
    <PanelShell
      title={
        <>
          <Hl>Construction</Hl> de votre app
        </>
      }
      subtitle="L'agent travaille directement dans GoodBarber : design, rubriques, contenu et page d'accueil."
    >
      {!session.mcp_connected && <NotConnected />}

      <Card className="bg-gb-peach-card p-7">
        <img src="/goodbarber-logo.svg" alt="GoodBarber" className="h-7 w-auto" />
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
              className="gb-btn-outline px-5 py-3 text-base font-medium"
            >
              Reprendre là où l&apos;agent s&apos;est arrêté
            </button>
          )}
          {finished && <PreviewLink url={session.preview_url} />}
          {finished && (
            <button
              type="button"
              onClick={onOpenLaunchKit}
              className="gb-btn-outline px-5 py-3 text-base font-medium"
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

      {running && (
        <AsyncNotifyBanner notifyEnabled={notifyEnabled} onRequestNotify={onRequestNotify} />
      )}

      <BuildMilestones session={session} />
      <TransparencySummary session={session} />
      <AgentSteps session={session} />
    </PanelShell>
  );
}

function TransparencySummary({ session }: { session: SessionState }) {
  const { telemetry, blueprint, osint_bundle } = session;
  const facts = blueprint?.facts ?? osint_bundle?.facts ?? [];
  const collectedCount = facts.filter((f) => f.origin === "collected").length;
  const generatedCount = facts.filter((f) => f.origin === "generated").length;
  const validatedCount = facts.filter((f) => f.origin === "validated").length;

  const sources = Array.from(
    new Set(
      [
        ...facts.map((f) => f.source).filter(Boolean),
        osint_bundle?.website_url ? `Site officiel (${osint_bundle.website_url})` : null,
        osint_bundle?.reviews?.length ? `${osint_bundle.reviews.length} avis publics` : null,
        osint_bundle?.competitors?.length
          ? `${osint_bundle.competitors.length} concurrents analysés`
          : null,
        osint_bundle?.inspiration?.best_in_sector?.length
          ? `${osint_bundle.inspiration.best_in_sector.length} références secteur`
          : null,
      ].filter((s): s is string => Boolean(s))
    )
  );

  const durationSec = (telemetry.generation_duration_ms / 1000).toFixed(1).replace(".", ",");
  const totalTokens = telemetry.total_input_tokens + telemetry.total_output_tokens;
  const costLabel =
    telemetry.estimated_cost_eur < 0.01
      ? "< 0,01 €"
      : `${telemetry.estimated_cost_eur.toFixed(4).replace(".", ",")} €`;

  return (
    <details className="rounded-[20px] border border-gb-line bg-white px-5 py-3.5 text-xs text-gb-ink-muted">
      <summary className="cursor-pointer list-none font-medium text-gb-ink-subtle hover:text-gb-ink [&::-webkit-details-marker]:hidden">
        Sources et coût · {durationSec} s · {costLabel}
      </summary>
      <div className="mt-3 space-y-2 border-t border-gb-line pt-3">
        <p>
          <span className="font-medium text-gb-ink">Durée :</span> {durationSec} s ·{" "}
          <span className="font-medium text-gb-ink">Coût estimé :</span> {costLabel} (
          {totalTokens.toLocaleString("fr-FR")} tokens)
        </p>
        <p>
          <span className="font-medium text-gb-ink">Origine des données :</span> {collectedCount} collecté
          {collectedCount > 1 ? "s" : ""}, {validatedCount} validé{validatedCount > 1 ? "s" : ""},{" "}
          {generatedCount} proposé{generatedCount > 1 ? "s" : ""}
        </p>
        {sources.length > 0 && (
          <p>
            <span className="font-medium text-gb-ink">Sources :</span> {sources.slice(0, 8).join(" · ")}
          </p>
        )}
      </div>
    </details>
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

  const reduced = useReducedMotion();
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const empty = session.chat_history.length === 0 && !running;

  const applySuggestion = (text: string) => {
    setInput(text);
    window.setTimeout(() => {
      const el = inputRef.current;
      if (!el) return;
      el.focus();
      el.setSelectionRange(text.length, text.length);
    }, 0);
  };

  return (
    <div className="flex h-full flex-col pt-12 pb-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-xl">
          <h2 className="font-heading text-[34px] leading-[1.15] font-bold tracking-tight text-gb-ink lg:text-[38px]">
            Ajustez <Hl>votre app</Hl>
          </h2>
          <p className="mt-4 text-[18px] leading-relaxed text-gb-ink">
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

      <div className="no-scrollbar mt-7 min-h-0 flex-1 overflow-y-auto pr-1">
        {empty ? (
          <div>
            <p className="font-heading text-lg font-bold text-gb-ink">Par où commencer ?</p>
            <div className="mt-4 grid gap-4 sm:grid-cols-3">
              {CHAT_IDEAS.map((idea, i) => {
                const Icon = idea.icon;
                return (
                  <motion.button
                    key={idea.title}
                    type="button"
                    onClick={() => applySuggestion(idea.prompt)}
                    initial={reduced ? false : { opacity: 0, y: 16 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.4, delay: i * 0.07, ease: [0.22, 1, 0.36, 1] }}
                    className="group flex flex-col rounded-[22px] bg-gb-peach-card p-5 text-left transition-[transform,box-shadow] duration-300 hover:-translate-y-1 hover:shadow-[0_18px_36px_-22px_rgba(254,108,117,0.7)]"
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon
                        className="h-6 w-6 text-gb-ink transition-transform duration-300 group-hover:-rotate-6"
                        strokeWidth={1.75}
                      />
                      <span className="font-heading text-[17px] font-bold text-gb-ink">{idea.title}</span>
                    </span>
                    <span className="mt-3 text-[15px] leading-relaxed text-gb-ink-muted">« {idea.prompt} »</span>
                    <span className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-gb-coral-text">
                      Utiliser
                      <ArrowRight className="gb-arrow h-4 w-4 group-hover:translate-x-1" />
                    </span>
                  </motion.button>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {session.chat_history.map((msg, idx) =>
              msg.role === "user" ? (
                <motion.div
                  key={msg.id}
                  initial={reduced ? false : { opacity: 0, y: 10, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                  style={{ transformOrigin: "bottom right" }}
                  className="ml-auto w-fit max-w-[80%] rounded-[20px] rounded-br-md bg-gb-ink px-5 py-3.5 text-[15px] leading-relaxed whitespace-pre-wrap text-white"
                >
                  {msg.content}
                </motion.div>
              ) : (
                <motion.div
                  key={msg.id}
                  initial={reduced ? false : { opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                  className="flex max-w-[88%] items-start gap-3"
                >
                  <AgentAvatar />
                  <div className="min-w-0">
                    <p className="mb-1.5 text-[13px] font-semibold text-gb-ink-subtle">Agent GoodBarber</p>
                    <div className="rounded-[20px] rounded-tl-md bg-gb-peach-card px-5 py-3.5 text-[15px] leading-relaxed text-gb-ink">
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                      {/* Last reply, once the agent is done: confirm it landed in GoodBarber */}
                      {idx === session.chat_history.length - 1 && !running && (
                        <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-[#F3DCCB] pt-2.5 text-[13px]">
                          <span className="inline-flex items-center gap-1.5 font-semibold text-gb-coral-text">
                            <Check className="h-3.5 w-3.5" strokeWidth={3} />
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
                  </div>
                </motion.div>
              )
            )}
            {running && (
              <motion.div
                initial={reduced ? false : { opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex max-w-[88%] items-start gap-3"
              >
                <AgentAvatar />
                <div className="min-w-0 flex-1">
                  <p className="mb-1.5 text-[13px] font-semibold text-gb-ink-subtle">
                    Agent GoodBarber · travaille dans votre app
                  </p>
                  <div className="inline-flex max-w-full items-center gap-3 rounded-[20px] rounded-tl-md bg-gb-peach-card px-5 py-3.5">
                    <span className="inline-flex shrink-0 items-center gap-1.5" aria-hidden="true">
                      {[0, 1, 2].map((d) => (
                        <motion.span
                          key={d}
                          className="h-2 w-2 rounded-full bg-gb-coral"
                          animate={reduced ? undefined : { y: [0, -5, 0], opacity: [0.5, 1, 0.5] }}
                          transition={{ duration: 0.9, repeat: Infinity, delay: d * 0.15, ease: "easeInOut" }}
                        />
                      ))}
                    </span>
                    {/* What the agent is doing right now (latest step) */}
                    <AnimatePresence mode="wait" initial={false}>
                      <motion.span
                        key={session.agent_steps.length}
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -6 }}
                        transition={{ duration: 0.2 }}
                        className="truncate text-sm text-gb-ink-muted"
                      >
                        {session.agent_steps.length > 0
                          ? session.agent_steps[session.agent_steps.length - 1].label
                          : "L'agent applique votre demande dans GoodBarber…"}
                      </motion.span>
                    </AnimatePresence>
                  </div>
                </div>
              </motion.div>
            )}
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
        className="mt-5 rounded-[24px] border-[1.5px] border-gb-line bg-white p-3 shadow-[0_14px_34px_-26px_rgba(28,42,57,0.45)] transition-[border-color,box-shadow] duration-150 focus-within:border-gb-coral focus-within:shadow-[0_0_0_4px_rgba(254,108,117,0.14)]"
      >
        <textarea
          ref={inputRef}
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
          placeholder={isListening ? "Je vous écoute…" : "Décrivez le changement à faire dans votre app…"}
          className="block min-h-[56px] w-full resize-none bg-transparent px-3 py-2 text-[16px] text-gb-ink placeholder:text-[#8C97A8] focus:outline-none"
        />
        <div className="mt-1 flex items-center justify-between gap-3 pl-3">
          <p className="hidden text-[13px] text-gb-ink-subtle sm:block">
            Entrée pour envoyer · Maj + Entrée pour aller à la ligne
          </p>
          <div className="ml-auto flex items-center gap-2">
            <button
              type="button"
              onClick={handleVoice}
              aria-label={isListening ? "Arrêter la dictée" : "Dicter au micro"}
              title={isListening ? "Arrêter la dictée" : "Dicter au micro"}
              className={`relative flex h-11 w-11 items-center justify-center rounded-full border-[1.5px] transition-colors duration-150 ${
                isListening
                  ? "border-gb-coral bg-gb-peach-card text-gb-coral-text"
                  : "border-gb-line text-gb-ink-muted hover:border-gb-ink hover:text-gb-ink"
              }`}
            >
              {isListening && !reduced && (
                <motion.span
                  aria-hidden="true"
                  className="absolute inset-0 rounded-full border-2 border-gb-coral"
                  animate={{ scale: [1, 1.35], opacity: [0.6, 0] }}
                  transition={{ duration: 1.2, repeat: Infinity, ease: "easeOut" }}
                />
              )}
              {isListening ? <Square className="h-3.5 w-3.5 fill-current" /> : <Mic className="h-[18px] w-[18px]" />}
            </button>
            <button
              type="submit"
              disabled={isBusy || running || !input.trim()}
              className="gb-btn-next inline-flex h-11 items-center gap-2 px-6 font-heading text-[16px] font-medium"
            >
              Envoyer
              <ArrowRight className="gb-arrow h-4.5 w-4.5" />
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}

function AgentAvatar() {
  return (
    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-gb-line bg-white">
      <img src="/icon.svg" alt="" className="h-5 w-5" />
    </span>
  );
}

const CHAT_IDEAS = [
  {
    icon: Clock,
    title: "Horaires",
    prompt: "Mets les horaires d'été dans la rubrique Accès",
  },
  {
    icon: Palette,
    title: "Couleurs",
    prompt: "Passe le menu en bleu marine",
  },
  {
    icon: CalendarPlus,
    title: "Nouvelle rubrique",
    prompt: "Ajoute une rubrique Événements avec le concert du 21 juin",
  },
];

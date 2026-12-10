"use client";

import React, { useEffect, useRef, useState } from "react";
import { Reorder, useDragControls } from "framer-motion";
import {
  AlertTriangle,
  Check,
  Code2,
  GripVertical,
  Loader2,
  Mic,
  Pencil,
  Plus,
  Send,
  Square,
  Undo2,
  X,
} from "lucide-react";
import type {
  AppSection,
  ColorPalette6,
  RegenerateTarget,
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

// Light segmented control: white pill on a warm track.
function Segmented<T extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string }[];
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-xl bg-[#F1ECE6] p-1">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={`rounded-lg px-4 py-2 text-sm transition-colors duration-150 ${
              active
                ? "bg-white font-semibold text-gb-ink shadow-[0_1px_2px_rgba(28,42,57,0.08)]"
                : "text-gb-ink-muted hover:text-gb-ink"
            }`}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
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
      <div className="flex h-24">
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

export function StepIdentityPanel({ session, isBusy, onResolve, onRegenerate }: StepCommonProps) {
  const blueprint = session.blueprint;
  if (!blueprint) return null;

  return (
    <PanelShell
      title="Identité visuelle"
      subtitle="Choisissez une ambiance. Toutes restent lisibles, même en extérieur."
    >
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
        placeholder="Ex : plus chaleureux, bleu marin, vert maquis…"
        onSubmit={(instruction) => onRegenerate("palettes", instruction)}
      />
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 4: Sections
 * ========================================================================== */
const SECTION_LABEL: Record<string, string> = {
  articles: "Articles",
  calendar: "Agenda",
  map: "Carte",
  form: "Formulaire",
  photos: "Photos",
  loyalty: "Fidélité",
  click: "Click & collect",
  contact: "Contact",
};

const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? "s" : ""}`;

function SectionRow({
  sec,
  index,
  count,
  isBusy,
  onMove,
  onDragEnd,
  onRename,
}: {
  sec: AppSection;
  index: number;
  count: number;
  isBusy: boolean;
  onMove: (from: number, to: number) => void;
  onDragEnd: () => void;
  onRename: (title: string) => void;
}) {
  const controls = useDragControls();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(sec.title);

  return (
    <Reorder.Item
      value={sec.id}
      dragListener={false}
      dragControls={controls}
      onDragEnd={onDragEnd}
      className="relative flex items-center gap-3 border-b border-gb-border bg-white px-4 py-4 last:border-b-0"
    >
      <button
        type="button"
        aria-label={`Déplacer ${sec.title} (flèches haut et bas)`}
        onPointerDown={(e) => controls.start(e)}
        onKeyDown={(e) => {
          if (e.key === "ArrowUp" && index > 0) {
            e.preventDefault();
            onMove(index, index - 1);
          } else if (e.key === "ArrowDown" && index < count - 1) {
            e.preventDefault();
            onMove(index, index + 1);
          }
        }}
        className="flex h-9 w-7 shrink-0 cursor-grab touch-none items-center justify-center rounded-md text-gb-ink-subtle hover:text-gb-ink active:cursor-grabbing"
      >
        <GripVertical className="h-4 w-4" />
      </button>

      {editing ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (value.trim() && value.trim() !== sec.title) onRename(value.trim());
            setEditing(false);
          }}
          className="flex min-w-0 flex-1 items-center gap-1.5"
        >
          <input
            type="text"
            autoFocus
            maxLength={32}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            aria-label="Nom de la rubrique"
            className="min-w-0 flex-1 rounded-lg border border-gb-ink/30 bg-white px-3 py-1.5 text-[15px] font-semibold text-gb-ink focus:outline-none"
          />
          <IconButton label="Enregistrer" type="submit">
            <Check className="h-4 w-4" />
          </IconButton>
          <IconButton
            label="Annuler"
            onClick={() => {
              setValue(sec.title);
              setEditing(false);
            }}
          >
            <X className="h-4 w-4" />
          </IconButton>
        </form>
      ) : (
        <>
          <p className="min-w-0 flex-1 truncate text-base font-semibold text-gb-ink">{sec.title}</p>
          <p className="hidden shrink-0 text-sm text-gb-ink-muted sm:block">
            {SECTION_LABEL[sec.goodbarber_type] ?? sec.goodbarber_type} ·{" "}
            {plural(sec.items.length, "élément")}
          </p>
          <IconButton label={`Renommer ${sec.title}`} onClick={() => setEditing(true)}>
            <Pencil className="h-4 w-4" />
          </IconButton>
        </>
      )}
      {isBusy && <span className="sr-only">Mise à jour…</span>}
    </Reorder.Item>
  );
}

export function StepArchitecturePanel({ session, isBusy, onResolve, onRegenerate }: StepCommonProps) {
  const [viewMode, setViewMode] = useState<"simple" | "expert">("simple");
  const [expertTab, setExpertTab] = useState<"radar" | "personas">("radar");
  const requestRef = useRef<HTMLInputElement>(null);

  const sections = session.blueprint?.sections ?? [];
  const serverOrder = sections.map((s) => s.id).join("|");
  const [order, setOrder] = useState<string[]>(sections.map((s) => s.id));
  const orderRef = useRef(order);
  orderRef.current = order;

  // Reset the local order when the server sends a different set or order of sections.
  useEffect(() => {
    setOrder(serverOrder ? serverOrder.split("|") : []);
  }, [serverOrder]);

  const blueprint = session.blueprint;
  if (!blueprint) return null;

  const byId = new Map(sections.map((s) => [s.id, s]));
  const ordered = order.map((id) => byId.get(id)).filter((s): s is AppSection => Boolean(s));

  const persistOrder = (next: string[]) => {
    if (next.join("|") !== serverOrder) onResolve({ section_order: next });
  };
  const move = (from: number, to: number) => {
    const next = [...order];
    next.splice(to, 0, next.splice(from, 1)[0]);
    setOrder(next);
    persistOrder(next);
  };

  return (
    <PanelShell
      title="Rubriques de votre app"
      subtitle="Glissez pour réordonner : l'aperçu se met à jour."
      aside={
        <Segmented
          label="Affichage"
          value={viewMode}
          onChange={setViewMode}
          options={[
            { value: "simple", label: "Vue simple" },
            { value: "expert", label: "Mode expert" },
          ]}
        />
      }
    >
      {viewMode === "simple" && (
        <>
          <Card className="overflow-hidden">
            <Reorder.Group axis="y" values={order} onReorder={setOrder}>
              {ordered.map((sec, i) => (
                <SectionRow
                  key={sec.id}
                  sec={sec}
                  index={i}
                  count={ordered.length}
                  isBusy={isBusy}
                  onMove={move}
                  onDragEnd={() => persistOrder(orderRef.current)}
                  onRename={(title) => onResolve({ section_titles: { [sec.id]: title } })}
                />
              ))}
            </Reorder.Group>

            <div className="flex items-center gap-3 border-t border-gb-border px-4 py-4">
              <span className="flex h-9 w-7 shrink-0 items-center justify-center text-gb-ink-subtle">
                <Code2 className="h-4 w-4" />
              </span>
              <p className="min-w-0 flex-1 truncate text-base font-semibold text-gb-ink">
                {blueprint.custom_code_title || "Module sur mesure"}
              </p>
              <p className="hidden shrink-0 text-sm text-gb-ink-muted sm:block">Module sur mesure</p>
              <button
                type="button"
                disabled={isBusy}
                onClick={() => onRegenerate("custom_code")}
                className="shrink-0 px-2 text-sm font-semibold text-gb-ink-muted hover:text-gb-ink disabled:opacity-50"
              >
                Changer
              </button>
            </div>

            <button
              type="button"
              onClick={() => {
                requestRef.current?.focus();
              }}
              className="flex w-full items-center gap-2 border-t border-gb-border px-5 py-4 text-[15px] font-semibold text-gb-coral-text hover:bg-[#FFF7F6]"
            >
              <Plus className="h-4 w-4" />
              Ajouter une rubrique
            </button>
          </Card>

          <RequestBar
            isBusy={isBusy}
            inputRef={requestRef}
            placeholder="Ex : ajouter une rubrique Fidélité"
            onSubmit={(instruction) => onRegenerate("sections", instruction)}
          />
        </>
      )}

      {viewMode === "expert" && (
        <div className="space-y-4">
          <Segmented
            label="Analyse"
            value={expertTab}
            onChange={setExpertTab}
            options={[
              { value: "radar", label: "Concurrents" },
              { value: "personas", label: "Avis de clients types" },
            ]}
          />

          {expertTab === "radar" && (
            <Card className="divide-y divide-gb-border">
              {blueprint.competitor_radar.map((comp) => (
                <div key={comp.name} className="flex items-start justify-between gap-4 px-5 py-4">
                  <div className="min-w-0">
                    <p className="text-[15px] font-semibold text-gb-ink">{comp.name}</p>
                    <p className="mt-0.5 text-sm text-gb-ink-muted">{comp.gap_opportunity}</p>
                  </div>
                  <span className="shrink-0 text-sm text-gb-ink-subtle">
                    {comp.distance_km} km · {comp.rating}/5
                  </span>
                </div>
              ))}
            </Card>
          )}

          {expertTab === "personas" && (
            <Card className="divide-y divide-gb-border">
              {blueprint.personas_qa.map((p) => (
                <div key={p.persona_name} className="px-5 py-4">
                  <p className="text-[15px] font-semibold text-gb-ink">
                    {p.persona_name}{" "}
                    <span className="font-normal text-gb-ink-subtle">· {p.role}</span>
                  </p>
                  <p className="mt-1 text-sm text-gb-ink-muted">{p.fix_applied}</p>
                </div>
              ))}
            </Card>
          )}
        </div>
      )}
    </PanelShell>
  );
}

/* ============================================================================
 * STEP 5: Publication & conversational edits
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
  const done = ops.length > 0 && ops.every((o) => o.status !== "failed");

  return (
    <PanelShell
      title="Publication"
      subtitle="Nous créons votre app dans GoodBarber. Chaque opération peut être annulée."
      aside={
        <Segmented
          label="Action"
          value={tab}
          onChange={setTab}
          options={[
            { value: "deploy", label: "Publier" },
            { value: "mcp", label: "Modifier en discutant" },
          ]}
        />
      }
    >
      {tab === "deploy" && (
        <>
          <Card className="p-6">
            <img src="/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
            <p className="mt-3 text-[15px] text-gb-ink-muted">
              {live
                ? `Connecté à ${cfg.host}${cfg.webzine_id ? `, app ${cfg.webzine_id}` : ""}. La palette puis chaque rubrique seront ajoutées à cette app.`
                : "Mode simulation : rien n'est envoyé tant que la connexion n'est pas configurée."}
            </p>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={isBusy}
                onClick={onDeploy}
                className="gb-btn-primary inline-flex items-center gap-2 px-6 py-3 text-base font-semibold disabled:opacity-60"
              >
                {isBusy && <Loader2 className="h-4 w-4 animate-spin" />}
                {ops.length > 0 ? "Relancer la création" : "Créer dans GoodBarber"}
              </button>
              <button
                type="button"
                onClick={onOpenLaunchKit}
                className="rounded-full border border-gb-border bg-white px-5 py-3 text-base font-semibold text-gb-ink hover:border-gb-ink/40"
              >
                Kit de lancement
              </button>
            </div>
            <div className="mt-5 flex flex-wrap gap-5 text-sm">
              <button type="button" onClick={onOpenConnect} className="font-medium text-gb-ink-muted underline-offset-4 hover:text-gb-ink hover:underline">
                Paramètres de connexion
              </button>
              <button type="button" onClick={onOpenMetrics} className="font-medium text-gb-ink-muted underline-offset-4 hover:text-gb-ink hover:underline">
                Coût et métriques
              </button>
            </div>
          </Card>

          {done && live && (
            <p className="text-[15px] text-gb-ink">
              C&apos;est fait. Ouvrez votre back-office GoodBarber{cfg.webzine_id ? ` (app ${cfg.webzine_id})` : ""} :
              la palette est appliquée et les rubriques sont publiées dans le menu.
            </p>
          )}

          {ops.length > 0 && (
            <div className="space-y-3">
              <SectionLabel>Opérations envoyées</SectionLabel>
              <Card className="divide-y divide-gb-border">
                {ops.map((op) => (
                  <div key={op.operation_id} className="flex items-start gap-3 px-5 py-4">
                    <span className="mt-0.5 shrink-0">
                      {op.status === "completed" ? (
                        <Check className="h-5 w-5 text-gb-success-text" strokeWidth={2.5} />
                      ) : op.status === "failed" ? (
                        <X className="h-5 w-5 text-gb-alert-text" strokeWidth={2.5} />
                      ) : (
                        <Undo2 className="h-5 w-5 text-gb-ink-subtle" />
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[15px] font-semibold text-gb-ink">{op.label}</p>
                      {op.status === "failed" && (
                        <p className="mt-0.5 line-clamp-2 text-sm text-gb-alert-text">{op.detail}</p>
                      )}
                    </div>
                    {op.status === "completed" ? (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => onUndo(op.journal_id)}
                        className="shrink-0 text-sm font-semibold text-gb-ink-muted hover:text-gb-alert-text disabled:opacity-50"
                      >
                        Annuler
                      </button>
                    ) : (
                      <span className="shrink-0 text-sm text-gb-ink-subtle">
                        {op.status === "undone" ? "Annulée" : "Échec"}
                      </span>
                    )}
                  </div>
                ))}
              </Card>
            </div>
          )}
        </>
      )}

      {tab === "mcp" && (
        <Card className="flex flex-col gap-4 p-5">
          <div className="no-scrollbar max-h-[360px] space-y-3 overflow-y-auto">
            {session.chat_history.map((msg) => (
              <div
                key={msg.id}
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-[15px] leading-relaxed ${
                  msg.role === "user"
                    ? "ml-auto rounded-br-md bg-gb-ink text-white"
                    : "rounded-bl-md bg-[#F5F1EC] text-gb-ink"
                }`}
              >
                <p>{msg.content}</p>
                {msg.proposed_action && (
                  <div className="mt-3 rounded-xl border border-gb-border bg-white p-3 text-gb-ink">
                    <p className="text-sm font-semibold">{msg.proposed_action.summary}</p>
                    {msg.proposed_action.irreversible && (
                      <p className="mt-1 text-sm text-gb-alert-text">Cette action ne pourra pas être annulée.</p>
                    )}
                    {msg.proposed_action.status === "pending_confirmation" ? (
                      <div className="mt-3 flex gap-2">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() =>
                            onSendChat({
                              message: "Confirmer l'action",
                              confirm_action_id: msg.proposed_action?.action_id,
                            })
                          }
                          className="rounded-lg bg-gb-ink px-4 py-2 text-sm font-semibold text-white"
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
                          className="rounded-lg border border-gb-border px-4 py-2 text-sm font-semibold text-gb-ink-muted"
                        >
                          Annuler
                        </button>
                      </div>
                    ) : (
                      <p className="mt-1.5 text-sm text-gb-ink-muted">
                        {msg.proposed_action.status === "executed" ? "Fait." : "Annulé."}
                      </p>
                    )}
                  </div>
                )}
              </div>
            ))}
            {session.chat_history.length === 0 && (
              <p className="text-[15px] text-gb-ink-muted">
                Demandez une modification en français, à l&apos;écrit ou à la voix.
              </p>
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
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              disabled={isBusy}
              aria-label="Message pour modifier l'app"
              placeholder="Ex : ajoute une rubrique Promotions"
              className="min-w-0 flex-1 rounded-xl border border-gb-border bg-[#FCFAF8] px-4 py-2.5 text-[15px] text-gb-ink placeholder:text-gb-ink-subtle focus:border-gb-ink/40 focus:bg-white focus:outline-none"
            />
            <IconButton label={isListening ? "Arrêter la dictée" : "Dicter au micro"} onClick={handleVoice}>
              {isListening ? <Square className="h-3.5 w-3.5 fill-current text-gb-alert-text" /> : <Mic className="h-4 w-4" />}
            </IconButton>
            <button
              type="submit"
              disabled={isBusy || !chatInput.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-gb-ink px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40"
            >
              <Send className="h-4 w-4" /> Envoyer
            </button>
          </form>
        </Card>
      )}
    </PanelShell>
  );
}

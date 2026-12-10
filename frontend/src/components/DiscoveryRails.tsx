"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  Loader2,
  Palette,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import type { SessionState } from "@/types/studio";
import type { ResolvePayload } from "@/lib/api";

interface DiscoveryRailsProps {
  session: SessionState;
  isResolving: boolean;
  onResolve: (payload: ResolvePayload) => void;
}

export function DiscoveryRails({
  session,
  isResolving,
  onResolve,
}: DiscoveryRailsProps) {
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const {
    timeline,
    completeness,
    contradictions,
    interview_questions,
    blueprint,
    phase,
  } = session;

  const unresolvedContradictions = contradictions.filter((c) => !c.resolved);
  const unansweredQuestions = interview_questions.filter((q) => !q.answered);

  const handleChooseContradiction = (
    contradictionId: string,
    optionId: string
  ) => {
    onResolve({
      contradiction_resolutions: { [contradictionId]: optionId },
    });
  };

  const handleSubmitAnswer = (questionId: string, value: string) => {
    const trimmed = value.trim();
    if (!trimmed) return;
    onResolve({
      interview_answers: { [questionId]: trimmed },
    });
  };

  const handleSelectPalette = (paletteId: string) => {
    onResolve({ selected_palette_id: paletteId });
  };

  return (
    <div className="space-y-4">
      {/* 1. Live SSE Timeline */}
      <section className="gb-card p-4">
        <div className="flex items-center justify-between">
          <h3 className="font-heading text-sm font-bold text-gb-ink">
            Pipeline d&apos;analyse en direct
          </h3>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-gb-surface-ice px-2.5 py-0.5 text-[11px] font-semibold text-gb-primary-dark">
            {phase === "analyzing" ? (
              <>
                <Loader2 className="h-3 w-3 animate-spin" />
                En cours
              </>
            ) : (
              <>
                <CheckCircle2 className="h-3 w-3 text-gb-success" />
                Prêt à valider
              </>
            )}
          </span>
        </div>

        <ol className="mt-3 space-y-2">
          {timeline.map((step) => (
            <li
              key={step.id}
              className="flex items-start gap-2.5 rounded-xl bg-gb-canvas/70 px-3 py-2 text-xs"
            >
              {step.status === "done" ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-gb-success" />
              ) : step.status === "warning" ? (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-gb-warn" />
              ) : (
                <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-gb-primary" />
              )}
              <div className="min-w-0 flex-1">
                <p className="font-semibold text-gb-ink">{step.label}</p>
                <p className="text-[11px] text-gb-ink-subtle">{step.detail}</p>
              </div>
            </li>
          ))}
          {timeline.length === 0 && (
            <li className="flex items-center gap-2 text-xs text-gb-ink-subtle">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-gb-primary" />
              Initialisation de la collecte…
            </li>
          )}
        </ol>
      </section>

      {/* 2. Completeness vs Reliability Score */}
      {completeness && (
        <section className="gb-card p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-heading text-sm font-bold text-gb-ink">
              Complétude &amp; Fiabilité
            </h3>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-gb-surface-ice px-2.5 py-0.5 text-xs font-bold text-gb-primary-dark">
                Complétude {completeness.overall_score}%
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-gb-success/10 px-2.5 py-0.5 text-xs font-bold text-gb-success">
                <ShieldCheck className="h-3.5 w-3.5" />
                Fiabilité {completeness.reliability_score}%
              </span>
            </div>
          </div>

          <div className="mt-3 space-y-2.5">
            {completeness.categories.map((cat) => (
              <div key={cat.category}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-gb-ink">{cat.label}</span>
                  <span className="text-[11px] text-gb-ink-subtle">
                    {cat.collected_count} collecté(s) · {cat.missing_count}{" "}
                    manquant(s) · <strong>{cat.score}%</strong>
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-gb-surface-ice">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-gb-primary to-gb-primary-dark transition-all duration-500"
                    style={{ width: `${Math.min(100, Math.max(4, cat.score))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 3. Contradictions (1-click resolution) */}
      {contradictions.length > 0 && (
        <section className="gb-card border-gb-alert/40 bg-gb-alert-bg/40 p-4">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-gb-alert" />
            <h3 className="font-heading text-sm font-bold text-gb-ink">
              Contradictions inter-sources ({unresolvedContradictions.length}{" "}
              restante{unresolvedContradictions.length > 1 ? "s" : ""})
            </h3>
          </div>

          <div className="mt-3 space-y-3">
            {contradictions.map((c) => (
              <div
                key={c.id}
                className="rounded-xl border border-gb-border bg-white p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-bold text-gb-ink">{c.label}</p>
                  {c.resolved && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-gb-success/10 px-2 py-0.5 text-[10px] font-semibold text-gb-success">
                      <CheckCircle2 className="h-3 w-3" />
                      Tranché
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-[11px] text-gb-ink-subtle">
                  {c.description}
                </p>

                <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
                  {c.options.map((opt) => {
                    const isChosen = c.chosen_option_id === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        disabled={isResolving}
                        onClick={() => handleChooseContradiction(c.id, opt.id)}
                        className={`rounded-xl border p-2.5 text-left transition ${
                          isChosen
                            ? "border-gb-success bg-gb-success/10"
                            : "border-gb-border bg-gb-canvas/50 hover:border-gb-primary"
                        }`}
                      >
                        <p className="text-xs font-semibold text-gb-ink">
                          {opt.value}
                        </p>
                        <p className="mt-1 text-[10px] text-gb-ink-subtle">
                          Source : {opt.source} ({Math.round(opt.confidence * 100)}
                          %)
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 4. Express Interview (max 3 questions) */}
      {interview_questions.length > 0 && (
        <section className="gb-card border-gb-warn/40 bg-gb-warn-bg/50 p-4">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-4 w-4 text-gb-warn" />
            <h3 className="font-heading text-sm font-bold text-gb-ink">
              Interview express ({unansweredQuestions.length} question
              {unansweredQuestions.length > 1 ? "s" : ""})
            </h3>
          </div>

          <div className="mt-3 space-y-3">
            {interview_questions.slice(0, 3).map((q) => (
              <div
                key={q.id}
                className="rounded-xl border border-gb-border bg-white p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold text-gb-ink">
                    {q.question}
                  </p>
                  {q.answered && (
                    <span className="rounded-full bg-gb-success/10 px-2 py-0.5 text-[10px] font-semibold text-gb-success">
                      Validé
                    </span>
                  )}
                </div>

                {q.quick_options.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {q.quick_options.map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        disabled={isResolving}
                        onClick={() => handleSubmitAnswer(q.id, opt)}
                        className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                          q.answer === opt
                            ? "border-gb-primary bg-gb-surface-ice text-gb-primary-dark"
                            : "border-gb-border bg-gb-canvas text-gb-ink-muted hover:border-gb-primary/50"
                        }`}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                )}

                <div className="mt-2 flex gap-2">
                  <input
                    type="text"
                    value={answers[q.id] ?? q.answer ?? ""}
                    onChange={(e) =>
                      setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                    }
                    placeholder={q.placeholder}
                    className="flex-1 rounded-xl border border-gb-border bg-gb-canvas px-3 py-1.5 text-xs text-gb-ink focus:border-gb-primary focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={isResolving}
                    onClick={() =>
                      handleSubmitAnswer(q.id, answers[q.id] ?? q.answer ?? "")
                    }
                    className="rounded-xl bg-gb-primary px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-gb-primary-dark disabled:opacity-50"
                  >
                    Valider
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 5. Brand Uplift WCAG (3 ambiances) */}
      {blueprint && blueprint.palettes.length > 0 && (
        <section className="gb-card p-4">
          <div className="flex items-center gap-2">
            <Palette className="h-4 w-4 text-gb-primary" />
            <h3 className="font-heading text-sm font-bold text-gb-ink">
              Brand Uplift WCAG 2.1 (3 ambiances)
            </h3>
          </div>

          <div className="mt-3 grid gap-2.5 sm:grid-cols-3">
            {blueprint.palettes.map((pal) => {
              const selected = blueprint.selected_palette_id === pal.id;
              return (
                <button
                  key={pal.id}
                  type="button"
                  disabled={isResolving}
                  onClick={() => handleSelectPalette(pal.id)}
                  className={`rounded-xl border p-3 text-left transition ${
                    selected
                      ? "border-gb-primary bg-gb-surface-ice-soft ring-2 ring-gb-primary/20"
                      : "border-gb-border bg-white hover:border-gb-primary/40"
                  }`}
                >
                  <div className="flex items-center gap-1">
                    {[
                      pal.primary,
                      pal.primary_dark,
                      pal.accent,
                      pal.background,
                      pal.text_primary,
                    ].map((hex, i) => (
                      <span
                        key={i}
                        className="h-4 w-4 rounded-full border border-black/10"
                        style={{ backgroundColor: hex }}
                      />
                    ))}
                  </div>
                  <p className="mt-2 text-xs font-bold text-gb-ink">
                    {pal.name}
                  </p>
                  <p className="mt-0.5 text-[10px] text-gb-ink-subtle">
                    {pal.mood_tagline}
                  </p>
                  <div className="mt-2 inline-flex items-center gap-1 rounded-full bg-gb-success/10 px-2 py-0.5 text-[10px] font-semibold text-gb-success">
                    <span>
                      {pal.wcag_before_ratio.toFixed(1)}:1 →{" "}
                      {pal.wcag_after_ratio.toFixed(1)}:1
                    </span>
                    <span>({pal.wcag_level})</span>
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {/* 6. 3 Personas Auto-QA */}
      {blueprint && blueprint.personas_qa.length > 0 && (
        <section className="gb-card p-4">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-gb-ai" />
            <h3 className="font-heading text-sm font-bold text-gb-ink">
              Auto-QA · 3 Personas
            </h3>
          </div>
          <div className="mt-3 grid gap-2.5 sm:grid-cols-3">
            {blueprint.personas_qa.map((p) => (
              <div
                key={p.persona_name}
                className="rounded-xl border border-gb-border bg-gb-canvas/60 p-3"
              >
                <div className="flex items-center justify-between gap-1">
                  <p className="text-xs font-bold text-gb-ink">
                    {p.persona_name}
                  </p>
                  <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-bold text-gb-primary-dark">
                    {p.score}/100
                  </span>
                </div>
                <p className="text-[10px] font-medium text-gb-ink-subtle">
                  {p.role}
                </p>
                <p className="mt-1.5 text-[11px] text-gb-ink-muted">
                  {p.critique}
                </p>
                <p className="mt-1.5 text-[10px] font-semibold text-gb-success">
                  ✓ {p.fix_applied}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Proceed to Studio CTA */}
      {blueprint && (
        <div className="flex justify-end">
          <button
            type="button"
            disabled={isResolving}
            onClick={() => onResolve({ proceed_to_studio: true })}
            className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-gb-primary to-gb-primary-dark px-6 py-3 text-sm font-semibold text-white shadow-md transition hover:brightness-110 disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            <span>Ouvrir le Studio interactif</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}

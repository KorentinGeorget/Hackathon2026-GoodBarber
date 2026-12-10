"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
} from "lucide-react";
import {
  createSession,
  deployToGoodBarber,
  getDemos,
  getSession,
  ingestOsint,
  regenerateSession,
  resolveSession,
  sendMcpChat,
  subscribeSessionEvents,
  undoGoodBarberOperation,
  updateGoodBarberConfig,
  type ChatPayload,
  type CreateSessionPayload,
  type GoodBarberConfigPayload,
  type ResolvePayload,
} from "@/lib/api";
import type {
  DemoPreset,
  GoodBarberConfig,
  RegenerateTarget,
  SessionState,
} from "@/types/studio";
import { HomeLanding } from "@/components/HomeLanding";
import { LivingPhoneStage } from "@/components/LivingPhoneStage";
import {
  StepAnalysisPanel,
  StepArchitecturePanel,
  StepDeployPanel,
  StepIdentityPanel,
  StepVerificationPanel,
} from "@/components/StepPanels";
import { LaunchKitModal } from "@/components/LaunchKitModal";
import { GoodBarberConnectModal } from "@/components/GoodBarberConnectModal";
import { AdminMetricsDrawer } from "@/components/AdminMetricsDrawer";

const DEFAULT_GB_CONFIG: GoodBarberConfig = {
  connected: false,
  dry_run: true,
  host: "classic.goodbarber.dev",
  webzine_id: null,
};

// Phone pose per studio step: a gentle drift between steps, no tilt.
const PHONE_POSES = [
  { x: 0, y: 0, scale: 1 },
  { x: 0, y: 10, scale: 0.97 },
  { x: -8, y: 0, scale: 1 },
  { x: 0, y: -6, scale: 1.02 },
  { x: 8, y: 0, scale: 1 },
  { x: 0, y: 0, scale: 1 },
];

const STEP_LABELS = [
  "Accueil",
  "Analyse",
  "Données",
  "Identité",
  "Rubriques",
  "Déploiement",
];

export default function HomePage() {
  const [step, setStep] = useState<number>(0);
  const [direction, setDirection] = useState<1 | -1>(1);
  const [demos, setDemos] = useState<DemoPreset[]>([]);
  const [session, setSession] = useState<SessionState | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showLaunchKit, setShowLaunchKit] = useState(false);
  const [showConnect, setShowConnect] = useState(false);
  const [showMetrics, setShowMetrics] = useState(false);

  const eventSourceRef = useRef<EventSource | null>(null);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    getDemos()
      .then(setDemos)
      .catch(() => {
        // Fallback demos handled inside MultimodalComposer
      });
  }, []);

  const closeSse = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => closeSse();
  }, [closeSse]);

  const attachSse = useCallback(
    (sessionId: string) => {
      closeSse();
      // Events fire refreshes in bursts: only the latest request may update state,
      // otherwise a stale "analyzing" response can land after the final one.
      let lastSent = 0;
      let lastApplied = 0;
      const refresh = async () => {
        const seq = ++lastSent;
        try {
          const fresh = await getSession(sessionId);
          if (seq < lastApplied) return;
          lastApplied = seq;
          setSession(fresh);
          if (
            fresh.phase === "awaiting_validation" ||
            fresh.phase === "studio" ||
            fresh.phase === "deployed"
          ) {
            closeSse();
          }
        } catch {
          // ignore transient refresh error
        }
      };

      const es = subscribeSessionEvents(
        sessionId,
        {
          timeline_step: () => void refresh(),
          completeness_update: () => void refresh(),
          contradictions_ready: () => void refresh(),
          interview_ready: () => void refresh(),
          brand_uplift_ready: () => void refresh(),
          personas_qa_ready: () => void refresh(),
          blueprint_ready: () => void refresh(),
          phase_change: () => void refresh(),
          error: (payload) => {
            setError(
              typeof payload === "string"
                ? payload
                : "Erreur pendant l'analyse."
            );
          },
        },
        () => {
          void refresh();
        }
      );

      eventSourceRef.current = es;
    },
    [closeSse]
  );

  const handleStartSession = async (payload: CreateSessionPayload) => {
    setError(null);
    setIsSubmitting(true);
    try {
      const created = await createSession(payload);
      setSession(created);
      setDirection(1);
      setStep(1);
      if (
        created.phase === "analyzing" ||
        created.phase === "awaiting_validation"
      ) {
        attachSse(created.session_id);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de démarrer la session. Vérifiez que le backend tourne sur :8000."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleIngestOsint = async (rawJson: Record<string, unknown>) => {
    setError(null);
    setIsSubmitting(true);
    try {
      const created = await ingestOsint(rawJson);
      setSession(created);
      setDirection(1);
      setStep(1);
      attachSse(created.session_id);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Échec de l'import JSON OSINT."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResolve = async (payload: ResolvePayload) => {
    if (!session) return;
    setError(null);
    setIsBusy(true);
    try {
      const updated = await resolveSession(session.session_id, payload);
      setSession(updated);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Erreur lors de la mise à jour."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleRegenerate = async (
    target: RegenerateTarget,
    instruction?: string
  ) => {
    if (!session) return;
    setError(null);
    setIsBusy(true);
    try {
      const updated = await regenerateSession(
        session.session_id,
        target,
        instruction
      );
      setSession(updated);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Erreur lors de la régénération IA."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleSaveConnect = async (payload: GoodBarberConfigPayload) => {
    if (!session) {
      setShowConnect(false);
      return;
    }
    setError(null);
    setIsBusy(true);
    try {
      const updated = await updateGoodBarberConfig(session.session_id, payload);
      setSession(updated);
      setShowConnect(false);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Erreur de configuration GoodBarber."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleDeploy = async () => {
    if (!session) return;
    setError(null);
    setIsBusy(true);
    try {
      const updated = await deployToGoodBarber(session.session_id);
      setSession(updated);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Erreur lors du déploiement."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleUndo = async (journalId: string) => {
    if (!session) return;
    setError(null);
    setIsBusy(true);
    try {
      const updated = await undoGoodBarberOperation(
        session.session_id,
        journalId
      );
      setSession(updated);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Impossible d'annuler l'opération."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleSendChat = async (payload: ChatPayload) => {
    if (!session) return;
    setError(null);
    setIsBusy(true);
    try {
      const res = await sendMcpChat(session.session_id, payload);
      setSession(res.session);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Erreur du chat GoodBarber MCP."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const canGoNext =
    step === 1
      ? Boolean(session?.blueprint)
      : step >= 2 && step < 5 && Boolean(session?.blueprint);

  const sectionCount = session?.blueprint?.sections.length ?? 0;
  const footerHint =
    step === 1
      ? session?.blueprint
        ? "Analyse terminée"
        : "Analyse en cours…"
      : step === 4
        ? `${sectionCount} rubrique${sectionCount > 1 ? "s" : ""}`
        : step === 5
          ? ""
          : "Modifiable à tout moment";

  const handleBack = () => {
    setDirection(-1);
    if (step <= 1) {
      closeSse();
      setSession(null);
      setStep(0);
      setError(null);
      return;
    }
    setStep((s) => Math.max(0, s - 1));
  };

  const handleNext = () => {
    if (canGoNext) {
      setDirection(1);
      setStep((s) => Math.min(5, s + 1));
    }
  };

  const goToStep = (target: number) => {
    setDirection(target >= step ? 1 : -1);
    if (target === 0) {
      closeSse();
      setSession(null);
      setStep(0);
      setError(null);
      return;
    }
    setStep(target);
  };

  const gbConfig = session?.goodbarber_config ?? DEFAULT_GB_CONFIG;

  return (
    <div
      className={
        step === 0 ? "relative" : "relative h-dvh w-screen overflow-hidden bg-[#FAF6F1]"
      }
    >
      {/* Floating Error Toast */}
      <AnimatePresence>
        {error && (
          <motion.div
            role="alert"
            initial={{ opacity: 0, y: -12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            className="fixed top-4 left-1/2 z-40 flex -translate-x-1/2 items-center gap-2 rounded-full border border-gb-alert/35 bg-gb-alert-bg px-4 py-2 text-xs font-medium text-gb-ink shadow-md"
          >
            <AlertCircle className="h-4 w-4 shrink-0 text-gb-alert" />
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              aria-label="Fermer"
              className="ml-1 rounded-full px-1.5 text-gb-ink-subtle hover:text-gb-ink"
            >
              ×
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {step === 0 && (
        <HomeLanding
          demos={demos}
          isSubmitting={isSubmitting}
          onSubmit={handleStartSession}
          onIngestOsint={handleIngestOsint}
        />
      )}

      {step >= 1 && session && (
        <>
          {/* Studio header: logo + app name, then the step tracker */}
          <header className="relative z-20 h-20 border-b border-gb-border bg-white">
            <div className="mx-auto flex h-full w-full max-w-[1360px] items-center gap-10 px-6">
              <button
                type="button"
                onClick={() => goToStep(0)}
                title="Retour à l'accueil"
                className="flex shrink-0 flex-col items-start"
              >
                <img
                  src="/goodbarber-logo.svg"
                  alt="GoodBarber"
                  width={132}
                  height={28}
                  className="h-6 w-auto"
                />
                <span className="mt-1 max-w-[180px] truncate text-xs text-gb-ink-subtle">
                  {session.blueprint?.app_name ||
                    session.osint_bundle?.business_name ||
                    "Nouvelle app"}
                </span>
              </button>

              <ol aria-label="Étapes" className="hidden flex-1 items-center md:flex">
                {STEP_LABELS.map((label, idx) => {
                  if (idx === 0) return null;
                  const isCurrent = step === idx;
                  const isDone = idx < step;
                  const isReachable = idx === 1 || Boolean(session?.blueprint);
                  return (
                    <li key={label} className="flex flex-1 items-center last:flex-none">
                      <button
                        type="button"
                        disabled={!isReachable}
                        onClick={() => goToStep(idx)}
                        aria-current={isCurrent ? "step" : undefined}
                        className="flex shrink-0 items-center gap-2 text-sm disabled:cursor-not-allowed"
                      >
                        <span
                          className={`flex h-6 w-6 items-center justify-center rounded-full ${
                            isDone
                              ? "bg-gb-coral-text text-white"
                              : isCurrent
                                ? "border-2 border-gb-coral-text"
                                : "border-2 border-gb-border"
                          }`}
                        >
                          {isDone && <Check className="h-3.5 w-3.5" strokeWidth={3} />}
                          {isCurrent && <span className="h-2 w-2 rounded-full bg-gb-coral-text" />}
                        </span>
                        <span
                          className={
                            isCurrent
                              ? "font-semibold text-gb-coral-text"
                              : isDone
                                ? "font-medium text-gb-ink"
                                : "text-gb-ink-subtle"
                          }
                        >
                          {label}
                        </span>
                      </button>
                      {idx < STEP_LABELS.length - 1 && (
                        <span
                          aria-hidden="true"
                          className={`mx-3 h-px flex-1 ${isDone ? "bg-gb-coral-text" : "bg-gb-border"}`}
                        />
                      )}
                    </li>
                  );
                })}
              </ol>
            </div>
          </header>

          <main className="relative z-10 mx-auto grid h-[calc(100%-10rem)] w-full max-w-[1360px] grid-cols-1 gap-10 px-6 lg:grid-cols-[1fr_400px]">
            <div className="h-full overflow-hidden">
              <AnimatePresence mode="wait" custom={direction}>
                <motion.div
                  key={`panel-${step}`}
                  custom={direction}
                  variants={{
                    enter: (dir: number) => ({ x: dir * 40, opacity: 0 }),
                    center: { x: 0, opacity: 1 },
                    exit: (dir: number) => ({ x: dir * -30, opacity: 0 }),
                  }}
                  initial="enter"
                  animate="center"
                  exit="exit"
                  transition={{ type: "spring", stiffness: 290, damping: 30 }}
                  className="h-full"
                >
                  {step === 1 && <StepAnalysisPanel session={session} />}
                  {step === 2 && (
                    <StepVerificationPanel
                      session={session}
                      isBusy={isBusy}
                      onResolve={handleResolve}
                      onRegenerate={handleRegenerate}
                    />
                  )}
                  {step === 3 && (
                    <StepIdentityPanel
                      session={session}
                      isBusy={isBusy}
                      onResolve={handleResolve}
                      onRegenerate={handleRegenerate}
                    />
                  )}
                  {step === 4 && (
                    <StepArchitecturePanel
                      session={session}
                      isBusy={isBusy}
                      onResolve={handleResolve}
                      onRegenerate={handleRegenerate}
                    />
                  )}
                  {step === 5 && (
                    <StepDeployPanel
                      session={session}
                      isBusy={isBusy}
                      onDeploy={handleDeploy}
                      onUndo={handleUndo}
                      onSendChat={handleSendChat}
                      onOpenLaunchKit={() => setShowLaunchKit(true)}
                      onOpenConnect={() => setShowConnect(true)}
                      onOpenMetrics={() => setShowMetrics(true)}
                    />
                  )}
                </motion.div>
              </AnimatePresence>
            </div>

            {/* Live preview: the phone drifts gently from one step to the next */}
            <motion.div
              animate={reduceMotion ? undefined : PHONE_POSES[step]}
              transition={{ type: "spring", stiffness: 140, damping: 20 }}
              className="hidden h-full items-center justify-center lg:flex"
            >
              <LivingPhoneStage
                step={step}
                blueprint={session.blueprint}
                completeness={session.completeness}
                activeSeason={session.active_season}
                businessName={session.osint_bundle?.business_name}
              />
            </motion.div>
          </main>

          {/* Bottom bar */}
          <nav
            aria-label="Navigation des étapes"
            className="fixed inset-x-0 bottom-0 z-30 h-20 border-t border-gb-border bg-white"
          >
            <div className="mx-auto grid h-full w-full max-w-[1360px] grid-cols-[1fr_auto_1fr] items-center px-6">
              <button
                type="button"
                onClick={handleBack}
                className="inline-flex items-center gap-2 justify-self-start rounded-full px-2 py-2 text-[15px] font-semibold text-gb-ink hover:text-gb-coral-text"
              >
                <ArrowLeft className="h-4 w-4" />
                <span>{step === 1 ? "Accueil" : "Retour"}</span>
              </button>

              <p className="text-sm text-gb-ink-muted">{footerHint}</p>

              {step < 5 ? (
                <button
                  type="button"
                  disabled={!canGoNext}
                  onClick={handleNext}
                  className="gb-btn-primary inline-flex items-center gap-2 justify-self-end px-7 py-3 text-base font-semibold disabled:opacity-40"
                >
                  <span>Continuer</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
              ) : (
                <span />
              )}
            </div>
          </nav>
        </>
      )}

      {/* Modals & Drawer */}
      {session?.blueprint && (
        <LaunchKitModal
          open={showLaunchKit}
          appName={session.blueprint.app_name}
          launchKit={session.blueprint.launch_kit}
          onClose={() => setShowLaunchKit(false)}
        />
      )}

      <GoodBarberConnectModal
        open={showConnect}
        config={gbConfig}
        isSaving={isBusy}
        onSave={handleSaveConnect}
        onClose={() => setShowConnect(false)}
      />

      <AdminMetricsDrawer
        open={showMetrics}
        onClose={() => setShowMetrics(false)}
      />
    </div>
  );
}

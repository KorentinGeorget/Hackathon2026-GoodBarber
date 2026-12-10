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
import { AmbientStudioCanvas, STEP_TINTS } from "@/components/AmbientStudioCanvas";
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

// Phone pose per studio step: it drifts, zooms and tilts as the user moves through the flow.
const PHONE_POSES = [
  { x: 0, y: 0, scale: 1, rotate: 0, rotateY: 0 },
  { x: 0, y: 12, scale: 0.92, rotate: -2, rotateY: 10 },
  { x: -10, y: 0, scale: 0.96, rotate: 1.5, rotateY: -8 },
  { x: 0, y: -6, scale: 1.04, rotate: 0, rotateY: 0 },
  { x: 10, y: 0, scale: 0.98, rotate: -1.5, rotateY: 8 },
  { x: 0, y: 0, scale: 1, rotate: 0, rotateY: 0 },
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
      const refresh = async () => {
        try {
          const fresh = await getSession(sessionId);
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
        step === 0 ? "relative" : "relative h-dvh w-screen overflow-hidden"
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
          <AmbientStudioCanvas />

          {/* Minimal studio header: GoodBarber logo + app being built */}
          <header className="relative z-20 mx-auto flex h-16 w-full max-w-[1360px] items-center justify-between px-6">
            <button
              type="button"
              onClick={() => goToStep(0)}
              title="Retour à l'accueil"
              className="flex items-center"
            >
              <img
                src="/goodbarber-logo.svg"
                alt="GoodBarber"
                width={132}
                height={28}
                className="h-7 w-auto"
              />
            </button>
            <p className="max-w-[40%] truncate text-sm font-semibold text-gb-ink">
              {session.blueprint?.app_name ||
                session.osint_bundle?.business_name ||
                "Nouvelle app"}
            </p>
          </header>

          <main className="relative z-10 mx-auto grid h-[calc(100%-4rem)] w-full max-w-[1360px] grid-cols-1 gap-8 px-6 pt-2 pb-20 lg:grid-cols-[1fr_480px]">
            <div className="h-full overflow-hidden">
              <AnimatePresence mode="wait" custom={direction}>
                <motion.div
                  key={`panel-${step}`}
                  custom={direction}
                  variants={{
                    enter: (dir: number) => ({ x: dir * 48, opacity: 0 }),
                    center: { x: 0, opacity: 1 },
                    exit: (dir: number) => ({ x: dir * -36, opacity: 0 }),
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

            {/* Phone column: pastel stage tinted per step, the phone travels / zooms between steps */}
            <motion.div
              animate={{ backgroundColor: STEP_TINTS[step] }}
              transition={{ duration: 0.5 }}
              className="relative hidden h-full items-center justify-center overflow-hidden rounded-[40px] lg:flex"
              style={{ perspective: 1400 }}
            >
              <motion.div
                animate={reduceMotion ? undefined : PHONE_POSES[step]}
                transition={{ type: "spring", stiffness: 140, damping: 18 }}
                className="flex h-full w-full items-center justify-center"
              >
                <LivingPhoneStage
                  step={step}
                  blueprint={session.blueprint}
                  completeness={session.completeness}
                  activeSeason={session.active_season}
                  businessName={session.osint_bundle?.business_name}
                />
              </motion.div>
            </motion.div>
          </main>

          {/* Step navigation */}
          <nav
            aria-label="Navigation des étapes"
            className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-between border-t border-gb-border bg-white px-6 py-3"
          >
            <motion.div
              aria-hidden="true"
              animate={{ scaleX: step / 5 }}
              transition={{ type: "spring", stiffness: 220, damping: 28 }}
              style={{ originX: 0 }}
              className="absolute inset-x-0 top-0 h-[3px] bg-gb-coral"
            />

            <button
              type="button"
              onClick={handleBack}
              className="inline-flex items-center gap-1.5 rounded-full border border-gb-border px-4 py-2 text-sm font-medium text-gb-ink-muted transition-colors hover:border-gb-ink/30 hover:text-gb-ink"
            >
              <ArrowLeft className="h-4 w-4" />
              <span>{step === 1 ? "Accueil" : "Retour"}</span>
            </button>

            <ol className="flex items-center gap-1">
              {STEP_LABELS.map((label, idx) => {
                if (idx === 0) return null;
                const isCurrent = step === idx;
                const isReachable = idx === 1 || Boolean(session?.blueprint);
                return (
                  <li key={label}>
                    <button
                      type="button"
                      disabled={!isReachable}
                      onClick={() => goToStep(idx)}
                      aria-current={isCurrent ? "step" : undefined}
                      className={`relative flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium transition-colors duration-150 disabled:opacity-35 ${
                        isCurrent
                          ? "text-white"
                          : "text-gb-ink-subtle hover:text-gb-ink"
                      }`}
                    >
                      {isCurrent && (
                        <motion.span
                          layoutId="active-step-pill"
                          transition={{ type: "spring", stiffness: 340, damping: 30 }}
                          className="absolute inset-0 -z-10 rounded-full bg-gb-ink"
                        />
                      )}
                      <span
                        className={`flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-bold tabular-nums ${
                          isCurrent
                            ? "bg-white/15"
                            : idx < step
                              ? "bg-gb-success text-white"
                              : "bg-gb-canvas"
                        }`}
                      >
                        {idx < step ? <Check className="h-3 w-3" strokeWidth={3} /> : idx}
                      </span>
                      <span className="hidden md:inline">{label}</span>
                    </button>
                  </li>
                );
              })}
            </ol>

            {step < 5 ? (
              <button
                type="button"
                disabled={!canGoNext}
                onClick={handleNext}
                className="gb-btn-primary inline-flex items-center gap-1.5 px-5 py-2 text-sm font-semibold disabled:opacity-40"
              >
                <span>Continuer</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            ) : (
              <div className="w-[120px]" />
            )}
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

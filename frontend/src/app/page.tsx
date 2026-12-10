"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useAnimationControls,
  useReducedMotion,
  useSpring,
} from "framer-motion";
import {
  AlertCircle,
  ArrowRight,
  Check,
  ChevronLeft,
} from "lucide-react";
import {
  chooseCompany,
  createSession,
  getSession,
  ingestOsint,
  refreshPreview,
  regenerateSession,
  resolveSession,
  sendAgentMessage,
  startBuild,
  subscribeSessionEvents,
  type CreateSessionPayload,
  type ResolvePayload,
} from "@/lib/api";
import type {
  RegenerateTarget,
  SessionState,
} from "@/types/studio";
import { HomeLanding } from "@/components/HomeLanding";
import { LivingPhoneStage } from "@/components/LivingPhoneStage";
import {
  StepAnalysisPanel,
  StepApproachPanel,
  StepBuildPanel,
  StepChatPanel,
  StepVerificationPanel,
} from "@/components/StepPanels";
import { LaunchKitModal } from "@/components/LaunchKitModal";


const STEP_LABELS = [
  "Accueil",
  "Analyse",
  "Informations",
  "Approche",
  "Construction",
  "Ajustements",
];

export default function HomePage() {
  const [step, setStep] = useState<number>(0);
  const [direction, setDirection] = useState<1 | -1>(1);
  const [session, setSession] = useState<SessionState | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showLaunchKit, setShowLaunchKit] = useState(false);
  const [notifyEnabled, setNotifyEnabled] = useState(false);

  /** Returns a message to show when notifications cannot be turned on (null when they are on). */
  const handleRequestNotify = useCallback(async (): Promise<string | null> => {
    if (typeof window === "undefined") return null;
    if (!("Notification" in window)) {
      return globalThis.isSecureContext
        ? "Ce navigateur ne gère pas les notifications. L'onglet affichera ✓ quand ce sera prêt."
        : "Notifications impossibles sur une adresse http:// autre que localhost. L'onglet affichera ✓ quand ce sera prêt.";
    }
    let perm = Notification.permission;
    if (perm === "default") {
      try {
        perm = await Notification.requestPermission();
      } catch {
        perm = "denied";
      }
    }
    if (perm !== "granted") {
      return "Notifications bloquées pour ce site : autorisez-les dans les réglages du navigateur (icône à gauche de l'adresse).";
    }
    setNotifyEnabled(true);
    try {
      new Notification("Notifications activées", { body: "Nous vous préviendrons ici dès que c'est prêt.", icon: "/icon.svg" });
    } catch {
      // Android Chrome only allows notifications from a service worker: the ✓ in the tab title remains.
    }
    return null;
  }, []);

  const notifyUser = useCallback(
    (title: string, body: string) => {
      if (typeof document !== "undefined" && document.hidden) {
        document.title = `✓ ${title} — GoodBarber`;
      }
      if (
        notifyEnabled &&
        typeof window !== "undefined" &&
        "Notification" in window &&
        Notification.permission === "granted"
      ) {
        try {
          const n = new Notification(title, { body, icon: "/icon.svg" });
          n.onclick = () => {
            window.focus();
            n.close();
          };
        } catch {
          // ignore notification error
        }
      }
    },
    [notifyEnabled]
  );

  useEffect(() => {
    const onVisible = () => {
      if (!document.hidden && document.title.startsWith("✓ ")) {
        document.title = "GoodBarber — Votre app montée pour vous";
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, []);

  const prevAnalyzingRef = useRef(false);
  const prevBuildingRef = useRef(false);
  useEffect(() => {
    const isAnalyzing = Boolean(session && (session.phase === "analyzing" || !session.blueprint));
    if (prevAnalyzingRef.current && !isAnalyzing && session?.blueprint) {
      notifyUser("Analyse terminée", `Vos informations pour ${session.blueprint.app_name} sont prêtes.`);
    }
    prevAnalyzingRef.current = isAnalyzing;

    const isBuilding = Boolean(session && session.agent_status === "running" && session.agent_task === "build");
    if (prevBuildingRef.current && !isBuilding && session?.app_built) {
      notifyUser("Votre app est prête", `${session.blueprint?.app_name || "Votre app"} a été construite dans GoodBarber.`);
    }
    prevBuildingRef.current = isBuilding;
  }, [session, notifyUser]);

  const handleRefreshPreview = useCallback(async () => {
    if (!session) return;
    try {
      const updated = await refreshPreview(session.session_id);
      setSession(updated);
    } catch {
      // keep current preview url
    }
  }, [session]);

  const eventSourceRef = useRef<EventSource | null>(null);
  const reduceMotion = useReducedMotion();
  const phoneHop = useAnimationControls();
  const prevStepRef = useRef(step);
  const [updateTick, setUpdateTick] = useState(0);

  // The phone follows the cursor with a light 3D tilt (rotation only: it never moves up).
  const tiltX = useSpring(0, { stiffness: 110, damping: 18 });
  const tiltY = useSpring(0, { stiffness: 110, damping: 18 });
  const handleTilt = (e: React.MouseEvent) => {
    if (reduceMotion) return;
    const nx = e.clientX / window.innerWidth - 0.5;
    const ny = e.clientY / window.innerHeight - 0.5;
    tiltY.set(nx * 9);
    tiltX.set(-ny * 6);
  };
  const resetTilt = () => {
    tiltX.set(0);
    tiltY.set(0);
  };

  // On each step change the phone turns slightly toward where we're going, steps back and settles.
  useEffect(() => {
    const prev = prevStepRef.current;
    prevStepRef.current = step;
    if (reduceMotion || step === 0 || prev === step) return;
    void phoneHop.start({
      rotateY: [0, direction * -12, 0],
      rotateZ: [0, direction * 1, 0],
      scale: [1, 0.95, 1],
      transition: { duration: 0.8, times: [0, 0.4, 1], ease: [0.22, 1, 0.36, 1] },
    });
  }, [step, direction, reduceMotion, phoneHop]);

  // Every change to the app (colours, name, facts, sections) is announced under the preview.
  const bp = session?.blueprint;
  const appSignature = bp
    ? [
        bp.selected_palette_id,
        bp.app_name,
        bp.tagline,
        bp.palettes.map((p) => p.id).join(","),
        bp.facts.map((f) => f.value).join("|"),
        bp.sections.map((sec) => `${sec.title}:${sec.items.length}`).join("|"),
      ].join("#")
    : "";
  const prevSignatureRef = useRef(appSignature);
  useEffect(() => {
    const prev = prevSignatureRef.current;
    prevSignatureRef.current = appSignature;
    if (!appSignature || prev === appSignature) return;
    // The phone itself stays still: the change animates inside its screen (LivingPhoneStage).
    setUpdateTick((t) => t + 1);
  }, [appSignature]);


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

  const handleChooseCompany = async (index: number | null) => {
    if (!session) return;
    setError(null);
    try {
      setSession(await chooseCompany(session.session_id, index));
      attachSse(session.session_id); // the paused pipeline closed its event stream
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de reprendre l'analyse.");
    }
  };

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
        err instanceof Error ? err.message : "Échec de l'import du dossier JSON."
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

  // Build and chat run as background agent jobs on the server.
  const runAgent = async (call: () => Promise<SessionState>, fallback: string) => {
    setError(null);
    setIsBusy(true);
    try {
      setSession(await call());
    } catch (err) {
      setError(err instanceof Error ? err.message : fallback);
    } finally {
      setIsBusy(false);
    }
  };
  const handleBuild = (resume = false) =>
    session && runAgent(() => startBuild(session.session_id, resume), "Impossible de lancer la construction.");
  const handleSendChat = (message: string) =>
    session && runAgent(() => sendAgentMessage(session.session_id, message), "Message non envoyé.");

  // Poll the session while the agent works in GoodBarber (anti-stale sequence guard).
  const agentRunning = session?.agent_status === "running";
  const sessionId = session?.session_id;
  useEffect(() => {
    if (!agentRunning || !sessionId) return;
    let cancelled = false;
    let lastSent = 0;
    let lastApplied = 0;
    const poll = () => {
      const seq = ++lastSent;
      getSession(sessionId)
        .then((fresh) => {
          if (cancelled || seq < lastApplied) return;
          lastApplied = seq;
          setSession(fresh);
        })
        .catch(() => {});
    };
    const timer = setInterval(poll, 1200);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [agentRunning, sessionId]);

  const canGoNext =
    step === 4
      ? Boolean(session?.app_built) && !agentRunning
      : step >= 1 && step < 5 && Boolean(session?.blueprint);

  // When "Suivant" becomes available (analysis done, app built), it gives one small nudge.
  const nextNudge = useAnimationControls();
  const prevCanGoNextRef = useRef(canGoNext);
  useEffect(() => {
    const was = prevCanGoNextRef.current;
    prevCanGoNextRef.current = canGoNext;
    if (!canGoNext || was || reduceMotion) return;
    void nextNudge.start({
      scale: [1, 1.06, 0.98, 1],
      transition: { duration: 0.6, times: [0, 0.35, 0.7, 1], ease: "easeOut" },
    });
  }, [canGoNext, reduceMotion, nextNudge]);

  const footerHint =
    step === 1
      ? session?.blueprint
        ? ""
        : "Analyse en cours…"
      : step === 4
        ? agentRunning
          ? "L'agent travaille dans GoodBarber…"
          : session?.app_built
            ? "App construite"
            : "Lancez la construction pour continuer"
        : "";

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


  return (
    <div
      className={
        step === 0 ? "relative" : "relative h-dvh w-screen overflow-hidden bg-white"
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
          isSubmitting={isSubmitting}
          onSubmit={handleStartSession}
          onIngestOsint={handleIngestOsint}
        />
      )}

      {step >= 1 && session && (
        <>
          {/* Studio header: logo (or Retour) + numbered GoodBarber stepper */}
          <header className="relative z-20 h-[104px] bg-white">
            <div className="mx-auto flex h-full w-full max-w-[1360px] items-center gap-10 px-6">
              <div className="flex w-[200px] shrink-0 items-center">
                <AnimatePresence mode="wait" initial={false}>
                  {step === 1 ? (
                    <motion.button
                      key="logo"
                      type="button"
                      onClick={() => goToStep(0)}
                      title="Retour à l'accueil"
                      initial={{ opacity: 0, y: -6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: 6 }}
                      transition={{ duration: 0.2 }}
                    >
                      <img
                        src="/goodbarber-logo.svg"
                        alt="GoodBarber"
                        width={150}
                        height={32}
                        className="h-8 w-auto"
                      />
                    </motion.button>
                  ) : (
                    <motion.button
                      key="back"
                      type="button"
                      onClick={handleBack}
                      initial={{ opacity: 0, y: -6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: 6 }}
                      transition={{ duration: 0.2 }}
                      className="gb-btn-outline inline-flex items-center gap-1.5 py-2.5 pr-5 pl-3.5 text-[15px] font-medium"
                    >
                      <ChevronLeft className="h-5 w-5" />
                      Retour
                    </motion.button>
                  )}
                </AnimatePresence>
              </div>

              <ol aria-label="Étapes" className="hidden flex-1 items-start md:flex">
                {STEP_LABELS.map((label, idx) => {
                  if (idx === 0) return null;
                  const isCurrent = step === idx;
                  const isDone = idx < step;
                  const isReachable = idx === 1 || Boolean(session?.blueprint);
                  const isLast = idx === STEP_LABELS.length - 1;
                  return (
                    <li key={label} className="relative flex flex-1 justify-center">
                      {/* Connector to the next step, filled in coral once this one is done */}
                      {!isLast && (
                        <span
                          aria-hidden="true"
                          className="absolute top-5 left-1/2 h-[3px] w-full bg-gb-peach-card"
                        >
                          <motion.span
                            className="absolute inset-y-0 left-0 w-full origin-left bg-gb-coral"
                            initial={false}
                            animate={{ scaleX: isDone ? 1 : 0 }}
                            transition={{ duration: reduceMotion ? 0 : 0.5, ease: [0.22, 1, 0.36, 1] }}
                          />
                        </span>
                      )}
                      <button
                        type="button"
                        disabled={!isReachable}
                        onClick={() => goToStep(idx)}
                        aria-current={isCurrent ? "step" : undefined}
                        className="group relative z-10 flex flex-col items-center gap-3 disabled:cursor-not-allowed"
                      >
                        <motion.span
                          initial={false}
                          animate={{ scale: isCurrent ? 1.06 : 1 }}
                          transition={{ type: "spring", stiffness: 400, damping: 22 }}
                          className={`flex h-10 w-10 items-center justify-center rounded-full font-heading text-[17px] font-semibold transition-colors duration-300 ${
                            isDone
                              ? "bg-gb-coral text-white"
                              : isCurrent
                                ? "border-2 border-gb-coral bg-white text-gb-coral-text"
                                : "bg-gb-peach-card text-[#F7A59A] group-enabled:group-hover:bg-gb-peach-ring"
                          }`}
                        >
                          {isDone ? (
                            <motion.span
                              initial={reduceMotion ? false : { scale: 0, rotate: -30 }}
                              animate={{ scale: 1, rotate: 0 }}
                              transition={{ type: "spring", stiffness: 500, damping: 18 }}
                            >
                              <Check className="h-5 w-5" strokeWidth={3} />
                            </motion.span>
                          ) : (
                            idx
                          )}
                        </motion.span>
                        <span
                          className={`text-[15px] transition-colors duration-300 ${
                            isCurrent || isDone ? "text-gb-coral-text" : "text-gb-ink"
                          }`}
                        >
                          {label}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ol>
            </div>
          </header>

          <main
            onMouseMove={handleTilt}
            onMouseLeave={resetTilt}
            className="gb-cream-band relative z-10 h-[calc(100%-104px)] w-full"
          >
            <div className="mx-auto grid h-full w-full max-w-[1360px] grid-cols-1 gap-12 px-6 lg:grid-cols-[1fr_460px]">
              <div className="relative h-full overflow-hidden">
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
                    {step === 1 && (
                      <StepAnalysisPanel
                        session={session}
                        notifyEnabled={notifyEnabled}
                        onRequestNotify={handleRequestNotify}
                        onChooseCompany={handleChooseCompany}
                      />
                    )}
                    {step === 2 && (
                      <StepVerificationPanel
                        session={session}
                        isBusy={isBusy}
                        onResolve={handleResolve}
                        onRegenerate={handleRegenerate}
                      />
                    )}
                    {step === 3 && (
                      <StepApproachPanel
                        session={session}
                        isBusy={isBusy}
                        onResolve={handleResolve}
                        onRegenerate={handleRegenerate}
                      />
                    )}
                    {step === 4 && (
                      <StepBuildPanel
                        session={session}
                        isBusy={isBusy}
                        onBuild={() => handleBuild()}
                        onResume={() => handleBuild(true)}
                        onOpenLaunchKit={() => setShowLaunchKit(true)}
                        notifyEnabled={notifyEnabled}
                        onRequestNotify={handleRequestNotify}
                      />
                    )}
                    {step === 5 && (
                      <StepChatPanel session={session} isBusy={isBusy} onSend={handleSendChat} />
                    )}
                  </motion.div>
                </AnimatePresence>

                {/* Floating "Suivant": content fades out underneath, as in GoodBarber */}
                {step < 5 && (
                  <div className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-col items-center bg-gradient-to-t from-white via-white/90 to-transparent pt-16 pb-7">
                    <AnimatePresence mode="wait">
                      {footerHint && (
                        <motion.p
                          key={footerHint}
                          initial={{ opacity: 0, y: 4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -4 }}
                          transition={{ duration: 0.2 }}
                          className="mb-3 text-sm text-gb-ink-muted"
                        >
                          {footerHint}
                        </motion.p>
                      )}
                    </AnimatePresence>
                    <motion.div animate={nextNudge} className="pointer-events-auto flex w-full max-w-[400px] justify-center">
                    <button
                      type="button"
                      disabled={!canGoNext}
                      onClick={handleNext}
                      className="gb-btn-next pointer-events-auto inline-flex h-16 w-full max-w-[400px] items-center justify-center gap-3 font-heading text-[22px] font-medium"
                    >
                      Suivant
                      <ArrowRight className="gb-arrow h-6 w-6" strokeWidth={2.25} />
                    </button>
                    </motion.div>
                  </div>
                )}
              </div>

              {/* Live preview: follows the cursor, turns on step change, reacts to every change */}
              <div
                className="hidden h-full flex-col items-center justify-center pt-3 pb-4 lg:flex"
                style={{ perspective: 1400 }}
              >
                <motion.div style={{ rotateX: tiltX, rotateY: tiltY, transformStyle: "preserve-3d" }}>
                  <motion.div animate={phoneHop} style={{ transformStyle: "preserve-3d" }}>
                    <LivingPhoneStage
                      step={step}
                      updateTick={updateTick}
                      blueprint={session.blueprint}
                      completeness={session.completeness}
                      businessName={session.osint_bundle?.business_name}
                      coverUrl={session.osint_bundle?.media_photos?.[0]?.url}
                      logoUrl={session.osint_bundle?.logo_url}
                      previewUrl={session.preview_url}
                      onRefreshPreview={handleRefreshPreview}
                      shots={session.preview_shots}
                      shotsUpdating={session.preview_shots_status === "running"}
                    />
                  </motion.div>
                </motion.div>
              </div>
            </div>
          </main>
        </>
      )}

      {/* Modals & Drawer */}
      {session?.blueprint && (
        <LaunchKitModal
          open={showLaunchKit}
          appName={session.blueprint.app_name}
          launchKit={session.blueprint.launch_kit}
          previewUrl={session.preview_url}
          telemetry={session.telemetry}
          facts={session.blueprint.facts}
          osintBundle={session.osint_bundle}
          onClose={() => setShowLaunchKit(false)}
        />
      )}

    </div>
  );
}

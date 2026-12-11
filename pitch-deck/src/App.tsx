import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, LayoutGroup, motion } from "framer-motion";
import { ChevronLeft, ChevronRight, Grid, Maximize2, Timer, FileText } from "lucide-react";
import { Slide01Trailer } from "./slides/Slide01Trailer";
import { Slide02Team } from "./slides/Slide02Team";
import { Slide03Architecture } from "./slides/Slide03Architecture";
import { Slide04Features } from "./slides/Slide04Features";
import { Slide05DemoGH } from "./slides/Slide05DemoGH";
import { Slide06DemoSplit } from "./slides/Slide06DemoSplit";
import { Slide07ImpactLimits } from "./slides/Slide07ImpactLimits";
import { Slide075Perspectives } from "./slides/Slide075Perspectives";
import { Slide08ClosingQR } from "./slides/Slide08ClosingQR";
import { MAGIC } from "./motion";

interface SlideMeta {
  id: string;
  title: string;
  maxStep: number;
  budget: string;
  bg: string;
  orbColor: string;
  notes: string;
}

const SLIDES: SlideMeta[] = [
  {
    id: "trailer",
    title: "Trailer Cinéma (25 s)",
    maxStep: 0,
    budget: "0:00 – 0:25",
    bg: "#141E2B",
    orbColor: "rgba(254,108,117,0.22)",
    notes: "Lancer le trailer MP4 avec musique et bruitages (25 s), puis enchaîner sur →.",
  },
  {
    id: "team",
    title: "L'équipe",
    maxStep: 4,
    budget: "0:25 – 0:42",
    bg: "#141E2B",
    orbColor: "rgba(254,108,117,0.16)",
    notes: "4 zooms rapides → : Eva (CEO), Korentin (Lead Dev), Matéo (Back-end), Théo (Front-end, orateur) en dernier.",
  },
  {
    id: "arch",
    title: "Comment ça fonctionne",
    maxStep: 2,
    budget: "0:42 – 1:18",
    bg: "#FAF6F1",
    orbColor: "rgba(254,108,117,0.12)",
    notes: "Flux 4 étapes : appuyer sur la collecte au-delà du site (avis, concurrents, Open Data) + validation humaine (l'IA peut halluciner, l'utilisateur vérifie et corrige). Le 4e bloc se transforme en MacBook.",
  },
  {
    id: "features",
    title: "4 fonctionnalités phares (PC + iPhone 3D)",
    maxStep: 4,
    budget: "1:18 – 2:05",
    bg: "#FFFFFF",
    orbColor: "rgba(254,108,117,0.10)",
    notes: "4 zooms PC + iPhone : (1) Multimodalité & toute empreinte numérique, (2) Simplicité + garde-fou humain anti-hallucination, (3) Au-delà de la partie émergée de l'iceberg, (4) Retouches chat post-génération.",
  },
  {
    id: "demo-gh",
    title: "Démo 1 : GH Maçonnerie",
    maxStep: 0,
    budget: "2:05 – 3:15",
    bg: "#FAF6F1",
    orbColor: "rgba(140,47,63,0.14)",
    notes: "Carte de visite → choix d'horaires → édition live → régénération palette IA → retouche chat → vraie app multi-pages.",
  },
  {
    id: "demo-split",
    title: "Comparatif : GH Maçonnerie & Corsica Ferries",
    maxStep: 0,
    budget: "3:15 – 4:15",
    bg: "#FAF6F1",
    orbColor: "rgba(37,43,106,0.14)",
    notes: "Les 2 vraies apps côte à côte : même studio, un artisan BTP et une grande marque, chacun à ses couleurs.",
  },
  {
    id: "impact",
    title: "En bref",
    maxStep: 0,
    budget: "4:15 – 4:35",
    bg: "#FFFFFF",
    orbColor: "rgba(254,108,117,0.10)",
    notes: "3 chiffres, un par un : 1 indice, ≈ 3 min de construction (+ ~4 min de recherche en amont, à dire si on demande), < 1 $ (mesuré, docs/COUTS.md).",
  },
  {
    id: "perspectives",
    title: "Et ce n'est que le début",
    maxStep: 0,
    budget: "4:35 – 4:45",
    bg: "#141E2B",
    orbColor: "rgba(254,108,117,0.20)",
    notes: "Les idées tombent toutes seules. En citer 2 (en rouge : extensions GoodBarber, IA locale), ton confiant : l'app est prête, voici la suite.",
  },
  {
    id: "qr",
    title: "Test Live sur Mobile",
    maxStep: 0,
    budget: "4:45 – 5:00",
    bg: "#141E2B",
    orbColor: "rgba(254,108,117,0.22)",
    notes: "Inviter le jury à scanner le QR code de l'application générée pendant les questions.",
  },
];

export default function App() {
  const [slideIdx, setSlideIdx] = useState(0);
  const [step, setStep] = useState(0);
  const [showHud, setShowHud] = useState(false);
  const [showGrid, setShowGrid] = useState(false);
  const [muted, setMuted] = useState(false);
  const [timerRunning, setTimerRunning] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(300);

  const meta = SLIDES[slideIdx];

  const next = useCallback(() => {
    if (step < SLIDES[slideIdx].maxStep) {
      setStep((s) => s + 1);
    } else if (slideIdx < SLIDES.length - 1) {
      setSlideIdx((i) => i + 1);
      setStep(0);
    }
  }, [slideIdx, step]);

  const prev = useCallback(() => {
    if (step > 0) {
      setStep((s) => s - 1);
    } else if (slideIdx > 0) {
      const target = slideIdx - 1;
      setSlideIdx(target);
      setStep(SLIDES[target].maxStep);
    }
  }, [slideIdx, step]);

  const jumpTo = useCallback((idx: number) => {
    setSlideIdx(idx);
    setStep(0);
    setShowGrid(false);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight" || e.key === "PageDown" || (e.key === " " && slideIdx > 0)) {
        e.preventDefault();
        next();
      } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
        e.preventDefault();
        prev();
      } else if (e.key === "Home") {
        jumpTo(0);
      } else if (e.key === "End") {
        jumpTo(SLIDES.length - 1);
      } else if (e.key.toLowerCase() === "p") {
        setShowHud((v) => !v);
      } else if (e.key.toLowerCase() === "g") {
        setShowGrid((v) => !v);
      } else if (e.key.toLowerCase() === "t") {
        setTimerRunning((v) => !v);
      } else if (e.key.toLowerCase() === "m") {
        setMuted((v) => !v);
      } else if (e.key.toLowerCase() === "f") {
        if (!document.fullscreenElement) {
          document.documentElement.requestFullscreen?.().catch(() => {});
        } else {
          document.exitFullscreen?.().catch(() => {});
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [next, prev, jumpTo, slideIdx]);

  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => {
      setSecondsLeft((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, [timerRunning]);

  const mm = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const ss = String(secondsLeft % 60).padStart(2, "0");
  const overallProgress =
    ((slideIdx + (meta.maxStep ? step / (meta.maxStep + 1) : 0)) / (SLIDES.length - 1)) * 100;

  return (
    <LayoutGroup>
      {/* Persistent living studio stage: smooth background & ambient light morphing */}
      <div className="relative h-screen w-screen overflow-hidden">
        {/* Background change = iris from the centre over the old colour: a dark/light colour tween goes through grey. */}
        <AnimatePresence initial={false}>
          <motion.div
            key={meta.bg}
            initial={{ clipPath: "circle(0% at 50% 50%)" }}
            animate={{ clipPath: "circle(75% at 50% 50%)" }}
            exit={{ opacity: 1, transition: { duration: 0.8 } }}
            transition={MAGIC}
            style={{ backgroundColor: meta.bg }}
            className="pointer-events-none absolute inset-0"
          />
        </AnimatePresence>
        <motion.div
          animate={{ backgroundColor: meta.orbColor }}
          transition={{ duration: 0.8 }}
          className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 h-[540px] w-[780px] rounded-full blur-[150px]"
        />

        <AnimatePresence mode="sync">
          <motion.div
            key={meta.id}
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 1.03 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-0 h-full w-full"
          >
            {slideIdx === 0 && (
              <Slide01Trailer
                onComplete={() => jumpTo(1)}
                muted={muted}
                onToggleMute={() => setMuted((m) => !m)}
              />
            )}
            {slideIdx === 1 && <Slide02Team step={step} />}
            {slideIdx === 2 && <Slide03Architecture step={step} />}
            {slideIdx === 3 && <Slide04Features step={step} />}
            {slideIdx === 4 && <Slide05DemoGH />}
            {slideIdx === 5 && <Slide06DemoSplit />}
            {slideIdx === 6 && <Slide07ImpactLimits />}
            {slideIdx === 7 && <Slide075Perspectives />}
            {slideIdx === 8 && <Slide08ClosingQR />}
          </motion.div>
        </AnimatePresence>

        {/* Discreet corner controls */}
        <div className="fixed bottom-4 right-5 z-30 flex items-center gap-1.5 opacity-45 hover:opacity-100 transition print:hidden">
          <button
            onClick={prev}
            className="rounded-full bg-white/90 border border-[#E9E2D9] p-1.5 text-[#1C2A39] shadow cursor-pointer"
            title="Précédent (←)"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="rounded-full bg-white/90 border border-[#E9E2D9] px-3 py-1 text-xs font-bold text-[#1C2A39] shadow tabular-nums">
            {slideIdx + 1} / {SLIDES.length}
          </span>
          <button
            onClick={next}
            className="rounded-full bg-white/90 border border-[#E9E2D9] p-1.5 text-[#1C2A39] shadow cursor-pointer"
            title="Suivant (→)"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
          <button
            onClick={() => setShowHud((v) => !v)}
            className="rounded-full bg-white/90 border border-[#E9E2D9] p-1.5 text-[#1C2A39] shadow cursor-pointer"
            title="Notes présentateur & Chrono (P)"
          >
            <FileText className="h-4 w-4" />
          </button>
          <button
            onClick={() => setShowGrid((v) => !v)}
            className="rounded-full bg-white/90 border border-[#E9E2D9] p-1.5 text-[#1C2A39] shadow cursor-pointer"
            title="Vue grille (G)"
          >
            <Grid className="h-4 w-4" />
          </button>
          <button
            onClick={() => document.documentElement.requestFullscreen?.().catch(() => {})}
            className="rounded-full bg-white/90 border border-[#E9E2D9] p-1.5 text-[#1C2A39] shadow cursor-pointer"
            title="Plein écran (F)"
          >
            <Maximize2 className="h-4 w-4" />
          </button>
        </div>

        {/* Presenter HUD (toggle with P) */}
        {showHud && (
          <div className="fixed bottom-14 left-6 z-40 max-w-xl rounded-2xl bg-[#1C2A39]/95 text-white p-4 shadow-2xl border border-white/15 backdrop-blur print:hidden">
            <div className="flex items-center justify-between gap-4 mb-2">
              <span className="text-xs font-extrabold uppercase tracking-wider text-[#FE6C75]">
                {meta.budget} · {meta.title}
              </span>
              <button
                onClick={() => setTimerRunning((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-mono font-bold hover:bg-white/20 cursor-pointer"
                title="Démarrer/Pause chrono (T)"
              >
                <Timer className="h-3.5 w-3.5 text-[#FE6C75]" />
                {mm}:{ss}
              </button>
            </div>
            <p className="text-xs text-white/85 leading-relaxed">{meta.notes}</p>
          </div>
        )}

        {/* Slide Grid Overview (toggle with G) */}
        {showGrid && (
          <div className="fixed inset-0 z-50 bg-[#141E2B]/92 backdrop-blur-md p-10 flex flex-col justify-center">
            <div className="max-w-5xl mx-auto w-full">
              <div className="flex items-center justify-between text-white mb-6">
                <h3 className="font-display text-2xl font-extrabold">Navigation rapide (8 slides)</h3>
                <button
                  onClick={() => setShowGrid(false)}
                  className="rounded-full bg-white/15 px-4 py-1.5 text-sm font-bold hover:bg-white/25 cursor-pointer"
                >
                  Fermer (G)
                </button>
              </div>
              <div className="grid grid-cols-4 gap-4">
                {SLIDES.map((s, idx) => (
                  <button
                    key={s.id}
                    onClick={() => jumpTo(idx)}
                    className={`rounded-2xl p-5 text-left transition cursor-pointer border-2 ${
                      idx === slideIdx
                        ? "bg-[#FFF3EE] border-[#FE6C75] text-[#1C2A39]"
                        : "bg-white/95 border-transparent text-[#1C2A39] hover:border-[#FE6C75]/60"
                    }`}
                  >
                    <p className="text-xs font-extrabold text-[#E8505A]">
                      Slide {idx + 1} · {s.budget}
                    </p>
                    <p className="font-display text-base font-extrabold mt-1">{s.title}</p>
                    <p className="text-xs text-[#556476] mt-2 line-clamp-2">{s.notes}</p>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Ultra-thin coral progress bar */}
        <div className="fixed bottom-0 inset-x-0 h-[3px] bg-black/10 z-40 print:hidden">
          <div
            className="h-full bg-[#FE6C75] transition-all duration-300"
            style={{ width: `${Math.min(100, Math.max(0, overallProgress))}%` }}
          />
        </div>
      </div>
    </LayoutGroup>
  );
}

"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "framer-motion";
import { QRCodeSVG } from "qrcode.react";
import {
  ArrowDown,
  ArrowRight,
  BatteryFull,
  Bell,
  Bot,
  CalendarDays,
  Check,
  CodeXml,
  FileText,
  Globe,
  House,
  Image as ImageIcon,
  LayoutGrid,
  MapPin,
  Mic,
  QrCode,
  ShoppingBag,
  Signal,
  Smartphone,
  Star,
  Undo2,
  UtensilsCrossed,
  Wifi,
} from "lucide-react";
import { MultimodalComposer } from "@/components/MultimodalComposer";
import type { DemoPreset } from "@/types/studio";
import type { CreateSessionPayload } from "@/lib/api";

interface HomeLandingProps {
  demos: DemoPreset[];
  isSubmitting: boolean;
  onSubmit: (payload: CreateSessionPayload) => void;
  onIngestOsint: (rawJson: Record<string, unknown>) => void;
}

type Side = "left" | "right";

interface Chapter {
  kicker: string;
  title: React.ReactNode;
  body: string;
  points: string[];
  tint: string;
  // phone pose: x/y in vw/vh, scale, z-rotation and y-rotation in degrees
  pose: { x: number; y: number; s: number; r: number; ry: number };
}

const CHAPTERS: Chapter[] = [
  {
    kicker: "",
    title: null,
    body: "",
    points: [],
    tint: "#FFFFFF",
    pose: { x: 21, y: 1, s: 1, r: 5, ry: -16 },
  },
  {
    kicker: "01 · Point de départ",
    title: (
      <>
        Un nom suffit.{" "}
        <span className="gb-highlight">On trouve le reste.</span>
      </>
    ),
    body: "Nom de l'établissement, lien du site, photo de la carte, PDF du menu ou note vocale : donnez ce que vous avez sous la main.",
    points: [
      "Texte, URL, image, PDF ou voix",
      "Aucun compte à créer pour essayer",
      "Les contenus importés sont nettoyés avant analyse",
    ],
    tint: "#F2FBFF",
    pose: { x: -21, y: 0, s: 0.94, r: -4, ry: 18 },
  },
  {
    kicker: "02 · Collecte vérifiée",
    title: (
      <>
        Chaque info a <span className="gb-highlight">sa source.</span>
      </>
    ),
    body: "Site web, avis, INSEE et Open Data Corsica sont croisés. Ce qui est collecté et ce que l'IA rédige restent séparés, et chaque contradiction vous est posée en un clic.",
    points: [
      "Badge de provenance sur chaque donnée",
      "Contradictions tranchées par vous, pas par l'IA",
      "Score de complétude par catégorie",
    ],
    tint: "#F6F3FC",
    pose: { x: 21, y: 0, s: 1, r: 3, ry: -14 },
  },
  {
    kicker: "03 · Identité",
    title: (
      <>
        Vos couleurs, <span className="gb-highlight">lisibles par tous.</span>
      </>
    ),
    body: "Trois ambiances tirées de votre univers, chacune corrigée pour passer le contraste WCAG 2.1 avant d'arriver dans votre app.",
    points: [
      "Palette de 6 couleurs au format GoodBarber",
      "Ratio de contraste avant / après affiché",
      "Aperçu clair, sombre et hors-ligne",
    ],
    tint: "#FFF2E3",
    pose: { x: 19, y: 3, s: 1.2, r: 0, ry: 0 },
  },
  {
    kicker: "04 · Rubriques GoodBarber",
    title: (
      <>
        Les bonnes rubriques, <span className="gb-highlight">déjà remplies.</span>
      </>
    ),
    body: "Menu, réservation, agenda, carte, fidélité, click & collect : nous choisissons les sections GoodBarber utiles à votre métier et les remplissons avec vos vraies données.",
    points: [
      "Sections natives GoodBarber, pas un gabarit figé",
      "Un module sur mesure en Custom Code",
      "Textes adaptés à la haute et à la basse saison",
    ],
    tint: "#D1FFF4",
    pose: { x: -21, y: 0, s: 1, r: -3, ry: 14 },
  },
  {
    kicker: "05 · Publication",
    title: (
      <>
        Envoyé dans <span className="gb-highlight">votre back-office.</span>
      </>
    ),
    body: "Un clic crée l'app dans GoodBarber via la Builder API. Chaque opération est journalisée et annulable. Vous repartez avec un QR code vitrine et vos campagnes push.",
    points: [
      "Builder API v1, avec annulation",
      "Fiche App Store et Google Play pré-rédigée",
      "Pilotage ensuite en conversation via MCP",
    ],
    tint: "#FFF2BD",
    pose: { x: 21, y: 0, s: 1.02, r: 0, ry: -8 },
  },
];

const N = CHAPTERS.length;
const SEG = 1 / (N - 1);
const HOLD = SEG * 0.28;
// Each chapter holds its pose for a stretch of scroll, then the phone travels to the next one.
const STOPS = CHAPTERS.flatMap((_, i) => [
  Math.max(0, i * SEG - HOLD),
  Math.min(1, i * SEG + HOLD),
]);
const AT = <T,>(pick: (c: Chapter) => T) =>
  CHAPTERS.flatMap((c) => [pick(c), pick(c)]);

const OFFER = [
  {
    icon: Smartphone,
    tile: "#DFF6FF",
    title: "Apps natives et PWA",
    text: "GoodBarber publie en Swift, Kotlin et PWA. Nous préparons le titre, le sous-titre et les mots-clés de la fiche store.",
  },
  {
    icon: LayoutGrid,
    tile: "#F6F3FC",
    title: "Rubriques du CMS",
    text: "Articles, agenda, carte, photos, formulaires, fidélité : créées et remplies avec vos données sourcées.",
  },
  {
    icon: Bell,
    tile: "#FFF2BD",
    title: "Campagnes push",
    text: "Des notifications prêtes à programmer, avec des messages différents en haute et en basse saison.",
  },
  {
    icon: CodeXml,
    tile: "#FFF2E3",
    title: "Module sur mesure",
    text: "Une section Custom Code générée pour votre métier, testée dans l'aperçu avant publication.",
  },
  {
    icon: QrCode,
    tile: "#D1FFF4",
    title: "Kit de lancement",
    text: "Affiche QR pour la vitrine, description store et pitch, imprimables dès la fin du parcours.",
  },
  {
    icon: Bot,
    tile: "#FFE9EB",
    title: "Pilotage par conversation",
    text: "Après publication, modifiez l'app en langage naturel grâce au serveur MCP GoodBarber.",
  },
];

function focusComposer() {
  window.scrollTo({ top: 0, behavior: "smooth" });
  window.setTimeout(
    () => document.querySelector<HTMLInputElement>("#creer input")?.focus(),
    450
  );
}

export function HomeLanding({
  demos,
  isSubmitting,
  onSubmit,
  onIngestOsint,
}: HomeLandingProps) {
  const reduced = useReducedMotion();
  const storyRef = useRef<HTMLElement>(null);
  const [active, setActive] = useState(0);
  const [scrolled, setScrolled] = useState(false);

  // 1 on wide screens (phone travels left/right), 0 on narrow (phone parks at the bottom).
  const wide = useMotionValue(1);
  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1024px)");
    const apply = () => wide.set(mq.matches ? 1 : 0);
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [wide]);

  const { scrollYProgress } = useScroll({
    target: storyRef,
    offset: ["start start", "end end"],
  });
  const smooth = useSpring(scrollYProgress, { stiffness: 80, damping: 20 });
  const p = reduced ? scrollYProgress : smooth;

  useMotionValueEvent(scrollYProgress, "change", (v) => {
    setActive(Math.min(N - 1, Math.round(v * (N - 1))));
  });
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const xN = useTransform(p, STOPS, AT((c) => c.pose.x));
  const yN = useTransform(p, STOPS, AT((c) => c.pose.y));
  const sN = useTransform(p, STOPS, AT((c) => c.pose.s));
  const rN = useTransform(p, STOPS, AT((c) => c.pose.r));
  const ryN = useTransform(p, STOPS, AT((c) => c.pose.ry));
  const bg = useTransform(p, STOPS, AT((c) => c.tint));

  const x = useTransform([xN, wide], ([v, w]: number[]) => `${v * w}vw`);
  const y = useTransform([yN, wide], ([v, w]: number[]) =>
    w ? `${v}vh` : "24vh"
  );
  const scale = useTransform([sN, wide], ([v, w]: number[]) => (w ? v : 0.6));
  const rotate = useTransform(rN, (v) => (reduced ? 0 : v));
  const rotateY = useTransform(ryN, (v) => (reduced ? 0 : v));

  const jumpTo = (i: number) => {
    const el = storyRef.current;
    if (!el) return;
    const travel = el.offsetHeight - window.innerHeight;
    window.scrollTo({
      top: el.offsetTop + travel * i * SEG,
      behavior: reduced ? "auto" : "smooth",
    });
  };

  return (
    <div className="relative bg-white">
      {/* Header */}
      <header
        className={`fixed inset-x-0 top-0 z-30 transition-colors duration-200 ${
          scrolled
            ? "border-b border-gb-border bg-white/92 backdrop-blur-md"
            : "border-b border-transparent"
        }`}
      >
        <div className="mx-auto flex h-16 max-w-[1280px] items-center justify-between px-5 lg:px-8">
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
            className="flex items-center gap-2.5"
          >
            <img
              src="/goodbarber-logo.svg"
              alt="GoodBarber"
              width={132}
              height={28}
              className="h-7 w-auto"
            />
          </button>

          <nav className="hidden items-center gap-7 text-sm font-medium text-gb-ink-muted md:flex">
            <button
              type="button"
              onClick={() => jumpTo(1)}
              className="hover:text-gb-ink"
            >
              Comment ça marche
            </button>
            <a href="#offre" className="hover:text-gb-ink">
              Ce qu&apos;on prépare
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={focusComposer}
              className="gb-btn-primary hidden px-5 py-2 text-sm font-semibold sm:inline-flex"
            >
              Créer mon app
            </button>
          </div>
        </div>
      </header>

      {/* Scroll story: one sticky stage, the phone travels between chapters */}
      <section
        ref={storyRef}
        style={{ height: `${N * 100}vh` }}
        className="relative"
        aria-label="Comment ça marche"
      >
        <motion.div
          style={{ backgroundColor: bg }}
          className="sticky top-0 h-dvh overflow-hidden"
        >
          <div className="gb-grid-lines pointer-events-none absolute inset-0 [mask-image:radial-gradient(ellipse_at_center,black_20%,transparent_75%)]" />

          {/* The traveling phone */}
          <div
            className="pointer-events-none absolute inset-0 flex items-center justify-center"
            style={{ perspective: 1600 }}
          >
            <motion.div
              style={{ x, y, scale, rotate, rotateY }}
              className={`relative transition-opacity duration-300 ${active === 0 ? "max-lg:opacity-0" : ""}`}
            >
              <div className={reduced ? "" : "gb-float"}>
                <StoryPhone active={active} />
              </div>
              <div className="absolute -bottom-12 left-1/2 h-6 w-[70%] -translate-x-1/2 rounded-full bg-gb-ink/15 blur-xl" />
            </motion.div>
          </div>

          {/* Chapter copy */}
          <div className="relative mx-auto h-full max-w-[1280px] px-5 lg:px-8">
            {CHAPTERS.map((c, i) => {
              const isActive = active === i;
              const side: Side = c.pose.x < 0 ? "right" : "left";
              return (
                <div
                  key={i}
                  inert={!isActive}
                  aria-hidden={!isActive}
                  className={`absolute inset-x-5 top-20 lg:inset-x-auto lg:top-1/2 lg:-translate-y-1/2 ${
                    i === 0
                      ? "lg:left-8 lg:w-[560px]"
                      : side === "left"
                        ? "lg:left-8 lg:w-[440px]"
                        : "lg:right-8 lg:w-[440px]"
                  } ${isActive ? "" : "pointer-events-none"}`}
                >
                  <motion.div
                    initial={false}
                    animate={{
                      opacity: isActive ? 1 : 0,
                      y: isActive ? 0 : i < active ? -36 : 36,
                    }}
                    transition={{ duration: reduced ? 0 : 0.45, ease: [0.22, 1, 0.36, 1] }}
                  >
                    {i === 0 ? (
                      <Hero
                        demos={demos}
                        isSubmitting={isSubmitting}
                        onSubmit={onSubmit}
                        onIngestOsint={onIngestOsint}
                        onNext={() => jumpTo(1)}
                      />
                    ) : (
                      <ChapterCopy chapter={c} />
                    )}
                  </motion.div>
                </div>
              );
            })}
          </div>

          {/* Chapter rail */}
          <div className="absolute bottom-6 left-1/2 flex -translate-x-1/2 items-center gap-1 rounded-full border border-gb-border bg-white/90 p-1 backdrop-blur-sm">
            {CHAPTERS.map((_, i) => (
              <button
                key={i}
                type="button"
                onClick={() => jumpTo(i)}
                aria-label={i === 0 ? "Accueil" : `Étape ${i}`}
                aria-current={active === i ? "step" : undefined}
                className="relative flex h-7 min-w-7 items-center justify-center rounded-full px-2 text-[11px] font-semibold tabular-nums"
              >
                {active === i && (
                  <motion.span
                    layoutId="story-rail"
                    className="absolute inset-0 rounded-full bg-gb-ink"
                    transition={{ type: "spring", stiffness: 380, damping: 32 }}
                  />
                )}
                <span
                  className={`relative ${
                    active === i ? "text-white" : "text-gb-ink-subtle"
                  }`}
                >
                  {i === 0 ? <House className="h-3.5 w-3.5" /> : `0${i}`}
                </span>
              </button>
            ))}
          </div>
        </motion.div>
      </section>

      {/* What we prepare inside GoodBarber */}
      <section id="offre" className="border-t border-gb-border bg-white py-24">
        <div className="mx-auto max-w-[1280px] px-5 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold text-gb-ink-subtle">
              À l&apos;arrivée dans GoodBarber
            </p>
            <h2 className="mt-2 font-heading text-4xl font-extrabold text-gb-ink lg:text-[44px] lg:leading-[1.15]">
              Tout ce que GoodBarber sait faire,{" "}
              <span className="gb-highlight">déjà configuré.</span>
            </h2>
            <p className="mt-4 text-lg text-gb-ink-muted">
              On ne remplace pas GoodBarber : on fait la mise en place à votre
              place, pour que vous ouvriez un back-office déjà prêt.
            </p>
          </div>

          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {OFFER.map((o, i) => {
              const Icon = o.icon;
              return (
                <motion.article
                  key={o.title}
                  initial={reduced ? false : { opacity: 0, y: 28 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, margin: "-60px" }}
                  transition={{ duration: 0.5, delay: (i % 3) * 0.08, ease: [0.22, 1, 0.36, 1] }}
                  whileHover={reduced ? undefined : { y: -4 }}
                  className="rounded-[20px] border border-gb-border bg-white p-6 transition-shadow duration-200 hover:shadow-[0_16px_40px_-24px_rgba(28,42,57,0.35)]"
                >
                  <span
                    className="flex h-11 w-11 items-center justify-center rounded-[14px]"
                    style={{ backgroundColor: o.tile }}
                  >
                    <Icon className="h-5 w-5 text-gb-ink" />
                  </span>
                  <h3 className="mt-5 font-heading text-lg font-bold text-gb-ink">
                    {o.title}
                  </h3>
                  <p className="mt-1.5 text-[15px] leading-relaxed text-gb-ink-muted">
                    {o.text}
                  </p>
                </motion.article>
              );
            })}
          </div>
        </div>
      </section>

      {/* Closing call to action */}
      <section className="px-5 pb-20 lg:px-8">
        <div className="mx-auto flex max-w-[1280px] flex-col items-start justify-between gap-6 rounded-[32px] bg-gb-coral px-8 py-12 lg:flex-row lg:items-center lg:px-14">
          <div>
            <h2 className="font-heading text-3xl font-extrabold text-gb-ink lg:text-4xl">
              Votre app commence par un nom.
            </h2>
            <p className="mt-2 text-base text-gb-ink/80">
              Essayez avec votre établissement, ou lancez une démo corse.
            </p>
          </div>
          <button
            type="button"
            onClick={focusComposer}
            className="inline-flex items-center gap-2 rounded-full bg-gb-ink px-6 py-3 text-sm font-semibold text-white transition-transform duration-150 hover:-translate-y-0.5"
          >
            Commencer
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
        <p className="mx-auto mt-8 max-w-[1280px] text-xs text-gb-ink-subtle">
          Projet du hackathon Université de Corse × GoodBarber 2026, construit
          sur la Builder API et le MCP GoodBarber.
        </p>
      </section>
    </div>
  );
}

function Hero({
  demos,
  isSubmitting,
  onSubmit,
  onIngestOsint,
  onNext,
}: {
  demos: DemoPreset[];
  isSubmitting: boolean;
  onSubmit: (payload: CreateSessionPayload) => void;
  onIngestOsint: (rawJson: Record<string, unknown>) => void;
  onNext: () => void;
}) {
  return (
    <div>
      <p className="inline-flex items-center gap-2 rounded-full bg-gb-surface-ice-soft px-3 py-1 text-xs font-semibold text-gb-primary-dark">
        <span className="h-1.5 w-1.5 rounded-full bg-gb-primary" />
        Commerces, restaurants, associations
      </p>
      <h1 className="mt-5 font-heading text-[40px] leading-[1.08] font-extrabold text-gb-ink sm:text-5xl lg:text-[60px]">
        Votre app GoodBarber,{" "}
        <span className="gb-highlight">montée pour vous.</span>
      </h1>
      <p className="mt-5 max-w-[500px] text-lg leading-relaxed text-gb-ink-muted">
        Donnez le nom de votre établissement, un lien ou une photo de votre
        carte. Nous rassemblons vos infos, vérifions chaque source et
        préparons votre app dans GoodBarber.
      </p>
      <div id="creer" className="mt-8 [&>div]:mx-0">
        <MultimodalComposer
          demos={demos}
          isSubmitting={isSubmitting}
          onSubmit={onSubmit}
          onIngestOsint={onIngestOsint}
        />
      </div>
      <button
        type="button"
        onClick={onNext}
        className="mt-10 hidden items-center gap-2 text-sm font-medium text-gb-ink-subtle hover:text-gb-ink lg:inline-flex"
      >
        <ArrowDown className="h-4 w-4 animate-bounce" />
        Voir comment ça marche
      </button>
    </div>
  );
}

function ChapterCopy({ chapter }: { chapter: Chapter }) {
  return (
    <div className="rounded-3xl bg-white/80 p-5 backdrop-blur-sm lg:bg-transparent lg:p-0 lg:backdrop-blur-none">
      <p className="text-sm font-semibold tabular-nums text-gb-ink-subtle">
        {chapter.kicker}
      </p>
      <h2 className="mt-3 font-heading text-[30px] leading-[1.12] font-extrabold text-gb-ink lg:text-[44px]">
        {chapter.title}
      </h2>
      <p className="mt-4 text-base leading-relaxed text-gb-ink-muted lg:text-lg">
        {chapter.body}
      </p>
      <ul className="mt-6 hidden space-y-2.5 lg:block">
        {chapter.points.map((pt) => (
          <li key={pt} className="flex items-start gap-2.5 text-[15px] text-gb-ink">
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-gb-success/12">
              <Check className="h-3 w-3 text-gb-success" strokeWidth={3} />
            </span>
            {pt}
          </li>
        ))}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Phone and its six screens (demo content: a restaurant in Ajaccio)   */
/* ------------------------------------------------------------------ */

const APP = {
  name: "A Cantina di u Portu",
  primary: "#9A3B26",
  surface: "#FFF8F3",
};

function StoryPhone({ active }: { active: number }) {
  return (
    <div className="relative h-[580px] w-[284px] rounded-[48px] bg-gb-ink p-[9px] shadow-[0_40px_80px_-30px_rgba(28,42,57,0.55)]">
      <div className="relative h-full w-full overflow-hidden rounded-[40px] bg-white">
        <div className="relative z-20 flex items-center justify-between px-6 pt-3 pb-1 text-[11px] font-semibold text-gb-ink">
          <span className="tabular-nums">09:41</span>
          <span className="absolute left-1/2 top-2.5 h-[22px] w-[86px] -translate-x-1/2 rounded-full bg-gb-ink" />
          <span className="flex items-center gap-1">
            <Signal className="h-3 w-3" />
            <Wifi className="h-3 w-3" />
            <BatteryFull className="h-3.5 w-3.5" />
          </span>
        </div>
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.div
            key={active}
            initial={{ opacity: 0, y: 28, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -28, scale: 0.97 }}
            transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
            className="absolute inset-x-0 top-9 bottom-0"
          >
            {active === 0 && <ScreenHome />}
            {active === 1 && <ScreenInput />}
            {active === 2 && <ScreenCollect />}
            {active === 3 && <ScreenIdentity />}
            {active === 4 && <ScreenSections />}
            {active === 5 && <ScreenDeploy />}
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}

const stagger = (i: number) => ({
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
  transition: { delay: 0.15 + i * 0.09, duration: 0.35 },
});

function ScreenHome() {
  const tiles = [
    { icon: UtensilsCrossed, label: "Menu", bg: "#FFF2E3" },
    { icon: CalendarDays, label: "Réserver", bg: "#F6F3FC" },
    { icon: MapPin, label: "Nous trouver", bg: "#DFF6FF" },
    { icon: ShoppingBag, label: "À emporter", bg: "#D1FFF4" },
  ];
  return (
    <div className="flex h-full flex-col" style={{ backgroundColor: APP.surface }}>
      <div className="mx-3 mt-2 rounded-[22px] p-4 text-white" style={{ backgroundColor: APP.primary }}>
        <p className="text-[10px] font-medium opacity-80">Ajaccio · Port Tino Rossi</p>
        <p className="mt-1 font-heading text-lg leading-tight font-extrabold">{APP.name}</p>
        <p className="mt-2 inline-flex items-center gap-1 text-[11px]">
          <Star className="h-3 w-3 fill-current" /> 4,7 · 312 avis
        </p>
      </div>
      <div className="grid grid-cols-2 gap-2 px-3 pt-3">
        {tiles.map((t) => (
          <div key={t.label} className="rounded-2xl p-3" style={{ backgroundColor: t.bg }}>
            <t.icon className="h-4 w-4 text-gb-ink" />
            <p className="mt-3 text-[11px] font-semibold text-gb-ink">{t.label}</p>
          </div>
        ))}
      </div>
      <div className="mx-3 mt-3 rounded-2xl border border-gb-border bg-white p-3">
        <p className="text-[10px] font-semibold uppercase tracking-wide text-gb-ink-subtle">Ce soir</p>
        <p className="mt-0.5 text-xs font-semibold text-gb-ink">Soirée polyphonies · 20h30</p>
      </div>
      <TabBar />
    </div>
  );
}

function TabBar() {
  const tabs = [House, UtensilsCrossed, CalendarDays, MapPin];
  return (
    <div className="mt-auto flex items-center justify-around border-t border-gb-border bg-white px-2 pt-2.5 pb-5">
      {tabs.map((Icon, i) => (
        <Icon
          key={i}
          className="h-[18px] w-[18px]"
          style={{ color: i === 0 ? APP.primary : "#9AA6B8" }}
        />
      ))}
    </div>
  );
}

function ScreenInput() {
  return (
    <div className="flex h-full flex-col px-4 pt-3">
      <p className="font-heading text-lg font-extrabold text-gb-ink">Nouvelle app</p>
      <p className="text-[11px] text-gb-ink-subtle">Ce que vous avez sous la main</p>
      <div className="mt-4 space-y-2">
        <motion.div {...stagger(0)} className="flex items-center gap-2 rounded-2xl bg-gb-surface-ice-soft p-2.5">
          <Globe className="h-4 w-4 text-gb-primary" />
          <span className="text-xs font-medium text-gb-ink">acantina-ajaccio.fr</span>
        </motion.div>
        <motion.div {...stagger(1)} className="rounded-2xl border border-gb-border p-2.5">
          <div className="flex items-center gap-2">
            <ImageIcon className="h-4 w-4 text-gb-coral-text" />
            <span className="text-xs font-medium text-gb-ink">carte-ete.jpg</span>
          </div>
          <div className="mt-2 space-y-1 rounded-xl bg-gb-peach p-2.5">
            {[80, 64, 72, 52].map((w, i) => (
              <div key={i} className="h-1.5 rounded-full bg-[#E7C9AE]" style={{ width: `${w}%` }} />
            ))}
          </div>
        </motion.div>
        <motion.div {...stagger(2)} className="flex items-center gap-2 rounded-2xl bg-gb-lavender p-2.5">
          <Mic className="h-4 w-4 text-gb-ai" />
          <span className="flex h-5 flex-1 items-center gap-[3px]">
            {[6, 12, 18, 9, 15, 20, 11, 7, 14, 18, 10, 6, 12, 16, 8].map((h, i) => (
              <motion.span
                key={i}
                className="w-[3px] rounded-full bg-gb-ai"
                animate={{ height: [h * 0.5, h, h * 0.5] }}
                transition={{ duration: 0.9, repeat: Infinity, delay: i * 0.06 }}
              />
            ))}
          </span>
          <span className="text-[10px] tabular-nums text-gb-ink-subtle">0:12</span>
        </motion.div>
        <motion.div {...stagger(3)} className="flex items-center gap-2 rounded-2xl border border-gb-border p-2.5">
          <FileText className="h-4 w-4 text-gb-ink-subtle" />
          <span className="text-xs font-medium text-gb-ink">menu-2026.pdf</span>
        </motion.div>
      </div>
      <motion.div {...stagger(4)} className="mt-auto mb-6 flex h-11 items-center justify-center rounded-full bg-gb-coral text-sm font-semibold text-gb-ink">
        Créer mon app
      </motion.div>
    </div>
  );
}

function SourceBadge({ label, color }: { label: string; color: string }) {
  return (
    <span className="rounded-full px-2 py-0.5 text-[9px] font-semibold" style={{ backgroundColor: `${color}1A`, color }}>
      {label}
    </span>
  );
}

function ScreenCollect() {
  const facts = [
    { k: "Adresse", v: "4 quai Napoléon", src: "Site web", c: "#0E7FB0" },
    { k: "Téléphone", v: "04 95 21 •• ••", src: "Avis Google", c: "#0E7FB0" },
    { k: "SIRET", v: "812 •••", src: "INSEE", c: "#007A5C" },
    { k: "Parking", v: "à 200 m", src: "Open Data Corsica", c: "#007A5C" },
    { k: "Description", v: "Cuisine du port…", src: "Rédigé par l'IA", c: "#863BF4" },
  ];
  return (
    <div className="flex h-full flex-col px-4 pt-3">
      <div className="flex items-end justify-between">
        <p className="font-heading text-lg font-extrabold text-gb-ink">Vos données</p>
        <p className="text-xs font-bold tabular-nums text-gb-success">86 %</p>
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-gb-border">
        <motion.div className="h-full rounded-full bg-gb-success" initial={{ width: 0 }} animate={{ width: "86%" }} transition={{ delay: 0.2, duration: 0.9 }} />
      </div>
      <div className="mt-3 divide-y divide-gb-border">
        {facts.map((f, i) => (
          <motion.div key={f.k} {...stagger(i)} className="flex items-center justify-between py-2">
            <div className="min-w-0">
              <p className="text-[10px] text-gb-ink-subtle">{f.k}</p>
              <p className="truncate text-xs font-semibold text-gb-ink">{f.v}</p>
            </div>
            <SourceBadge label={f.src} color={f.c} />
          </motion.div>
        ))}
      </div>
      <motion.div {...stagger(6)} className="mt-2 rounded-2xl border border-gb-warn/50 bg-gb-warn-bg p-3">
        <p className="text-[11px] font-semibold text-gb-ink">Fermeture le samedi ?</p>
        <div className="mt-2 flex gap-1.5">
          <span className="flex-1 rounded-full bg-white py-1 text-center text-[10px] font-semibold text-gb-ink ring-1 ring-gb-border">22h30 · site</span>
          <span className="flex-1 rounded-full bg-gb-ink py-1 text-center text-[10px] font-semibold text-white">23h · avis</span>
        </div>
      </motion.div>
    </div>
  );
}

const AMBIANCES = [
  { name: "Port", colors: ["#9A3B26", "#6E2616", "#E9A23B", "#FFF8F3", "#FFFFFF", "#2A1A14"], before: "2,9", after: "7,4" },
  { name: "Maquis", colors: ["#3F6B3A", "#284524", "#D9A441", "#F6F8F1", "#FFFFFF", "#1E2A1C"], before: "3,1", after: "6,8" },
  { name: "Golfe", colors: ["#1F5F8B", "#123D5C", "#F08A5D", "#F3F8FB", "#FFFFFF", "#14222E"], before: "3,4", after: "8,1" },
];

function ScreenIdentity() {
  const [idx, setIdx] = useState(0);
  useEffect(() => {
    const t = window.setInterval(() => setIdx((v) => (v + 1) % AMBIANCES.length), 1800);
    return () => window.clearInterval(t);
  }, []);
  const a = AMBIANCES[idx];
  return (
    <div className="flex h-full flex-col px-4 pt-3">
      <p className="font-heading text-lg font-extrabold text-gb-ink">Identité</p>
      <div className="mt-1 flex gap-1">
        {AMBIANCES.map((x, i) => (
          <span key={x.name} className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${i === idx ? "bg-gb-ink text-white" : "bg-gb-canvas text-gb-ink-subtle"}`}>
            {x.name}
          </span>
        ))}
      </div>
      <motion.div animate={{ backgroundColor: a.colors[0] }} transition={{ duration: 0.5 }} className="mt-3 rounded-[20px] p-4 text-white">
        <p className="text-[10px] opacity-80">En-tête de l&apos;app</p>
        <p className="mt-1 font-heading text-base font-extrabold leading-tight">{APP.name}</p>
        <motion.span animate={{ backgroundColor: a.colors[2] }} className="mt-3 inline-block rounded-full px-3 py-1 text-[10px] font-semibold text-gb-ink">
          Réserver
        </motion.span>
      </motion.div>
      <div className="mt-3 grid grid-cols-6 gap-1.5">
        {a.colors.map((c, i) => (
          <motion.span key={i} animate={{ backgroundColor: c }} transition={{ duration: 0.5, delay: i * 0.04 }} className="aspect-square rounded-lg ring-1 ring-black/5" />
        ))}
      </div>
      <div className="mt-4 rounded-2xl bg-gb-canvas p-3">
        <p className="text-[10px] font-semibold uppercase tracking-wide text-gb-ink-subtle">Contraste WCAG 2.1</p>
        <div className="mt-2 flex items-center justify-between">
          <span className="text-xs text-gb-ink-subtle line-through tabular-nums">{a.before}:1</span>
          <ArrowRight className="h-3.5 w-3.5 text-gb-ink-subtle" />
          <span className="text-lg font-extrabold tabular-nums text-gb-ink">{a.after}:1</span>
          <span className="rounded-full bg-gb-success px-2 py-0.5 text-[10px] font-bold text-white">AAA</span>
        </div>
      </div>
    </div>
  );
}

function ScreenSections() {
  const rows = [
    { icon: UtensilsCrossed, t: "Menu", g: "Articles" },
    { icon: CalendarDays, t: "Réserver", g: "Formulaire" },
    { icon: Star, t: "Soirées", g: "Agenda" },
    { icon: MapPin, t: "Nous trouver", g: "Carte" },
    { icon: ShoppingBag, t: "À emporter", g: "Click & collect" },
    { icon: CodeXml, t: "Plats du jour", g: "Custom Code" },
  ];
  return (
    <div className="flex h-full flex-col" style={{ backgroundColor: APP.surface }}>
      <div className="px-4 pt-3">
        <p className="font-heading text-lg font-extrabold text-gb-ink">Rubriques</p>
        <p className="text-[11px] text-gb-ink-subtle">Sections GoodBarber choisies</p>
      </div>
      <div className="mt-3 space-y-1.5 px-3">
        {rows.map((r, i) => (
          <motion.div key={r.t} {...stagger(i)} className="flex items-center gap-2.5 rounded-2xl bg-white p-2.5 ring-1 ring-gb-border">
            <span className="flex h-7 w-7 items-center justify-center rounded-xl" style={{ backgroundColor: `${APP.primary}14` }}>
              <r.icon className="h-3.5 w-3.5" style={{ color: APP.primary }} />
            </span>
            <span className="flex-1 text-xs font-semibold text-gb-ink">{r.t}</span>
            <span className="text-[10px] text-gb-ink-subtle">{r.g}</span>
            <Check className="h-3.5 w-3.5 text-gb-success" strokeWidth={3} />
          </motion.div>
        ))}
      </div>
      <TabBar />
    </div>
  );
}

function ScreenDeploy() {
  const steps = ["6 rubriques créées", "Palette « Port » appliquée", "Fiche store rédigée", "3 campagnes push prêtes"];
  return (
    <div className="relative flex h-full flex-col px-4 pt-3">
      <motion.div
        initial={{ y: -90, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ type: "spring", stiffness: 260, damping: 20, delay: 0.25 }}
        className="rounded-2xl bg-gb-ink/92 p-3 text-white shadow-lg"
      >
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-md text-[9px] font-bold" style={{ backgroundColor: APP.primary }}>
            AC
          </span>
          <span className="text-[10px] font-semibold opacity-80">A Cantina · maintenant</span>
        </div>
        <p className="mt-1.5 text-xs font-semibold">Ce soir, polyphonies sur le port 🎶</p>
      </motion.div>
      <p className="mt-5 font-heading text-lg font-extrabold text-gb-ink">Publié dans GoodBarber</p>
      <div className="mt-2 space-y-2">
        {steps.map((s, i) => (
          <motion.div key={s} {...stagger(i + 3)} className="flex items-center gap-2 text-xs text-gb-ink">
            <span className="flex h-4.5 w-4.5 items-center justify-center rounded-full bg-gb-success">
              <Check className="h-3 w-3 text-white" strokeWidth={3} />
            </span>
            {s}
          </motion.div>
        ))}
      </div>
      <div className="mt-auto mb-6 flex items-center gap-3 rounded-2xl bg-gb-canvas p-3">
        <div className="rounded-lg bg-white p-1.5">
          <QRCodeSVG value="https://atelier.goodbarber.dev/preview" size={54} fgColor="#1C2A39" />
        </div>
        <div>
          <p className="text-xs font-semibold text-gb-ink">QR vitrine</p>
          <p className="mt-0.5 inline-flex items-center gap-1 text-[10px] text-gb-ink-subtle">
            <Undo2 className="h-3 w-3" /> Chaque opération est annulable
          </p>
        </div>
      </div>
    </div>
  );
}

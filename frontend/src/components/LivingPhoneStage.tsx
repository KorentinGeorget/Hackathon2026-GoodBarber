"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { AnimatePresence, PresenceContext, motion, useReducedMotion } from "framer-motion";
import {
  Battery,
  Check,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Gift,
  Home,
  Images,
  Layers,
  MapPin,
  Newspaper,
  Phone,
  QrCode,
  ShoppingBag,
  Signal,
  Wifi,
  X,
} from "lucide-react";
import type {
  AppBlueprint,
  AppSection,
  ColorPalette6,
  CompletenessScore,
  PreviewShot,
} from "@/types/studio";
import { API_BASE_URL } from "@/lib/api";

interface LivingPhoneStageProps {
  step: number;
  /** Bumped by the page on every change to the app: the screen replays its entrance. */
  updateTick?: number;
  blueprint: AppBlueprint | null;
  completeness: CompletenessScore | null;
  businessName?: string;
  /** First real photo of the business: the home banner, as in the built app. */
  coverUrl?: string | null;
  logoUrl?: string | null;
  previewUrl?: string | null;
  onRefreshPreview?: () => void;
  /** Real screenshots of the built app, one per page: they replace the mock screen. */
  shots?: PreviewShot[];
  shotsUpdating?: boolean;
}

// Header 104px + small gaps + one caption row: as tall as the screen allows, never under the header.
const PHONE_H = "min(780px, calc(100dvh - 172px))";
const PHONE_W = `calc(${PHONE_H} * 9 / 19.5)`;

const DEFAULT_PALETTE: ColorPalette6 = {
  id: "default",
  name: "GoodBarber",
  mood_tagline: "",
  primary: "#1C2A39",
  primary_dark: "#0F1A26",
  accent: "#FE6C75",
  background: "#F5F7F8",
  surface: "#FFFFFF",
  text_primary: "#1C2A39",
  wcag_before_ratio: 4.5,
  wcag_after_ratio: 7.4,
  wcag_level: "AAA",
  uplift_notes: "",
};

const SECTION_ICON: Record<string, typeof Newspaper> = {
  articles: Newspaper,
  calendar: CalendarDays,
  map: MapPin,
  form: ClipboardList,
  photos: Images,
  loyalty: Gift,
  click: ShoppingBag,
  contact: Phone,
};
const iconFor = (s: AppSection) => SECTION_ICON[s.goodbarber_type] ?? Layers;

function shortLabel(title: string): string {
  const words = title.trim().split(/[\s/&]+/).filter(Boolean);
  const first = words.find((w) => w.length > 3) ?? words[0] ?? title; // skip "La", "Les", "Nos"…
  return first.length > 9 ? `${first.slice(0, 8)}…` : first;
}

const EASE = [0.22, 1, 0.36, 1] as const;

/**
 * Text that shows its own edits: when the value changes, the new text slides in under a
 * coral marker that fades out, and the phone screen scrolls to it so you see it land.
 */
function Live({
  value,
  className = "",
  style,
}: {
  value: string;
  className?: string;
  style?: React.CSSProperties;
}) {
  const reduced = useReducedMotion();
  const mounted = useRef(false);
  const ref = useRef<HTMLSpanElement>(null);
  const changed = mounted.current && !reduced;
  useEffect(() => {
    if (mounted.current && !reduced) {
      ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    mounted.current = true;
  }, [value, reduced]);
  // Reset the presence context: an AnimatePresence initial={false} above (the section list)
  // would otherwise block this entrance for everything inside it.
  return (
    <PresenceContext.Provider value={null}>
    <motion.span
      ref={ref}
      key={value}
      initial={changed ? { opacity: 0, y: 5, backgroundColor: "rgba(254,108,117,0.32)" } : false}
      animate={{ opacity: 1, y: 0, backgroundColor: "rgba(254,108,117,0)" }}
      transition={{
        opacity: { duration: 0.3 },
        y: { duration: 0.35, ease: EASE },
        backgroundColor: { duration: 1.6, delay: 0.5, ease: "easeOut" },
      }}
      className={`-mx-1 rounded px-1 ${className}`}
      style={style}
    >
      {value}
    </motion.span>
    </PresenceContext.Provider>
  );
}

/**
 * Preview of the app as GoodBarber renders it with what we deploy:
 * header in the palette colour (header.background_color), home made of section widgets,
 * tab bar navigation with one tab per section (menu.enabled_color = primary).
 */
export function LivingPhoneStage({
  step,
  updateTick = 0,
  blueprint,
  businessName,
  coverUrl,
  logoUrl,
  previewUrl,
  onRefreshPreview,
  shots = [],
  shotsUpdating = false,
}: LivingPhoneStageProps) {
  const [shotIndex, setShotIndex] = useState(0);
  const shot = shots.length ? shots[Math.min(shotIndex, shots.length - 1)] : null;
  const stepShot = (delta: number) => setShotIndex((i) => (i + delta + shots.length) % shots.length);
  const [showQr, setShowQr] = useState(false);
  const [copiedUrl, setCopiedUrl] = useState(false);
  const [logoFailed, setLogoFailed] = useState(false);
  useEffect(() => {
    setLogoFailed(false);
  }, [logoUrl]);
  const canTestOnMobile = Boolean(previewUrl);
  useEffect(() => {
    if (!previewUrl) setShowQr(false);
  }, [previewUrl]);
  const reduced = useReducedMotion();
  const [justUpdated, setJustUpdated] = useState(false);
  useEffect(() => {
    if (!updateTick) return;
    setJustUpdated(true);
    const t = window.setTimeout(() => setJustUpdated(false), 1800);
    return () => window.clearTimeout(t);
  }, [updateTick]);
  const [activeTab, setActiveTab] = useState<string>("home");

  const palette = useMemo<ColorPalette6>(() => {
    if (!blueprint || blueprint.palettes.length === 0) return DEFAULT_PALETTE;
    return (
      blueprint.palettes.find((p) => p.id === blueprint.selected_palette_id) ||
      blueprint.palettes[0]
    );
  }, [blueprint]);

  // Palette change: the new colour spreads through the nav bar from its centre, a soft
  // band of the new accent sweeps down the screen, and colours below follow top to bottom.
  const [navBase, setNavBase] = useState(palette.primary);
  const [sweepKey, setSweepKey] = useState(0);
  const prevPaletteRef = useRef(palette.id);
  useEffect(() => {
    if (prevPaletteRef.current === palette.id) return;
    prevPaletteRef.current = palette.id;
    if (reduced) {
      setNavBase(palette.primary);
      return;
    }
    setSweepKey((k) => k + 1);
  }, [palette.id, palette.primary, reduced]);
  const colorDelay = (i: number) => ({
    transition: "background-color 600ms ease, color 600ms ease, border-color 600ms ease",
    transitionDelay: `${150 + i * 90}ms`,
  });

  const sections = blueprint?.sections ?? [];
  const selected = sections.find((s) => s.id === activeTab) ?? null;
  const ready = step >= 2 && Boolean(blueprint);
  const appName = blueprint?.app_name || businessName || "Votre app";
  const muted = "#59677E";

  const headerTitle = activeTab === "home" ? appName : selected?.title || appName;
  const [coverFailed, setCoverFailed] = useState(false);
  useEffect(() => setCoverFailed(false), [coverUrl]);

  // Tab bar: Accueil + up to 4 sections (beyond, the build switches to a side menu)
  const tabs = sections.slice(0, 4);

  return (
    <div className="flex flex-col items-center gap-2.5">
      <div
        className="relative rounded-[48px] border border-[#ECE4DC] bg-white p-[8px] shadow-[0_40px_80px_-40px_rgba(28,42,57,0.35),0_12px_30px_-18px_rgba(28,42,57,0.18)]"
        style={{
          // Explicit width: aspect-ratio alone lets nowrap text widen the frame.
          height: PHONE_H,
          width: PHONE_W,
        }}
      >
        <div
          className="relative flex h-full flex-col overflow-hidden rounded-[40px]"
          style={{
            backgroundColor: palette.background,
            color: palette.text_primary,
            transition: "background-color 700ms ease, color 700ms ease",
          }}
        >
          {/* A soft band of the new accent travels down the screen on palette change */}
          {sweepKey > 0 && (
            <motion.div
              key={`sweep-${sweepKey}`}
              aria-hidden="true"
              className="pointer-events-none absolute inset-x-0 z-10 h-32"
              style={{
                background: `linear-gradient(180deg, transparent, ${palette.accent}33 45%, ${palette.primary}22 55%, transparent)`,
              }}
              initial={{ top: "-8rem", opacity: 0 }}
              animate={{ top: "100%", opacity: [0, 1, 1, 0] }}
              transition={{ duration: 1.1, ease: [0.45, 0, 0.25, 1] }}
            />
          )}
          {shot && (
            <a
              href={previewUrl || undefined}
              target="_blank"
              rel="noopener noreferrer"
              title="Ouvrir l'aperçu interactif GoodBarber"
              className="absolute inset-0 z-[15] bg-white"
            >
              <img
                src={`${API_BASE_URL}${shot.image_url}`}
                alt={`Page « ${shot.title} » de l'app réelle`}
                className="h-full w-full object-cover object-top"
              />
            </a>
          )}
          {/* Status bar + GoodBarber navigation bar, both in header.background_color */}
          <div style={{ backgroundColor: navBase }} className="relative text-white">
            {/* New nav colour spreads from the centre, then becomes the base */}
            {sweepKey > 0 && navBase !== palette.primary && (
              <motion.div
                key={`nav-${sweepKey}`}
                aria-hidden="true"
                className="absolute inset-0"
                style={{ backgroundColor: palette.primary }}
                initial={{ clipPath: "circle(0% at 50% 70%)" }}
                animate={{ clipPath: "circle(120% at 50% 70%)" }}
                transition={{ duration: 0.7, ease: [0.65, 0, 0.35, 1] }}
                onAnimationComplete={() => setNavBase(palette.primary)}
              />
            )}
            <div className="relative">
            <div className="flex items-center justify-between px-6 pt-3 pb-1 text-[11px] font-semibold">
              <span className="tabular-nums">09:41</span>
              <span className="h-[18px] w-[72px] rounded-full bg-[#111A24]" />
              <span className="flex items-center gap-1">
                <Signal className="h-3 w-3" />
                <Wifi className="h-3 w-3" />
                <Battery className="h-3.5 w-3.5" />
              </span>
            </div>
            <div className="relative flex h-11 items-center justify-center px-10">
              {activeTab !== "home" && (
                <button
                  type="button"
                  onClick={() => setActiveTab("home")}
                  aria-label="Retour à l'accueil de l'app"
                  className="absolute left-2 flex h-8 w-8 items-center justify-center"
                >
                  <ChevronLeft className="h-5 w-5" />
                </button>
              )}
              {activeTab === "home" && logoUrl && !logoFailed ? (
                <img
                  src={logoUrl}
                  alt={appName}
                  onError={() => setLogoFailed(true)}
                  className="max-h-7 max-w-[130px] rounded bg-white/90 px-2 py-0.5 object-contain"
                />
              ) : (
                <p className="truncate font-heading text-[15px] font-bold">
                  {/* Only the app name animates its edits; switching tabs just swaps the title */}
                  {activeTab === "home" ? <Live value={appName} /> : headerTitle}
                </p>
              )}
            </div>
            </div>
          </div>

          {/* Content */}
          {/* Re-keyed on each step: the screen content slides in again */}
          <motion.div
            key={`screen-${step}`}
            initial={reduced ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
            className="no-scrollbar flex-1 overflow-y-auto"
          >
            {!ready && <AssemblingScreen sectionsCount={sections.length} />}

            {ready && activeTab === "home" && (
              <div className="space-y-5 pb-4">
                {/* Home banner: real photo when there is one, else the brand colours */}
                <div
                  className="relative mx-4 mt-4 h-40 overflow-hidden rounded-2xl"
                  style={{ background: `linear-gradient(135deg, ${palette.primary}, ${palette.primary_dark})`, ...colorDelay(0) }}
                >
                  {coverUrl && !coverFailed && (
                    <img
                      src={coverUrl}
                      alt=""
                      onError={() => setCoverFailed(true)}
                      className="absolute inset-0 h-full w-full object-cover"
                    />
                  )}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/65 via-black/15 to-transparent" />
                  <div className="absolute inset-x-0 bottom-0 p-3.5 text-white">
                    <p className="font-heading text-[18px] leading-tight font-bold">
                      <Live value={appName} />
                    </p>
                    {blueprint?.tagline && (
                      <p className="mt-0.5 line-clamp-2 text-[12px] leading-snug text-white/90">
                        <Live value={blueprint.tagline} />
                      </p>
                    )}
                  </div>
                </div>

                <AnimatePresence initial={false}>
                {sections.map((sec, i) => (
                  <motion.section
                    key={sec.id}
                    layout={!reduced}
                    initial={reduced ? false : { opacity: 0, y: 14 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, height: 0, marginTop: 0 }}
                    transition={{
                      duration: 0.45,
                      delay: 0.25 + i * 0.07,
                      ease: EASE,
                      layout: { type: "spring", stiffness: 300, damping: 32 },
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => setActiveTab(sec.id)}
                      className="flex w-full items-center justify-between px-4 pb-2"
                    >
                      <span className="truncate text-[14px] font-bold">
                        <Live value={sec.title} />
                      </span>
                      <span
                        className="flex shrink-0 items-center text-[12px] font-semibold"
                        style={{ color: palette.primary, ...colorDelay(i + 1) }}
                      >
                        Voir <ChevronRight className="h-3.5 w-3.5" />
                      </span>
                    </button>
                    <ItemList section={sec} palette={palette} limit={2} delayIndex={i + 1} />
                  </motion.section>
                ))}
                </AnimatePresence>
              </div>
            )}

            {ready && selected && (
              <div className="py-3">
                <ItemList section={selected} palette={palette} />
              </div>
            )}

          </motion.div>

          {/* GoodBarber tab bar */}
          {ready && (
            <nav
              className="flex items-stretch border-t px-1 pt-1.5 pb-4"
              style={{ backgroundColor: palette.surface, borderColor: "#E6EBF0" }}
            >
              {[
                { id: "home", label: "Accueil", Icon: Home },
                ...tabs.map((s) => ({ id: s.id, label: shortLabel(s.title), Icon: iconFor(s) })),
              ].map(({ id, label, Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveTab(id)}
                  className="flex min-w-0 flex-1 flex-col items-center gap-0.5 text-[10px] font-medium"
                  style={{ color: activeTab === id ? palette.primary : muted, ...colorDelay(sections.length + 1) }}
                >
                  <Icon className="h-[18px] w-[18px]" />
                  <span className="w-full truncate text-center">{label}</span>
                </button>
              ))}
            </nav>
          )}

          {showQr && previewUrl && (
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 bg-white p-5 text-center">
              <div className="rounded-2xl border border-gb-border bg-white p-2 shadow-xs">
                <QRCodeSVG
                  value={previewUrl}
                  size={216}
                  level="L"
                  includeMargin
                  fgColor="#1C2A39"
                  bgColor="#FFFFFF"
                />
              </div>
              <p className="text-sm font-semibold text-gb-ink">
                Scannez avec l&apos;appareil photo
              </p>
              <div className="flex flex-wrap items-center justify-center gap-2">
                <a
                  href={previewUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-full bg-gb-ink px-3.5 py-1.5 text-xs font-semibold text-white"
                >
                  Ouvrir
                </a>
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard?.writeText(previewUrl).catch(() => {});
                    setCopiedUrl(true);
                    window.setTimeout(() => setCopiedUrl(false), 1800);
                  }}
                  className="inline-flex items-center gap-1 rounded-full border border-gb-border px-3 py-1.5 text-xs font-medium text-gb-ink"
                >
                  {copiedUrl ? "Copié" : "Copier"}
                </button>
                {onRefreshPreview && (
                  <button
                    type="button"
                    onClick={onRefreshPreview}
                    className="inline-flex items-center gap-1 rounded-full border border-gb-border px-3 py-1.5 text-xs font-medium text-gb-ink"
                  >
                    Actualiser
                  </button>
                )}
              </div>
              <button
                type="button"
                onClick={() => setShowQr(false)}
                className="inline-flex items-center gap-1 text-xs font-medium text-gb-ink-subtle hover:text-gb-ink"
              >
                <X className="h-3.5 w-3.5" /> Fermer
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Caption row, always rendered so the phone keeps the same height from step to step */}
      {/* Container query: the caption only shows when the phone is wide enough for both */}
      <div className="@container h-6" style={{ width: PHONE_W }}>
      <div className="flex h-full items-center justify-center gap-3 @[300px]:justify-between">
        {shot ? (
          <div className="flex min-w-0 items-center gap-1 text-sm font-semibold text-gb-ink" aria-live="polite">
            <button type="button" onClick={() => stepShot(-1)} aria-label="Page précédente" className="rounded-full p-0.5 hover:bg-gb-peach-card">
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="truncate">
              {shotsUpdating ? "Mise à jour…" : shot.title}
              <span className="ml-1 font-normal text-[#9AA3B2] tabular-nums">
                {Math.min(shotIndex, shots.length - 1) + 1}/{shots.length}
              </span>
            </span>
            <button type="button" onClick={() => stepShot(1)} aria-label="Page suivante" className="rounded-full p-0.5 hover:bg-gb-peach-card">
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        ) : (
        <p className="hidden text-sm whitespace-nowrap @[300px]:block" aria-live="polite">
          <AnimatePresence initial={false}>
            {justUpdated && (
              <motion.span
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.2 }}
                className="inline-flex items-center gap-1.5 font-semibold text-gb-coral-text"
              >
                <Check className="h-4 w-4" strokeWidth={3} /> Mis à jour
              </motion.span>
            )}
          </AnimatePresence>
        </p>
        )}
        {canTestOnMobile && (
          <button
            type="button"
            onClick={() => setShowQr((q) => !q)}
            className="inline-flex h-6 shrink-0 items-center gap-1.5 text-sm font-semibold text-gb-ink transition-opacity duration-300 hover:text-gb-coral-text"
          >
            <QrCode className="h-4 w-4" />
            Tester sur mobile
          </button>
        )}
      </div>
      </div>
    </div>
  );
}

function ItemList({
  section,
  palette,
  limit,
  delayIndex = 0,
}: {
  section: AppSection;
  palette: ColorPalette6;
  limit?: number;
  delayIndex?: number;
}) {
  // Colours follow a palette change from top to bottom of the screen.
  const tint = {
    transition: "background-color 600ms ease, color 600ms ease",
    transitionDelay: `${150 + delayIndex * 90}ms`,
  };
  const Icon = iconFor(section);
  const items = limit ? section.items.slice(0, limit) : section.items;
  return (
    <ul className="mx-4 divide-y overflow-hidden rounded-xl" style={{ backgroundColor: palette.surface, borderColor: "#EEF2F6" }}>
      {items.map((item) => (
        <li key={item.id} className="flex items-center gap-3 p-2.5" style={{ borderColor: "#EEF2F6" }}>
          <span
            className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg"
            style={{ backgroundColor: `${palette.primary}14`, color: palette.primary, ...tint }}
          >
            <Icon className="h-5 w-5" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-semibold">
              <Live value={item.title} />
            </span>
            <span className="block truncate text-[11px] text-[#59677E]">
              <Live value={item.subtitle} />
            </span>
            {item.meta && (
              <span
                className="block truncate text-[11px] font-semibold"
                style={{ color: palette.primary, ...tint }}
              >
                {item.meta}
              </span>
            )}
          </span>
        </li>
      ))}
    </ul>
  );
}

function AssemblingScreen({ sectionsCount }: { sectionsCount: number }) {
  return (
    <div className="space-y-4 p-4" aria-label="Votre app se prépare">
      <div className="h-3 w-3/4 animate-pulse rounded bg-black/8" />
      <div className="h-10 animate-pulse rounded-xl bg-black/6" />
      {Array.from({ length: Math.max(3, sectionsCount) }).map((_, i) => (
        <div key={i} className="space-y-2">
          <div className="h-3 w-1/2 animate-pulse rounded bg-black/8" />
          <div className="flex gap-3 rounded-xl bg-white p-2.5">
            <div className="h-12 w-12 animate-pulse rounded-lg bg-black/6" />
            <div className="flex-1 space-y-2 py-1">
              <div className="h-2.5 w-2/3 animate-pulse rounded bg-black/8" />
              <div className="h-2.5 w-1/2 animate-pulse rounded bg-black/6" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

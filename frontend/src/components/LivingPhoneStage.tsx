"use client";

import React, { useMemo, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { QRCodeSVG } from "qrcode.react";
import {
  Battery,
  ChevronRight,
  Code2,
  Compass,
  Globe,
  Home,
  MapPin,
  Monitor,
  Moon,
  QrCode,
  Signal,
  Smartphone,
  Sparkles,
  Sun,
  Tablet,
  Wifi,
  WifiOff,
} from "lucide-react";
import type {
  AppBlueprint,
  AppSection,
  ColorPalette6,
  CompletenessScore,
  SeasonMode,
} from "@/types/studio";

interface LivingPhoneStageProps {
  step: number;
  blueprint: AppBlueprint | null;
  completeness: CompletenessScore | null;
  activeSeason: SeasonMode;
  businessName?: string;
}

const DEFAULT_PALETTE: ColorPalette6 = {
  id: "default",
  name: "GoodBarber Azur",
  mood_tagline: "Clair, lumineux et contemporain",
  primary: "#15A0DA",
  primary_dark: "#1032CF",
  accent: "#863BF4",
  background: "#F5F7F8",
  surface: "#FFFFFF",
  text_primary: "#1C2A39",
  wcag_before_ratio: 4.5,
  wcag_after_ratio: 7.4,
  wcag_level: "AAA",
  uplift_notes: "",
};

function shortLabel(title: string): string {
  const first = title.trim().split(/[\s/&]+/)[0] || title;
  return first.length > 9 ? `${first.slice(0, 8)}…` : first;
}

export function LivingPhoneStage({
  step,
  blueprint,
  completeness,
  activeSeason,
  businessName,
}: LivingPhoneStageProps) {
  const prefersReduced = useReducedMotion();
  const [device, setDevice] = useState<"mobile" | "tablet" | "desktop">(
    "mobile"
  );
  const [darkMode, setDarkMode] = useState(false);
  const [offlineMode, setOfflineMode] = useState(false);
  const [showQr, setShowQr] = useState(false);
  const [activeTab, setActiveTab] = useState<string>("home");

  const palette = useMemo<ColorPalette6>(() => {
    if (!blueprint || blueprint.palettes.length === 0) return DEFAULT_PALETTE;
    return (
      blueprint.palettes.find((p) => p.id === blueprint.selected_palette_id) ||
      blueprint.palettes[0]
    );
  }, [blueprint]);

  const sections = useMemo<AppSection[]>(
    () => blueprint?.sections ?? [],
    [blueprint]
  );

  const seasonal = blueprint?.seasonal_copy?.[activeSeason];

  const selectedSection: AppSection | null = useMemo(() => {
    if (activeTab === "home" || activeTab === "custom") return null;
    return sections.find((s) => s.id === activeTab) || null;
  }, [activeTab, sections]);

  const screenBg = darkMode ? "#121A26" : palette.background;
  const cardBg = darkMode ? "#1B2638" : palette.surface;
  const inkColor = darkMode ? "#F3F6FA" : palette.text_primary;
  const mutedColor = darkMode ? "#9FB0C7" : "#59677E";
  const borderCol = darkMode ? "#2A3950" : "#E9F0F6";

  const qrUrl =
    blueprint?.launch_kit?.vitrine_qr_url ||
    "https://atelier.goodbarber.dev/preview";

  const isInteractive = step >= 2 && Boolean(blueprint);

  return (
    <div className="relative flex h-full flex-col items-center justify-center">
      {/* Compact Device & Mode Controls */}
      {isInteractive && (
        <div className="mb-3 flex flex-wrap items-center justify-center gap-1 rounded-2xl border border-gb-border bg-white/90 p-1 shadow-xs">
          <div
            role="radiogroup"
            aria-label="Format d'aperçu"
            className="flex items-center rounded-xl bg-gb-canvas p-0.5"
          >
            {(
              [
                { id: "mobile", label: "Mobile", icon: Smartphone },
                { id: "tablet", label: "Tablette", icon: Tablet },
                { id: "desktop", label: "Web", icon: Monitor },
              ] as const
            ).map((item) => {
              const Icon = item.icon;
              const active = device === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setDevice(item.id)}
                  className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium transition-colors duration-150 ${
                    active
                      ? "bg-white text-gb-primary-dark shadow-xs"
                      : "text-gb-ink-subtle hover:text-gb-ink"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>

          <span className="mx-0.5 h-4 w-px bg-gb-border" />

          <button
            type="button"
            onClick={() => setDarkMode((d) => !d)}
            className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-gb-ink-subtle transition-colors duration-150 hover:bg-gb-canvas hover:text-gb-ink"
            title={darkMode ? "Mode clair" : "Mode sombre"}
          >
            {darkMode ? (
              <Sun className="h-3.5 w-3.5 text-gb-warn" />
            ) : (
              <Moon className="h-3.5 w-3.5" />
            )}
          </button>

          <button
            type="button"
            onClick={() => setOfflineMode((o) => !o)}
            className={`inline-flex h-7 items-center gap-1 rounded-lg px-2 text-xs font-medium transition-colors duration-150 ${
              offlineMode
                ? "bg-gb-warn-bg text-gb-ink"
                : "text-gb-ink-subtle hover:bg-gb-canvas hover:text-gb-ink"
            }`}
            title="Simuler le mode Hors-Ligne"
          >
            {offlineMode ? (
              <WifiOff className="h-3.5 w-3.5 text-gb-warn" />
            ) : (
              <Wifi className="h-3.5 w-3.5 text-gb-success" />
            )}
            <span className="hidden xl:inline">
              {offlineMode ? "Hors-ligne" : "En ligne"}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setShowQr((q) => !q)}
            className={`inline-flex h-7 items-center gap-1 rounded-lg px-2 text-xs font-medium transition-colors duration-150 ${
              showQr
                ? "bg-gb-ai/10 text-gb-ai"
                : "text-gb-ink-subtle hover:bg-gb-canvas hover:text-gb-ink"
            }`}
            title="QR Code d'aperçu"
          >
            <QrCode className="h-3.5 w-3.5" />
            <span>QR</span>
          </button>
        </div>
      )}

      {/* Living Device Shell: Desktop PWA vs Phone/Tablet */}
      <motion.div
        key={`stage-impulse-${step}`}
        initial={
          prefersReduced
            ? false
            : { scale: 0.982, rotate: step % 2 === 0 ? -0.6 : 0.6 }
        }
        animate={{ scale: 1, rotate: 0 }}
        transition={{ type: "spring", stiffness: 260, damping: 24 }}
        className="relative flex w-full justify-center"
      >
      {device === "desktop" && isInteractive && blueprint ? (
        <motion.div
          layoutId="living-phone"
          layout
          transition={{ type: "spring", stiffness: 210, damping: 26 }}
          className="relative flex h-[510px] w-full max-w-[520px] flex-col overflow-hidden rounded-2xl border border-gb-border bg-white shadow-[0_24px_60px_-20px_rgba(28,42,57,0.32)]"
        >
          {/* Browser Chrome */}
          <div className="flex items-center justify-between border-b border-gb-border bg-gb-canvas px-3.5 py-2">
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-[#FE6C75]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#FFB421]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#009872]" />
            </div>
            <div className="flex items-center gap-1.5 rounded-lg border border-gb-border bg-white px-3 py-0.5 text-[11px] text-gb-ink-subtle">
              <Globe className="h-3 w-3 text-gb-primary" />
              <span className="max-w-[200px] truncate">{qrUrl}</span>
            </div>
            <div className="w-10" />
          </div>

          {/* Desktop PWA Top Nav */}
          <div
            className="flex items-center justify-between border-b px-4 py-2.5"
            style={{ backgroundColor: cardBg, borderColor: borderCol }}
          >
            <span
              className="font-heading text-xs font-bold"
              style={{ color: inkColor }}
            >
              {blueprint.app_name}
            </span>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setActiveTab("home")}
                className="rounded-lg px-2 py-1 text-[11px] font-medium"
                style={{
                  color: activeTab === "home" ? palette.primary : mutedColor,
                  backgroundColor:
                    activeTab === "home" ? `${palette.primary}15` : "transparent",
                }}
              >
                Accueil
              </button>
              {sections.slice(0, 3).map((sec) => (
                <button
                  key={sec.id}
                  type="button"
                  onClick={() => setActiveTab(sec.id)}
                  className="rounded-lg px-2 py-1 text-[11px] font-medium"
                  style={{
                    color: activeTab === sec.id ? palette.primary : mutedColor,
                    backgroundColor:
                      activeTab === sec.id
                        ? `${palette.primary}15`
                        : "transparent",
                  }}
                >
                  {shortLabel(sec.title)}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setActiveTab("custom")}
                className="rounded-lg px-2 py-1 text-[11px] font-medium"
                style={{
                  color: activeTab === "custom" ? palette.accent : mutedColor,
                }}
              >
                Module
              </button>
            </div>
          </div>

          {offlineMode && (
            <div className="flex items-center justify-center gap-1.5 bg-gb-warn px-3 py-1 text-[11px] font-semibold text-[#1C2A39]">
              <WifiOff className="h-3 w-3" />
              <span>Mode Hors-Ligne actif · Cache PWA</span>
            </div>
          )}

          {/* Desktop Content */}
          <div
            className="no-scrollbar relative flex-1 overflow-y-auto p-4"
            style={{ backgroundColor: screenBg, color: inkColor }}
          >
            {activeTab === "home" && (
              <div className="space-y-4">
                <div
                  className="rounded-2xl p-4 text-white"
                  style={{
                    background: `linear-gradient(135deg, ${palette.primary}, ${palette.primary_dark})`,
                  }}
                >
                  <p className="text-[11px] font-medium opacity-90">
                    {activeSeason === "high" ? "Haute saison" : "Basse saison"} ·
                    WCAG {palette.wcag_level}
                  </p>
                  <h3 className="mt-1 font-heading text-lg font-bold">
                    {blueprint.app_name}
                  </h3>
                  <p className="mt-0.5 text-xs opacity-90">
                    {seasonal?.banner_title || blueprint.tagline}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  {sections.map((sec) => {
                    const disabled = offlineMode && !sec.offline_capable;
                    return (
                      <button
                        key={sec.id}
                        type="button"
                        disabled={disabled}
                        onClick={() => setActiveTab(sec.id)}
                        className={`rounded-xl border p-3 text-left transition-opacity duration-150 ${
                          disabled ? "opacity-45" : "hover:opacity-90"
                        }`}
                        style={{
                          backgroundColor: cardBg,
                          borderColor: borderCol,
                        }}
                      >
                        <p className="truncate text-xs font-semibold">
                          {sec.title}
                        </p>
                        <p
                          className="mt-0.5 truncate text-[11px]"
                          style={{ color: mutedColor }}
                        >
                          {sec.items.length} élément(s)
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {activeTab === "custom" && (
              <iframe
                title={blueprint.custom_code_title || "Module Interactif"}
                sandbox="allow-scripts"
                srcDoc={blueprint.custom_code_html}
                className="h-[370px] w-full rounded-xl border border-gb-border bg-white"
              />
            )}

            {selectedSection && (
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <h4 className="font-heading text-sm font-bold">
                    {selectedSection.title}
                  </h4>
                  <button
                    type="button"
                    onClick={() => setActiveTab("home")}
                    className="text-xs font-medium"
                    style={{ color: palette.primary }}
                  >
                    Retour
                  </button>
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  {selectedSection.items.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-xl border p-3"
                      style={{
                        backgroundColor: cardBg,
                        borderColor: borderCol,
                      }}
                    >
                      <p className="text-xs font-semibold">{item.title}</p>
                      <p
                        className="mt-1 text-[11px]"
                        style={{ color: mutedColor }}
                      >
                        {item.subtitle}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {showQr && (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-[#1C2A39]/85 p-6 text-center text-white backdrop-blur-xs">
                <div className="rounded-2xl bg-white p-3.5 shadow-lg">
                  <QRCodeSVG
                    value={qrUrl}
                    size={150}
                    fgColor="#1C2A39"
                    bgColor="#FFFFFF"
                  />
                </div>
                <p className="mt-3 font-heading text-sm font-bold">
                  Ouvrir sur mobile
                </p>
                <button
                  type="button"
                  onClick={() => setShowQr(false)}
                  className="mt-3 rounded-xl bg-white/15 px-4 py-1.5 text-xs font-semibold hover:bg-white/25"
                >
                  Fermer
                </button>
              </div>
            )}
          </div>
        </motion.div>
      ) : (
        /* Mobile / Tablet Shell */
        <motion.div
          layoutId="living-phone"
          layout
          transition={{ type: "spring", stiffness: 210, damping: 26 }}
          className={`relative overflow-hidden rounded-[40px] border-[7px] border-[#1C2A39] bg-[#1C2A39] shadow-[0_24px_60px_-18px_rgba(28,42,57,0.42)] transition-[width] duration-200 ${
            device === "tablet" && isInteractive
              ? "w-full max-w-[420px]"
              : "w-[296px] sm:w-[314px]"
          }`}
        >
          {/* Status bar */}
          <div
            className="flex items-center justify-between px-5 pt-2.5 pb-1.5 text-[11px] font-semibold"
            style={{ backgroundColor: screenBg, color: inkColor }}
          >
            <span className="tabular-nums">09:41</span>
            <div className="h-4 w-20 rounded-full bg-[#1C2A39]" />
            <div className="flex items-center gap-1.5">
              <Signal className="h-3 w-3" />
              {offlineMode ? (
                <WifiOff className="h-3 w-3 text-gb-warn" />
              ) : (
                <Wifi className="h-3 w-3" />
              )}
              <Battery className="h-3.5 w-3.5" />
            </div>
          </div>

          {/* Screen Body */}
          <div
            className="relative flex h-[480px] flex-col overflow-hidden transition-colors duration-200"
            style={{ backgroundColor: screenBg, color: inkColor }}
          >
            {offlineMode && (
              <div className="flex items-center justify-center gap-1.5 bg-gb-warn px-3 py-1 text-[11px] font-semibold text-[#1C2A39]">
                <WifiOff className="h-3 w-3" />
                <span>Mode Hors-Ligne · Cache PWA</span>
              </div>
            )}

            {/* Step 1: Assembling */}
            {!isInteractive && (
              <div className="flex flex-1 flex-col justify-between p-4">
                <div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1 font-semibold text-gb-ai">
                      <Sparkles className="h-3.5 w-3.5 animate-pulse" />
                      Assemblage en direct
                    </span>
                    {completeness && (
                      <span className="font-bold tabular-nums text-gb-primary-dark">
                        {completeness.overall_score}%
                      </span>
                    )}
                  </div>
                  <h3 className="mt-2 font-heading text-base font-bold">
                    {blueprint?.app_name ||
                      businessName ||
                      "Nouvelle application"}
                  </h3>
                  <p className="mt-1 text-xs" style={{ color: mutedColor }}>
                    {blueprint?.tagline ||
                      "Collecte des données, contraste WCAG et rubriques…"}
                  </p>
                </div>

                <div className="space-y-2">
                  <div
                    className="h-20 rounded-2xl p-3 text-white"
                    style={{
                      background: `linear-gradient(135deg, ${palette.primary}, ${palette.primary_dark})`,
                    }}
                  >
                    <p className="text-[11px] opacity-90">
                      {palette.name} · WCAG {palette.wcag_level}
                    </p>
                    <p className="mt-1 font-heading text-sm font-bold">
                      {blueprint?.app_name || businessName || "En-tête App"}
                    </p>
                  </div>
                  {(sections.length > 0 ? sections.slice(0, 3) : [1, 2, 3]).map(
                    (sec, idx) =>
                      typeof sec === "number" ? (
                        <div
                          key={idx}
                          className="h-11 animate-pulse rounded-xl bg-gb-surface-ice/80"
                        />
                      ) : (
                        <div
                          key={sec.id}
                          className="flex items-center justify-between rounded-xl border border-gb-border bg-white px-3 py-2"
                        >
                          <span className="truncate text-xs font-semibold text-gb-ink">
                            {sec.title}
                          </span>
                          <span className="text-[11px] text-gb-ink-subtle">
                            {sec.goodbarber_type}
                          </span>
                        </div>
                      )
                  )}
                </div>
              </div>
            )}

            {/* Step 2..5: Interactive Preview */}
            {isInteractive && blueprint && (
              <>
                <div className="no-scrollbar flex-1 overflow-y-auto px-3.5 pt-2 pb-16">
                  {activeTab === "home" && (
                    <div className="space-y-3">
                      <div
                        className="rounded-2xl p-3.5 text-white shadow-xs"
                        style={{
                          background: `linear-gradient(135deg, ${palette.primary}, ${palette.primary_dark})`,
                        }}
                      >
                        <div className="flex items-center justify-between text-[11px] opacity-90">
                          <span>
                            {activeSeason === "high"
                              ? "Haute saison"
                              : "Basse saison"}
                          </span>
                          <span>WCAG {palette.wcag_level}</span>
                        </div>
                        <h3 className="mt-1.5 font-heading text-base font-bold leading-snug">
                          {blueprint.app_name}
                        </h3>
                        <p className="mt-0.5 text-xs opacity-90">
                          {seasonal?.banner_title || blueprint.tagline}
                        </p>
                        {seasonal?.banner_cta && (
                          <button
                            type="button"
                            onClick={() => {
                              const firstId =
                                seasonal.highlighted_section_ids?.[0] ||
                                sections[0]?.id;
                              if (firstId) setActiveTab(firstId);
                            }}
                            className="mt-2.5 inline-flex items-center gap-1 rounded-xl bg-white px-3 py-1 text-xs font-semibold"
                            style={{ color: palette.primary_dark }}
                          >
                            <span>{seasonal.banner_cta}</span>
                            <ChevronRight className="h-3 w-3" />
                          </button>
                        )}
                      </div>

                      <div className="space-y-2">
                        {sections.map((sec) => {
                          const isUnavailableOffline =
                            offlineMode && !sec.offline_capable;
                          const isHighlighted =
                            seasonal?.highlighted_section_ids?.includes(sec.id);
                          return (
                            <button
                              key={sec.id}
                              type="button"
                              disabled={isUnavailableOffline}
                              onClick={() => setActiveTab(sec.id)}
                              className={`flex w-full items-center justify-between rounded-xl border px-3 py-2.5 text-left transition-opacity duration-150 ${
                                isUnavailableOffline
                                  ? "cursor-not-allowed opacity-45"
                                  : "hover:opacity-90"
                              }`}
                              style={{
                                backgroundColor: cardBg,
                                borderColor: isHighlighted
                                  ? palette.primary
                                  : borderCol,
                              }}
                            >
                              <div className="min-w-0 pr-2">
                                <p className="truncate text-xs font-semibold">
                                  {sec.title}
                                </p>
                                <p
                                  className="truncate text-[11px]"
                                  style={{ color: mutedColor }}
                                >
                                  {isUnavailableOffline
                                    ? "Indisponible hors-ligne"
                                    : `${sec.items.length} élément(s)`}
                                </p>
                              </div>
                              <ChevronRight
                                className="h-4 w-4 shrink-0"
                                style={{ color: mutedColor }}
                              />
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {activeTab === "custom" && (
                    <div className="space-y-2">
                      <p className="font-heading text-xs font-bold">
                        {blueprint.custom_code_title || "Module Interactif"}
                      </p>
                      <iframe
                        title={
                          blueprint.custom_code_title || "Custom Code Section"
                        }
                        sandbox="allow-scripts"
                        srcDoc={blueprint.custom_code_html}
                        className="h-[365px] w-full rounded-xl border border-gb-border bg-white"
                      />
                    </div>
                  )}

                  {selectedSection && (
                    <div className="space-y-2.5">
                      <div className="flex items-center justify-between">
                        <h4 className="font-heading text-sm font-bold">
                          {selectedSection.title}
                        </h4>
                        <button
                          type="button"
                          onClick={() => setActiveTab("home")}
                          className="text-xs font-medium"
                          style={{ color: palette.primary }}
                        >
                          Retour
                        </button>
                      </div>
                      <div className="space-y-2">
                        {selectedSection.items.map((item) => (
                          <div
                            key={item.id}
                            className="rounded-xl border p-2.5"
                            style={{
                              backgroundColor: cardBg,
                              borderColor: borderCol,
                            }}
                          >
                            <p className="text-xs font-semibold">
                              {item.title}
                            </p>
                            <p
                              className="mt-0.5 text-[11px] leading-relaxed"
                              style={{ color: mutedColor }}
                            >
                              {item.subtitle}
                            </p>
                            {item.meta && (
                              <p
                                className="mt-1 text-[11px] font-semibold"
                                style={{ color: palette.primary }}
                              >
                                {item.meta}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Clean Non-Overlapping Bottom Tab Bar */}
                <div
                  className="absolute inset-x-0 bottom-0 flex items-center border-t px-1.5 py-2"
                  style={{
                    backgroundColor: cardBg,
                    borderColor: borderCol,
                  }}
                >
                  <button
                    type="button"
                    onClick={() => setActiveTab("home")}
                    className="flex min-w-0 flex-1 flex-col items-center gap-0.5 px-1 text-[10px] font-medium"
                    style={{
                      color:
                        activeTab === "home" ? palette.primary : mutedColor,
                    }}
                  >
                    <Home className="h-4 w-4 shrink-0" />
                    <span className="w-full truncate text-center">Accueil</span>
                  </button>

                  {sections.slice(0, 2).map((sec, i) => (
                    <button
                      key={sec.id}
                      type="button"
                      onClick={() => setActiveTab(sec.id)}
                      className="flex min-w-0 flex-1 flex-col items-center gap-0.5 px-1 text-[10px] font-medium"
                      style={{
                        color:
                          activeTab === sec.id ? palette.primary : mutedColor,
                      }}
                    >
                      {i === 0 ? (
                        <Compass className="h-4 w-4 shrink-0" />
                      ) : (
                        <MapPin className="h-4 w-4 shrink-0" />
                      )}
                      <span className="w-full truncate text-center">
                        {shortLabel(sec.title)}
                      </span>
                    </button>
                  ))}

                  <button
                    type="button"
                    onClick={() => setActiveTab("custom")}
                    className="flex min-w-0 flex-1 flex-col items-center gap-0.5 px-1 text-[10px] font-medium"
                    style={{
                      color:
                        activeTab === "custom" ? palette.accent : mutedColor,
                    }}
                  >
                    <Code2 className="h-4 w-4 shrink-0" />
                    <span className="w-full truncate text-center">Module</span>
                  </button>
                </div>
              </>
            )}

            {/* Shimmer sweep on palette or section regeneration */}
            {!prefersReduced && isInteractive && (
              <AnimatePresence mode="popLayout">
                <motion.div
                  key={`shimmer-${palette.id}-${sections.length}`}
                  initial={{ x: "-100%", opacity: 0.55 }}
                  animate={{ x: "140%", opacity: 0 }}
                  transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
                  className="pointer-events-none absolute inset-y-0 left-0 z-30 w-1/2 skew-x-[-18deg]"
                  style={{
                    background:
                      "linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.45) 50%, transparent 100%)",
                  }}
                />
              </AnimatePresence>
            )}

            {/* Floating QR Overlay */}
            {showQr && isInteractive && (
              <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-[#1C2A39]/85 p-5 text-center text-white backdrop-blur-xs">
                <div className="rounded-2xl bg-white p-3 shadow-lg">
                  <QRCodeSVG
                    value={qrUrl}
                    size={148}
                    fgColor="#1C2A39"
                    bgColor="#FFFFFF"
                  />
                </div>
                <p className="mt-3 font-heading text-sm font-bold">
                  Tester sur mobile
                </p>
                <button
                  type="button"
                  onClick={() => setShowQr(false)}
                  className="mt-3 rounded-xl bg-white/15 px-4 py-1.5 text-xs font-semibold hover:bg-white/25"
                >
                  Fermer
                </button>
              </div>
            )}
          </div>
        </motion.div>
      )}
      </motion.div>
    </div>
  );
}

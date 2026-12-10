"use client";

import React, { useMemo, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  Battery,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Code2,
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

/**
 * Preview of the app as GoodBarber renders it with what we deploy:
 * header in the palette colour (header.background_color), home made of section widgets,
 * tab bar navigation with one tab per section (menu.enabled_color = primary).
 */
export function LivingPhoneStage({
  step,
  blueprint,
  activeSeason,
  businessName,
}: LivingPhoneStageProps) {
  const [showQr, setShowQr] = useState(false);
  const [activeTab, setActiveTab] = useState<string>("home");

  const palette = useMemo<ColorPalette6>(() => {
    if (!blueprint || blueprint.palettes.length === 0) return DEFAULT_PALETTE;
    return (
      blueprint.palettes.find((p) => p.id === blueprint.selected_palette_id) ||
      blueprint.palettes[0]
    );
  }, [blueprint]);

  const sections = blueprint?.sections ?? [];
  const seasonal = blueprint?.seasonal_copy?.[activeSeason];
  const selected = sections.find((s) => s.id === activeTab) ?? null;
  const ready = step >= 2 && Boolean(blueprint);
  const appName = blueprint?.app_name || businessName || "Votre app";
  const muted = "#59677E";
  const qrUrl =
    blueprint?.launch_kit?.vitrine_qr_url || "https://www.goodbarber.com";

  const headerTitle =
    activeTab === "home"
      ? appName
      : activeTab === "custom"
        ? blueprint?.custom_code_title || "Module"
        : selected?.title || appName;

  // Tab bar: Accueil + up to 3 sections + the custom module (GoodBarber shows 5 tabs max)
  const tabs = sections.slice(0, 3);

  return (
    <div className="flex h-full flex-col items-center justify-center gap-4">
      <div
        className="relative rounded-[46px] bg-[#111A24] p-[9px] shadow-[0_30px_60px_-24px_rgba(28,42,57,0.45)]"
        style={{
          // Explicit width: aspect-ratio alone lets nowrap text widen the frame.
          height: "min(640px, calc(100dvh - 15rem))",
          width: "calc(min(640px, calc(100dvh - 15rem)) * 9 / 19.5)",
        }}
      >
        <div
          className="relative flex h-full flex-col overflow-hidden rounded-[37px]"
          style={{ backgroundColor: palette.background, color: palette.text_primary }}
        >
          {/* Status bar + GoodBarber navigation bar, both in header.background_color */}
          <div style={{ backgroundColor: palette.primary }} className="text-white">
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
              <p className="truncate font-heading text-[15px] font-bold">
                {headerTitle}
              </p>
            </div>
          </div>

          {/* Content */}
          <div className="no-scrollbar flex-1 overflow-y-auto">
            {!ready && <AssemblingScreen sectionsCount={sections.length} />}

            {ready && activeTab === "home" && (
              <div className="space-y-5 pb-4">
                <div className="px-4 pt-4">
                  <p className="text-[13px] leading-snug" style={{ color: muted }}>
                    {blueprint?.tagline}
                  </p>
                  {seasonal?.banner_cta && (
                    <button
                      type="button"
                      onClick={() => {
                        const id = seasonal.highlighted_section_ids?.[0] || sections[0]?.id;
                        if (id) setActiveTab(id);
                      }}
                      className="mt-3 w-full rounded-xl py-2.5 text-[13px] font-semibold text-white"
                      style={{ backgroundColor: palette.primary }}
                    >
                      {seasonal.banner_cta}
                    </button>
                  )}
                </div>

                {sections.map((sec) => (
                  <section key={sec.id}>
                    <button
                      type="button"
                      onClick={() => setActiveTab(sec.id)}
                      className="flex w-full items-center justify-between px-4 pb-2"
                    >
                      <span className="truncate text-[14px] font-bold">{sec.title}</span>
                      <span
                        className="flex shrink-0 items-center text-[12px] font-semibold"
                        style={{ color: palette.primary }}
                      >
                        Voir <ChevronRight className="h-3.5 w-3.5" />
                      </span>
                    </button>
                    <ItemList section={sec} palette={palette} limit={2} />
                  </section>
                ))}
              </div>
            )}

            {ready && selected && (
              <div className="py-3">
                <ItemList section={selected} palette={palette} />
              </div>
            )}

            {ready && activeTab === "custom" && blueprint && (
              <iframe
                title={blueprint.custom_code_title || "Module"}
                sandbox="allow-scripts"
                srcDoc={blueprint.custom_code_html}
                className="h-full w-full bg-white"
              />
            )}
          </div>

          {/* GoodBarber tab bar */}
          {ready && (
            <nav
              className="flex items-stretch border-t px-1 pt-1.5 pb-4"
              style={{ backgroundColor: palette.surface, borderColor: "#E6EBF0" }}
            >
              {[
                { id: "home", label: "Accueil", Icon: Home },
                ...tabs.map((s) => ({ id: s.id, label: shortLabel(s.title), Icon: iconFor(s) })),
                { id: "custom", label: "Module", Icon: Code2 },
              ].map(({ id, label, Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveTab(id)}
                  className="flex min-w-0 flex-1 flex-col items-center gap-0.5 text-[10px] font-medium"
                  style={{ color: activeTab === id ? palette.primary : muted }}
                >
                  <Icon className="h-[18px] w-[18px]" />
                  <span className="w-full truncate text-center">{label}</span>
                </button>
              ))}
            </nav>
          )}

          {showQr && (
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 bg-white p-6 text-center">
              <QRCodeSVG value={qrUrl} size={150} fgColor="#1C2A39" bgColor="#FFFFFF" />
              <p className="text-sm font-semibold text-gb-ink">
                Scannez pour ouvrir l&apos;app
              </p>
              <button
                type="button"
                onClick={() => setShowQr(false)}
                className="inline-flex items-center gap-1 rounded-full border border-gb-border px-3 py-1.5 text-xs font-medium text-gb-ink"
              >
                <X className="h-3.5 w-3.5" /> Fermer
              </button>
            </div>
          )}
        </div>
      </div>

      {ready && (
        <button
          type="button"
          onClick={() => setShowQr((q) => !q)}
          className="inline-flex items-center gap-2 text-sm font-semibold text-gb-ink hover:text-gb-coral-text"
        >
          <QrCode className="h-4 w-4" />
          Tester sur mon téléphone
        </button>
      )}
    </div>
  );
}

function ItemList({
  section,
  palette,
  limit,
}: {
  section: AppSection;
  palette: ColorPalette6;
  limit?: number;
}) {
  const Icon = iconFor(section);
  const items = limit ? section.items.slice(0, limit) : section.items;
  return (
    <ul className="mx-4 divide-y overflow-hidden rounded-xl" style={{ backgroundColor: palette.surface, borderColor: "#EEF2F6" }}>
      {items.map((item) => (
        <li key={item.id} className="flex items-center gap-3 p-2.5" style={{ borderColor: "#EEF2F6" }}>
          <span
            className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg"
            style={{ backgroundColor: `${palette.primary}14`, color: palette.primary }}
          >
            <Icon className="h-5 w-5" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-semibold">{item.title}</span>
            <span className="block truncate text-[11px] text-[#59677E]">{item.subtitle}</span>
            {item.meta && (
              <span
                className="block truncate text-[11px] font-semibold"
                style={{ color: palette.primary }}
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

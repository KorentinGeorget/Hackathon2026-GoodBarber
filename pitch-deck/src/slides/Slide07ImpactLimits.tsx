import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";

interface Props {
  step: number; // 0 = 3 big numbers, 1 = unified 4-card Aujourd'hui -> Demain grid
}

const METRICS = [
  { value: "2–4 min", label: "par application" },
  { value: "~0,15 €", label: "0 € en offre gratuite" },
  { value: "8 profils", label: "du commerce à la mairie" },
];

const EVOLUTIONS = [
  {
    title: "Création d'app vierge",
    now: "Déploiement sur app brouillon existante",
    next: "Création autonome en étape 0",
  },
  {
    title: "Formulaires & extensions",
    now: "Pages structurées sans configuration manuelle",
    next: "Champs dynamiques et modules à la demande",
  },
  {
    title: "Open Data Corse",
    now: "APIs nationales certifiées (100 % des communes)",
    next: "Agenda, parkings et tourisme data.corsica",
  },
  {
    title: "Déploiement & suivi",
    now: "Génération initiale et retouches par chat",
    next: "Synchronisation continue, multi-sites & e-commerce",
  },
];

export function Slide07ImpactLimits({ step }: Props) {
  return (
    <div className="relative h-full w-full px-16 py-12 flex flex-col justify-between">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-5xl font-extrabold text-[#1C2A39]">
          Bilan &amp; <span className="text-[#E8505A]">perspectives</span>.
        </h2>
        <motion.div layoutId="gb-mark" className="rounded-2xl bg-white/90 px-4 py-2 shadow-sm border border-[#E9E2D9]">
          <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
        </motion.div>
      </div>

      {/* Step 0: 3 bold numbers */}
      <div className="grid grid-cols-3 gap-7">
        {METRICS.map((m, idx) => (
          <motion.div
            key={m.label}
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.1, duration: 0.4 }}
            className="rounded-3xl bg-[#FAF6F1] px-8 py-6 text-center"
          >
            <p className="font-display text-5xl font-extrabold text-[#1C2A39]">{m.value}</p>
            <p className="text-base font-medium text-[#556476] mt-1.5">{m.label}</p>
          </motion.div>
        ))}
      </div>

      {/* Step 1: Unified 4-card Aujourd'hui -> Demain grid */}
      <div className="grid grid-cols-2 gap-5">
        {EVOLUTIONS.map((item, idx) => (
          <motion.div
            key={item.title}
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: step >= 1 ? 1 : 0.12, y: step >= 1 ? 0 : 14 }}
            transition={{ duration: 0.4, delay: step >= 1 ? idx * 0.08 : 0 }}
            className="rounded-3xl bg-[#FAF6F1] border border-[#E9E2D9] px-7 py-5 flex flex-col justify-between gap-2.5"
          >
            <h3 className="font-display text-xl font-extrabold text-[#1C2A39]">{item.title}</h3>
            <div className="flex items-center gap-3 text-sm leading-snug">
              <span className="flex-1 text-[#556476] font-medium">{item.now}</span>
              <ArrowRight className="h-4 w-4 text-[#E8505A] shrink-0" />
              <span className="flex-1 text-[#1C2A39] font-bold">{item.next}</span>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

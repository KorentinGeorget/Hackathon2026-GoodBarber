import { motion } from "framer-motion";

/** Ideas raining down: the speaker picks 2 or 3, the rest says "the road ahead is long". */
const IDEAS = [
  "Extensions via MCP",
  "Formulaires sur mesure",
  "IA locale, données en France",
  "Traduction automatique",
  "Notifications rédigées par l'IA",
  "Mise à jour auto depuis le site",
  "Multi-établissements",
  "Agenda auto-alimenté",
  "Avis clients en continu",
  "Visuels IA à la charte",
  "Actus Instagram & Facebook",
  "Retouches à la voix",
  "Thèmes de saison",
  "Score de fiabilité par source",
  "Espace agences multi-clients",
  "Accessibilité vérifiée à chaque retouche",
];
// Said out loud. Custom code already goes through the MCP (coaches, 2026-12-11), extensions do not yet.
const HIGHLIGHT = new Set(["Extensions via MCP", "Formulaires sur mesure", "IA locale, données en France"]);

// Fixed pseudo-random tilt per chip: the same "messy pile" on every run.
const tilt = (i: number) => ((i * 37) % 11) - 5;

export function Slide075Perspectives() {
  return (
    <div className="relative h-full w-full px-16 py-12 flex flex-col overflow-hidden text-white">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-5xl font-extrabold">
          Et ce n&apos;est <span className="text-[#FE6C75]">que le début</span>.
        </h2>
        <motion.div layoutId="gb-mark" className="rounded-2xl bg-white/90 px-4 py-2 shadow-sm">
          <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
        </motion.div>
      </div>

      <div className="flex-1 flex flex-wrap content-center justify-center gap-x-5 gap-y-6 px-10">
        {IDEAS.map((idea, i) => (
          <motion.span
            key={idea}
            initial={{ y: -900, opacity: 0, rotate: tilt(i) * 4 }}
            animate={{ y: 0, opacity: 1, rotate: tilt(i) }}
            transition={{ delay: 0.3 + i * 0.13, type: "spring", stiffness: 140, damping: 13, mass: 1.1 }}
            className={`rounded-full px-6 py-3 text-[clamp(1rem,1.5vw,1.5rem)] font-bold shadow-[0_18px_40px_rgba(0,0,0,0.35)] ${
              HIGHLIGHT.has(idea)
                ? "bg-[#FE6C75] text-[#1C2A39]"
                : "bg-white/10 border border-white/15 text-white/90 backdrop-blur"
            }`}
          >
            {idea}
          </motion.span>
        ))}
      </div>
    </div>
  );
}

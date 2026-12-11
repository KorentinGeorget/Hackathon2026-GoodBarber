import { motion } from "framer-motion";

/** Three numbers, keynote style: what you give, how long it takes, what it costs (measured, docs/COUTS.md). */
const METRICS = [
  { value: "1 indice", label: "un nom, un lien ou une photo suffit" },
  { value: "≈ 3 min", label: "pour construire l'app dans GoodBarber" },
  { value: "< 1 $", label: "par application" },
];

export function Slide07ImpactLimits() {
  return (
    <div className="relative h-full w-full px-16 py-12 flex flex-col">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-5xl font-extrabold text-[#1C2A39]">
          En <span className="text-[#E8505A]">bref</span>.
        </h2>
        <motion.div layoutId="gb-mark" className="rounded-2xl bg-white/90 px-4 py-2 shadow-sm border border-[#E9E2D9]">
          <img src="media/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
        </motion.div>
      </div>

      <div className="flex-1 grid grid-cols-3 items-center gap-10">
        {METRICS.map((m, idx) => (
          <motion.div
            key={m.value}
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.25 + idx * 0.45, duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
            className="text-center"
          >
            <p className="font-display text-[clamp(4rem,8vw,8.5rem)] leading-none font-extrabold text-[#1C2A39]">
              {m.value}
            </p>
            <p className="mt-5 text-xl font-medium text-[#556476]">{m.label}</p>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

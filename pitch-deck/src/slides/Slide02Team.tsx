import { AnimatePresence, motion } from "framer-motion";
import { MAGIC } from "../motion";

interface Props {
  step: number; // 0 = wide, 1 = Eva, 2 = Korentin, 3 = Matéo, 4 = Théo
}

interface Member {
  name: string;
  role: string;
  originX: number;
  originY: number;
  scale: number;
  badgePos: "left" | "right";
}

const MEMBERS: Member[] = [
  { name: "Eva", role: "CEO", originX: 36, originY: 39, scale: 2.55, badgePos: "right" },
  { name: "Korentin", role: "Lead Dev", originX: 66, originY: 11, scale: 2.55, badgePos: "left" },
  { name: "Matéo", role: "Back-end", originX: 73, originY: 55, scale: 2.55, badgePos: "left" },
  // Théo is the speaker: introduced last, he hands straight over to the pitch.
  { name: "Théo", role: "Front-end", originX: 39, originY: 14, scale: 2.55, badgePos: "right" },
];

export function Slide02Team({ step }: Props) {
  const active = step >= 1 && step <= MEMBERS.length ? MEMBERS[step - 1] : null;

  return (
    <div className="relative h-full w-full overflow-hidden bg-[#1C2A39]">
      <motion.div
        className="h-full w-full"
        animate={{
          scale: active ? active.scale : 1,
          transformOrigin: active ? `${active.originX}% ${active.originY}%` : "50% 50%",
        }}
        transition={MAGIC}
      >
        <img src="/media/team.jpg" alt="Équipe Hackathon GoodBarber 2026" className="h-full w-full object-cover" />
      </motion.div>

      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#141E2B]/80 via-transparent to-[#141E2B]/30" />

      {/* Persistent Magic-Move brand mark */}
      <motion.div
        layoutId="gb-mark"
        className="absolute top-7 left-10 z-20 rounded-2xl bg-white/95 px-4 py-2 shadow-lg backdrop-blur"
      >
        <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-5 w-auto" />
      </motion.div>

      {/* Minimal top-right dots */}
      <div className="absolute top-8 right-10 flex items-center gap-2">
        {MEMBERS.map((m, idx) => (
          <div
            key={m.name}
            className={`h-2.5 rounded-full transition-all ${
              step === idx + 1 ? "w-8 bg-[#FE6C75]" : "w-2.5 bg-white/45"
            }`}
          />
        ))}
      </div>

      <AnimatePresence mode="wait">
        {!active ? (
          <motion.div
            key="wide"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 10 }}
            transition={{ duration: 0.35 }}
            className="absolute bottom-12 left-12 right-12 text-white"
          >
            <h2 className="font-display text-6xl font-extrabold">L&apos;équipe.</h2>
          </motion.div>
        ) : (
          <motion.div
            key={active.name}
            initial={{ opacity: 0, y: 24, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -10, scale: 0.96 }}
            transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
            className={`absolute bottom-12 ${
              active.badgePos === "left" ? "left-12" : "right-12"
            } rounded-3xl bg-white/95 backdrop-blur-md px-9 py-6 shadow-2xl text-[#1C2A39]`}
          >
            <h2 className="font-display text-5xl font-extrabold">{active.name}</h2>
            <p className="text-xl font-bold text-[#E8505A] mt-1">{active.role}</p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

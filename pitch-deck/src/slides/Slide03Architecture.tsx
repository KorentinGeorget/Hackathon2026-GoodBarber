import { motion } from "framer-motion";
import { Upload, Search, UserCheck, Smartphone, Type, Link2, Camera, FileText, Mic } from "lucide-react";

interface Props {
  step: number; // 0 = title, 1 = clean 4-node flow diagram, 2 = hybrid split
}

const NODES = [
  { icon: Upload, title: "Entrée libre", sub: "Un seul indice suffit : le studio trouve le reste." },
  { icon: Search, title: "Collecte publique", sub: "Au-delà du site : avis, concurrents & Open Data" },
  { icon: UserCheck, title: "Validation humaine", sub: "L'IA propose, l'humain vérifie & corrige" },
  { icon: Smartphone, title: "Création GoodBarber", sub: "Design, contenus & retouches" },
];

// What the merchant can drop in: any one of these starts the whole build.
const INPUTS = [
  { icon: Type, label: "« Corsica Ferries »" },
  { icon: Link2, label: "corsicaferries.com" },
  { icon: Camera, label: "Carte de visite" },
  { icon: FileText, label: "Menu PDF" },
  { icon: Mic, label: "Dictée vocale" },
];

export function Slide03Architecture({ step }: Props) {
  return (
    <div className="relative h-full w-full px-16 py-14 flex flex-col justify-between">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-5xl font-extrabold text-[#1C2A39]">
          Comment ça <span className="text-[#E8505A]">fonctionne</span>.
        </h2>
        <motion.div layoutId="gb-mark" className="rounded-2xl bg-white/90 px-4 py-2 shadow-sm border border-[#E9E2D9]">
          <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
        </motion.div>
      </div>

      {/* Clean visual flow diagram with live traveling signal pulse */}
      <div className="relative my-auto py-8">
        <svg className="absolute left-0 right-0 top-[54px] w-full h-4 pointer-events-none" preserveAspectRatio="none">
          <motion.line
            x1="12%"
            y1="8"
            x2="88%"
            y2="8"
            stroke="#FE6C75"
            strokeWidth="3"
            strokeLinecap="round"
            initial={{ pathLength: 0, opacity: 0 }}
            animate={{ pathLength: step >= 1 ? 1 : 0, opacity: step >= 1 ? 0.55 : 0 }}
            transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
          />
          {step >= 1 && (
            <motion.circle
              cy="8"
              r="5"
              fill="#E8505A"
              initial={{ cx: "12%", opacity: 0 }}
              animate={{ cx: ["12%", "88%"], opacity: [0, 1, 1, 0] }}
              transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }}
            />
          )}
        </svg>

        <div className="relative z-10 grid grid-cols-4 gap-8">
          {NODES.map((n, idx) => {
            const Icon = n.icon;
            const visible = step >= 1;
            const isHeroAnchor = idx === 3;
            return (
              <motion.div
                key={n.title}
                layoutId={isHeroAnchor ? "hero-device" : undefined}
                initial={{ opacity: 0, y: 24 }}
                animate={{ opacity: visible ? 1 : 0.15, y: visible ? 0 : 20 }}
                transition={{ duration: 0.45, delay: visible ? idx * 0.12 : 0 }}
                className="flex flex-col items-center text-center"
              >
                <div
                  className={`h-24 w-24 rounded-3xl shadow-md flex items-center justify-center ${
                    isHeroAnchor
                      ? "bg-[#1C2A39] text-[#FE6C75] border-2 border-[#FE6C75]/50 shadow-xl"
                      : "bg-white border-2 border-[#E9E2D9] text-[#E8505A]"
                  }`}
                >
                  <Icon className="h-10 w-10" strokeWidth={1.8} />
                </div>
                <h3 className="font-display text-2xl font-extrabold text-[#1C2A39] mt-6">{n.title}</h3>
                <p className={`mt-2 max-w-[240px] ${idx === 0 ? "text-lg font-bold text-[#E8505A]" : "text-base text-[#556476]"}`}>{n.sub}</p>
                {idx === 0 && (
                  <div className="mt-4 flex max-w-[300px] flex-wrap justify-center gap-2">
                    {INPUTS.map((input, i) => {
                      const InputIcon = input.icon;
                      return (
                        <motion.span
                          key={input.label}
                          initial={{ opacity: 0, y: 10, scale: 0.9 }}
                          animate={{ opacity: visible ? 1 : 0, y: visible ? 0 : 10, scale: visible ? 1 : 0.9 }}
                          transition={{ duration: 0.35, delay: visible ? 0.5 + i * 0.12 : 0, ease: [0.16, 1, 0.3, 1] }}
                          className="inline-flex items-center gap-1.5 rounded-full border border-[#E9E2D9] bg-white px-3 py-1.5 text-sm font-semibold text-[#1C2A39] shadow-sm"
                        >
                          <InputIcon className="h-3.5 w-3.5 text-[#E8505A]" strokeWidth={2.2} />
                          {input.label}
                        </motion.span>
                      );
                    })}
                  </div>
                )}
              </motion.div>
            );
          })}
        </div>
      </div>

      {/* Step 2: Clean hybrid takeaway */}
      <motion.div
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: step >= 2 ? 1 : 0, y: step >= 2 ? 0 : 18 }}
        transition={{ duration: 0.45 }}
        className="grid grid-cols-2 gap-8"
      >
        <div className="rounded-3xl bg-[#1C2A39] text-white px-8 py-6 shadow-lg">
          <h3 className="font-display text-2xl font-extrabold">Moteur structuré</h3>
          <p className="text-base text-white/75 mt-1">
            Charte fidèle, contraste accessible et mise en page sans erreur.
          </p>
        </div>
        <div className="rounded-3xl bg-white border border-[#E9E2D9] px-8 py-6 shadow-sm">
          <h3 className="font-display text-2xl font-extrabold text-[#1C2A39]">Intelligence artificielle</h3>
          <p className="text-base text-[#556476] mt-1">
            Contenus sur mesure, finitions et ajustements par la conversation.
          </p>
        </div>
      </motion.div>
    </div>
  );
}

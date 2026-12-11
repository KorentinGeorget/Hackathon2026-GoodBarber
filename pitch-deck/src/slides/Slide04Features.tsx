import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Camera, ShieldCheck, Palette, MessageSquareText, Check, Send } from "lucide-react";
import { MAGIC } from "../motion";
import { MacBookFrame } from "../components/MacBookFrame";

interface Props {
  step: number; // 0 = overview laptop, 1..4 = real micro-interaction + synced iPhone popping out
}

const FEATURES = [
  {
    icon: Camera,
    title: "Multimodalité & toute empreinte",
    line: "Peu importe la présence en ligne : on reprend vos codes ou on propose une charte.",
  },
  {
    icon: ShieldCheck,
    title: "Simplicité + garde-fou humain",
    line: "Tout valider en 1 clic, ou corriger l'IA avant génération : zéro hallucination imposée.",
  },
  {
    icon: Palette,
    title: "Au-delà de la partie émergée",
    line: "Vraie recherche publique (avis, concurrents, offres) pour un contenu riche et utile.",
  },
  {
    icon: MessageSquareText,
    title: "Retouches après génération",
    line: "Un oubli ou un changement ? Ajustez l'app directement par chat, sans back-office.",
  },
];

/** Laptop zoom that fills the screen: the 800px layout is designed once and zoomed, never transformed. */
function useStageZoom(): number {
  const calc = () => Math.max(0.8, Math.min(1.45, (window.innerHeight - 250) / 480, (window.innerWidth - 300) / 960));
  const [k, setK] = useState(calc);
  useEffect(() => {
    const onResize = () => setK(calc());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  return k;
}

export function Slide04Features({ step }: Props) {
  const k = useStageZoom();
  const active = step >= 1 && step <= FEATURES.length ? FEATURES[step - 1] : null;

  return (
    <div
      className="relative h-full w-full px-16 py-11 flex flex-col justify-between overflow-hidden"
      style={{ perspective: "1500px" }}
    >
      <div className="flex items-center justify-between">
        <h2 className="font-display text-5xl font-extrabold text-[#1C2A39]">
          Pensé pour <span className="text-[#E8505A]">l&apos;utilisateur</span>.
        </h2>
        <motion.div layoutId="gb-mark" className="rounded-2xl bg-white/90 px-4 py-2 shadow-sm border border-[#E9E2D9]">
          <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-6 w-auto" />
        </motion.div>
      </div>

      {/* Persistent Magic-Move 3D Laptop + Synchronized Pop-Out iPhone */}
      <div className="relative flex-1 flex items-center justify-center">
        <div className="relative flex items-center justify-center">
          <motion.div
            layoutId="hero-device"
            animate={{
              x: active ? -75 : 0,
              scale: active ? 0.96 : 0.98,
              rotateY: step === 1 ? 6 : step === 2 ? 4 : step === 3 ? 6 : step === 4 ? 4 : 0,
              rotateX: active ? 2 : 4,
            }}
            transition={MAGIC}
            className="relative z-10"
            style={{ width: 800 * k }}
          >
            <MacBookFrame>
              <div style={{ zoom: k }}>
              <div className="relative h-[435px] bg-[#FAF6F1] overflow-hidden flex flex-col items-center justify-center p-9">
                <div className="absolute top-0 inset-x-0 h-9 bg-white border-b border-[#E9E2D9] px-4 flex items-center justify-between">
                  <div className="flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-[#FE6C75]/80" />
                    <span className="h-2.5 w-2.5 rounded-full bg-[#E9E2D9]" />
                    <span className="h-2.5 w-2.5 rounded-full bg-[#E9E2D9]" />
                  </div>
                  <img src="/media/goodbarber-logo.svg" alt="" className="h-3.5 opacity-80" />
                  <div className="w-10" />
                </div>

                <AnimatePresence mode="popLayout">
                  {step === 0 && (
                    <motion.div
                      key="f0"
                      initial={{ opacity: 0, scale: 0.96 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0, scale: 1.05 }}
                      transition={{ duration: 0.28 }}
                      className="grid grid-cols-2 gap-5 w-full mt-5"
                    >
                      {FEATURES.map((f) => {
                        const Icon = f.icon;
                        return (
                          <div
                            key={f.title}
                            className="rounded-2xl bg-white border border-[#E9E2D9] p-6 flex items-center gap-4 shadow-sm"
                          >
                            <div className="h-12 w-12 rounded-xl bg-[#FFF3EE] flex items-center justify-center text-[#E8505A] shrink-0">
                              <Icon className="h-6 w-6" />
                            </div>
                            <span className="font-display text-xl font-extrabold text-[#1C2A39]">{f.title}</span>
                          </div>
                        );
                      })}
                    </motion.div>
                  )}

                  {step === 1 && (
                    <motion.div
                      key="f1"
                      initial={{ opacity: 0, y: 18 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -14 }}
                      className="flex items-center gap-8 w-full mt-4"
                    >
                      <div className="relative w-[225px] rounded-2xl overflow-hidden shadow-xl border border-[#E9E2D9] shrink-0">
                        <img src="/media/carte-visite-gh.jpg" alt="" className="w-full h-[148px] object-cover" />
                        <motion.div
                          animate={{ y: [0, 144, 0] }}
                          transition={{ duration: 2.0, repeat: Infinity, ease: "easeInOut" }}
                          className="absolute inset-x-0 top-0 h-1 bg-[#FE6C75] shadow-[0_0_16px_3px_#FE6C75]"
                        />
                      </div>
                      <div className="text-left space-y-2.5">
                        <h3 className="font-display text-4xl font-extrabold text-[#1C2A39]">{FEATURES[0].title}</h3>
                        <p className="text-lg text-[#556476] leading-snug">{FEATURES[0].line}</p>
                      </div>
                    </motion.div>
                  )}

                  {step === 2 && (
                    <motion.div
                      key="f2"
                      initial={{ opacity: 0, y: 18 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -14 }}
                      className="flex items-center gap-8 w-full mt-4"
                    >
                      <div className="w-[270px] rounded-2xl bg-white border border-[#E9E2D9] p-5 shadow-md space-y-3 shrink-0">
                        <p className="text-xs font-bold uppercase tracking-wider text-[#556476]">Horaires manquants</p>
                        <motion.div
                          initial={{ backgroundColor: "#FAF6F1", borderColor: "#E9E2D9" }}
                          animate={{ backgroundColor: "#FFF3EE", borderColor: "#FE6C75" }}
                          transition={{ delay: 0.4, duration: 0.4 }}
                          className="rounded-xl border-2 px-4 py-3 flex items-center justify-between text-sm font-bold text-[#1C2A39]"
                        >
                          <span>Lun–Sam · 08h00–19h00</span>
                          <motion.span
                            initial={{ scale: 0 }}
                            animate={{ scale: 1 }}
                            transition={{ delay: 0.55, type: "spring" }}
                            className="h-6 w-6 rounded-full bg-[#FE6C75] flex items-center justify-center"
                          >
                            <Check className="h-3.5 w-3.5 text-[#1C2A39]" strokeWidth={3} />
                          </motion.span>
                        </motion.div>
                      </div>
                      <div className="text-left space-y-2.5">
                        <h3 className="font-display text-4xl font-extrabold text-[#1C2A39]">{FEATURES[1].title}</h3>
                        <p className="text-lg text-[#556476] leading-snug">{FEATURES[1].line}</p>
                      </div>
                    </motion.div>
                  )}

                  {step === 3 && (
                    <motion.div
                      key="f3"
                      initial={{ opacity: 0, y: 18 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -14 }}
                      className="flex items-center gap-8 w-full mt-4"
                    >
                      <div className="w-[230px] rounded-3xl bg-white border border-[#E9E2D9] p-4 shadow-md space-y-3 shrink-0">
                        <motion.div
                          animate={{ backgroundColor: ["#8C2F3F", "#252B6A", "#8C2F3F"] }}
                          transition={{ duration: 3.0, repeat: Infinity }}
                          className="h-24 rounded-2xl flex items-end p-3 text-white font-display font-extrabold text-sm"
                        >
                          Contraste AAA
                        </motion.div>
                        <div className="flex gap-2">
                          <span className="h-6 flex-1 rounded-lg bg-[#8C2F3F]" />
                          <span className="h-6 flex-1 rounded-lg bg-[#252B6A]" />
                          <span className="h-6 flex-1 rounded-lg bg-[#FFED00]" />
                        </div>
                      </div>
                      <div className="text-left space-y-2.5">
                        <h3 className="font-display text-4xl font-extrabold text-[#1C2A39]">{FEATURES[2].title}</h3>
                        <p className="text-lg text-[#556476] leading-snug">{FEATURES[2].line}</p>
                      </div>
                    </motion.div>
                  )}

                  {step === 4 && (
                    <motion.div
                      key="f4"
                      initial={{ opacity: 0, y: 18 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -14 }}
                      className="flex items-center gap-8 w-full mt-4"
                    >
                      <div className="w-[280px] space-y-3 shrink-0">
                        <div className="rounded-2xl bg-[#1C2A39] text-white px-4 py-3 text-sm font-medium flex items-center justify-between gap-2">
                          <span>« Ajoute notre zone Balagne »</span>
                          <Send className="h-4 w-4 text-[#FE6C75] shrink-0" />
                        </div>
                        <motion.div
                          initial={{ opacity: 0, y: 10 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ delay: 0.4 }}
                          className="rounded-2xl bg-[#FFF3EE] border border-[#F9D4C9] px-4 py-3 text-sm font-bold text-[#1C2A39]"
                        >
                          ✓ Appliqué dans GoodBarber
                        </motion.div>
                      </div>
                      <div className="text-left space-y-2.5">
                        <h3 className="font-display text-4xl font-extrabold text-[#1C2A39]">{FEATURES[3].title}</h3>
                        <p className="text-lg text-[#556476] leading-snug">{FEATURES[3].line}</p>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
              </div>
            </MacBookFrame>
          </motion.div>

          {/* Synchronized 3D GoodBarber iPhone sliding out on steps 1..4 */}
          <motion.div
            initial={{ opacity: 0, x: -90, scale: 0.86, rotateY: -18 }}
            animate={{
              opacity: active ? 1 : 0,
              x: active ? -35 : -110,
              scale: active ? 1 : 0.86,
              rotateY: active ? -10 : -18,
            }}
            transition={MAGIC}
            style={{ zoom: k }}
            className="relative z-20 w-[205px] rounded-[34px] bg-[#141E2B] p-2 shadow-[0_32px_70px_rgba(20,30,43,0.35)] border border-white/15 shrink-0 pointer-events-none"
          >
            <div className="overflow-hidden rounded-[26px] bg-white aspect-[9/19] relative">
              <img
                src={step === 3 ? "/media/preview-cf.png" : "/media/preview-gh.png"}
                alt="Aperçu synchronisé"
                className="h-full w-full object-cover object-top"
              />
              <motion.div
                key={step}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className="absolute bottom-3 inset-x-2.5 rounded-xl bg-[#141E2B]/90 backdrop-blur px-3 py-2 text-[11px] font-bold text-white text-center shadow-lg"
              >
                {step === 1 && "Identité & logo extraits"}
                {step === 2 && "✓ Horaires validés"}
                {step === 3 && "Charte WCAG AAA appliquée"}
                {step === 4 && "✓ Zone Balagne publiée"}
              </motion.div>
            </div>
          </motion.div>
        </div>
      </div>

      <div className="flex items-center justify-center gap-2">
        {[0, 1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className={`h-2 rounded-full transition-all ${step === i ? "w-8 bg-[#FE6C75]" : "w-2 bg-[#E9E2D9]"}`}
          />
        ))}
      </div>
    </div>
  );
}

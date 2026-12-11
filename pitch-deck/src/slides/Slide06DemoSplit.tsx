import { useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Play, Pause, RotateCcw } from "lucide-react";
import { MAGIC } from "../motion";
import { MacBookFrame } from "../components/MacBookFrame";

interface Props {
  step: number; // 0 = Corsica Ferries in persistent Laptop, 1 = Wide side-by-side real previews in motion
}

export function Slide06DemoSplit({ step }: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [playing, setPlaying] = useState(true);

  const togglePlay = () => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      v.play();
      setPlaying(true);
    } else {
      v.pause();
      setPlaying(false);
    }
  };

  const restart = () => {
    const v = videoRef.current;
    if (!v) return;
    v.currentTime = 0;
    v.play();
    setPlaying(true);
  };

  return (
    <div className="relative h-full w-full px-10 py-6 flex flex-col justify-between overflow-hidden">
      <div className="flex items-center justify-between gap-4">
        <h2 className="font-display text-3xl md:text-4xl font-extrabold text-[#1C2A39]">
          {step === 0 ? (
            <>
              Deuxième profil : <span className="text-[#252B6A]">Corsica Ferries</span>.
            </>
          ) : (
            <>
              Même studio, <span className="text-[#E8505A]">deux apps</span> radicalement différentes.
            </>
          )}
        </h2>
        <div className="flex items-center gap-3">
          <button
            onClick={togglePlay}
            className="rounded-full bg-[#1C2A39] px-4 py-2 text-xs font-bold text-white flex items-center gap-1.5 cursor-pointer"
          >
            {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {playing ? "Pause" : "Lire"}
          </button>
          <button
            onClick={restart}
            className="rounded-full bg-white border border-[#E9E2D9] p-2 text-[#1C2A39] cursor-pointer"
            title="Rejouer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <motion.div layoutId="gb-mark" className="rounded-xl bg-white/90 px-3 py-1.5 shadow-sm border border-[#E9E2D9]">
            <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-5 w-auto" />
          </motion.div>
        </div>
      </div>

      <div className="relative flex-1 flex items-center justify-center py-2">
        <AnimatePresence mode="popLayout">
          {step === 0 ? (
            <motion.div
              key="cf-laptop"
              layoutId="hero-device"
              transition={MAGIC}
              className="relative w-[min(94vw,calc((100vh-170px)*1.6))]"
            >
              <MacBookFrame accentRing="ring-[#252B6A]/50">
                <video
                  ref={videoRef}
                  src="/videos/demo-corsica-ferries.mp4"
                  poster="/media/posters/demo-corsica-ferries.jpg"
                  preload="auto"
                  autoPlay
                  muted
                  playsInline
                  loop
                  className="block w-full h-auto"
                />
              </MacBookFrame>
            </motion.div>
          ) : (
            <motion.div
              key="compare-previews"
              layoutId="hero-device"
              transition={MAGIC}
              className="w-[min(94vw,calc((100vh-200px)*1.778))] flex flex-col gap-3"
            >
              <div className="rounded-3xl overflow-hidden bg-[#141E2B] shadow-2xl">
                <video
                  ref={videoRef}
                  src="/videos/demo-compare-previews.mp4"
                  poster="/media/posters/demo-compare-previews.jpg"
                  preload="auto"
                  autoPlay
                  muted
                  playsInline
                  loop
                  className="block w-full h-auto"
                />
              </div>
              <div className="mx-auto grid w-[61%] grid-cols-2 gap-6 text-center text-sm font-bold text-[#1C2A39]">
                <div>GH Maçonnerie · Artisan BTP · #8C2F3F</div>
                <div>Corsica Ferries · Grande marque · #252B6A &amp; #FFED00</div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

import { useRef, useState } from "react";
import { motion } from "framer-motion";
import { Play, Pause, RotateCcw } from "lucide-react";
import { MAGIC } from "../motion";
import { MacBookFrame } from "../components/MacBookFrame";

export function Slide05DemoGH() {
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
          D&apos;une carte de visite à l&apos;app <span className="text-[#8C2F3F]">GH Maçonnerie</span>.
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

      {/* Persistent Magic-Move Laptop morphing from Slide 4 -> Slide 5 */}
      <div className="relative flex-1 flex items-center justify-center py-2">
        <motion.div
          layoutId="hero-device"
          transition={MAGIC}
          className="relative w-[86vw] max-w-[1020px]"
        >
          <MacBookFrame accentRing="ring-[#8C2F3F]/45">
            <video
              ref={videoRef}
              src="/videos/demo-gh-maconnerie.mp4"
              poster="/media/posters/demo-gh-maconnerie.jpg"
              preload="auto"
              autoPlay
              muted
              playsInline
              loop
              className="w-full max-h-[540px] object-contain"
            />
          </MacBookFrame>
        </motion.div>

        {/* Discreet physical business card thumbnail */}
        <motion.div
          initial={{ opacity: 0, y: 18, rotate: -4 }}
          animate={{ opacity: 1, y: 0, rotate: -3 }}
          transition={{ delay: 0.25, duration: 0.45 }}
          className="absolute bottom-3 left-3 w-[176px] rounded-2xl bg-white p-1.5 shadow-xl border border-[#E9E2D9]"
        >
          <img
            src="/media/carte-visite-gh.jpg"
            alt="Carte de visite GH Maçonnerie"
            className="w-full h-[106px] object-cover rounded-xl"
          />
        </motion.div>
      </div>
    </div>
  );
}

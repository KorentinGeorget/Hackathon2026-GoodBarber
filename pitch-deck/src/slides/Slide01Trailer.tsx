import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Play, Pause, RotateCcw, Volume2, VolumeX, ArrowRight } from "lucide-react";

interface Props {
  onComplete: () => void;
  muted: boolean;
  onToggleMute: () => void;
}

export function Slide01Trailer({ onComplete, muted, onToggleMute }: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [playing, setPlaying] = useState(true);
  const [ended, setEnded] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(25);
  const [needsAudioClick, setNeedsAudioClick] = useState(false);

  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    v.muted = muted;
  }, [muted]);

  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    v.muted = muted;
    v.play()
      .then(() => {
        setPlaying(true);
        setNeedsAudioClick(false);
      })
      .catch(() => {
        // Browser blocked unmuted autoplay: fall back to muted play with one-click sound button
        v.muted = true;
        setNeedsAudioClick(true);
        v.play().then(() => setPlaying(true)).catch(() => setPlaying(false));
      });
  }, []);

  const togglePlay = () => {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      v.play().catch(() => {});
      setPlaying(true);
      setEnded(false);
    } else {
      v.pause();
      setPlaying(false);
    }
  };

  const restart = () => {
    const v = videoRef.current;
    if (!v) return;
    v.currentTime = 0;
    v.muted = false;
    setNeedsAudioClick(false);
    v.play().catch(() => {});
    setPlaying(true);
    setEnded(false);
  };

  const enableSound = () => {
    const v = videoRef.current;
    if (!v) return;
    v.muted = false;
    setNeedsAudioClick(false);
    if (muted) onToggleMute();
    if (v.paused) v.play().catch(() => {});
  };

  return (
    <div className="relative h-full w-full overflow-hidden bg-[#141E2B] flex items-center justify-center">
      <video
        ref={videoRef}
        src="/videos/trailer-keynote.mp4"
        playsInline
        onTimeUpdate={(e) => {
          const v = e.currentTarget;
          if (v.duration) {
            setDuration(v.duration);
            setProgress((v.currentTime / v.duration) * 100);
          }
        }}
        onEnded={() => {
          setPlaying(false);
          setEnded(true);
        }}
        className="h-full w-full object-contain"
      />

      {needsAudioClick && (
        <motion.button
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          onClick={enableSound}
          className="absolute top-6 right-8 z-30 inline-flex items-center gap-2 rounded-full bg-[#FE6C75] px-5 py-2.5 text-sm font-extrabold text-[#1C2A39] shadow-xl cursor-pointer hover:brightness-105"
        >
          <Volume2 className="h-4 w-4" />
          Activer le son du trailer
        </motion.button>
      )}

      {ended && (
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="absolute bottom-20 z-30"
        >
          <button
            onClick={onComplete}
            className="inline-flex items-center gap-2 rounded-full bg-[#FE6C75] px-7 py-3.5 text-base font-extrabold text-[#1C2A39] shadow-2xl transition hover:brightness-105 cursor-pointer"
          >
            Commencer la présentation
            <ArrowRight className="h-5 w-5" />
          </button>
        </motion.div>
      )}

      {/* Minimal trailer bar (shifted left of corner slide controls) */}
      <div className="absolute bottom-5 left-8 right-60 z-20 flex items-center gap-3">
        <button
          onClick={togglePlay}
          className="rounded-full bg-white/15 p-2 text-white hover:bg-white/25 cursor-pointer backdrop-blur"
          title="Lecture / Pause"
        >
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <button
          onClick={restart}
          className="rounded-full bg-white/15 p-2 text-white hover:bg-white/25 cursor-pointer backdrop-blur"
          title="Rejouer avec le son"
        >
          <RotateCcw className="h-4 w-4" />
        </button>
        <button
          onClick={() => {
            if (needsAudioClick) enableSound();
            else onToggleMute();
          }}
          className="rounded-full bg-white/15 p-2 text-white hover:bg-white/25 cursor-pointer backdrop-blur"
          title="Son"
        >
          {muted || needsAudioClick ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
        </button>
        <div className="flex-1 h-1 rounded-full bg-white/20 overflow-hidden">
          <div className="h-full bg-[#FE6C75] transition-all duration-150" style={{ width: `${progress}%` }} />
        </div>
        <span className="text-xs font-mono text-white/60 tabular-nums">
          {Math.floor((progress / 100) * duration)}s / {Math.round(duration)}s
        </span>
      </div>
    </div>
  );
}

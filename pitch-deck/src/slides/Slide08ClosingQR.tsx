import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { QRCodeSVG } from "qrcode.react";
import { Smartphone } from "lucide-react";

export function Slide08ClosingQR() {
  // One app, one QR code. A preview link lives one hour: ask the backend for a fresh one, else the last recorded one.
  const [url, setUrl] = useState("https://www.goodbarber.com/");

  useEffect(() => {
    fetch("http://localhost:8000/api/v1/preview")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d: { preview_url?: string | null }) => {
        if (!d.preview_url) throw new Error("no preview");
        setUrl(d.preview_url);
      })
      .catch(() =>
        fetch("/media/live-preview.json")
          .then((r) => (r.ok ? r.json() : null))
          .then((d) => {
            const last = d?.gh_maconnerie_url || d?.corsica_ferries_url;
            if (last) setUrl(last);
          })
          .catch(() => {}),
      );
  }, []);

  return (
    <div className="relative h-full w-full text-white px-14 py-12 flex items-center justify-between gap-10 overflow-hidden">
      <div className="max-w-lg space-y-6">
        <motion.div layoutId="gb-mark" className="inline-block rounded-2xl bg-white px-6 py-3 shadow-2xl">
          <img src="/media/goodbarber-logo.svg" alt="GoodBarber" className="h-8 w-auto" />
        </motion.div>
        <h2 className="font-display text-6xl font-extrabold leading-[1.05]">
          Testez-la sur <span className="text-[#FE6C75]">votre téléphone</span>.
        </h2>
        <p className="text-xl text-white/75 leading-relaxed">
          Scannez le QR code pour parcourir l&apos;application réellement générée dans GoodBarber pendant nos échanges.
        </p>
        <div className="pt-2 flex items-center gap-3 text-sm text-white/65">
          <Smartphone className="h-4 w-4 text-[#FE6C75] shrink-0" />
          <span>Eva · Théo · Korentin · Matéo · Hackathon Université de Corse × GoodBarber 2026</span>
        </div>
      </div>

      {/* Right column: 2 real 3D mobile previews + the single app QR */}
      <div className="flex items-center gap-8">
        <div className="flex items-end justify-center gap-6">
          <motion.div
            initial={{ y: 24, rotate: -5, opacity: 0 }}
            animate={{ y: 0, rotate: -4, opacity: 1 }}
            transition={{ delay: 0.15, duration: 0.5 }}
            className="w-[min(13vw,250px)] rounded-[30px] bg-[#0B1220] p-2 shadow-2xl border border-white/15"
          >
            <div className="overflow-hidden rounded-[22px] bg-white aspect-[9/18]">
              <img src="/media/preview-gh.png" alt="GH Maçonnerie" className="h-full w-full object-cover object-top" />
            </div>
          </motion.div>
          <motion.div
            initial={{ y: 28, rotate: 5, opacity: 0 }}
            animate={{ y: -10, rotate: 4, opacity: 1 }}
            transition={{ delay: 0.25, duration: 0.5 }}
            className="w-[min(13.5vw,260px)] rounded-[32px] bg-[#0B1220] p-2 shadow-2xl border border-[#FFED00]/55"
          >
            <div className="overflow-hidden rounded-[24px] bg-white aspect-[9/18]">
              <img src="/media/preview-cf.png" alt="Corsica Ferries" className="h-full w-full object-cover object-top" />
            </div>
          </motion.div>
        </div>

        <motion.div
          initial={{ opacity: 0, scale: 0.92 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.2, duration: 0.45 }}
          className="rounded-3xl bg-white p-6 shadow-2xl flex flex-col items-center gap-3 text-[#1C2A39]"
        >
          <QRCodeSVG value={url} size={220} level="M" fgColor="#1C2A39" bgColor="#FFFFFF" />
          <div className="text-center">
            <p className="text-xs font-extrabold uppercase tracking-[0.15em] text-[#E8505A]">Aperçu GoodBarber Live</p>
            <p className="text-[11px] font-medium text-[#556476]">Application générée</p>
          </div>
        </motion.div>
      </div>
    </div>
  );
}

"use client";

import React, { useEffect, useRef, useState } from "react";
import { Camera, X } from "lucide-react";

// Desktop photo capture through the computer's webcam (phones use <input capture> instead).
export function WebcamCaptureModal({
  open,
  onClose,
  onCapture,
}: {
  open: boolean;
  onClose: () => void;
  onCapture: (file: File) => void;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const shootRef = useRef<HTMLButtonElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  // Ref so an inline onClose from the parent does not restart the camera on every render.
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    let stream: MediaStream | null = null;
    let cancelled = false;
    setError(null);
    setReady(false);
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: "environment", width: { ideal: 1600 } } })
      .then((s) => {
        if (cancelled) {
          s.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          void videoRef.current.play();
        }
        setReady(true);
        shootRef.current?.focus();
      })
      .catch((e: unknown) => {
        const name = e instanceof DOMException ? e.name : "";
        setError(
          name === "NotAllowedError"
            ? "L'accès à la caméra a été refusé. Autorisez-le dans votre navigateur, ou joignez une photo avec le trombone."
            : "Aucune caméra disponible. Joignez une photo avec le trombone."
        );
      });
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && closeRef.current();
    window.addEventListener("keydown", onKey);
    return () => {
      cancelled = true;
      stream?.getTracks().forEach((t) => t.stop());
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!open) return null;

  const shoot = () => {
    const v = videoRef.current;
    if (!v || !v.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = v.videoWidth;
    canvas.height = v.videoHeight;
    canvas.getContext("2d")?.drawImage(v, 0, 0);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        onCapture(new File([blob], `photo-${Date.now()}.jpg`, { type: "image/jpeg" }));
        onClose();
      },
      "image/jpeg",
      0.9
    );
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Prendre une photo"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C2A39]/60 p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl overflow-hidden rounded-2xl bg-white"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4">
          <p className="font-semibold text-gb-ink">Prendre une photo</p>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer"
            className="flex h-9 w-9 items-center justify-center rounded-lg text-gb-ink-muted hover:bg-gb-canvas hover:text-gb-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        {error ? (
          <p className="px-5 pb-6 text-[15px] text-gb-ink-muted">{error}</p>
        ) : (
          <>
            <video
              ref={videoRef}
              playsInline
              muted
              className="aspect-[4/3] w-full bg-[#111A24] object-cover"
            />
            <div className="flex justify-center px-5 py-4">
              <button
                ref={shootRef}
                type="button"
                disabled={!ready}
                onClick={shoot}
                className="gb-btn-primary inline-flex items-center gap-2 px-6 py-3 text-base font-semibold disabled:opacity-50"
              >
                <Camera className="h-4 w-4" />
                Prendre la photo
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

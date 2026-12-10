"use client";

import React from "react";

// One GoodBarber pastel per studio step: the stage behind the phone changes tint as you advance.
export const STEP_TINTS = [
  "#F2FBFF", // accueil
  "#DFF6FF", // analyse
  "#F6F3FC", // données
  "#FFF2E3", // identité
  "#D1FFF4", // rubriques
  "#FFF2BD", // déploiement
];

export function AmbientStudioCanvas() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 bg-white"
    >
      <div className="gb-grid-lines absolute inset-0 [mask-image:linear-gradient(to_bottom,black,transparent_80%)]" />
    </div>
  );
}

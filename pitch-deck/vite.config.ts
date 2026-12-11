import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

/** `--mode secours`: a copy that opens by double-click (file://), no server, no Docker.
 * Chrome refuses ES modules from file://, so this build is one classic script. */
const classicScript: Plugin = {
  name: "classic-script",
  enforce: "post",
  transformIndexHtml: (html) =>
    html.replace(/<script type="module" crossorigin/g, "<script defer").replace(/ crossorigin/g, ""),
};

export default defineConfig(({ mode }) =>
  mode === "secours"
    ? {
        base: "./",
        plugins: [react(), tailwindcss(), classicScript],
        build: { outDir: "secours", rollupOptions: { output: { format: "iife", inlineDynamicImports: true } } },
      }
    : { plugins: [react(), tailwindcss()] },
);

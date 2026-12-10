/**
 * Génération optionnelle (Paid Tier) des 4 assets 2.5D transparents d'Atelier GoodBarber
 * via Gemini Nano Banana 3 (`@google/genai >= 3.8.0`).
 *
 * Prérequis :
 *   export GEMINI_API_KEY="votre_cle_paid_tier"
 *   npm install @google/genai
 *   node scripts/generate_assets.mjs
 */

import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { GoogleGenAI } from "@google/genai";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const OUTPUT_DIR = path.resolve(__dirname, "../frontend/public/assets");

const ASSETS = [
  {
    filename: "hero-glass-prism.png",
    prompt:
      "Minimalist 2.5D isometric frosted glass prism floating at a gentle tilt, luminous translucent glass reflections in icy blue #EAF4FB, signature GoodBarber blue #15A0DA and AI violet #863BF4 inner refractions, crisp specular edges, premium SaaS product hero object, isolated centered on a pure transparent background with no cropped drop shadow, no text.",
  },
  {
    filename: "floating-badge-maps.png",
    prompt:
      "Minimalist 2.5D frosted glass floating rounded square badge with a sleek 3D location map pin in signature GoodBarber blue #15A0DA and emerald green #009872 accent dot, subtle icy blue #EAF4FB glass bevel highlights, premium SaaS UI icon, isolated centered on a pure transparent background, no cropped shadow, no text.",
  },
  {
    filename: "floating-badge-palette.png",
    prompt:
      "Minimalist 2.5D frosted glass floating rounded square badge displaying a refined chromatic color swatch fan with signature blue #15A0DA, AI violet #863BF4, and warm amber #FFB421 swatches, soft icy blue #EAF4FB glass reflections, premium SaaS design tool icon, isolated centered on a pure transparent background, no cropped shadow, no text.",
  },
  {
    filename: "floating-badge-spark.png",
    prompt:
      "Minimalist 2.5D frosted glass floating rounded square badge with a luminous 3D four-point AI sparkle star in vibrant violet #863BF4 and soft icy blue #EAF4FB aura glow, crisp glassmorphism edges, premium SaaS AI icon, isolated centered on a pure transparent background, no cropped shadow, no text.",
  },
];

async function generateAsset(ai, asset) {
  console.log(`→ Génération de ${asset.filename} via gemini-nano-banana-3...`);

  const interaction = await ai.interactions.create({
    model: "gemini-nano-banana-3",
    input: asset.prompt,
    response_modalities: ["text", "image"],
    generation_config: {
      thinking_level: "medium",
    },
    response_format: {
      type: "image",
      background: "transparent",
      mime_type: "image/png",
      aspect_ratio: "1:1",
      image_size: "2K",
    },
  });

  const outputs = interaction.outputs ?? [];
  const imageOutput = outputs.find(
    (item) =>
      item?.type === "image" ||
      item?.mime_type?.startsWith("image/") ||
      item?.data,
  );

  if (!imageOutput?.data) {
    throw new Error(`Aucune image retournée pour ${asset.filename}`);
  }

  const buffer = Buffer.from(imageOutput.data, "base64");
  const outPath = path.join(OUTPUT_DIR, asset.filename);
  await writeFile(outPath, buffer);
  console.log(`✓ Sauvegardé : ${outPath} (${buffer.byteLength} octets)`);
}

async function main() {
  if (!process.env.GEMINI_API_KEY) {
    console.error(
      "Erreur : GEMINI_API_KEY est absente. Exportez votre clé Paid Tier avant d'exécuter ce script.",
    );
    process.exit(1);
  }

  await mkdir(OUTPUT_DIR, { recursive: true });

  const ai = new GoogleGenAI({
    httpOptions: {
      apiVersion: "v1beta",
      timeout: 300_000,
    },
  });

  for (const asset of ASSETS) {
    await generateAsset(ai, asset);
  }

  console.log("Tous les assets 2.5D ont été générés dans frontend/public/assets/.");
}

main().catch((err) => {
  console.error("Échec de la génération d'assets :", err);
  process.exit(1);
});

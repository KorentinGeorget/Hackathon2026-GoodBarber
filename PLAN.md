# PLAN.md — Atelier GoodBarber (V1 Premier Jet — Hackathon GoodBarber 2026)

> **Document autonome d'exécution** pour une nouvelle session vierge.
> L'objectif est de construire de bout en bout une **V1 fonctionnelle, démontrable et visuellement remarquable** d'**Atelier GoodBarber**, sans dépendre de Stitch, sans compte GoodBarber préalable (mode Dry-Run intégré + client réel prêt à basculer), et avec un contrat plug-and-play propre pour le module OSINT développé par un coéquipier.

---

## 1. Contexte, Objectifs & Contraintes

- **Sujet Hackathon (Université de Corse × GoodBarber) :** créer une application GoodBarber clés en main à partir d'une présence en ligne (ou quasi inexistante), en comprenant l'activité et ses publics, en proposant une identité visuelle et des rubriques adaptées, en distinguant strictement **données collectées** vs **contenus générés**, et en pilotant l'app dans GoodBarber.
- **Priorités du jury (`Consignes`) :**
  1. Prototype fonctionnel démontrable de bout en bout (`#1`).
  2. Pertinence de la personnalisation, fidélité aux sources, distinction **collecté vs généré**, et autonomie (`#2`).
  3. Expérience utilisateur : ergonomie, design, fluidité, originalité (`#3`).
  4. Proposition de nouvelles fonctionnalités (`#4`).
  5. Valorisation **Open Data Corsica** (`data.corsica`), prise en compte de la **mobilité / hors-ligne**, **sécurité (anti prompt-injection)**, et **estimation du temps et du coût de génération**.
- **État des accès au démarrage :**
  - **GoodBarber :** aucun compte/clé pour le moment → coder le vrai client **Builder API v1** + **MCP v2** avec un **mode Dry-Run / Simulation complet activé par défaut** tant que `GOODBARBER_API_KEY` et `GOODBARBER_WEBZINE_ID` ne sont pas renseignés (bascule live sans toucher au code dès saisie dans `.env` ou l'UI).
  - **OSINT :** géré séparément par un coéquipier → exposer un contrat Pydantic strict `OsintBundle` + endpoint `POST /api/v1/ingest/osint` + un adaptateur `osint_provider.py` livré avec un fallback léger INSEE (`recherche-entreprises.api.gouv.fr`) et **2 fixtures réalistes corses** (*restaurant Ajaccio avec site + avis + contradiction d'horaires* et *boulangerie/artisan sans site web enrichi Open Data Corsica*).
  - **Gemini API (`GEMINI_API_KEY`) :** **Free Tier** au démarrage (bascule Paid Tier possible plus tard).
    - Runtime : `gemini-3.5-flash-lite` + `gemini-3.8-flash` (tous deux compatibles Free Tier).
    - `ENABLE_GEMINI_GROUNDING=false` par défaut (car Grounding Google Search/Maps est Paid Tier only).
    - Fallback mock déterministe intégré si `GEMINI_API_KEY` est absente lors des tests automatisés.
  - **Assets visuels statiques du site (`frontend/public/assets/`) :** générés **une seule fois** (zéro appel image au runtime).
    - **Méthode recommandée (0 clé API requise) :** utiliser le sous-agent intégré **`image-generator`** d'Antigravity pour générer les 4 assets 2.5D transparents dans `frontend/public/assets/`.
    - **Méthode alternative (si clé Paid Tier) :** fournir aussi `scripts/generate_assets.mjs` utilisant `gemini-nano-banana-3` via `@google/genai >= 3.8.0` (`apiVersion: "v1beta"`).

---

## 2. Direction Artistique & Design System (Charte Officielle GoodBarber — Sans Stitch)

Palette et typographie relevées directement sur `goodbarber.com` et `goodbarber.com/ai/` :

| Token CSS | Valeur | Rôle |
|---|---|---|
| `--gb-canvas` | `#F5F7F8` | Fond studio clair, lumineux et aéré |
| `--gb-surface` | `#FFFFFF` | Cartes principales (`1px solid #E9F0F6`, rayon `14px`) |
| `--gb-surface-ice` | `#EAF4FB` / `#F2FBFF` | Surfaces teintées bleu glacé, badges, encadrés |
| `--gb-primary` | `#15A0DA` | Bleu signature GoodBarber (CTA primaires, états actifs) |
| `--gb-primary-dark` | `#1032CF` | Cobalt (hover, profondeur, accents forts) |
| `--gb-ai` | `#863BF4` | Violet IA GoodBarber (étincelles IA, badges `Généré IA`) |
| `--gb-ink` | `#1C2A39` | Marine profond (titres & texte principal — jamais `#000000` brut) |
| `--gb-ink-muted` | `#3F4960` / `#59677E` | Texte courant et métadonnées |
| `--gb-success` | `#009872` / `#16D8A8` | Étapes validées, badge `Collecté / Vérifié` |
| `--gb-alert` | `#FE6C75` / `#FFE9EB` | Contradictions inter-sources à trancher |
| `--gb-warn` | `#FFB421` / `#FFF9F1` | Données manquantes / Interview express |
| **Polices** | `Plus Jakarta Sans` + `Inter` | Titres géométriques (`-0.025em`) + UI haute lisibilité |

### Chorégraphie « Téléphone vivant » (Framer Motion `layoutId="living-phone"`)
Un **seul composant `<LivingPhoneStage />`** animé en continu par springs physiques traverse les 4 phases sans coupure :
1. **Phase 0 — Accueil :** Titre monumental + barre d'entrée universelle (Nom / URL / Micro / Photo-PDF / 2 démos corses 1 clic / Import JSON OSINT) + iPhone émergeant du bas au centre, entouré des 4 assets 2.5D transparents (`hero-glass-prism.png`, `floating-badge-maps.png`, `floating-badge-palette.png`, `floating-badge-spark.png`).
2. **Phase 1 — Analyse & Validation en direct :** Le même iPhone monte au centre et s'assemble visuellement pendant que les rails latéraux affichent en SSE :
   - Timeline vivante + **Score de complétude** par catégorie (Identité, Coordonnées, Services, Communication, Médias — distinct de la fiabilité),
   - **Cartes de contradiction** (trancher en 1 clic),
   - **Interview express** (max 3 micro-questions si une info critique manque),
   - **Brand Uplift WCAG** (3 ambiances + preuve contraste avant/après) + **Rapport 3 Personas Auto-QA**.
3. **Phase 2 — Studio interactif & Aperçu :** Le même iPhone glisse à droite (navigable, switch **Mobile / Tablette**, **Clair / Sombre**, simulation **Hors-Ligne**, iframe sandboxée de la **Custom Code Section**, QR code flottant). À gauche : toggle **Vue Simple | Mode Expert / Agence** avec badges `Collecté` / `Généré IA` / `Validé client`, toggle **Mode Saison (Haute/Basse)**, **Radar concurrentiel**, **Kit de lancement** (chevalet vitrine QR imprimable + pack App Store ASO + 4 pushs + Pitch Agence) et compteur temps/tokens/coût.
4. **Phase 3 — Déploiement GoodBarber & Pilotage live :** Modale connexion GoodBarber (`Webzine ID` + clé Bearer ou Dry-Run), bouton **« Créer dans GoodBarber »** avec journal d'opérations en direct + **Annuler (Undo)**, et barre **« Modifier mon app »** (texte / voix) branchée sur **GoodBarber MCP v2**.

---

## 3. Règles Techniques Critiques (Gemini SDK & GoodBarber API)

### A. Gemini API (`google-genai >= 3.8.0` / `@google/genai >= 3.8.0`)
- Utiliser exclusivement `from google import genai` et `client.interactions.create(...)` (JAMAIS `google-generativeai`, JAMAIS `gemini-2.5-*` / `2.0-*` / `1.5-*`).
- **Modèles runtime :**
  - `gemini-3.5-flash-lite` : intake multimodal (texte, audio, image, PDF), extraction, nettoyage, détection de contradictions.
  - `gemini-3.8-flash` : blueprint sectoriel (Structured Output JSON), boucle 3 Personas Auto-QA, génération de la Custom Code Section, chat MCP v2. *(Attention : sur `gemini-3.8-flash`, `thinking_level` accepte uniquement `"low"`, `"medium"` ou `"high"` — JAMAIS `"minimal"`).*
- **Nano Banana 3 (`scripts/generate_assets.mjs`, optionnel Paid Tier) :**
  - `new GoogleGenAI({ apiVersion: "v1beta" })`, modèle `gemini-nano-banana-3`, `response_format: { background: "transparent", mime_type: "image/png", image_size: "2K" }`, `thinking_level: "medium"`, omettre `max_output_tokens`, timeout >= `300_000` ms.

### B. GoodBarber Builder API v1 & MCP v2
- **Base URL Builder API :** `https://{host}/myappapi/v1/apps/{webzine_id}` (`host` = `classic.goodbarber.dev` par défaut, ou `commerce.goodbarber.dev`).
- **Authentification :** header `Authorization: Bearer <GOODBARBER_API_KEY>`.
- **Règles impératives de la spec :**
  - `follow_redirects=False` sur le client `httpx` (pour ne jamais perdre le header `Authorization`).
  - Header `Idempotency-Key: <uuid4>` unique sur chaque `POST .../functions/{functionId}` avec body `{"options": {...}}`.
  - Enregistrer chaque `journal_id` retourné pour permettre `POST /journal/{journal_id}/undo`.
  - Gérer `429` (`Retry-After`) et `403 wrong_api_host`.
- **MCP v2 (post-création) :** `https://mcp.goodbarber.dev/v2/{webzine_id}/mcp` (Streamable HTTP) avec confirmation explicite avant toute action irréversible.

---

## 4. Arborescence & Spécification Fichier par Fichier

```text
goodBarber2026/
├── .env.example
├── README.md
├── PLAN.md
├── scripts/
│   └── generate_assets.mjs              # Optionnel Paid Tier (Nano Banana 3)
├── backend/
│   ├── pyproject.toml                   # uv: fastapi, uvicorn, pydantic>=2.10, google-genai>=3.8.0, httpx, mcp, sse-starlette, pytest
│   ├── app/
│   │   ├── config.py                    # Settings (.env), flags Dry-Run & ENABLE_GEMINI_GROUNDING=false
│   │   ├── main.py                      # FastAPI + CORS + routes sessions/SSE/resolve/blueprint/deploy/undo/chat/admin
│   │   ├── schemas/
│   │   │   ├── osint.py                 # Contrat OsintBundle + FactItem (value, source, confidence, origin, status)
│   │   │   └── app_blueprint.py         # AppBlueprint (6 couleurs GoodBarber + WCAG, 3 ambiances, sections, Custom Code, Personas, Saison, Kit, Telemetry)
│   │   └── services/
│   │       ├── osint_provider.py        # Réception POST /ingest/osint + fallback INSEE + 2 fixtures corses réalistes
│   │       ├── intake_service.py        # gemini-3.5-flash-lite multimodal + sanitation anti prompt-injection
│   │       ├── trust_and_brand_service.py # Score complétude, contradictions, max 3 questions Interview express, Brand Uplift WCAG 2.1
│   │       ├── architect_service.py     # gemini-3.8-flash: 6 secteurs, Review-Driven, Open Data Corsica, Radar concurrentiel, Custom Code Section, Auto-QA 3 Personas
│   │       ├── goodbarber_builder.py    # Client Builder API v1 (Bearer, Idempotency-Key, follow_redirects=False, journal_id/undo) + mode Dry-Run
│   │       ├── goodbarber_mcp_chat.py   # Client MCP v2 conversationnel + confirmation irréversible + fallback Dry-Run
│   │       └── telemetry.py             # Compteur tokens, latence, coût estimé USD/EUR par session + métriques admin
│   └── tests/
│       └── test_pipeline.py             # Tests pytest (schémas, WCAG, Builder API mock + Undo, parcours FastAPI TestClient)
└── frontend/
    ├── package.json                     # Next.js 15, React 19, TypeScript, Tailwind v4, framer-motion, lucide-react, qrcode.react
    ├── public/assets/                   # 4 PNG 2.5D transparents (hero-glass-prism, floating-badge-maps, floating-badge-palette, floating-badge-spark)
    └── src/
        ├── app/
        │   ├── layout.tsx               # Plus Jakarta Sans + Inter, metadata Atelier GoodBarber
        │   ├── globals.css              # Variables CSS officielles GoodBarber
        │   └── page.tsx                 # Orchestrateur des 4 phases + SSE client
        ├── types/studio.ts              # Types TS miroirs des schémas Pydantic
        ├── lib/api.ts                   # Client HTTP + SSE vers FastAPI
        └── components/
            ├── TopBar.tsx               # Wordmark Atelier GoodBarber + connexion GoodBarber + bouton Métriques
            ├── LivingPhoneStage.tsx     # iPhone animé (layoutId), navigable, Mobile/Tablette, Clair/Sombre, Hors-Ligne, iframe Custom Section, QR code
            ├── UniversalInputBar.tsx    # Texte/URL, micro (MediaRecorder), upload Photo/PDF, 2 démos corses 1 clic, import OSINT JSON
            ├── DiscoveryRails.tsx       # Timeline SSE, Score complétude, Contradictions 1 clic, Interview express, Ambiances WCAG, 3 Personas
            ├── StudioWorkspace.tsx      # Toggle Simple/Expert-Agence, badges Collecté/Généré/Validé, Mode Saison, Radar concurrentiel, Deploy + Undo, Chat « Modifier mon app »
            ├── LaunchKitModal.tsx       # Chevalet vitrine QR imprimable (window.print / PDF), Pack App Store ASO, 4 pushs, Pitch Agence
            ├── GoodBarberConnectModal.tsx # Saisie Webzine ID + Clé Bearer + choix Classic/Commerce (ou Dry-Run)
            └── AdminMetricsDrawer.tsx   # Supervision tokens, coûts, temps moyen, journal d'opérations
```

---

## 5. Ordre d'exécution en 6 phases

1. **Phase 1 — Scaffolding :** créer `.env.example`, initialiser `backend/` (`uv init` / `pyproject.toml` + `uv sync`) et `frontend/` (Next.js 15 + TypeScript + Tailwind v4 + `framer-motion` + `lucide-react` + `qrcode.react`).
2. **Phase 2 — Assets visuels statiques :** générer les 4 PNG transparents dans `frontend/public/assets/` via le sous-agent `image-generator` (style SaaS GoodBarber `#15A0DA` / `#863BF4` / `#EAF4FB`, verre dépoli clair) + créer `scripts/generate_assets.mjs` en option Paid Tier.
3. **Phase 3 — Cœur Backend & IA :** écrire `schemas/osint.py`, `schemas/app_blueprint.py`, `osint_provider.py` (2 fixtures corses + INSEE), `trust_and_brand_service.py` (WCAG 2.1 exact), `intake_service.py` et `architect_service.py` (avec fallback mock propre si `GEMINI_API_KEY` absente).
4. **Phase 4 — Intégration GoodBarber & API FastAPI :** écrire `goodbarber_builder.py` (Dry-Run + Live + Undo), `goodbarber_mcp_chat.py`, `telemetry.py`, `main.py` (SSE + routes REST) et `tests/test_pipeline.py`.
5. **Phase 5 — Frontend Studio :** implémenter la charte GoodBarber (`globals.css`), `<LivingPhoneStage />` et tous les composants des 4 phases, modales et tiroir métriques.
6. **Phase 6 — Vérification complète :**
   - `cd backend && uv run pytest -v` → 100 % vert.
   - `cd frontend && npm run lint && npm run build` → 0 erreur TS/ESLint, build production réussi.
   - Démarrer backend (`:8000`) + frontend (`:3000`) et vérifier visuellement le parcours complet des 4 phases dans le navigateur sur les 2 démos corses.

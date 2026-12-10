# PROJECT_SYNC.md — Atelier GoodBarber (Mémoire partagée Claude ↔ Gemini)

> **Source de vérité unique** partagée entre **Claude Code** et **Gemini (Antigravity)** sur le projet **Atelier GoodBarber** (Hackathon Université de Corse × GoodBarber 2026).

## Protocole de collaboration Claude ↔ Gemini
1. **En début de session :** lire ce fichier avant toute modification pour connaître l'état exact, les fichiers actifs (ne pas modifier les composants V1 hérités) et les décisions produit/UX déjà actées.
2. **En fin de session :** cocher/ajouter les tâches dans [Avancement & Prochaines priorités](#avancement--prochaines-priorités) et ajouter une ligne datée dans le [Journal de bord](#journal-de-bord).
3. **Sécurité :** ne **jamais** écrire de clé API ou de secret dans ce fichier ni dans le dépôt (toutes les clés vivent uniquement dans `.env`, ignoré par `.gitignore`).

---

## 1. Vision & Objectifs (Hackathon Université de Corse × GoodBarber 2026)

Créer une application GoodBarber clés en main (Native iOS/Android + Progressive Web App responsive Mobile/Tablette/Desktop) à partir d'une présence en ligne existante ou quasi inexistante :
- **Priorités jury :**
  1. Prototype fonctionnel démontrable de bout en bout (`#1`).
  2. Pertinence de la personnalisation, fidélité aux sources, distinction stricte **Collecté** vs **Généré IA** vs **Validé client**, et autonomie (`#2`).
  3. Expérience utilisateur : ergonomie, design aéré, fluidité, originalité (`#3`).
  4. Nouvelles fonctionnalités à forte valeur (`#4`).
  5. Valorisation **Open Data Corsica** (`data.corsica`), **mobilité / mode hors-ligne PWA**, **sécurité anti prompt-injection**, et **estimation temps / tokens / coût**.

---

## 2. Décisions Produit & UX actées (ce que veut l'utilisateur)

- **Charte = celle de goodbarber.com (V3, 2026-12-10) :** l'Atelier doit avoir l'air d'une brique de GoodBarber. Fond blanc, encre `#1C2A39`, titres Plus Jakarta 800 avec un mot mis en avant en corail, CTA en pilule corail `#FE6C75`, cartes blanches à bordure fine, tuiles pastel (`--gb-sky/lavender/peach/mint/butter`). **Interdits (« AI slop ») :** texte en dégradé, halos flous, badges 3D en verre, et sur l'accueil : numéros de chapitre (« 01 · … »), surtitres, pastilles/badges décoratifs, listes à coches, rail de chapitres numéroté, flèche qui rebondit.
  - **Accessibilité :** blanc sur corail = 2,76:1 (échoue AA) → les boutons corail ont un **libellé encre** (classe `.gb-btn-primary`, 5,29:1) et les mots mis en avant utilisent `--gb-coral-text #E8505A` (3,67:1, AA grand texte).
- **Périmètre produit :** on ne refait pas GoodBarber, on fait **la partie « avant »** (la mise en place). La landing raconte ce parcours et ce que l'Atelier prépare dans GoodBarber.
- **Marque :** le logo officiel GoodBarber (`frontend/public/goodbarber-logo.svg`, favicon `src/app/icon.svg`) remplace « Atelier » partout dans l'UI ; pas de nom « Atelier » visible (le footer précise que c'est un projet du hackathon).
- **Accueil (étape 0) = landing scrollable (`HomeLanding.tsx`) :** en-tête minimal (logo GoodBarber + « Créer mon app ») validé par l'utilisateur ; hero avec le compositeur ; récit en 5 chapitres sur une scène collante où **le téléphone voyage gauche/droite, zoome et pivote en 3D au scroll** pendant que le fond change de teinte pastel et que l'écran du téléphone change ; grille « Tout ce que GoodBarber sait faire, déjà configuré » ; bandeau CTA final.
- **Studio (étapes 1..5) : en-tête minimal (logo GoodBarber à gauche, nom de l'app à droite), plein écran sans scroll de page (`h-dvh w-screen overflow-hidden`) ; chaque panneau défile en interne si besoin.** Connexion GoodBarber et Métriques restent dans l'étape 5. Barre basse : `← Retour` · étapes numérotées (pastille encre `layoutId`, coche verte pour les étapes faites) · `Continuer →` corail, ligne de progression corail.
- **Panneaux du studio V3 (`StepPanels.tsx`) :** briques partagées `PanelShell` (« Étape n sur 5 » + titre avec mot corail), `Card`, `Segmented` (pilule encre animée), `OriginBadge` (Collecté / Rédigé par l'IA / Validé par vous), `Meter`, `AiPromptBar` (consigne libre + suggestions en 1 clic). Toutes les contradictions et questions sont visibles (plus seulement la première), aperçu mini-app par palette, rubriques façon back-office (icône par type GoodBarber), journal de déploiement avec états réussite/échec/annulée.
- **Chorégraphie du studio :** fond = grille fine (`AmbientStudioCanvas`). La colonne du téléphone est un **plateau pastel dont la teinte change par étape** (`STEP_TINTS`) et le téléphone change de pose à chaque étape (`PHONE_POSES` : déplacement, zoom, inclinaison, en ressort). `LivingPhoneStage` reste persistant, avec le shimmer lors d'une régénération.
- **Compositeur multimodal style Gemini (`MultimodalComposer`) :**
  - Glisser-déposer global plein écran (`window` overlay) pour images, PDF, audio, texte et `.json` OSINT.
  - Coller image (`Ctrl+V`) + multi-fichiers.
  - **Bouton Micro avec transcription vocale en direct** (`SpeechRecognition` / `webkitSpeechRecognition` `fr-FR`, `interimResults: true`) écrivant en temps réel dans le champ, avec fallback `MediaRecorder`.
- **Édition manuelle + Régénération par IA à chaque étape :**
  - Bouton **« Régénérer par IA »** (1 clic ou consigne libre) via `POST /api/v1/sessions/{id}/regenerate` sur l'identité, les ambiances WCAG 2.1, les rubriques et la Custom Code Section.
- **Aperçu 3 formats GoodBarber :** **Mobile / Tablette / Web Desktop (PWA)** + switch Clair/Sombre + simulation Hors-Ligne + iframe sandboxée Custom Code + QR code.
- **OSINT :** géré par un coéquipier qui enverra un JSON → endpoint tolérant `POST /api/v1/ingest/osint` (`normalize_arbitrary_osint_json`) + dépôt direct `.json` sur la page d'accueil (fallback INSEE `recherche-entreprises.api.gouv.fr` + 2 démos corses Ajaccio & Corte).
- **Motion design pour le pitch :** remis à plus tard, **après** finalisation complète de l'application (piste retenue : teaser 30 s sans voix off via `cinetic` + `map-animation` en ouverture avant la démo live).

---

## 3. Architecture & Fichiers actifs

### Backend (`backend/` — Python / FastAPI / `uv`)
- `backend/app/config.py` : settings Pydantic (`../.env`, `.env`), support `GOODBARBER_API_HOST` / `GOODBARBER_HOST`, `GOODBARBER_MCP_URL`, `GOODBARBER_DRY_RUN`.
- `backend/app/main.py` : API REST + SSE (`events_log` + `asyncio.Event` sans race condition) + CORS `:3000`.
- `backend/app/schemas/osint.py` & `app_blueprint.py` : schémas Pydantic en `snake_case` strict (miroir 1:1 de `frontend/src/types/studio.ts`).
- `backend/app/services/` :
  - `osint_provider.py` : 2 fixtures corses (`ajaccio_restaurant`, `corti_boulangerie`), fallback INSEE, `normalize_arbitrary_osint_json()`.
  - `intake_service.py` : sanitation anti prompt-injection + intake multimodal (`gemini-3.5-flash-lite`).
  - `trust_and_brand_service.py` : score complétude (5 catégories) distinct de la fiabilité, contradictions, max 3 questions Interview express, calcul **WCAG 2.1 exact** (`>= 4.5:1`).
  - `architect_service.py` : génération blueprint + `regenerate_blueprint_target()` (`identity`, `palettes`, `sections`, `custom_code`, `launch_kit`, `all`), 6 secteurs, 3 Personas Auto-QA, Mode Saison, Custom Code HTML, LaunchKit.
  - `goodbarber_builder.py` : client Builder API v1 (`follow_redirects=False`, `Idempotency-Key`, `429`, `403 wrong_api_host`, `colors.create_palette`, `content.add_section` avec `GBModuleType*`, `journal/{id}/undo`) + mode Dry-Run.
  - `goodbarber_mcp_chat.py` : chat « Modifier mon app » avec confirmation explicite des actions irréversibles (`publish_app`, `delete_section`, `broadcast_push`) + exécution live `content.add_section`.
  - `telemetry.py` : suivi tokens, latence, coût USD/EUR.
- `backend/tests/test_pipeline.py` : 6 tests `pytest` isolés de `../.env` (fixture `autouse` pour ne jamais appeler GoodBarber/Gemini en test).

### Frontend (`frontend/` — Next.js 15 / React 19 / TypeScript / Tailwind v4 / Framer Motion)
- **Fichiers actifs (V2.1) :**
  - `frontend/src/app/{layout.tsx,globals.css,page.tsx}`
  - `frontend/src/types/studio.ts` & `frontend/src/lib/api.ts`
  - `frontend/src/components/HomeLanding.tsx` (landing étape 0 + téléphone voyageur au scroll)
  - `frontend/src/components/AmbientStudioCanvas.tsx` (grille + `STEP_TINTS`)
  - `frontend/src/components/MultimodalComposer.tsx`
  - `frontend/src/components/StepPanels.tsx`
  - `frontend/src/components/LivingPhoneStage.tsx`
  - `frontend/src/components/LaunchKitModal.tsx`
  - `frontend/src/components/GoodBarberConnectModal.tsx`
  - `frontend/src/components/AdminMetricsDrawer.tsx`
- **Composants V1 hérités non montés (NE PAS éditer par erreur, à supprimer lors d'un nettoyage) :**
  - `TopBar.tsx`, `UniversalInputBar.tsx`, `DiscoveryRails.tsx`, `StudioWorkspace.tsx`.
  - `frontend/public/assets/*.png` (badges 3D en verre) : plus utilisés depuis la V3, à supprimer.

---

## 4. Intégrations LIVE & Contraintes Techniques vérifiées

- **Gemini API (`google-genai >= 3.8.0`) :**
  - Utiliser `genai.Client(api_key=..., http_options={"timeout": 20000})` et `client.interactions.create(...)` via `asyncio.to_thread(...)`.
  - Lire `interaction.output_text` en priorité ; pour le JSON strict utiliser `response_format={"type": "text", "mime_type": "application/json"}` (jamais `response_mime_type` dans `generation_config`).
  - Modèle rapide vérifié sur la clé `.env` : `gemini-3.5-flash-lite` (~3–5 s). `ENABLE_GEMINI_GROUNDING=false`.
- **GoodBarber Builder API v1 (app `4661794`) :**
  - Host vérifié : `classic.goodbarber.dev` (1 355 fonctions disponibles ; `commerce.goodbarber.dev` renvoie `403 wrong_api_host`).
  - **Route des fonctions :** `POST /myappapi/v1/apps/{webzine_id}/app/functions/{functionId}` pour les fonctions globales (toutes celles qu'on utilise). L'ancien `.../functions/{id}` renvoyait `404 not_found` « Unknown My App API route ». Liste et schémas : `GET .../functions` et `GET .../functions/{id}`. Undo : `POST .../journal/{id}/undo`.
  - Vraies fonctions utilisées : `colors.create_palette` (`palette.name <= 30` car., `palette.apply: true`), `content.add_section` (`title <= 32` car., types `GBModuleTypeArticle`, `GBModuleTypeMaps`, `GBModuleTypeAgenda`, `GBModuleTypeContact`), et `POST /journal/{journal_id}/undo`.
  - Note MCP v2 : `https://mcp.goodbarber.dev/v2/4661794/mcp` exige un flux OAuth séparé ; la clé `myapp_4661794_...` pilote directement la Builder API v1 en Bearer.

### Commandes utiles
```bash
# Backend (port 8000)
cd backend && uv run uvicorn app.main:app --reload --port 8000
cd backend && uv run pytest -v

# Frontend (port 3000)
cd frontend && npm run dev
cd frontend && npm run lint && npx tsc --noEmit
# ⚠ Ne pas lancer `npm run build` pendant que `npm run dev` tourne : les deux écrivent dans `.next/`
#   et le serveur dev renvoie ensuite 500 « Internal Server Error » jusqu'à son redémarrage.
```

---

## 5. Avancement & Prochaines priorités

### Fait
- [x] **V1 complète** (scaffolding `uv` + Next.js 15, 4 PNG 2.5D transparents, pipeline SSE, 2 démos corses, WCAG 2.1, Builder API v1 + Undo, MCP v2, LaunchKit, télémétrie).
- [x] **V2 Refonte UI/UX Zero-Scroll** (6 pages `100dvh`, zéro header, compositeur multimodal drag&drop + voix transcription live, régénération IA `POST /regenerate`, normaliseur JSON OSINT tolérant, aperçu 3 formats Mobile/Tablette/Web Desktop PWA).
- [x] **V2.1 Chorégraphie dynamique inter-pages** (`AmbientStudioCanvas` réactif par étape + palette, `LivingPhoneStage` persistant, transitions directionnelles + barre basse `layoutId`).
- [x] **Branchement LIVE Gemini & GoodBarber** (`.env`, `.gitignore`, vraies fonctions `colors.create_palette` & `content.add_section`, `output_text` + `response_format`, vérifié live en `5.3s`, 6/6 `pytest` isolés verts).
- [x] **Polish UI** (suppression des boutons flottants du haut, accès discret Connexion/Métriques dans l'étape 5, placeholder corrigé).
- [x] **Correctif connexion GoodBarber** : route `/app/functions/{id}` ; vérifié en live (`content.add_section` + undo, `colors.create_palette` + undo, HTTP 200) ; mapping `photos`→`GBModuleTypePhoto`, `form`→`GBModuleTypeForm` ; test pytest qui exige `/app/functions/`.
- [x] **Panneaux du studio refaits + logo GoodBarber partout + dépôt git initialisé** (branche `main`, `.gitignore` complet).
- [x] **V3 Refonte design charte GoodBarber** (landing scrollable `HomeLanding` + téléphone voyageur, tokens corail/pastel, boutons corail AA, plateau pastel + poses du téléphone par étape dans le studio, suppression halos/dégradés/badges verre).

### À faire (par ordre de priorité)
- [ ] **Test live réel complet depuis l'UI sur l'app GoodBarber `4661794` :** (les appels unitaires sont validés) cliquer « Créer dans GoodBarber » + tester « Annuler (Undo) » depuis l'UI, vérifier le rendu dans le back-office GoodBarber et ajuster les options si nécessaire (ex. icônes de sections, widgets accueil).
- [ ] **Intégration du vrai JSON OSINT du coéquipier :** tester le glisser-déposer de son fichier JSON réel sur la page 0 et affiner `normalize_arbitrary_osint_json()` si certaines de ses clés spécifiques méritent un mapping dédié.
- [ ] **Étudier les propositions d'interface en image** que l'utilisateur va fournir et les confronter au studio V3.
- [ ] **Nettoyage & polish final de l'app :** supprimer les 4 composants V1 inutilisés (`TopBar.tsx`, `UniversalInputBar.tsx`, `DiscoveryRails.tsx`, `StudioWorkspace.tsx`) + les 4 PNG de `public/assets/`, et appliquer les derniers retours utilisateur.
- [ ] **Pitch Motion Design (plus tard) :** teaser 30 s sans voix off (`cinetic` + `map-animation`) dans un dossier séparé `pitch-video/` en ouverture avant la démo live.

---

## 6. Journal de bord

| Date | Agent | Modifications | Vérifications |
|---|---|---|---|
| 2026-12-10 | Gemini (Swarm) | Build V1 complet (phases 1–6) : backend FastAPI, frontend Next.js 15, 4 PNG 2.5D, contrat JSON/SSE 1:1. | `pytest` 4/4, `lint`/`build` 0 err, E2E 2 démos corses OK. |
| 2026-12-10 | Gemini (Swarm) | Refonte V2 + V2.1 : zéro header, 6 pages `100dvh` zéro scroll, fond animé chorégraphié, `LivingPhoneStage` persistant (Mobile/Tablette/Web PWA), compositeur multimodal (drag&drop + voix live), `POST /regenerate` IA, ingest JSON OSINT tolérant. | `pytest` 6/6, `lint`/`build` 0 err, E2E `1440×900` + `390×844` zéro scroll OK. |
| 2026-12-10 | Gemini (Swarm) | Branchement LIVE Gemini (`gemini-3.5-flash-lite`) + GoodBarber Builder API v1 (`4661794`, `classic.goodbarber.dev`, `colors.create_palette`, `content.add_section`), `.env` + `.gitignore`, suppression boutons flottants du haut. | `pytest` 6/6, `lint`/`build` 0 err, `/health` live OK, session Gemini live 5.3 s OK. |
| 2026-12-10 | Gemini | Création de `PROJECT_SYNC.md` et `CLAUDE.md` pour la collaboration Claude ↔ Gemini. | Vérifié sans aucune clé API en clair. |
| 2026-12-10 | Claude Code | Refonte V3 charte goodbarber.com : `HomeLanding.tsx` (landing scrollable, téléphone qui voyage/zoome/pivote au scroll, 5 chapitres du parcours « avant GoodBarber », grille de ce qui est préparé, CTA), tokens corail/pastel + `.gb-btn-primary` (libellé encre, AA), `AmbientStudioCanvas` réduit à une grille, plateau pastel + `PHONE_POSES` par étape, barre basse refaite, branche étape 0 de `LivingPhoneStage` supprimée. Studio : zéro header conservé, Connexion/Métriques toujours à l'étape 5. | `tsc` 0 err, `lint` 0 err ; landing vérifiée en 1440×900 et 375×812 sur une copie isolée `:3001`. Studio non testé en navigateur (CORS backend limité à `:3000`). |
| 2026-12-10 | Claude Code | Correctif Builder API (`/app/functions/{id}` au lieu de `/functions/{id}`, vérifié en live avec undo), logo officiel GoodBarber dans les en-têtes landing + studio et en favicon, suppression du nom « Atelier » de l'UI, refonte complète des 5 panneaux `StepPanels.tsx`, tokens texte AA (`--gb-success-text`, `--gb-warn-text`, `--gb-alert-text`), `git init` + `.gitignore`. | `pytest` 6/6, `tsc` 0 err, `lint` 0 err ; parcours démo Cantina étapes 1→5 vérifié en 1440×900 sur `:3000` (déploiement complet depuis l'UI non lancé). |
| 2026-12-10 | Claude Code | Accueil épuré à la demande de l'utilisateur : suppression des numéros/surtitres de chapitre, de la pastille du hero, des listes à coches, du rail de chapitres, de la flèche « Voir comment ça marche », du surtitre de l'offre et des points dans les puces de démo. | `tsc` 0 err, `lint` 0 err, rendu vérifié 1440×900. |

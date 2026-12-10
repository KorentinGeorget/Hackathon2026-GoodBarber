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
- **Studio V6 (2026-12-10, calqué sur l'onboarding GoodBarber, remplace les points V4 contraires ci-dessous) :** en-tête blanc avec logo (étape 1) ou pilule « Retour » encre (étapes 2+), **stepper numéroté** (cercle pêche + chiffre corail = à venir, anneau corail = en cours, rond corail + coche = fait, trait corail qui se remplit), bande crème `--gb-cream` qui fond vers le blanc, titres avec **un mot en corail** (`Hl`), grand bouton « Suivant → » corail centré qui flotte en bas de la colonne de gauche (plus de barre basse), téléphone à cadre clair + légende « Aperçu en temps réel de votre app ». Cartes pêche `--gb-peach-card`, champs `.gb-field` (focus corail), palettes en mini-en-tête d'app (sélection = bordure corail 3 px). Accueil : grille « Tout ce que GoodBarber sait faire » en cartes pêche filtrables (Tous / Mise en place / Après la mise en ligne), marques Android · iOS · PWA sous le compositeur. Animations sobres seulement (remplissage du stepper, coche qui apparaît, entrée décalée des lignes, survols légers). **Ajustements :** 3 cartes pêche d'idées (Horaires / Couleurs / Nouvelle rubrique) quand la conversation est vide, un clic remplit le champ (exception assumée à l'interdit « puces de suggestions ») ; réponses de l'agent avec avatar GoodBarber + bulle pêche, indicateur 3 points pendant le travail, compositeur large (micro rond avec onde, « Envoyer → » corail, aide clavier).
- **Approche V6 (2026-12-10) :** « Choisissez un style » **au-dessus** des consignes. Chaque palette est une carte d'après la maquette de l'utilisateur : bande des 6 couleurs (survol = la couleur s'élargit et affiche son code), nom + bouton radio corail, ambiance, puis contraste avant → après (le chiffre monte à l'apparition) et « WCAG AA/AAA » — **exception voulue par l'utilisateur** à l'interdit des ratios WCAG dans le studio. Dessous : champ « Ex : … » + bouton corail « Régénérer », et la phrase « lisible en extérieur, même en plein soleil » (`RequestBar` supprimé). Puis « Comment construire votre app » : grand champ direct, état « Enregistré / Enregistrer » discret ; le mot « IA » n'apparaît plus sur la page.
- **Studio dynamique (2026-12-10, version retenue) :** le téléphone **reste à droite** (le changement de côté et la « plongée » dans le téléphone à l'arrivée sur Ajustements ont été essayés puis **abandonnés à la demande de l'utilisateur**). Animations gardées, sobres : le téléphone suit le curseur en légère 3D (rotation seule, ±4,5° / ±3°), pivote un peu dans le sens de navigation à chaque étape (rotateY ±12°, recul à 95 %), ne tremble plus aux modifications : **chaque changement s'anime à l'endroit où il arrive dans l'écran** — palette : la nouvelle couleur se diffuse dans la barre de nav depuis le centre (`clip-path`), une bande douce de l'accent balaie l'écran et les couleurs suivent de haut en bas (délais CSS par rubrique) ; textes (nom, accroche, titres de rubriques, éléments) : composant `Live`, le nouveau texte glisse sous un surlignage corail qui s'efface et l'écran défile jusqu'à lui ; rubriques ajoutées/retirées/réordonnées : animation `layout`. « ✓ Aperçu mis à jour » reste sous le téléphone. Piège : un `AnimatePresence initial={false}` bloque l'animation d'entrée de tous ses descendants → `Live` remet `PresenceContext` à `null`. Les rubriques apparaissent en cascade ; dans les panneaux, titre puis blocs montent l'un après l'autre (`PanelShell`) ; le bouton « Suivant » fait un petit « coup de coude » quand il devient disponible. Tout est coupé avec `prefers-reduced-motion`.
- **Téléphone d'aperçu (mis à jour) :** hauteur `min(780px, 100dvh - 172px)` (`PHONE_H` dans `LivingPhoneStage`), colonne 460 px, une seule ligne dessous « Aperçu en direct · Tester sur mobile » (légende masquée par container query si le téléphone fait moins de 300 px de large). À chaque changement d'étape : le téléphone pivote un peu vers la direction (rotateY ±11°, léger recul à 95 %, jamais vers le haut) et le contenu de l'écran glisse à nouveau ; la barre de nav change de couleur en fondu. Ancienne version : hauteur `min(660px, 100dvh - 250px)`, bouton « Tester sur mon téléphone » toujours rendu (invisible avant l'étape 2) et poses réduites à un léger décalage horizontal : le téléphone reste à la même hauteur sous l'en-tête à chaque étape (il montait dedans à l'étape 3).
- **Studio V4 (étapes 1..5), d'après les maquettes de l'utilisateur :** fond chaud uni `#FAF6F1`, en-tête blanc (logo GoodBarber + nom de l'app, stepper horizontal **sans numéros** : coche corail = fait, anneau + point = en cours, anneau gris = à venir), barre basse blanche (Retour · indication courte · grand bouton corail Continuer). Plein écran sans scroll de page ; chaque panneau défile en interne. **Pas de paramètres de connexion dans l'UI** (décision utilisateur : en produit on sera déjà dans l'app / connecté à l'utilisateur) : la clé, l'app et l'hôte viennent du `.env` serveur ; l'étape 5 affiche l'app détectée (titre + type Contenu/eCommerce via `GET /myappapi/v1/apps`, champs `app_title`/`app_family` de `goodbarber_config`). Métriques restent dans l'étape 5.
- **Parcours V5 (2026-12-10, consigne des coachs GoodBarber : MCP uniquement) :** Analyse → Informations → **Approche** → **Construction** → **Ajustements**.
  - **Approche :** un grand texte libre proposé par l'IA (`state.approach`, brouillon `services/approach.py`) que l'utilisateur réécrit ; il guide l'agent. Le choix des couleurs (3 palettes) est sur la même étape. Plus d'étape Identité ni Rubriques séparées, **plus de mode expert**.
  - **Construction :** l'agent GoodBarber (Gemini + MCP) **remet l'app Test à zéro** (supprime pages et blocs d'accueil sauf home/réglages), puis crée nom, palette, pages, menu, contenu et accueil. Journal des appels en direct (`agent_steps`), lien « Voir l'aperçu GoodBarber » (vrai aperçu MCP, valable 1 h, non intégrable en iframe : `X-Frame-Options: DENY`).
  - **Ajustements :** grand chat plein panneau ; chaque message relance l'agent MCP sur l'app (mémoire de conversation gardée côté serveur).
  - Pas de création d'app possible : on travaille toujours sur l'app Test `4661794`. Le design (`myapp_change`) attend le « Publier » du back-office ; le contenu est en ligne tout de suite.
- **Panneaux du studio V4 (`StepPanels.tsx`) :** titre simple sans surtitre ni mot coloré, `Segmented` clair (pilule blanche sur fond `#F1ECE6`), `RequestBar` « Demander une modification » (texte libre → IA). **Interdits dans le studio :** numéros d'étape ou de ligne, badges d'origine (Collecté / IA / Validé), pastilles WCAG ou ratios, compteurs, scores en %, saisons haute/basse, puces de suggestions. Rubriques réordonnables (glisser la poignée, ou flèches haut/bas au clavier) et renommables, persistés via `resolve` (`section_order`, `section_titles`).
- **Aperçu (`LivingPhoneStage.tsx`) = rendu d'une vraie app GoodBarber** avec ce qu'on déploie : barre de navigation dans `header.background_color` (= primaire), accueil fait de widgets par rubrique (liste vignette + titre + sous-titre + prix), barre d'onglets (Accueil + 3 rubriques + Module). Téléphone au ratio 9:19,5 (largeur calculée, pas `aspect-ratio` seul). Pas de barre d'outils au-dessus (ni mobile/tablette/web, ni sombre, ni hors-ligne) ; « Tester sur mon téléphone » (QR) sous le téléphone. Le téléphone glisse légèrement d'une étape à l'autre (x/y/scale, pas d'inclinaison).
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
  - ~~`AmbientStudioCanvas.tsx`~~ supprimé en V4.
  - `frontend/src/components/MultimodalComposer.tsx`
  - `frontend/src/components/StepPanels.tsx`
  - `frontend/src/components/LivingPhoneStage.tsx`
  - `frontend/src/components/LaunchKitModal.tsx`
  - ~~`GoodBarberConnectModal.tsx`~~ supprimé (plus de saisie de connexion). L'endpoint `/goodbarber/config` reste pour les tests (dry-run).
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
  - **`classic.goodbarber.dev` = domaine API/docs uniquement** (la racine renvoie 404, ce n'est pas un back-office). L'app `4661794` (titre « Test », seule app visible par la clé : `GET /myappapi/v1/apps`) se consulte dans le back-office GoodBarber habituel. À vérifier : selon la doc MCP GoodBarber, les changements de configuration restent en brouillon jusqu'au « Publier » du back-office (le contenu, lui, est visible tout de suite).
  - **Route des fonctions :** `POST /myappapi/v1/apps/{webzine_id}/app/functions/{functionId}` pour les fonctions globales (toutes celles qu'on utilise). L'ancien `.../functions/{id}` renvoyait `404 not_found` « Unknown My App API route ». Liste et schémas : `GET .../functions` et `GET .../functions/{id}`. Undo : `POST .../journal/{id}/undo`.
  - Vraies fonctions utilisées : `colors.create_palette` (`palette.name <= 30` car., `palette.apply: true`), `content.add_section` (`title <= 32` car., types `GBModuleTypeArticle`, `GBModuleTypeMaps`, `GBModuleTypeAgenda`, `GBModuleTypeContact`), et `POST /journal/{journal_id}/undo`.
  - **Obsolète depuis le 2026-12-10 :** la Builder API REST ne sert plus qu'au titre/type de l'app (`fetch_app_identity`) et aux anciennes routes `/deploy` `/undo` (plus appelées par l'UI). Tout se fait par le MCP (voir ci-dessous).
  - **Créer une nouvelle app :** impossible par la Builder API (une clé = une app ; `GET /apps` ne liste que celle-là). La doc du MCP public mentionne `myapp_create` / `myapp_propose` (brouillon d'app puis rattachement au compte), mais ces outils ne figurent pas dans la liste publiée des outils au 2026-12-10 : à confirmer auprès de GoodBarber.
- **GoodBarber MCP v2 (seule voie de création, consigne des coachs) :**
  - URL `https://mcp.goodbarber.dev/v2/{webzine_id}/mcp`. La clé API en Bearer est refusée (401) : **OAuth 2.1** (code + PKCE, enregistrement dynamique du client, scopes `myapp:read myapp:write`).
  - **Connexion une seule fois par machine** (aussi dans le README, et toutes les variables commentées dans `.env.example`) : `cd backend && uv run python scripts/gb_mcp_login.py` (ouvre le navigateur, écoute `127.0.0.1:8765`). Jetons dans `backend/.goodbarber_mcp.json` (git-ignoré, chmod 600, rafraîchis automatiquement par le SDK `mcp`). Schémas des 22 outils dumpés dans `backend/.goodbarber_mcp_tools.json` (git-ignoré).
  - Client : `services/goodbarber_mcp.py` (`open_mcp_session`). Agent : `services/goodbarber_agent.py`, boucle d'appels de fonctions Gemini **manuelle** (chaque appel d'outil journalisé), outils autorisés : `myapp_*` (sauf preview), `content_*`. Interdits : `push_send`, bookings, members, stats, studio.
  - Pièges vérifiés : `myapp_change.changes[].value` a un type union que Gemini ignore → exposé en chaîne puis décodé (`_prepare_args`) ; le modèle s'arrête après la remise à zéro → la construction est un 2e tour forcé ; quota gratuit Gemini 250 k tokens d'entrée/min → anciens résultats d'outils coupés à 1 200 car., relances 503/429 puis repli `gemini-3.5-flash-lite`.
  - Routes : `POST /sessions/{id}/build` et `POST /sessions/{id}/chat` (tâches de fond, 409 si l'agent travaille déjà, 400 clair si MCP non connecté) ; le front interroge la session toutes les 1,5 s tant que `agent_status == "running"`.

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

- [x] **V5.1 Refonte agent GoodBarber (`gemini-3.8-flash`), médias hybrides, adaptateur OSINT `BrandKit` & UX Studio** : `.env` passé sur `gemini-3.8-flash` ; pipeline 4 phases (reset Python déterministe + `media_service.py` OSINT/`gemini-3.1-flash-image`/Wikimedia avec résolution `img://...` sans base64 dans l'historique + DA complète `palette`/`background`/`typography`/`header`/`menu_type` + contenu illustré avec `author` + Home variée & audit contraste) ; adaptateur `BrandKit` + appel auto `OSINT_API_URL` ; correction race condition réponse chat `Ajustements` ; UX `Approche` (`Segmented` Consignes / Couleurs & style — **remplacé à la fusion** par la page unique style + consignes de la refonte front) et `Construction` (5 jalons clairs sans scroll, logs repliés).

### À faire (par ordre de priorité)
- [ ] **Fiabilité de l'agent :** une construction prend 3 à 6 min et ~35 appels ; le modèle se trompe parfois d'arguments puis se corrige. Le thème sombre du modèle d'origine reste (seule la palette change) : à traiter si on veut un fond clair. Quota gratuit Gemini serré (250 k tokens/min) : une clé payante est conseillée pour la démo.
- [ ] **Construction lancée depuis l'UI de bout en bout** (bouton « Construire mon app » puis chat « Ajustements ») : les routes ont été testées par API, l'écran de chat n'a pas encore été vu avec une vraie conversation.
- [ ] **Nettoyage :** routes `/deploy`, `/undo`, `/admin/metrics` et `goodbarber_mcp_chat.py` (ancien chat Builder API) ne sont plus appelées par l'UI ; helpers `deployToGoodBarber`/`undoGoodBarberOperation`/`getAdminMetrics` morts dans `api.ts`.
- [ ] **Intégration du vrai JSON OSINT du coéquipier :** tester le glisser-déposer de son fichier JSON réel sur la page 0 et affiner `normalize_arbitrary_osint_json()` si certaines de ses clés spécifiques méritent un mapping dédié.
- [x] **Studio V4 d'après les maquettes de l'utilisateur** (stepper sans numéros, aperçu façon app GoodBarber, panneaux épurés, rubriques réordonnables).
- [ ] **Brancher le modèle OSINT du collègue :** il renverra un JSON (infos trouvées, palettes, logos…) à partir du texte + photos saisis à l'accueil ; adapter `build_bundle_from_query` / `osint_bundle` quand le format sera connu. L'accueil n'envoie que du texte, des photos (bouton appareil photo : `capture="environment"` sur téléphone, webcam via `WebcamCaptureModal` sur ordinateur) et des fichiers.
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
| 2026-12-10 | Claude Code | Studio V4 d'après maquettes : coque (en-tête + stepper sans numéros, fond chaud, barre basse), `LivingPhoneStage` réécrit en rendu d'app GoodBarber 9:19,5 sans barre d'outils, `StepPanels` sans badges/numéros/saisons/scores, rubriques réordonnables + renommage persistés (`section_order`/`section_titles` dans `/resolve`, test ajouté). Accueil : champ qui grandit avec le texte (sans scrollbar), bouton appareil photo, placeholder sans JSON. Libellés d'analyse en français simple. Correctif course SSE (une réponse périmée écrasait l'état final : studio bloqué sur « Analyse en cours »). Déploiement GoodBarber vérifié : palette 51922 appliquée + 5 rubriques publiées dans l'app 4661794. | `pytest` 6/6, `tsc` 0 err, `lint` 0 err, parcours Cantina 1→5 vérifié 1440×900. |
| 2026-12-10 | Claude Code | Webcam sur ordinateur pour le bouton appareil photo (`WebcamCaptureModal`, `getUserMedia`, Échap pour fermer, message si refus ou absence de caméra). Précision : `classic.goodbarber.dev` n'est que le domaine de l'API. | `tsc` 0 err, `lint` 0 err ; ouverture de la fenêtre et cas « refusé » vérifiés, prise de vue réelle non testée (caméra bloquée dans le navigateur de test). |
| 2026-12-10 | Claude Code | Suppression des paramètres de connexion (modal + lien) ; l'étape 5 affiche l'app détectée depuis la clé serveur (« Test », Contenu). Recherche : Builder API = pas de création d'app ; MCP = `myapp_create` évoqué mais non publié. | `pytest` 6/6, `tsc` 0 err, `lint` 0 err, étape 5 vérifiée. |
| 2026-12-10 | Claude Code | Pivot MCP (consigne des coachs) : OAuth MCP (`scripts/gb_mcp_login.py`), agent Gemini + MCP (`goodbarber_agent.py` : remise à zéro → construction → vérification, journal en direct, reprise après coupure), étapes Approche / Construction / Ajustements, suppression du mode expert et des métriques. | `pytest` 7/7, `tsc` + `lint` 0 err ; 3 constructions réelles sur l'app Test, la dernière (Corte) complète et vérifiée dans l'aperçu GoodBarber ; chat testé par API. |
| 2026-12-10 | Claude Code | README réécrit (démarrage, connexion MCP, « À savoir », architecture V5) ; `.env.example` complet et commenté (quota Gemini, remise à zéro de l'app, rôle de chaque clé), mêmes commentaires reportés dans `.env` sans toucher aux valeurs. | Settings relus OK (clés présentes) ; `.env` toujours ignoré par git. |
| 2026-12-10 | Claude Code | Dépôt poussé sur GitHub (`KorentinGeorget/Hackathon2026-GoodBarber`, branche `main`). Dossier `osint/` réservé au coéquipier, avec le contrat d'échange (`POST /api/v1/ingest/osint`, `OsintBundle` ou JSON libre) et ce qu'on attend en plus (palettes, logos en URL, horaires). | Historique scanné : aucune clé ; `pytest` 7/7. |
| 2026-12-10 | Gemini | V5.1 : passage `.env` sur `gemini-3.8-flash` (`thinking_level="LOW"`), refonte `goodbarber_agent.py` en pipeline 4 phases (reset Python + `media_service.py` hybride OSINT / `gemini-3.1-flash-image` / Wikimedia via `img://...` + DA complète `background`/`typography`/`menu_type`/`header` + contenu illustré `author` + audit contraste), adaptateur `BrandKit` + `OSINT_API_URL`, fix race condition chat (`main.py`), UX `Approche` (onglets `Segmented`), `Construction` (5 jalons sans scroll) et `Ajustements` (retour clair). | `pytest` 11/11, `next lint` 0 err, `tsc --noEmit` vérifié. |
| 2026-12-10 | Gemini | V5.2 : fast-failover 429 journalier (`3.8-flash` → `3.6-flash` → `3.5-flash` → `3.5-flash-lite`) + repli photos Wikimedia par item ; refonte formulaire d'accueil `MultimodalComposer.tsx` (2 étages pleine largeur) + audit/fix flux vers OSINT (`audio_base64`, image uniquement pour Vision OSINT, extraction URL dans query, `png_base64` préféré aux URLs internes Docker) ; Dockerisation complète (`docker-compose.yml` + 3 Dockerfiles + `.env` unique + stockage MCP `backend/.mcp/`) et `README.md` réécrit. | `pytest` 13/13, `lint`/`tsc` 0 err, `docker compose config` OK. |
| 2026-12-10 | Claude Code | Refonte front V6 calquée sur l'onboarding GoodBarber (front uniquement) : stepper numéroté animé, pilule Retour, bouton Suivant flottant, bande crème, titres à mot corail, cartes pêche, champs à focus corail, palettes en mini-app, cadre clair du téléphone ; accueil : cartes pêche filtrables + marques de plateformes ; nouveaux tokens `--gb-cream/peach-card/peach-ring/line` et classes `.gb-btn-next/.gb-btn-outline/.gb-field/.gb-cream-band`. | `tsc` + `lint` 0 err, `build` OK (copie isolée) ; accueil et étapes Informations/Approche/Construction vérifiées en 1440×900 avec la démo Cantina. Backend non touché (lancé via `.venv` pip, `uv` absent sur ce poste). |
| 2026-12-10 | Claude Code | Étape Ajustements peaufinée (front uniquement) : cartes d'idées cliquables, avatar « Agent GoodBarber », bulles pêche/encre animées, indicateur de travail, compositeur style GoodBarber, carte « non connecté » adoucie. | `tsc` + `lint` 0 err ; écran vide et clic sur une idée vérifiés en 1440×900. Bulles d'une vraie conversation non vues (MCP non connecté sur ce poste). |
| 2026-12-10 | Claude Code | Page Approche refaite (style en premier, palettes en mini-écrans d'app, pilule « Autres couleurs ? », consignes sans vocabulaire « IA ») ; téléphone d'aperçu stabilisé (plus de dérive verticale ni de zoom, hauteur adaptée à l'écran). | `tsc` + `lint` 0 err ; haut du téléphone mesuré à 142 px (en-tête 104 px) aux 5 étapes en 1440×900 et 1280×720. |
| 2026-12-10 | Claude Code | Cartes de palettes refaites d'après la maquette de l'utilisateur (bandes de couleurs interactives, contraste animé, WCAG), barre « Régénérer ». | `tsc` + `lint` 0 err ; survol, sélection (aperçu mis à jour) et rendu vérifiés en 1440×900. |
| 2026-12-10 | Claude Code | Téléphone d'aperçu agrandi (650 → 728 px en 1440×900) et animé au changement d'étape (pivot + recul, contenu qui glisse, couleur de nav en fondu). | `tsc` + `lint` 0 err ; haut du téléphone à 119 px (en-tête 104) à toutes les étapes, y compris pendant l'animation, en 1440×900 et 1280×720. |
| 2026-12-10 | Claude Code | Studio dynamique : téléphone qui change de côté à chaque étape (colonnes animées), réaction à chaque modification de l'app (« Aperçu mis à jour »), plongée dans l'écran du téléphone en arrivant sur Ajustements. | `tsc` + `lint` 0 err ; en 1440×900 : côtés alternés mesurés aux étapes 2→5, téléphone jamais au-dessus de 119 px, plongée capturée en cours, changement de palette → « Aperçu mis à jour ». |
| 2026-12-10 | Claude Code | Retour arrière : plus de changement de côté ni de plongée dans le téléphone. À la place : inclinaison 3D qui suit le curseur, pivot léger au changement d'étape, apparition en cascade des blocs des panneaux et des rubriques du téléphone, « Suivant » qui s'anime quand il devient disponible. | `tsc` + `lint` 0 err ; en 1440×900 : téléphone à droite aux 5 étapes, jamais au-dessus de 119 px (en-tête 104) même incliné, transition capturée en cours. |
| 2026-12-10 | Claude Code | Plus de tremblement du téléphone : les modifications s'animent dans l'écran (diffusion de la palette dans la nav + balayage + couleurs en cascade, surlignage corail des textes modifiés avec défilement jusqu'à eux, rubriques animées en `layout`). | `tsc` + `lint` 0 err ; 1440×900 : téléphone immobile au changement de palette (transform inchangé), diffusion + balayage détectés, surlignage capturé sur une rubrique renommée par `/resolve` (titres de démo remis ensuite). |
| 2026-12-10 | Claude Code | Fusion de `main` (V5.1/V5.2 Gemini, OSINT v2) dans `front/style-onboarding-goodbarber`. Gardé côté Gemini : compositeur d'accueil sur 2 étages (accents corail réappliqués), jalons de construction `BuildMilestones` + journal technique repliable, « ✓ Appliqué dans GoodBarber » et étape en cours dans le chat. Gardé côté refonte : page Approche sur une seule page, style au-dessus des consignes (les onglets Consignes / Couleurs de la V5.1 sont retirés, à la demande de l'utilisateur). | Voir ligne de vérification ci-dessous. |

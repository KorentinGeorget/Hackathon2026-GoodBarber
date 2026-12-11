# Studio GoodBarber — Hackathon Université de Corse × GoodBarber 2026

Un studio qui réalise **la mise en place complète d'une app GoodBarber** à partir de presque rien : nom d'un commerce, site web, photo de vitrine ou carte de visite, PDF de menu ou note vocale.

Parcours : **Analyse (OSINT) → Informations → Approche → Construction → Ajustements**.
1. Le module **OSINT BrandKit** collecte les informations publiques réelles (identité, horaires, avis, photos, logo vectorisé, charte mesurée).
2. Vous validez/corrigez les infos, ajustez l'**approche** et les **couleurs** (WCAG 2.1).
3. Un **agent IA (Gemini + MCP GoodBarber)** construit l'app en 4 phases dans GoodBarber : préparation, visuels (OSINT + génération IA `gemini-3.1-flash-image` / repli Wikimedia), design complet (palette, fond, typographie, en-tête, barre de navigation), rubriques illustrées et page d'accueil vérifiée.
4. Vous **ajustez l'app en discutant** : chaque message applique la modification dans GoodBarber et renvoie le lien d'aperçu mis à jour.

---

## 1. Configuration unique (`.env` à la racine)

**Tout se configure dans un seul fichier `.env`** (Studio, Agent GoodBarber MCP **et** module OSINT) :

```bash
cp .env.example .env
```

Remplissez ensuite les champs essentiels dans `.env` :

| Variable | Rôle |
|---|---|
| `GEMINI_API_KEY` | Clé Google AI Studio — partagée automatiquement par le **backend** et le **module OSINT**. |
| `GEMINI_ARCHITECT_MODEL` | `gemini-3.8-flash` (recommandé avec clé Pay-as-you-go) ou `gemini-3.6-flash` (clé gratuite). |
| `OSINT_MODEL` | Modèle utilisé par l'agent OSINT (`gemini-3.8-flash` en payant, `gemini-3.6-flash` en gratuit). |
| `GOODBARBER_WEBZINE_ID` | Id de l'app GoodBarber sur laquelle l'agent travaille. |
| `GOODBARBER_API_KEY` | Clé Builder API (`myapp_<id>_...`) pour afficher le titre et le type de l'app. |
| `SERPER_API_KEY` | *(Recommandé)* Moteur de recherche web principal pour le module OSINT v6. |
| `BRAVE_API_KEY` | *(Facultatif)* Moteur de recherche secondaire pour le module OSINT v6. |
| `GOOGLE_PLACES_API_KEY` | *(Facultatif)* Enrichit les fiches lieux/horaires/avis dans l'OSINT. |
| `JINA_API_KEY` | *(Facultatif)* Améliore la lecture de pages web dans l'OSINT. |
| `ENABLE_GEMINI_GROUNDING` | `true`/`false` — active la recherche web complémentaire Google Search (`research.py`). |
| `ENABLE_IMAGE_GENERATION` | `false` par défaut (banque stock libre + scraping officiel) ; `true` pour `gemini-3.1-flash-image`. |

> **Clé Gemini gratuite vs Pay-as-you-go :** en offre gratuite, `gemini-3.8-flash` est limité à 20 req/jour et la génération d'images (`gemini-3.1-flash-image`) a un quota à 0 (le backend bascule automatiquement sur `gemini-3.6-flash` + photos Wikimedia Commons). Avec une clé Pay-as-you-go (Tier 1), une app complète avec images coûte environ **0,15 € à 0,45 €**.

Ne commitez jamais `.env` (déjà exclu par `.gitignore`).

---

## 2. Lancement rapide avec Docker (recommandé)

Lance les **4 services** d'un coup : `frontend` (`:3000`), `backend` (`:8000`), `osint` (`:8001`) et `searxng` (`:8080`).

### A. Démarrer la stack
```bash
docker compose up --build
```

### B. Connecter GoodBarber MCP (une seule fois par machine)
Le MCP GoodBarber utilise OAuth 2.1 (la clé API seule est refusée). Ouvrez un second terminal et lancez :

```bash
docker compose run --rm -p 8765:8765 backend uv run python scripts/gb_mcp_login.py
```

Cliquez sur le lien affiché pour vous connecter à GoodBarber : le jeton est sauvegardé dans `backend/.mcp/goodbarber_mcp.json` (monté en volume, ignoré par git) et se renouvelle automatiquement.

Ouvrez ensuite le studio sur **[http://localhost:3000](http://localhost:3000)** (interface OSINT autonome aussi disponible sur [http://localhost:8001](http://localhost:8001)).

---

## 3. Lancement manuel sans Docker (développement local)

```bash
# 1. Backend (port 8000)
cd backend && uv sync
uv run python scripts/gb_mcp_login.py   # une seule fois
uv run uvicorn app.main:app --reload --port 8000

# 2. Frontend (port 3000)
cd frontend && npm install && npm run dev

# 3. Module OSINT (facultatif, port 8001 — sinon repli auto sur INSEE)
cd osint/infra && docker compose up -d          # SearXNG (:8080)
cd osint && ./install.sh
cd osint/backend && ../.venv/bin/uvicorn main:app --port 8001
# + ajouter OSINT_API_URL=http://localhost:8001 dans le .env racine
```

---

## 4. Vérifications

```bash
cd backend && uv run pytest -v
cd frontend && npm run lint && npx tsc --noEmit
docker compose config -q
```

*(Ne lancez pas `npm run build` pendant que `npm run dev` tourne en local : les deux écrivent dans `.next/`.)*

---

## 5. Architecture

```text
goodBarber2026/
├── .env.example                 # Configuration UNIQUE (Gemini, GoodBarber, OSINT, Frontend)
├── docker-compose.yml           # Orchestration des 4 services (frontend, backend, osint, searxng)
├── docs/
│   ├── SYNTHESE.md              # Synthèse écrite (sources, résultats, limites, temps & coût)
│   └── goodbarber_mcp_best_practices.md  # Playbook UI/UX & règles MCP vérifiées
├── PROJECT_SYNC.md              # Mémoire partagée Claude ↔ Gemini
├── osint/                       # Service BrandKit OSINT v6 (port 8001) + SearXNG (port 8080)
│   ├── Dockerfile
│   └── backend/                 # Agent OSINT v6, extraction charte/logo SVG, POST /api/v1/brandkit
├── backend/                     # FastAPI + Gemini + MCP GoodBarber (port 8000)
│   ├── Dockerfile               # Inclut Chromium headless pour les captures d'aperçu
│   ├── dossiers/                # Dossiers de recherche enregistrés et rejouables sans quota OSINT
│   ├── scripts/gb_mcp_login.py  # Connexion OAuth MCP (local ou Docker)
│   ├── app/
│   │   ├── main.py              # API REST + SSE (sessions, choose, resolve, build, chat, dossiers, ingest/osint)
│   │   ├── schemas/             # OsintBundle, AppBlueprint, SessionState (snake_case strict)
│   │   └── services/
│   │       ├── goodbarber_mcp.py     # Client MCP OAuth 2.1 + refresh proactif (backend/.mcp/)
│   │       ├── goodbarber_agent.py   # Moteur hybride : reset, médias, DA/menu/Settings, contenu, Home, finition libre
│   │       ├── goodbarber_design_playbook.py  # 8 archétypes (dont Collectivité/Mairie), lois UX, build_spec
│   │       ├── media_service.py      # Site officiel + stock libre anti-concurrents + Pillow + Gemini Image
│   │       ├── osint_provider.py     # Adaptateur BrandKit v6 + détection homonymes + fallback INSEE
│   │       ├── public_open_data.py   # Open Data officiel collectivités (geo.api.gouv.fr, service-public.fr)
│   │       ├── preview_shots.py      # Captures Chromium parallèles de chaque page du menu
│   │       ├── research.py           # Recherches web complémentaires sourcées (Google Search grounding)
│   │       └── …                     # approach, intake multimodal, WCAG 2.1, architect, telemetry
│   └── tests/test_pipeline.py   # 39 tests pytest isolés du réseau
└── frontend/                    # Next.js 15 + React 19 + Tailwind v4 + Framer Motion (port 3000)
    ├── Dockerfile
    └── src/
        ├── app/page.tsx         # Studio 5 étapes + polling anti-stale
        ├── components/          # HomeLanding, MultimodalComposer, StepPanels, LivingPhoneStage…
        ├── lib/api.ts           # Client HTTP + SSE
        └── types/studio.ts      # Miroir TypeScript des schémas Pydantic
```

---

## 6. Choix techniques clés & documentation complémentaire

- **Moteur hybride déterministe + agentique** : la palette 20 couleurs WCAG 2.1, l'en-tête compact, le menu (logo + copyright + icônes `v2:*`), les réglages `Settings` et les blocs natifs sont appliqués de manière déterministe en Python ; Gemini rédige l'Approche, le plan de structure/contenu et réalise une passe de finition libre bornée (sans suppression, avec nettoyage des blocs vides).
- **Dossiers rejouables (`backend/dossiers/`)** : chaque recherche OSINT réussie est sauvegardée localement et rejouable depuis l'accueil (« Rejouer un dossier enregistré ») sans consommer de quota OSINT — idéal pour les tests et en Plan B de démonstration.
- **Synthèse complète** (sources, résultats, limites, estimation temps/coût) : voir [`docs/SYNTHESE.md`](./docs/SYNTHESE.md).
- **Playbook GoodBarber MCP** : voir [`docs/goodbarber_mcp_best_practices.md`](./docs/goodbarber_mcp_best_practices.md).

---

## À savoir

- **Une seule app reconstruite à chaque lancement :** le MCP ne permet pas de créer une nouvelle app ; l'agent remet au propre `GOODBARBER_WEBZINE_ID` puis construit votre app.
- **Publication :** le contenu (articles, lieux, photos) est en ligne immédiatement ; les changements de design (palette, typographie, en-tête, menu) restent en brouillon jusqu'au bouton « Publier » du back-office GoodBarber (visibles de suite via « Voir l'aperçu GoodBarber », valable 1 h).
- **Sécurité :** l'agent n'a accès qu'à `myapp_*` et `content_*` (jamais de notifications push, réservations, membres ou statistiques).

# Atelier GoodBarber — Hackathon Université de Corse × GoodBarber 2026

**Atelier GoodBarber** est un studio IA de création et de pilotage d'applications mobiles/PWA GoodBarber clés en main à partir d'une présence en ligne (site web, avis, Open Data) ou quasi inexistante (photo de carte, PDF, note vocale, nom d'établissement).

Il distingue strictement les **données collectées** des **contenus générés par IA**, détecte les contradictions inter-sources, vérifie le contraste **WCAG 2.1**, simule un aperçu vivant navigable (Mobile / Tablette, Clair / Sombre, Hors-Ligne) et déploie directement sur **GoodBarber Builder API v1** (avec annulation `Undo`) et **GoodBarber MCP v2**.

---

## Architecture du projet

```text
goodBarber2026/
├── .env.example                     # Variables d'environnement (Gemini, GoodBarber, Frontend)
├── README.md
├── PLAN.md                          # Spécification complète V1
├── scripts/
│   └── generate_assets.mjs          # Génération optionnelle Paid Tier (Gemini Nano Banana 3)
├── backend/                         # API FastAPI + Gemini + GoodBarber Builder API v1 & MCP v2
│   ├── pyproject.toml               # Gestionnaire uv (Python 3.12+)
│   ├── app/
│   │   ├── config.py                # Settings & drapeaux Dry-Run / Grounding
│   │   ├── main.py                  # Routes REST + SSE streaming
│   │   ├── schemas/
│   │   │   ├── osint.py             # Contrat plug-and-play OsintBundle & FactItem
│   │   │   └── app_blueprint.py     # Blueprint GoodBarber (couleurs WCAG, sections, personas, kit)
│   │   └── services/
│   │       ├── osint_provider.py    # Réception OSINT + fallback INSEE + 2 fixtures corses
│   │       ├── intake_service.py    # gemini-3.5-flash-lite multimodal + anti prompt-injection
│   │       ├── trust_and_brand_service.py # Complétude, contradictions, interview express, WCAG 2.1
│   │       ├── architect_service.py # gemini-3.8-flash : blueprint, Open Data Corsica, Custom Code, 3 Personas
│   │       ├── goodbarber_builder.py # Client Builder API v1 (Idempotency-Key, Undo) + Dry-Run
│   │       ├── goodbarber_mcp_chat.py # Client MCP v2 conversationnel + Dry-Run
│   │       └── telemetry.py         # Tokens, latence et coût estimé par session
│   └── tests/
│       └── test_pipeline.py         # Suite pytest complète
└── frontend/                        # Studio Next.js 15 + React 19 + Tailwind v4 + Framer Motion
    ├── public/assets/               # 4 assets 2.5D transparents (verre dépoli GoodBarber)
    └── src/
        ├── app/                     # Layout (Plus Jakarta Sans + Inter), globals.css, page.tsx
        ├── types/studio.ts          # Miroirs TypeScript des schémas Pydantic
        ├── lib/api.ts               # Client HTTP + SSE vers FastAPI
        └── components/              # LivingPhoneStage, UniversalInputBar, DiscoveryRails, StudioWorkspace, Modals
```

---

## Démarrage rapide

### 1. Configuration de l'environnement

Copiez `.env.example` vers `.env` à la racine du projet :

```bash
cp .env.example .env
```

- **Sans aucune clé API :** l'application démarre immédiatement avec un fallback déterministe IA et le **mode Dry-Run GoodBarber** activé.
- **Avec `GEMINI_API_KEY` (Free Tier) :** active `gemini-3.5-flash-lite` (intake multimodal) et `gemini-3.8-flash` (architecte & 3 Personas). Laissez `ENABLE_GEMINI_GROUNDING=false` en Free Tier.

### 2. Lancer le backend (FastAPI)

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Vérifier la suite de tests backend :

```bash
cd backend
uv run pytest -v
```

### 3. Lancer le frontend (Next.js 15)

```bash
cd frontend
npm install
npm run dev
```

L'interface est accessible sur [http://localhost:3000](http://localhost:3000) et communique avec le backend sur `http://localhost:8000`.

---

## Contrat plug-and-play OSINT (`POST /api/v1/ingest/osint`)

Le module OSINT développé en parallèle s'intègre sans couplage via l'endpoint **`POST /api/v1/ingest/osint`**, qui accepte un payload JSON conforme au schéma Pydantic **`OsintBundle`** (`backend/app/schemas/osint.py`).

### Exemple de payload `OsintBundle`

```json
{
  "query": "A Cantina di u Portu Ajaccio",
  "business_name": {
    "value": "A Cantina di u Portu",
    "source": "Google Maps",
    "confidence": 0.96,
    "origin": "collected",
    "status": "verified"
  },
  "website_url": "https://acantina-ajaccio.corsica",
  "sector_hint": "restaurant",
  "facts": [
    {
      "field": "opening_hours",
      "value": "Mar-Dim 12h00-14h30 / 19h00-22h30",
      "source": "Site officiel",
      "confidence": 0.92,
      "origin": "collected",
      "status": "conflicting"
    },
    {
      "field": "opening_hours",
      "value": "Lun-Dim 11h30-23h00",
      "source": "Google Business Profile",
      "confidence": 0.85,
      "origin": "collected",
      "status": "conflicting"
    }
  ],
  "reviews_summary": {
    "rating": 4.7,
    "count": 312,
    "highlights": ["Poissons frais du golfe", "Terrasse vue port", "Service rapide le midi"]
  },
  "open_data_corsica": {
    "commune": "Ajaccio",
    "code_postal": "20000",
    "pois_proximite": ["Port Tino Rossi", "Citadelle d'Ajaccio"]
  }
}
```

- Chaque fait porte son **origine** (`collected` | `generated` | `validated`), sa **source**, son **score de confiance** et son **statut** (`verified` | `conflicting` | `missing`).
- En l'absence de module OSINT externe, `osint_provider.py` fournit automatiquement un **fallback INSEE** (`recherche-entreprises.api.gouv.fr`) ainsi que **2 fixtures réalistes corses** accessibles en 1 clic depuis l'interface.

---

## Bascule Dry-Run → Live (GoodBarber Builder API v1 & MCP v2)

Par défaut, si `GOODBARBER_API_KEY` ou `GOODBARBER_WEBZINE_ID` sont vides, le backend fonctionne en **mode Dry-Run / Simulation** : toutes les opérations Builder API et MCP v2 sont simulées avec journalisation complète et support `Undo`.

Pour basculer en **mode Live** sans modifier le code :

1. Renseignez dans `.env` (ou directement dans la modale **Connexion GoodBarber** de l'interface) :
   ```env
   GOODBARBER_API_KEY=votre_jeton_bearer
   GOODBARBER_WEBZINE_ID=1234567
   GOODBARBER_API_HOST=classic.goodbarber.dev   # ou commerce.goodbarber.dev
   ```
2. **Builder API v1** (`https://{host}/myappapi/v1/apps/{webzine_id}`) :
   - Requêtes `httpx` avec `follow_redirects=False` (préservation du header `Authorization: Bearer`).
   - En-tête `Idempotency-Key` UUIDv4 unique sur chaque appel `POST .../functions/{functionId}`.
   - Enregistrement de chaque `journal_id` pour annulation instantanée via `POST /journal/{journal_id}/undo`.
3. **MCP v2** (`https://mcp.goodbarber.dev/v2/{webzine_id}/mcp`) :
   - Pilotage conversationnel post-création (« Modifier mon app ») avec confirmation explicite avant toute action irréversible.

---

## Assets visuels 2.5D

Les 4 assets PNG 2.5D transparents utilisés dans le hero (`frontend/public/assets/`) sont générés statiquement (zéro appel image au runtime) :
- `hero-glass-prism.png`
- `floating-badge-maps.png`
- `floating-badge-palette.png`
- `floating-badge-spark.png`

Pour les régénérer en haute définition 2K via **Gemini Nano Banana 3** (nécessite une clé `GEMINI_API_KEY` Paid Tier et `@google/genai >= 3.8.0`) :

```bash
export GEMINI_API_KEY="votre_cle_paid_tier"
node scripts/generate_assets.mjs
```

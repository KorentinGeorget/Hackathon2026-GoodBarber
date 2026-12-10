# Studio GoodBarber — Hackathon Université de Corse × GoodBarber 2026

Un studio qui fait **la mise en place d'une app GoodBarber** à partir de presque rien : le nom d'un commerce, un lien, une photo de la carte, un PDF ou une note vocale.

Parcours : **Analyse → Informations → Approche → Construction → Ajustements**.
1. On rassemble et vérifie les informations publiques du commerce.
2. L'IA propose une **approche** (texte libre) que vous réécrivez, et vous choisissez les couleurs.
3. Un **agent (Gemini + MCP GoodBarber)** construit l'app directement dans GoodBarber : nom, palette, rubriques, contenu, accueil.
4. Vous l'**ajustez en discutant** : chaque message fait travailler l'agent sur l'app.

---

## Démarrage rapide

### 1. Variables d'environnement

```bash
cp .env.example .env
```

Puis remplissez `.env` à la racine. Chaque variable y est commentée. L'essentiel :

| Variable | Rôle |
|---|---|
| `GEMINI_API_KEY` | Clé Google AI Studio. Obligatoire pour l'agent ; sans elle, l'analyse tourne en mode démo. |
| `GOODBARBER_WEBZINE_ID` | Id de l'app GoodBarber sur laquelle l'agent travaille. |
| `GOODBARBER_API_KEY` | Clé Builder API (`myapp_<id>_...`), sert seulement à lire le titre et le type de l'app. |
| `NEXT_PUBLIC_API_URL` | URL du backend pour le navigateur (`http://localhost:8000`). |

Ne commitez jamais `.env` (déjà dans `.gitignore`).

### 2. Backend (FastAPI)

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

### 3. Connexion au MCP GoodBarber (une seule fois par machine)

Le MCP GoodBarber refuse la clé API : il demande une connexion OAuth avec votre compte GoodBarber.

```bash
cd backend
uv run python scripts/gb_mcp_login.py
```

La commande ouvre le navigateur sur la page de connexion GoodBarber, attend le retour sur `127.0.0.1:8765` puis affiche « Connecté. 22 outils MCP ». Les jetons sont gardés dans `backend/.goodbarber_mcp.json` (ignoré par git) et se renouvellent seuls. Relancez la commande si le studio affiche « GoodBarber n'est pas connecté » ou si vous changez d'app.

### 4. Frontend (Next.js 15)

```bash
cd frontend
npm install
npm run dev
```

Studio sur [http://localhost:3000](http://localhost:3000).

### Vérifications

```bash
cd backend && uv run pytest -v
```

```bash
cd frontend && npm run lint && npx tsc --noEmit
```

(`npm run build` seulement quand `npm run dev` est arrêté : les deux écrivent dans `.next/`.)

---

## À savoir

- **Une seule app, remise à zéro à chaque construction.** On ne peut pas créer d'app par l'API ni le MCP : l'agent reconstruit toujours l'app de `GOODBARBER_WEBZINE_ID`, et commence par en supprimer les pages et les blocs d'accueil.
- **Publier.** Le design (couleurs, en-tête, menu) reste en brouillon jusqu'au bouton « Publier » du back-office GoodBarber. Le contenu (articles, lieux…) est en ligne tout de suite. Le lien « Voir l'aperçu GoodBarber » du studio montre le brouillon (valable 1 h).
- **Durée et quota.** Une construction prend 3 à 6 minutes, pour une trentaine d'actions. En offre Gemini gratuite (250 000 tokens d'entrée par minute), elle peut s'arrêter en route : le bouton « Reprendre » continue sans tout supprimer. Une clé payante est conseillée pour la démo.
- **Ce que l'agent a le droit de faire.** Lire et modifier l'app (`myapp_*`) et son contenu (`content_*`). Jamais de notification push, ni de réservations, membres ou statistiques.
- **Le thème sombre** du modèle d'origine de l'app reste : l'agent change la palette, pas le thème.

---

## Architecture

```text
goodBarber2026/
├── .env.example                 # Toutes les variables, commentées
├── PROJECT_SYNC.md              # Mémoire partagée Claude ↔ Gemini (décisions, avancement)
├── osint/                       # Module OSINT du coéquipier (contrat dans osint/README.md)
├── backend/                     # FastAPI + Gemini + MCP GoodBarber (uv, Python 3.12+)
│   ├── scripts/gb_mcp_login.py  # Connexion OAuth au MCP (une fois)
│   ├── app/
│   │   ├── main.py              # Routes REST + SSE (sessions, resolve, build, chat)
│   │   ├── schemas/             # osint.py (OsintBundle), app_blueprint.py (SessionState…)
│   │   └── services/
│   │       ├── goodbarber_mcp.py    # Client MCP + stockage des jetons OAuth
│   │       ├── goodbarber_agent.py  # Agent : remise à zéro → construction → vérification
│   │       ├── approach.py          # Premier brouillon de l'approche
│   │       ├── architect_service.py # Blueprint (rubriques, palettes, textes)
│   │       └── …                    # intake, OSINT, contrôles WCAG
│   └── tests/test_pipeline.py
└── frontend/                    # Next.js 15 + React 19 + Tailwind v4 + Framer Motion
    └── src/
        ├── app/page.tsx         # Studio (étapes, rafraîchissement pendant que l'agent travaille)
        ├── components/          # HomeLanding, StepPanels, LivingPhoneStage, MultimodalComposer…
        ├── lib/api.ts           # Client HTTP + SSE
        └── types/studio.ts      # Miroir TypeScript des schémas Pydantic (snake_case)
```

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

# Coût réel d'une app (mesuré le 2026-12-11)

Mesure faite sur **GH Maçonnerie Générale** : une recherche OSINT complète lancée depuis la photo de la carte de visite, puis la construction complète dans GoodBarber (approche, contenu, accueil, une retouche par chat). Les tokens viennent des réponses de l'API (`usage_metadata` côté backend, `usage` côté OSINT), journalisés à chaque appel :

- backend : `gemini_usage ...` (`backend/app/services/telemetry.py`, `log_gemini_usage`) ;
- OSINT : `llm_usage ...` et `paid_call ...` (`osint/backend/llm.py`, `tools/places_lookup.py`, `tools/search_web.py`).

Pour refaire la mesure : `podman logs goodbarber2026_backend_1 | grep gemini_usage` et `podman logs goodbarber2026_osint_1 | grep -E "llm_usage|paid_call"`.

## Volumes mesurés

| Étape | Appels | Entrée | Sortie |
|---|---|---|---|
| OSINT (Gemini 3.5 Flash-Lite) | 32 | 248 893 tokens | 6 028 tokens |
| Construction (Gemini 3.5 Flash-Lite) | 28, dont 2 avec recherche Google | 439 105 tokens | 5 340 tokens |
| Google Places Text Search (avec avis) | 13 | | |
| Serper (recherche Google) | 56 | | |
| Images générées | 0 (photos réelles uniquement) | | |

## Tarifs officiels (lus le 2026-12-11)

- Gemini 3.5 Flash-Lite, palier payant : 0,30 $ / 1 M tokens en entrée, 2,50 $ / 1 M en sortie (réflexion incluse). Recherche Google : 5 000 requêtes gratuites par mois, puis 14 $ / 1 000. Source : ai.google.dev/gemini-api/docs/pricing.
- Places API Text Search Enterprise + Atmosphere (le champ `reviews` déclenche ce palier) : 40 $ / 1 000 appels, 1 000 gratuits par mois. Source : developers.google.com/maps/billing-and-pricing/pricing.
- Serper : 1 $ / 1 000 requêtes (pack de 50 $), 2 500 requêtes offertes une fois à l'inscription. Source : serper.dev.

## Coût par app

| Poste | Tarif plein |
|---|---|
| IA OSINT | 0,090 $ |
| IA construction | 0,145 $ |
| Recherche Google (Gemini) | 0,028 $ |
| Google Places | 0,520 $ |
| Serper | 0,056 $ |
| **Total** | **≈ 0,84 $** |

- **IA seule : ≈ 0,26 $ par app.**
- Dans les quotas gratuits (1 000 appels Places par mois, soit environ 75 apps), on ne paie que l'IA.
- Le poste le plus lourd est Google Places (62 %). Levier simple : moins d'appels par recherche (13 aujourd'hui) ou ne demander les avis qu'une fois.
- Le chiffre « ~0,15 € par app » des anciennes versions du deck était une estimation avec d'anciens tarifs : il est faux.

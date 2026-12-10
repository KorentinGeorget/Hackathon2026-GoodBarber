# BrandKit Agent

## Démarrage rapide (Windows)
1. Dézippe dans un **dossier neuf** (pas dans un dossier existant du projet) et remets ton fichier `.env` à la racine, à côté de `install.bat`.
2. Double-clique **install.bat** (une fois, et après chaque mise à jour) : crée le `.venv`, installe les modules et le navigateur, puis vérifie.
3. Double-clique **start.bat** : lance l'application et ouvre http://localhost:8000.
4. En cas de pastille rouge ou de doute : **verifier.bat** (ou `verifier.bat --ia` pour tester aussi les modèles IA) indique précisément ce qui manque.
   SearXNG se lance à part : `cd infra` puis `docker compose up -d`.

Mac / Linux : `./install.sh` puis `./start.sh`.

---

## Lancer (3 étapes)
1. **SearXNG** : `cd infra && docker compose up -d`
2. **Configuration** : copie `.env.example` en `.env` (à la racine) et colle ta clé IA.
3. **Backend + interface** :
   ```bash
   python -m venv .venv
   source .venv/bin/activate          # Windows : .venv\Scripts\activate
   pip install -r backend/requirements.txt
   crawl4ai-setup                     # une seule fois (installe le navigateur)
   cd backend
   uvicorn main:app --port 8000       # Windows : surtout SANS --reload
   ```
4. Ouvre **http://localhost:8000** dans ton navigateur.

Les pastilles en haut à droite de la page indiquent ce qui est prêt (IA, Vision, SearXNG).

## Test sur téléphone
Lance `uvicorn main:app --host 0.0.0.0 --port 8000` puis ouvre `http://IP-DE-TON-PC:8000` (même Wi-Fi).
Attention : l'accès à l'appareil photo peut exiger HTTPS sur certains navigateurs ; sinon, choisis une photo déjà prise.

## Logo propre (SVG) et charte graphique

Ces deux fonctions se déclenchent toutes seules à la fin de la recherche (calculées par l'application, pas par l'IA).

**Logo**
- Logo trouvé en ligne -> on le garde (`branding.logo_url`).
- Sinon, s'il est visible sur la photo -> il est détouré, ses couleurs sont aplaties, le fond devient transparent et il est
  tracé en SVG (`branding.logo_svg_url`, `logo_svg` en texte, `logo_png_url`). `logo_background_hex` donne la couleur du
  support photographié (carte sombre, par exemple) : un logo clair doit être posé sur un fond sombre.
- Découpe : le fond est modélisé localement (ombres et dégradés de lumière d'une photo sont compensés), un bord de carte ou
  de table est écarté, ainsi que le texte voisin coupé par le cadre ; un logo photographié de travers est redressé.
- Tracé : chaque couleur est tracée avec potrace (comme un graphiste qui redessine) : droites nettes, coins francs, courbes
  lisses ; les couleurs sont empilées sans interstice. Les faux gris/bruns de flou entre deux couleurs sont supprimés.
- Limites : le résultat dépend de la netteté de la photo (un avertissement est ajouté dans `meta.notes` si le logo est
  petit) ; les textes du logo deviennent des formes (pas de police modifiable) ; un dégradé est réduit à quelques aplats.

**Charte graphique (`brand_guidelines`)**
1. Site officiel trouvé -> couleurs réellement affichées par la page (surface des fonds, quantité de texte, boutons et
   liens) et polices principales. Les images et photos sont ignorées.
2. Sinon -> couleurs du logo, de la plus à la moins utilisée.
3. Sinon -> `"brand_guidelines": null`.

Chaque couleur a une `share` (part d'usage, somme = 1) et un `role` : `primary`, `secondary`, `accent` (couleurs de
marque, dans l'ordre d'importance) ou `neutral` (blanc, noir, gris). `source` vaut `website` ou `logo`.
Les pages Facebook, Instagram, annuaires... ne comptent pas comme « site officiel ».

Après mise à jour : `pip install -r backend/requirements.txt` (ajoute `numpy`, `scipy`, `potracer` et `vtracer`), puis relance le serveur.


### Le logo de la photo n'est pas vectorisé ?
L'application cherche la zone du logo en 4 temps : (1) la zone donnée par l'IA (formats Gemini 0–1000 et 0–1 acceptés),
(2) une 2e question dédiée à l'IA, (3) une détection sans IA (forme la plus colorée/compacte), (4) l'image entière si c'est un logo seul.
Si tout échoue, un panneau **« Logo sur la photo : choisir la zone »** apparaît dans l'onglet Brand Kit :
trace un rectangle à la souris (ou au doigt) autour du logo, puis « Vectoriser la zone sélectionnée »
(ou « Détection automatique »). Le SVG, le PNG et la charte (couleurs du logo) sont alors mis à jour, ainsi que le JSON.

## Utiliser BrandKit Agent depuis une autre application (API locale)

Le serveur (`http://localhost:8000`) peut être appelé par le frontend d'un autre site local.

**Réglages (`.env`)**
- `CORS_ORIGINS` : origines autorisées, séparées par des virgules (ex. `http://localhost:5173,http://localhost:3000`).
  Vide = toute page servie depuis `localhost` / `127.0.0.1` (n'importe quel port). `*` = tout autoriser.
- `API_KEY` (facultatif) : si renseignée, l'autre application doit envoyer l'en-tête `X-API-Key: <clé>`
  (ou `Authorization: Bearer <clé>`). L'interface intégrée n'en a pas besoin.

**`POST /api/v1/brandkit`** : une requête → une réponse JSON (compter 20 à 90 s, l'agent travaille).
Corps JSON `{"text": "...", "image_base64": "<base64 ou data:image/jpeg;base64,...>"}`
ou multipart (`text` + fichier `image`). Réponse :
```json
{
  "status": "ok",
  "data":  { "...la fiche Brand Kit complète (identity, contact, branding, brand_guidelines...)" },
  "logo": {
    "found_online": false,           // true = logo trouvé en ligne : seule `url` est renseignée
    "source": "photo_vectorized",    // web | photo_vectorized | photo_cleaned | null
    "url": "http://localhost:8000/uploads/logo_xxx.svg",
    "svg": "<svg ...>",              // SVG complet en texte (si logo tiré de la photo)
    "svg_url": "...", "png_url": "...",
    "png_base64": "data:image/png;base64,...",
    "background_hex": "#FFFFFF"
  },
  "events": [ "...journal des outils utilisés" ]
}
```
Les fichiers générés sont servis en URL complètes (`/uploads/...`). Erreurs : 400 (requête vide), 401 (clé), 413 (image > 12 Mo), 502 (l'agent n'a pas abouti).
Le suivi en direct reste disponible via `POST /api/run` (flux SSE) et la doc interactive sur `http://localhost:8000/docs`.

**Exemple depuis le frontend de l'autre site**
```js
const res = await fetch("http://localhost:8000/api/v1/brandkit", {
  method: "POST",
  headers: {"Content-Type": "application/json" /*, "X-API-Key": "..." */},
  body: JSON.stringify({ text: "Boulangerie Dupont, Lyon", image_base64: imageDataUrl }),
});
const { data, logo } = await res.json();
if (!logo.found_online && logo.svg) document.querySelector("#logo").innerHTML = logo.svg;
```
**Exemple curl** : `curl -X POST http://localhost:8000/api/v1/brandkit -F "text=Boulangerie Dupont" -F "image=@carte.jpg"`

> Pour que l'autre application tourne sur un autre ordinateur du réseau, lance `uvicorn main:app --host 0.0.0.0 --port 8000`
> **et** définis `API_KEY` + `CORS_ORIGINS` : l'outil appelle des IA et des sites avec tes clés.


## Logo pris en photo (carte de visite sur moquette, bureau…)
- Le logo est repéré par l'IA, sinon par détection d'aplats colorés pleins ; si la zone coupe le logo, elle est élargie automatiquement.
- Fonds multiples (carte blanche + bandeau gris + moquette) : séparés par la teinte ; le PNG propre et le SVG sont issus de la même carte lissée (aplats, bords droits).
- Limite : les dégradés/ombres 3D deviennent des aplats (2 à 4 teintes).


## Section « inspiration » (concurrence + meilleurs du secteur)
Après la fiche du client, l'agent lance une 2e phase de recherche (désactivable : `INSPIRATION=0` dans `.env`). Le JSON gagne :
- `inspiration.competition` : 5 à 8 concurrents directs (ou proches) classés par **proximité x popularité** (note Google/OSM x nombre d'avis, distance en km), avec services, positionnement, forces/faiblesses, ton, rubriques du site, **couleurs et polices mesurées sur leur site**. `insights` : couleurs dominantes du secteur, position de la couleur du client, services courants et **services absents chez le client**, tendances, opportunités, recommandations.
- `inspiration.best_in_sector` : 3 à 5 entreprises de référence et ce qui est réutilisable (`standout`), avec la même synthèse.
Les notes, distances, classements, couleurs et polices sont **calculés par l'application** ; l'IA ne fait que chercher et analyser. Sans clé Google Places, notes et avis sont absents (OSM n'en fournit pas) : le classement repose alors surtout sur la proximité.
Compte ~2 à 4 minutes et quelques dizaines d'appels IA de plus par recherche.

### Pays et nouvelles sections (v2 de l'inspiration)
- Le **pays du client** est déduit de son adresse géolocalisée ; recherches dans la langue du pays, et tout établissement situé dans un autre pays est écarté.
- Nouvelles sections du JSON : `audience` (cible, zone d'intervention), `offers` (offres/tarifs publics), `portfolio` (réalisations, produits, projets... selon l'activité), `news` (articles de presse, saisonnalité, événements), `visual_style` (photos, ambiance, typographie), `review_analysis` (mérites, citations VERBATIM vérifiées, attentes), `seo` (mots-clés, mots-clés locaux, questions, titre/description proposés), `inspiration.advantages` et `inspiration.expected_features` (d'après les avis et les sites du client, des concurrents et des références).
- Limites : Google Places ne renvoie que 5 avis par établissement ; l'agent complète avec les pages d'avis publiques qu'il peut lire. Les volumes de recherche SEO ne sont pas mesurés.

### Logo en ligne et presse locale (v3)
- **Logo en ligne** : l'application le cherche elle-même (elle ne se fie plus à l'IA) : données structurées du site (JSON-LD), image « logo » de l'en-tête, icône Apple/SVG, page rendue (sites en JavaScript), Wikidata, puis recherche d'images limitée au site officiel. Chaque candidat est téléchargé et vérifié. L'URL proposée par l'IA est aussi vérifiée. Désactivable : `LOGO_SEARCH=0`.
- **Actualité locale** : repère les journaux de la ville/région (dans la langue du pays), cherche le client dans l'actualité puis directement sur chaque journal (`site:`), vérifie que l'article parle bien du client, et classe la presse locale d'abord. Aucune URL inventée : l'IA ne peut choisir que parmi les résultats trouvés. Désactivable : `NEWS_SEARCH=0`. Nécessite que SearXNG renvoie la catégorie « news » (activée par défaut).

### Recherche approfondie sur le client (v4) — désactivable : `CLIENT_RESEARCH=0`
Outils exécutés par l'application après l'agent (visibles dans le suivi en direct) :
- `site_audit` -> `existing_site` : HTTPS, vitesse, poids, mobile, CMS, outils de mesure, données structurées, sitemap, pages et titres, images sans alt, liens cassés, ancienneté (©), points solides / à corriger. Tout est mesuré dans le HTML.
- (même passage) -> `contact_journey` : téléphones, e-mails, formulaires, réservation en ligne, WhatsApp, chat, boutons d'action, délais de réponse annoncés.
- `directory_presence` -> `presence` : fiches trouvées (PagesJaunes, Yelp, Tripadvisor... selon le pays), notes, **cohérence nom / adresse / téléphone**.
- `social_activity` -> `social_activity` : abonnés, hashtags, thèmes, rythme, dernier post quand la page est publique (Facebook / Instagram bloquent souvent : `accessible: false`).
- `extract_profile` -> `trust_signals`, `how_it_works`, `about`, `brand_voice`, `languages_clientele` : l'IA lit les textes déjà collectés ; **chaque citation, élément de confiance, nom d'équipe ou année est vérifié dans le texte source, sinon supprimé**.
Chaque concurrent / référence a aussi `trust_signals` et `contact_channels`.

### Inspiration plus robuste (v5)
- La recherche est faite en **deux demandes séparées** à l'IA (concurrents, puis meilleures entreprises du secteur) : schémas plus légers, un échec n'emporte plus tout.
- Si l'IA échoue (quota, schéma refusé par le fournisseur...), l'application **bascule sur Google Places / OpenStreetMap** : établissements du même métier autour du client (concurrents) et mieux notés du pays (références), puis mesure notes, distances et couleurs comme d'habitude. La cause de l'échec est affichée en entier dans le suivi.
- L'inspiration est lancée **juste après la fiche principale**, avant la recherche approfondie sur le client et la presse.

### Réseaux sociaux et presse locale plus efficaces (v6)
- **Recherche de profils sociaux** (`social_finder`) : Instagram, Facebook, YouTube, TikTok, LinkedIn, X, Pinterest. Sources : liens du site officiel, profils déjà trouvés, recherche `site:instagram.com "nom"`, puis identifiants déduits (`buroplusajaccio`...). Chaque profil est ouvert et **confirmé** (la page cite l'entreprise) ; abonnés et nombre de publications sont lus dans les balises de partage, même derrière un mur de connexion. Le champ `social[].found_via` dit d'où vient le profil.
- **Noms** : l'application teste toutes les variantes (« Buro+ Ajaccio », « Buro plus Ajaccio », « EBM Group »...) au lieu du nom complet entre guillemets, qui ne correspondait jamais aux articles.
- **Presse locale** : journaux régionaux connus selon le code postal + journaux découverts par recherche ; interrogés par `site:` ET via leur propre moteur de recherche interne (indépendant de Google).
- **Moteurs de recherche** : ordre Serper -> Brave -> SearXNG -> DuckDuckGo/Bing (`ddgs`, sans clé). `/api/health` indique les fournisseurs actifs et les moteurs SearXNG en échec. Mettre `SERPER_API_KEY` ou `BRAVE_API_KEY` dans `.env` (gratuit) est le plus efficace. Après mise à jour : relance `install.bat` (nouvelle dépendance `ddgs`).
- Corrections : e-mails invalides (`#`), CMS tronqué, fiche Google Maps ajoutée à `presence`, analyse texte des concurrents/références (`insights`), second passage si peu de concurrents, site de concurrent qui était un réseau social.

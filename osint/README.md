# OSINT : la partie de notre coéquipier

Ce dossier est réservé au module OSINT : à partir de ce que l'utilisateur donne à l'accueil (nom du commerce, texte libre, photos, fichiers), il retrouve les informations publiques et renvoie **un JSON**.

Le studio (dossiers `backend/` et `frontend/`) n'a pas besoin d'être modifié pour l'essayer. Mettez votre code ici, avec ses propres dépendances.

## Comment le studio reçoit le JSON

```
POST http://localhost:8000/api/v1/ingest/osint
Content-Type: application/json
```

Réponse : `{ "session_id": "...", "phase": "...", "status": "accepted" }`. La session lance ensuite l'analyse, l'approche, puis la construction GoodBarber.

On peut aussi glisser le fichier `.json` sur la page d'accueil du studio.

Deux formats sont acceptés :

1. **Le format exact `OsintBundle`** (voir `backend/app/schemas/osint.py`). C'est le plus fiable : chaque info (`facts`) porte sa source, sa confiance et son statut.
2. **N'importe quel JSON raisonnable.** `normalize_arbitrary_osint_json` (dans `backend/app/services/osint_provider.py`) va y chercher, entre autres, les clés `name`/`nom`/`business_name`, `city`/`ville`, `website`/`url`, `siret`, `description`, `sector`/`category`.

## Ce qu'on aimerait recevoir en plus

Ce qui n'a pas encore de place dans `OsintBundle`, et qu'on branchera quand votre format sera fixé :

- les **palettes de couleurs** trouvées (logo, site, devanture), en `#RRGGBB` ;
- les **logos et photos**, en URL `https://` publiques : le MCP GoodBarber n'accepte les images que par URL ;
- les horaires, l'adresse et les coordonnées GPS (pour la rubrique carte).

Un exemple de votre JSON réel déposé dans ce dossier (`exemple.json`) nous aidera à faire la correspondance.

## Règles du dépôt

- Aucune clé API dans le code ni dans les fichiers `.md` : tout va dans le `.env` à la racine (voir `.env.example`), qui n'est pas commité.
- Ne modifiez pas `backend/` ni `frontend/` dans votre push : on fera le branchement ensemble, pour éviter les conflits.

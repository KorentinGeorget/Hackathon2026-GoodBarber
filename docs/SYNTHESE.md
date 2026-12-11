# Synthèse du projet — Studio GoodBarber (Hackathon Université de Corse × GoodBarber 2026)

## 1. Objectif & parcours produit

Le **Studio GoodBarber** automatise la **phase amont** de création d'une application GoodBarber (Native iOS/Android + Progressive Web App) à partir d'une présence en ligne existante ou minimale : un nom d'entreprise/collectivité, une URL, une photo (vitrine, carte de visite, menu), un PDF ou une note vocale.

Le parcours est structuré en **5 étapes** avec l'humain dans la boucle à chaque décision clé :

1. **Analyse (Recherche publique & registres)** : interrogation du moteur OSINT v6 (BrandKit) et des registres officiels. En cas d'homonymes ou de doute sur l'entité (ex. plusieurs entreprises au même nom dans des villes différentes), le studio met en pause **avant** de consommer une recherche OSINT et demande à l'utilisateur de confirmer l'établissement exact.
2. **Informations** : affichage clair des faits collectés avec distinction de provenance (**Collecté** / **Généré IA** / **Validé client**), détection des contradictions éventuelles, édition directe des champs et upload de logo.
3. **Approche & style** : choix parmi 3 palettes WCAG 2.1 (ancrées sur les vraies couleurs mesurées de la marque, sans écraser les teintes foncées ou claires) + cahier des charges éditorial rédigé par Gemini et librement modifiable par l'utilisateur.
4. **Construction dans GoodBarber (MCP v2)** : exécution hybride (moteur déterministe Python + plan de contenu Gemini + finition libre bornée) qui remet le brouillon au propre, applique la direction artistique complète, publie les contenus illustrés, compose l'accueil et génère des captures réelles de l'app dans le téléphone d'aperçu.
5. **Ajustements** : conversation en langage naturel pilotant directement le MCP GoodBarber pour affiner l'app (couleurs, textes, rubriques, horaires…) avec rafraîchissement immédiat de l'aperçu.

---

## 2. Sources utilisées

| Source | Rôle | Données extraites |
|---|---|---|
| **Moteur OSINT BrandKit v6** (`osint/`, Serper / Brave / SearXNG + Vision) | Collecte multi-sources automatisée | Identité, slogan, adresse, téléphone, horaires, services, offres/tarifs, avis clients + notes multi-plateformes, réseaux sociaux, charte graphique mesurée (couleurs, polices, logo), concurrence & bonnes pratiques sectorielles (`inspiration`). |
| **Registre INSEE (`recherche-entreprises.api.gouv.fr`)** | Désambiguïsation & repli | Détection d'homonymes avant OSINT, SIRET/ville/adresse légale, détection de collectivités. |
| **Open Data Collectivités (`geo.api.gouv.fr` + Annuaire `service-public.fr`)** | Données officielles mairies / communes | Code INSEE, population, département, adresse officielle de la mairie, téléphone, courriel, horaires et site officiel (remplacent les données scrapées avec source affichée). |
| **Gemini + Google Search Grounding (`research.py`)** | Complément factuel sourcé | Événements datés (agenda), comptes officiels manquants, faits vérifiés avec URL source obligatoire. |
| **Scraping site officiel + Banques libres (SearXNG / Unsplash / Pexels / Wikimedia)** | Médias & visuels | Photos officielles du site en priorité, puis stock libre sans filigrane avec filtre qualité (Pillow : rejet des images trop petites, noires ou transparentes) et filtre **anti-concurrents**. |
| **GoodBarber MCP v2 (`mcp.goodbarber.dev/v2/{id}/mcp`)** | Construction réelle | Création/suppression de pages, blocs d'accueil, palette 20 couleurs, typographie, en-tête, menu, icônes `v2:*`, publication CMS (`content_add`), aperçu live (`myapp_get_preview`). |

---

## 3. Résultats obtenus

- **Prototype fonctionnel démontrable de bout en bout** (Docker Compose 4 services : `frontend`, `backend`, `osint`, `searxng`), testé en conditions réelles sur plusieurs profils très différents :
  - **Artisan / BTP** : *SD Bois* (constructions réelles vérifiées).
  - **Tourisme / Nautisme** : *Cappai Croisière* (Ajaccio, fixture OSINT v6 complète).
  - **Collectivité / Mairie** : *Commune de Porto-Vecchio* (profil collectivité + Open Data officiel `geo.api.gouv.fr` / `service-public.fr`).
  - **Grande marque transport maritime** : *Corsica Ferries* (charte marine `#252B6A` + jaune `#FFED00`, audit visuel complet et durcissement du générateur).
- **Architecture hybride fiable** : le design system GoodBarber (palette 20 couleurs WCAG 2.1, en-tête compact, menu latéral + logo + copyright, réglages Paramètres, icônes sémantiques, blocs natifs) est appliqué de façon déterministe en Python, tandis que Gemini rédige le cahier des charges, le plan de structure et les contenus éditoriaux, puis effectue une passe de finition libre bornée (sans suppression, avec retrait automatique de tout bloc resté vide).
- **Rendu réel dans le studio** : contournement propre de `X-Frame-Options: DENY` sur l'aperçu GoodBarber par captures automatisées Chromium (`preview_shots.py`, 3 onglets en parallèle) affichées page par page dans le téléphone, complétées par le lien d'aperçu interactif + QR code mobile.
- **Dossiers rejouables** (`backend/dossiers/*.json`) : chaque recherche réussie est enregistrée et rejouable en 1 clic depuis l'accueil sans consommer de quota OSINT (Plan B fiable pour la démonstration).
- **Qualité logicielle** : 39 tests automatisés `pytest` isolés du réseau, 0 erreur ESLint/TypeScript, rafraîchissement proactif des jetons OAuth 2.1 MCP GoodBarber.

---

## 4. Limites constatées

1. **App brouillon unique (`4661794`)** : ni la Builder API ni la liste publiée des outils MCP v2 ne permettent encore de créer une nouvelle application vierge (`myapp_create` évoqué dans la doc mais non exposé). Chaque construction réinitialise donc l'app brouillon dédiée.
2. **Formulaires personnalisés non éditables via MCP** : le MCP crée une page `form` mais ne permet pas d'y ajouter des champs. Contournement : les rubriques *Devis / Réserver / Signaler* sont générées en pages de contenu structurées (liste de préparation + liens directs Appeler / Écrire / Réserver en ligne).
3. **Blocs GoodBarber soumis à extensions inactives** : les blocs d'accueil `quotes` et `countdown` nécessitent des extensions non activées sur l'app de test ; les avis clients utilisent donc un bloc `about` structuré et une section dédiée dans *À propos*.
4. **Aperçu GoodBarber sandboxé** : `X-Frame-Options: DENY` empêche l'intégration directe en iframe ; la CSP du preview bloque le chargement de `maps.googleapis.com` dans la vue Carte (fonctionnelle dans l'app publiée) ; les changements de design (`myapp_change`) restent en brouillon jusqu'au bouton *Publier* du back-office.
5. **Personnalités publiques & Open Data Corse** : pas de registre dédié aux personnalités publiques ; le branchement Open Data couvre aujourd'hui les API nationales (`geo.api.gouv.fr`, `service-public.fr`, INSEE) mais pas encore le portail `data.corsica`.
6. **Monolocalisation par défaut** : pour les grands réseaux multi-agences (ex. gares maritimes de Corsica Ferries), l'OSINT remonte principalement le siège social ; l'ajout multi-lieux sur la carte reste une piste d'évolution.

---

## 5. Approfondissements réalisés & envisagés

### Réalisés
- **Garde-fous qualité issus d'audits visuels réels** : préservation des bleus foncés et couleurs claires sans dérive olive/kaki, nettoyage systématique du logo et du copyright du menu latéral, polissage des icônes sur `menu_body`, filtrage des images de concurrents, rejet des URLs de chaînes YouTube dans *Vidéos*, auteur CMS forcé au nom de la marque, masquage de `contact.email` si absent, seuil de mise en avant des notes publiques (`>= 4.0/5`).
- **Profil Collectivité / Mairie** avec enrichissement Open Data officiel prioritaire.
- **Sécurité anti prompt-injection** sur les entrées utilisateur et contenus scrapés.

### Envisagés
- **Intégration des fonctionnalités manquantes dès que le MCP GoodBarber les exposera** : création d'applications vierges à la volée (`myapp_create` / `myapp_propose`), ajout de champs personnalisés dans les formulaires (`form`), activation et configuration directe d'extensions natives (`Quotes widget`, `Countdown`, `Booking`, `Loyalty Card`), et publication automatique du design sans passage manuel par le back-office.
- **Multi-établissements / gares maritimes** sur la carte `Contact`.
- **Branchement `data.corsica`** (événements culturels, patrimoine, mobilité insulaire).
- **Support e-commerce GoodBarber** (catalogue produits, panier, paiement) lorsque le commerce vend en ligne.
- **Contrôle visuel automatisé post-build** (analyse des captures `preview_shots` par Gemini Vision pour corriger automatiquement un cadrage ou un contraste).

---

## 6. Estimation du temps et du coût de génération (par application)

| Phase | Durée moyenne | Modèle / Service | Coût estimé (Tier 1 Pay-as-you-go) |
|---|---|---|---|
| **1. Collecte OSINT BrandKit v6** | 30 à 90 s | `gemini-3.8-flash` / `3.6-flash` + Serper/Brave/SearXNG | ~0,03 € – 0,08 € |
| **2. Analyse, Approche & Recherche complémentaire** | 5 à 12 s | `gemini-3.8-flash` (+ Search Grounding optionnel) | ~0,01 € – 0,02 € |
| **3. Plan de contenu + Construction GoodBarber MCP** | 45 à 90 s | 1 appel JSON + ~35 appels MCP déterministes | ~0,02 € – 0,05 € |
| **4. Passe de finition libre bornée** | 15 à 45 s | `gemini-3.8-flash` (`thinking_level="LOW"`, <= 14 tours) | ~0,02 € – 0,06 € |
| **5. Captures réelles de l'aperçu (arrière-plan)** | ~25 à 35 s | Chromium headless local (3 onglets parallèles) | 0,00 € |
| **Images** *(banque stock par défaut / IA optionnelle)* | 2 à 8 s | SearXNG + Wikimedia *(ou `gemini-3.1-flash-image`)* | 0,00 € *(ou ~0,15 € – 0,25 € si IA activée)* |
| **Total par application** | **~2 à 4 min** | **Pipeline complet de bout en bout** | **~0,08 € – 0,21 €** *(~0,25 € – 0,45 € avec images IA)* |

> **Offre gratuite Gemini** : le pipeline fonctionne également à **0 €** grâce au basculement automatique (`gemini-3.8-flash` → `3.6-flash` → `3.5-flash` → `3.5-flash-lite`) et aux banques d'images libres, sous réserve des quotas journaliers / par minute de Google AI Studio.

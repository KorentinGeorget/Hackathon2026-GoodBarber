# GoodBarber MCP — Bonnes pratiques UI/UX vérifiées en live

Ce document répertorie toutes les règles empiriques vérifiées directement contre le serveur MCP GoodBarber (`https://mcp.goodbarber.dev/v2/{webzine_id}/mcp`) lors de nos tests itératifs.

## 1. Palette & Contrastes (20 slots vérifiés)
- `main.color_4` = **couleur de fond des cartes et pages** → toujours `#FFFFFF` en thème clair (jamais une couleur sombre).
- `main.color_2` = couleur des titres de cartes/pages → toujours l'encre la plus foncée de la charte (`text_primary`).
- `main.color_3` = métadonnées (dates, auteur, sous-titres) → teinte harmonisée avec la palette (`_harmonized_muted_ink`, contraste >= 4.5:1 sur blanc), pas un gris-bleu froid sur une palette chaude.
- `buttons.level1_background` et `buttons.level2_background` → harmonisés sur `palette.primary` pour éviter les clashs de couleurs sur la fiche Contact.

## 2. En-tête, Logo, Espacements & Typographie
- `header.logo` doit être envoyé **seul** dans son propre `myapp_change(intent="logo")` et n'accepte qu'une URL `https://` publique.
- Toujours passer un poids explicite sur les titres (`Family:700` sur `main_title` / `heading_1`, `Family:600` sur `heading_2`) sinon GoodBarber laisse `font-weight: normal`.
- `header` layout `"Small"` est le plus propre sur mobile ; `"Large"` crée un en-tête de > 300 px qui mange l'écran.
- `app.spacing` : appliquer `density` (`Compact` / `Standard` / `Spacious`) et `inner_spacing` (`12` / `16` / `20` px, grille 4/8pt) selon l'archétype (Loi de proximité Gestalt).
- `app.thumbnails` : harmoniser `thumbnails.shape` (`Square` / `Rounded` / `Round`) avec `buttons.shape` et activer `pictures.hover_effect = "Zoom in"` ou `"Opacity"`.
- Lois UI/UX intégrées : Hick (4–5 onglets max), Fitts (CTA court contrasté), Jakob (conventions mobiles), Miller/Chunking (3–5 items, paragraphes courts, listes `<ul><li>`), Von Restorff (1 couleur d'accent CTA), Position sérielle (Hero → Offres → Preuve/Galerie → Contact).

## 3. Navigation & Icônes
- 11 types de menus disponibles (`tab_bar`, `clean_tab_bar`, `minimal_tab_bar`, `floating_tab_bar`, `bold_tab_bar`, `little_side_menu`, `slate`, etc.) → varier selon l'archétype du site (7 archétypes dans `goodbarber_design_playbook.py`).
- `floating_tab_bar` n'affiche que 3 onglets + `More` : basculer sur `clean_tab_bar` / `tab_bar` / `minimal_tab_bar` dès qu'il y a 5 onglets.
- Toujours traduire `"Home"` → `"Accueil"` et `"More"` → `"Plus"`.
- Rechercher les icônes avec `myapp_get_app(target={"scope": "menu_item", "item": mid}, include=["icons"], query=...)` et privilégier la collection `v2` (icônes vectorielles cohérentes).

## 4. Contenu, Pages & Blocs Home (pièges MCP éliminés)
- **`myapp_add` IDs** : ne jamais supposer un champ top-level `"id"` ; toujours re-synchroniser avec `myapp_get_app({})` après création des pages et par diff d'IDs après ajout de chaque bloc Home.
- **Blocs Home auto-créés** : chaque `myapp_add(kind="page")` crée automatiquement un bloc Home par défaut → toujours supprimer tous les `home_blocks` auto-créés avant de composer la Home.
- **`content_add(type="article")`** : ne **JAMAIS** envoyer `show_summary_in_list: True` avec `blocks` (refus silencieux côté GoodBarber).
- **Images & Galerie** : utiliser en priorité les vraies photos OSINT puis la banque stock libre (SearXNG Unsplash/Pexels/Wikimedia, filtrage anti-filigrane). Si GoodBarber refuse une URL distante, convertir en `data:image/...;base64,...` en repli ; supprimer `Galerie` si 0 photo n'a pu être ajoutée.
- **Carte (`map`)** : sur la Home, utiliser le template `"Enriched"` (pleine largeur) pour éviter un demi-écran vide quand il n'y a qu'un seul établissement.

## 5. Journal des tests live récursifs
- **Tour 1 (2026-12-10, `SD Bois` sur app `4661794`, archétype `artisan_craft`) :**
  - Résultat : 5/5 visuels stock gratuits via SearXNG, 3 articles illustrés publiés (`Produits`), 5 photos publiées (`Galerie`), `Contact` géocodé, `À propos` rempli, `tab_bar` 5 onglets directs (zéro `"More"`), icônes `v2:*` appliquées.
  - Découverte MCP : sur un bloc Home de type `photo_galleries`, `"Visual Cards Small"` est refusé ; les layouts valides sont **`Grid`**, **`Visual Cards`**, **`Classic Horizontal`**. Corrigé immédiatement sur `"Grid"` dans `goodbarber_agent.py`.
  - Découverte inspection visuelle (`browser`) : le design complet (Hero, CTA, 5 onglets FR, icônes `v2` marteau/caméra/pin/info, Contact pleine largeur, À propos rempli) est validé, mais `media_service.py` utilisait les items génériques de `blueprint.sections` pour les requêtes stock au lieu des vrais `bundle.portfolio_items` / `bundle.services_detail`. Corrigé immédiatement dans `media_service.py`.

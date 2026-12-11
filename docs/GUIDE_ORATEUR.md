# Guide Orateur — Inventaire complet des fonctionnalités & « Pourquoi »

> **À quoi sert ce document :** récapitulatif 100 % vérifié de tout ce qui existe réellement dans notre application (front-end, back-end, collecte publique, intégration GoodBarber), avec pour chaque brique **le « pourquoi » utilisateur** à dire à l'oral devant le jury.

---

## 0. Les 2 messages clés à marteler devant le jury

1. **Simplicité « tout-en-un » ET garde-fou humain contre les hallucinations :**
   - L'utilisateur peut cliquer *Continuer* du début à la fin sans effort, **mais** il garde la main à chaque étape (visualisation et édition des infos, choix de l'approche et de la charte, retouches par chat après génération).
   - **Pourquoi c'est fort :** on sait tous que l'IA fait encore parfois des erreurs ou hallucine. Plutôt qu'imposer une app vite générée mais fausse, on préfère livrer une app **fiable et maîtrisée**.
2. **Au-delà de la partie émergée de l'iceberg (pas un simple copier-coller de site) :**
   - Quelle que soit l'empreinte numérique de l'entreprise (carte de visite papier d'un artisan ou grande marque établie), le studio reprend ses codes existants **ou** lui propose une charte accessible.
   - Il ne se contente pas de résumer une page web : il croise avis clients, prestations réelles, concurrents locaux et Open Data pour générer du **vrai contenu enrichi**.

---

## 1. Entrée libre & Multimodalité (Accueil)

| Fonctionnalité réelle | Le « Pourquoi » utilisateur (à dire à l'oral) | Origine Google Doc |
|---|---|---|
| **Zéro formulaire : champ unique** (nom seul, URL, description) | Un commerçant ou un artisan n'a pas le temps de remplir 15 champs : il tape un nom ou colle un lien et l'app démarre immédiatement. | Korentin · Théo |
| **Photo directe (upload, glisser-déposer plein écran, `Ctrl+V`)** | « Imaginons un artisan qui n'a pas encore de site web mais qui a une carte de visite ou une vitrine : il la glisse ou la prend en photo, on en extrait tout. » | Korentin · Théo |
| **Capture photo Webcam / Caméra téléphone (`WebcamCaptureModal`)** | Sur ordinateur via la webcam ou sur mobile via la caméra arrière (`capture="environment"`), on peut photographier sa carte de visite ou sa devanture sans quitter le studio. | Théo · Front-end |
| **Dictée vocale en direct (`SpeechRecognition fr-FR` + fallback audio)** | Un restaurateur ou un artisan en déplacement peut simplement décrire son activité à la voix au lieu de taper sur un clavier. | Korentin |
| **Import PDF / documents** (menu papier, plaquette, flyer) | Beaucoup de commerces n'ont leurs tarifs ou leur carte qu'en PDF : l'analyse multimodale en extrait les prestations et prix sans ressaisie. | Korentin · Théo |
| **Dossiers enregistrés & rejouables** | Chaque recherche réussie est sauvegardée localement : zéro coût de re-collecte si on veut relancer une app, et filet de sécurité absolu en démo. | Équipe |

---

## 2. Collecte multi-sources & Veille (Étape 1 — Analyse)

| Fonctionnalité réelle | Le « Pourquoi » utilisateur | Origine Google Doc |
|---|---|---|
| **Désambiguïsation des homonymes *avant* la collecte** | S'il existe plusieurs entreprises au même nom dans des villes différentes (registre INSEE), le studio demande *« Laquelle est la vôtre ? »* avant de lancer la recherche. On évite de construire l'app du mauvais commerce et on économise les appels. | Équipe |
| **Collecte publique multi-sources** | Croise site officiel, fiches Google, avis clients, réseaux sociaux, articles de presse, offres/tarifs et médias publics pour reconstituer un dossier complet même si la présence est dispersée. | Consignes · Théo |
| **Extraction & vectorisation du logo depuis une photo** | Même sans fichier logo propre, le module extrait le logo directement depuis la carte de visite (ex. `GH Maçonnerie Générale`) ou le site web. | Théo · Back-end |
| **Veille concurrentielle & inspiration sectorielle** | Analyse les concurrents locaux (forces, faiblesses, différenciateurs) pour inspirer la structure et les arguments de l'app — sans jamais citer un concurrent dans le texte public. | Korentin |
| **Profil Collectivité / Mairie + Open Data officiel** | Pour une mairie (ex. Porto-Vecchio), le studio détecte automatiquement le statut public et interroge les APIs officielles (*geo.api.gouv.fr* et *Annuaire service-public.fr*) : les coordonnées certifiées remplacent les données scrapées, et les rubriques passent en *Démarches · Actualités · Agenda · Signaler*. | Consignes (I) · Eva · Théo |
| **Recherche web complémentaire pré-construction (`research.py`)** | Juste avant de bâtir l'app, l'agent lance une recherche Google Search ciblée pour trouver des événements datés réels et les comptes réseaux officiels — zéro invention sans URL source. | Qualité · Back-end |
| **Notifications navigateur asynchrones (« Me prévenir »)** | Une collecte ou une construction prend 1 à 3 minutes : l'utilisateur peut changer d'onglet et recevoir une notification dès que c'est prêt. | UX Studio |

---

## 3. Confiance, Traçabilité & Humain dans la boucle (Étape 2 — Informations)

| Fonctionnalité réelle | Le « Pourquoi » utilisateur | Origine Google Doc |
|---|---|---|
| **Distinction visuelle Collecté / Généré IA / Validé** | Le jury comme le commerçant doivent savoir à tout moment ce qui vient d'une source réelle, ce qui a été rédigé par l'IA, et ce que l'humain a confirmé. | Consignes · Eva |
| **Détection de contradictions & questions ciblées (anti-invention)** | Si les horaires manquent (comme sur la carte de visite `GH`) ou divergent entre deux sources, le studio pose 1 à 3 micro-questions cliquables en 1 clic plutôt que d'inventer. | Korentin · Eva |
| **Édition directe & upload de logo** | L'utilisateur corrige n'importe quel fait (adresse, téléphone, horaires) ou importe son propre logo, et voit la mise à jour s'animer en direct dans le téléphone à droite. | Équipe |
| **Téléphone vivant à animations locales (`LivingPhoneStage`)** | Le téléphone suit subtilement le curseur en 3D, diffuse la nouvelle palette par balayage couleur sans faire trembler l'écran, et surligne en corail chaque texte ou rubrique modifié pour un feedback immédiat. | Front-end · UX |
| **Réordonnancement & renommage des rubriques** | L'utilisateur peut réordonner ses rubriques (glisser-déposer ou flèches clavier) et les renommer librement ; l'ordre et les titres sont persistés tels quels dans GoodBarber. | Front-end · Back-end |

---

## 4. Identité visuelle, Accessibilité & Approche (Étape 3 — Approche)

| Fonctionnalité réelle | Le « Pourquoi » utilisateur | Origine Google Doc |
|---|---|---|
| **Extraction des vraies couleurs + Accessibilité WCAG 2.1 exacte** | Les couleurs sont mesurées sur le site ou le logo, puis calibrées pour rester lisibles même en plein soleil (AA/AAA), tout en préservant les bleus profonds et les jaunes vifs de marque (ex. `#8C2F3F` pour GH, `#252B6A` + `#FFED00` pour Corsica Ferries). | Korentin |
| **Régénération de palette par consigne libre** | Un commerçant peut taper « plus solaire » ou « plus sobre » et voir le téléphone d'aperçu adopter la nouvelle palette en temps réel par balayage couleur — tout en gardant sa **Charte officielle épinglée en 1re position** pour revenir à ses couleurs d'origine en 1 clic. | UX Studio |
| **Cahier des charges éditorial (*Approche*)** | Avant de construire, l'IA rédige un brief clair (cibles, promesse, ton, points forts, rubriques) que le client peut relire et modifier librement. | Équipe |

---

## 5. Construction réelle dans GoodBarber & Pilotage (Étapes 4 & 5)

| Fonctionnalité réelle | Le « Pourquoi » utilisateur | Origine Google Doc |
|---|---|---|
| **Moteur hybride (structuré + IA)** | Le design système (palette 20 couleurs, en-tête compact, menu + logo + copyright, icônes sémantiques, réglages Paramètres) est appliqué de façon déterministe (zéro erreur de schéma), tandis que l'IA rédige les contenus sourcés et réalise une passe de finition libre bornée. | Architecture |
| **Adaptation par profil (8 archétypes)** | Un artisan BTP (*Devis*, *Savoir-faire*, barre d'onglets) n'obtient pas la même app qu'une compagnie maritime (*Traversées*, *Actus* presse réelles, *Réserver*, menu latéral) ni qu'une mairie (*Démarches*, *Signaler*). | Consignes (J) |
| **Garde-fous qualité médias & contenus** | Priorité aux vraies photos du site officiel, rejet des images noires/transparentes/trop petites, **filtre anti-photos de concurrents**, rejet des chaînes YouTube non lisibles, vrais auteurs d'avis Google, pas d'événements sans date réelle. | Qualité |
| **Captures réelles automatisées dans le studio + QR code mobile** | L'aperçu GoodBarber refusant l'iframe, le studio photographie automatiquement chaque page du menu en arrière-plan pour afficher la *vraie* app dans le téléphone, avec un QR code scannable sur mobile. | UX Studio |
| **Chat *Ajustements* + 3 cartes d'idées cliquables** | « Change une info, ajoute un bloc sur l'accueil, ajuste le ton » : 3 cartes d'idées (*Horaires*, *Couleurs*, *Nouvelle rubrique*) guident le commerçant dès l'arrivée, et chaque message applique directement la modification dans GoodBarber puis rafraîchit l'aperçu. | Korentin · Front-end |
| **Synthèse Sources, Temps & Coût (`LaunchKitModal`)** | Transparence totale pour le jury et le client : provenance des données, temps de génération et coût réel mesuré par application (≈ 0,84 $ au tarif plein dont 0,26 $ d'IA, détail dans `docs/COUTS.md`). | Consignes (G) · Théo |
| **Sécurité & maîtrise des coûts** | Sanitation anti prompt-injection sur les entrées/contenus scrapés, périmètre d'actions strict (jamais d'envoi de push ni de suppression imprévue), rafraîchissement OAuth silencieux, basculement automatique entre modèles. | Consignes (G) · Théo |

---

## 6. Ce qu'on a volontairement épuré (un vrai argument produit !)

Si le jury demande pourquoi certains points du brainstorming initial ne sont pas dans l'interface :
- **Mode Saison (Haute/Basse saison) & Mode Expert** : volontairement retirés après tests utilisateurs, car ils ajoutaient trop de réglages manuels et cassaient la promesse de simplicité d'onboarding GoodBarber.
- **Extensions manuelles (citations CSV, compte à rebours)** : non activées à la main dans le back-office pour rester fidèles à une création 100 % autonome de bout en bout.

---

## 7. Réponses express aux 5 questions probables du jury

1. **« Pourquoi n'y a-t-il qu'une seule app brouillon ? »** → Les outils d'intégration actuels permettent de configurer et remplir une app existante mais n'exposent pas encore la création d'une app vierge ; dès que ce sera disponible, notre moteur l'appellera en étape 0.
2. **« Pourquoi pas de vrai formulaire sur la page Devis / Réserver ? »** → L'intégration crée la page formulaire mais ne permet pas encore d'ajouter les champs ; plutôt que de livrer une page vide, on génère une page structurée (photo, quoi préparer, horaires traduits, appel/mail/lien de réservation en 1 clic).
3. **« Et Open Data Corsica (`data.corsica`) ? »** → Nous avons d'abord branché les APIs Open Data officielles nationales (*geo.api.gouv.fr*, *Annuaire service-public.fr*, *INSEE*) qui couvrent 100 % des communes corses avec des données certifiées ; le branchement de `data.corsica` (événements, parkings, tourisme) est la suite directe.
4. **« Combien ça coûte et combien de temps ça prend ? »** → **2 à 4 minutes** de bout en bout, environ **0,08 € à 0,21 €** par app en offre payante (et **0 €** en offre gratuite grâce au basculement automatique entre modèles).
5. **« Comment évitez-vous les hallucinations ? »** → 4 verrous : désambiguïsation des homonymes avant collecte, provenance *Collecté / IA / Validé*, questions ciblées quand une info manque, et interdiction d'inventer dates/prix/horaires.

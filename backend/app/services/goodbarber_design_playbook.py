"""GoodBarber UI/UX Design Playbook, Universal UX Laws & OSINT Section Recommender.

Maps any business/project to one of 7 distinct mobile app archetypes (e-commerce,
restaurant/food, blog/media, association/event, artisan/craft, hotel/tourism,
local service) with universal Laws of UX and empirically verified GoodBarber MCP rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.schemas.app_blueprint import AppBlueprint
from app.schemas.osint import OsintBundle

SiteArchetype = str


@dataclass(frozen=True)
class ArchetypeProfile:
    id: str
    label: str
    default_tab_title: str
    menu_type: str
    button_shape: str
    header_layout: str
    spacing_density: str  # Compact | Standard | Spacious
    inner_spacing: int    # 12 | 16 | 20 (4/8pt grid)
    thumbnail_shape: str  # Square | Rounded | Round
    picture_hover: str    # Zoom in | Opacity
    articles_list_template: str
    home_articles_template: str
    gallery_layout: str
    map_layout: str
    heading_font_fallback: str
    icon_keywords: dict[str, str]
    editorial_guidelines: str


ARCHETYPE_PROFILES: dict[str, ArchetypeProfile] = {
    "ecommerce_shop": ArchetypeProfile(
        id="ecommerce_shop",
        label="E-commerce / Boutique",
        default_tab_title="Boutique",
        menu_type="clean_tab_bar",
        button_shape="Rounded",
        header_layout="Small",
        spacing_density="Compact",
        inner_spacing=12,
        thumbnail_shape="Rounded",
        picture_hover="Zoom in",
        articles_list_template="Grid Visual",
        home_articles_template="Visual Cards",
        gallery_layout="Square",
        map_layout="Enriched",
        heading_font_fallback="Plus Jakarta Sans",
        icon_keywords={
            "home": "house", "articles": "bag", "gallery": "image", "map": "location",
            "about": "info", "form": "mail", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style catalogue e-commerce clair : mets en avant les produits phares, les prix publics si connus, "
            "les bénéfices concrets et des CTA orientés découverte/commande (« Voir la boutique », « Découvrir »)."
        ),
    ),
    "restaurant_food": ArchetypeProfile(
        id="restaurant_food",
        label="Restaurant / Boulangerie / Food",
        default_tab_title="La Carte",
        menu_type="floating_tab_bar",
        button_shape="Round",
        header_layout="Small",
        spacing_density="Standard",
        inner_spacing=16,
        thumbnail_shape="Rounded",
        picture_hover="Zoom in",
        articles_list_template="Immersive",
        home_articles_template="Immersive Card Banner",
        gallery_layout="Ratio",
        map_layout="Enriched",
        heading_font_fallback="Playfair Display",
        icon_keywords={
            "home": "house", "articles": "utensils", "gallery": "camera", "map": "location",
            "about": "info", "form": "calendar", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style gourmand et chaleureux : titres courts et appétissants, spécialités maison en avant, "
            "horaires et accès immédiats, CTA conviviaux (« Voir la carte », « Nos spécialités »)."
        ),
    ),
    "blog_media": ArchetypeProfile(
        id="blog_media",
        label="Blog / Média / Créateur",
        default_tab_title="Articles",
        menu_type="minimal_tab_bar",
        button_shape="Square",
        header_layout="Small",
        spacing_density="Spacious",
        inner_spacing=20,
        thumbnail_shape="Square",
        picture_hover="Opacity",
        articles_list_template="Une Story",
        home_articles_template="Une Story",
        gallery_layout="Visual Card",
        map_layout="Enriched",
        heading_font_fallback="Playfair Display",
        icon_keywords={
            "home": "house", "articles": "newspaper", "gallery": "image", "map": "location",
            "about": "info", "form": "mail", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style éditorial magazine : hiérarchie de lecture nette, accroches journalistiques, "
            "angles forts et articles structurés avec intertitres <h3>."
        ),
    ),
    "association_event": ArchetypeProfile(
        id="association_event",
        label="Association / Collectivité / Événement",
        default_tab_title="Actus",
        menu_type="bold_tab_bar",
        button_shape="Round",
        header_layout="Small",
        spacing_density="Standard",
        inner_spacing=16,
        thumbnail_shape="Rounded",
        picture_hover="Zoom in",
        articles_list_template="Checkerboard",
        home_articles_template="Une Story",
        gallery_layout="Visual Card",
        map_layout="Enriched",
        heading_font_fallback="Plus Jakarta Sans",
        icon_keywords={
            "home": "house", "articles": "calendar", "gallery": "image", "map": "location",
            "about": "info", "form": "mail", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style communautaire et accessible : mets en avant les événements, initiatives locales, "
            "informations pratiques et moyens de participer ou contacter l'équipe."
        ),
    ),
    "artisan_craft": ArchetypeProfile(
        id="artisan_craft",
        label="Artisan / Atelier / BTP",
        default_tab_title="Savoir-faire",
        menu_type="clean_tab_bar",
        button_shape="Rounded",
        header_layout="Small",
        spacing_density="Standard",
        inner_spacing=16,
        thumbnail_shape="Rounded",
        picture_hover="Zoom in",
        articles_list_template="Visual Card",
        home_articles_template="Visual Cards",
        gallery_layout="Square",
        map_layout="Enriched",
        heading_font_fallback="Plus Jakarta Sans",
        icon_keywords={
            "home": "house", "articles": "store", "gallery": "camera", "map": "location",
            "about": "info", "form": "mail", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style portfolio artisanal et rassurant : valorise le savoir-faire, les matériaux, les réalisations "
            "concrètes, les preuves de confiance (avis clients) et la prise de contact / devis."
        ),
    ),
    "hotel_tourism": ArchetypeProfile(
        id="hotel_tourism",
        label="Hôtel / Tourisme / Loisirs",
        default_tab_title="Découvrir",
        menu_type="minimal_tab_bar",
        button_shape="Square",
        header_layout="Small",
        spacing_density="Spacious",
        inner_spacing=20,
        thumbnail_shape="Square",
        picture_hover="Zoom in",
        articles_list_template="Immersive",
        home_articles_template="Slideshow",
        gallery_layout="Ratio",
        map_layout="Visual",
        heading_font_fallback="Playfair Display",
        icon_keywords={
            "home": "house", "articles": "compass", "gallery": "camera", "map": "location",
            "about": "star", "form": "calendar", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style destination épuré : visuels immersifs, atmosphère lumineuse, infos pratiques d'accès "
            "et expériences incontournables sur place."
        ),
    ),
    "local_service": ArchetypeProfile(
        id="local_service",
        label="Service local / Cabinet / Agence",
        default_tab_title="Services",
        menu_type="tab_bar",
        button_shape="Rounded",
        header_layout="Small",
        spacing_density="Standard",
        inner_spacing=16,
        thumbnail_shape="Rounded",
        picture_hover="Opacity",
        articles_list_template="Visual Card",
        home_articles_template="Visual Cards",
        gallery_layout="Square",
        map_layout="Enriched",
        heading_font_fallback="Plus Jakarta Sans",
        icon_keywords={
            "home": "house", "articles": "briefcase", "gallery": "image", "map": "phone",
            "about": "info", "form": "mail", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Style clair et professionnel : prestations structurées, promesse lisible dès le premier écran, "
            "questions fréquentes et contact rapide."
        ),
    ),
}


UIUX_LAWS_PLAYBOOK = """LOIS FONDAMENTALES UI/UX MOBILE :
- Loi de Hick : limiter les choix visibles (4–5 onglets principaux max, libellés 1 mot <= 11 car.).
- Loi de Fitts : CTA principal clair, court (verbe d'action <= 20 car.) et contrasté.
- Loi de Jakob : conventions mobiles familières (Accueil à gauche, icônes universelles, Contact/À propos prévisibles).
- Loi de Miller & Chunking : 3 à 5 éléments par bloc, paragraphes courts (2–3 lignes max par <p>), listes <ul><li> scannables.
- Proximité & Grille 8pt (Gestalt) : espacements cohérents (`Standard`/`Spacious` 16–20px, jamais de surcharge visuelle).
- Effet Von Restorff : 1 seule couleur d'accent CTA par écran, titres en gras (`:700`), contraste WCAG AA >= 4.5:1.
- Position sérielle : l'essentiel en 1er (Hero + offre phare) et en dernier (Contact / Action) sur l'accueil.
- Preuve sociale : avis clients verbatim + FAQ qui lève les objections avant la prise de contact."""


GOODBARBER_MCP_UX_RULES = f"""{UIUX_LAWS_PLAYBOOK}

RÈGLES TECHNIQUES GOODBARBER VÉRIFIÉES :
- Palette : `main.color_4` = fond des cartes/pages (`#FFFFFF` en thème clair), `main.color_2` = titres foncés, `main.color_3` = métadonnées harmonisées avec la palette.
- Navigation : icônes sémantiques `v2:*` cohérentes, jamais d'onglet anglais (« Home » -> « Accueil », « More » -> « Plus »). Éviter `floating_tab_bar` au-delà de 4 onglets.
- Contenu : zéro page vide, zéro bloc Home auto-créé en doublon, zéro `Lorem ipsum`, zéro bouton CTA vide. Toujours privilégier les vraies photos du site officiel, puis banque stock libre sans filigrane."""


def detect_site_archetype(bundle: OsintBundle, blueprint: AppBlueprint | None = None) -> str:
    """Detect the best-fitting UI/UX archetype among 7 distinct site types."""
    parts = [
        bundle.business_name,
        bundle.raw_notes or "",
        bundle.visual_mood or "",
        " ".join(s.title for s in bundle.services_detail[:8]),
        " ".join(p.title for p in bundle.portfolio_items[:6]),
        " ".join(bundle.seo_keywords[:8]),
    ]
    blob = " ".join(parts).lower()

    if any(k in blob for k in ("e-commerce", "ecommerce", "boutique en ligne", "shop", "panier", "livraison", "vente en ligne", "magasin")):
        return "ecommerce_shop"
    if any(k in blob for k in ("blog", "magazine", "média", "media", "journal", "podcast", "rédaction", "newsletter")):
        return "blog_media"
    if any(k in blob for k in ("association", "collectivité", "mairie", "commune", "club ", "festival", "concert", "théâtre", "événement")):
        return "association_event"
    if any(k in blob for k in ("restaurant", "boulangerie", "pâtisserie", "patisserie", "pizzeria", "café", "bistrot", "brasserie", "traiteur", "bar ", "glacier")):
        return "restaurant_food"
    if any(k in blob for k in ("hôtel", "hotel", "gîte", "gite", "camping", "chambre d'hôte", "tourisme", "excursion", "croisière", "location saisonnière")):
        return "hotel_tourism"
    if any(k in blob for k in ("menuiserie", "bois", "charpente", "artisan", "plombier", "électricien", "maçon", "atelier", "paysagiste", "peintre", "rénovation", "btp")):
        return "artisan_craft"

    sector = (blueprint.sector if blueprint else None) or bundle.sector_hint or "local_service"
    fallback_map = {
        "restaurant": "restaurant_food",
        "artisan_commerce": "artisan_craft",
        "hotel_tourism": "hotel_tourism",
        "culture_event": "association_event",
        "association_collectivite": "association_event",
        "local_service": "local_service",
    }
    return fallback_map.get(sector, "local_service")


def get_archetype_profile(archetype_id: str) -> ArchetypeProfile:
    return ARCHETYPE_PROFILES.get(archetype_id, ARCHETYPE_PROFILES["local_service"])


def archetype_to_direction_defaults(archetype_id: str) -> dict[str, Any]:
    prof = get_archetype_profile(archetype_id)
    return {
        "archetype": prof.id,
        "menu_type": prof.menu_type,
        "button_shape": prof.button_shape,
        "header_layout": prof.header_layout,
        "spacing_density": prof.spacing_density,
        "inner_spacing": prof.inner_spacing,
        "thumbnail_shape": prof.thumbnail_shape,
        "picture_hover": prof.picture_hover,
        "articles_list_template": prof.articles_list_template,
        "home_articles_template": prof.home_articles_template,
        "gallery_layout": prof.gallery_layout,
        "map_layout": prof.map_layout,
        "heading_font_fallback": prof.heading_font_fallback,
        "default_tab_title": prof.default_tab_title,
        "icon_keywords": dict(prof.icon_keywords),
    }


def recommend_osint_sections(bundle: OsintBundle, archetype_id: str) -> dict[str, Any]:
    """Decide which extra GoodBarber sections to build based on OSINT competitor & feature signals."""
    signals: list[str] = []
    if bundle.inspiration:
        signals.extend(bundle.inspiration.typical_site_sections)
        signals.extend(bundle.inspiration.recommendations)
        signals.extend(f.feature for f in bundle.inspiration.expected_features)
    blob = " ".join(signals).lower()

    wants_form = any(k in blob for k in ("devis", "réservation", "reservation", "rdv", "rendez-vous", "formulaire", "booking"))
    if archetype_id in ("restaurant_food", "hotel_tourism"):
        form_tab = "Réserver"
    elif archetype_id in ("artisan_craft", "local_service"):
        form_tab = "Devis"
    else:
        form_tab = "Demande"

    has_events = bool(bundle.osint_events)
    has_videos = any(
        any(host in v.url.lower() for host in ("youtube.com", "youtu.be", "vimeo.com"))
        for v in bundle.media_videos
    )
    has_separate_news = (
        len(bundle.scraped_articles) >= 2
        and (len(bundle.services_detail) + len(bundle.portfolio_items)) >= 2
    )

    return {
        "include_form": wants_form,
        "form_tab_title": form_tab,
        "include_events": has_events,
        "include_videos": has_videos,
        "include_news": has_separate_news,
    }

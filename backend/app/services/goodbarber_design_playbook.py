"""GoodBarber UI/UX Design Playbook, Universal UX Laws & OSINT Section Recommender.

Maps any business/project to one of 7 distinct mobile app archetypes (e-commerce,
restaurant/food, blog/media, association/event, artisan/craft, hotel/tourism,
local service) with universal Laws of UX and empirically verified GoodBarber MCP rules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.schemas.app_blueprint import AppBlueprint
from app.schemas.osint import OsintBundle, OsintSocial

SiteArchetype = str

# Menu order and home order per archetype. A page is only created when it gets real content
# (articles, map and about always; gallery/form/events/videos when the OSINT gives material for them).
ARCHETYPE_PAGE_ORDER: dict[str, tuple[str, ...]] = {
    "ecommerce_shop": ("articles", "gallery", "videos", "form", "events", "map", "about"),
    "restaurant_food": ("articles", "form", "gallery", "events", "videos", "map", "about"),
    "blog_media": ("articles", "videos", "events", "gallery", "about", "map", "form"),
    "association_event": ("events", "articles", "gallery", "videos", "form", "map", "about"),
    "artisan_craft": ("articles", "gallery", "form", "videos", "events", "map", "about"),
    "hotel_tourism": ("articles", "form", "gallery", "events", "videos", "map", "about"),
    "local_service": ("articles", "form", "gallery", "videos", "events", "map", "about"),
    # Town hall: what residents come for first (procedures, news, agenda, reporting an issue), then the town hall itself.
    "public_collectivity": ("articles", "news", "events", "form", "gallery", "videos", "map", "about"),
}

_MONTHS = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12,
}
_FR_DATE = re.compile(
    r"(?:(\d{1,2})(?:er)?\s*(?:au|-|–)\s*)?(\d{1,2})(?:er)?\s+(" + "|".join(_MONTHS) + r")\s+(\d{4})",
    re.IGNORECASE,
)
_NUM_DATE = re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b")
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def _event_dates(text: str) -> tuple[date, date] | None:
    try:
        if m := _ISO_DATE.search(text):
            d = date(int(m[1]), int(m[2]), int(m[3]))
            return d, d
        if m := _FR_DATE.search(text):
            month, year = _MONTHS[m[3].lower()], int(m[4])
            end = date(year, month, int(m[2]))
            return (date(year, month, int(m[1])) if m[1] else end), end
        if m := _NUM_DATE.search(text):
            d = date(int(m[3]), int(m[2]), int(m[1]))
            return d, d
    except ValueError:
        return None
    return None


def dated_events(events: list[str], today: date | None = None) -> list[tuple[date, date, str]]:
    """Events whose source text gives an explicit day, month AND year, not yet over.

    Undated events never reach the agenda: publishing them would mean inventing a date."""
    today = today or date.today()
    out = []
    for text in events:
        span = _event_dates(text)
        if span and span[1] >= today and span[0] <= span[1]:
            out.append((span[0], span[1], text))
    return sorted(out)


_SOCIAL_RANK = ("instagram", "facebook", "tiktok", "youtube", "linkedin", "x", "twitter")
_SOCIAL_DISPLAY_NAMES: dict[str, str] = {
    "instagram": "Instagram",
    "facebook": "Facebook",
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "linkedin": "LinkedIn",
    "x": "X",
    "twitter": "X",
    "pinterest": "Pinterest",
    "whatsapp": "WhatsApp",
    "threads": "Threads",
}
_YT_CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_YT_VIDEO_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|embed/|shorts/)|youtu\.be/)([A-Za-z0-9_-]{11})",
    re.IGNORECASE,
)
_VIMEO_VIDEO_RE = re.compile(r"vimeo\.com/(?:video/)?(\d+)", re.IGNORECASE)


def social_display_name(network: str) -> str:
    key = (network or "").strip().lower()
    return _SOCIAL_DISPLAY_NAMES.get(key, (network or "").strip().capitalize())


def extract_playable_video_embed(url: str) -> tuple[str, str | None] | None:
    """Return (embed_url, thumbnail_url) ONLY for actual playable YouTube/Vimeo videos.

    Rejects channel pages (/channel/, /@...), playlists, or bare youtube.com/ roots.
    """
    raw = (url or "").strip()
    if not raw.startswith(("http://", "https://")):
        return None
    m_yt = _YT_VIDEO_RE.search(raw)
    if m_yt:
        vid = m_yt.group(1)
        return f"https://www.youtube.com/embed/{vid}", f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    m_vm = _VIMEO_VIDEO_RE.search(raw)
    if m_vm:
        vid = m_vm.group(1)
        return f"https://player.vimeo.com/video/{vid}", None
    return None


def social_profiles(bundle: OsintBundle) -> list[OsintSocial]:
    """Collected social profiles with a usable https URL, sanitized and ordered by usefulness."""
    brand_tokens = {
        tok for tok in re.findall(r"[a-z0-9]{4,}", (bundle.business_name or "").lower())
        if tok not in ("sarl", "eurl", "sasu", "france", "corse")
    }
    seen: set[str] = set()
    out: list[OsintSocial] = []
    for s in bundle.social_links:
        url = (s.url or "").strip()
        net = (s.network or "").strip().lower()
        handle = (s.handle or "").strip() or None
        # Repair truncated YouTube channel URLs when the handle carries the valid 24-char UC... channel ID.
        if net == "youtube" and handle and _YT_CHANNEL_ID_RE.match(handle):
            if "/channel/" in url and handle not in url:
                url = f"https://www.youtube.com/channel/{handle}"
        if not url.startswith("https://") or url in seen:
            continue
        # Drop obviously unrelated personal Pinterest accounts found via generic search.
        if net == "pinterest" and brand_tokens:
            check_blob = f"{url} {handle or ''}".lower()
            if not any(tok in check_blob for tok in brand_tokens):
                continue
        seen.add(url)
        out.append(OsintSocial(network=s.network, url=url, handle=handle))
    rank = {n: i for i, n in enumerate(_SOCIAL_RANK)}
    return sorted(out, key=lambda s: rank.get(s.network.strip().lower(), len(rank)))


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
    "public_collectivity": ArchetypeProfile(
        id="public_collectivity",
        label="Collectivité / Mairie",
        default_tab_title="Démarches",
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
            "home": "house", "articles": "briefcase", "gallery": "image", "map": "location",
            "about": "info", "form": "mail", "events": "calendar", "videos": "video", "news": "newspaper",
        },
        editorial_guidelines=(
            "Service public local, clair et accessible (vouvoiement, phrases courtes, mots simples) : les démarches "
            "d'abord (état civil, urbanisme, inscriptions, avec ce qu'il faut apporter), puis les actualités et l'agenda "
            "de la commune, le signalement d'un problème sur l'espace public, enfin les horaires et le contact de la mairie. "
            "Les données officielles (annuaire de l'administration, INSEE) sont citées comme telles ; aucun ton commercial."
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
    name = bundle.business_name.lower()
    if re.match(r"(commune|mairie|ville|municipalit[ée])\b", name) or any(k in blob for k in (
        "hôtel de ville", "communauté de communes", "communauté d'agglomération", "conseil départemental",
        "conseil régional", "collectivité territoriale", "collectivité de corse", "intercommunal", "métropole de",
    )):
        return "public_collectivity"
    if any(k in blob for k in ("association", "collectivité", "mairie", "commune", "club ", "festival", "concert", "théâtre", "événement")):
        return "association_event"
    if any(k in blob for k in ("restaurant", "boulangerie", "pâtisserie", "patisserie", "pizzeria", "café", "bistrot", "brasserie", "traiteur", "bar ", "glacier")):
        return "restaurant_food"
    if any(k in blob for k in ("hôtel", "hotel", "gîte", "gite", "camping", "chambre d'hôte", "tourisme", "excursion", "croisière", "location saisonnière", "ferry", "ferries", "maritime", "traversée", "bateau", "navire", "compagnie")):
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
    signals: list[str] = [bundle.raw_notes or "", *bundle.faq_questions]
    signals.extend(f"{s.title} {s.description or ''}" for s in bundle.services_detail)
    if bundle.inspiration:
        signals.extend(bundle.inspiration.typical_site_sections)
        signals.extend(bundle.inspiration.recommendations)
        signals.extend(f.feature for f in bundle.inspiration.expected_features)
    blob = " ".join(signals).lower()

    wants_form = archetype_id == "public_collectivity" or any(
        k in blob for k in ("devis", "réservation", "reservation", "rdv", "rendez-vous", "formulaire", "booking")
    )
    if archetype_id == "public_collectivity":
        form_tab = "Signaler"
    elif archetype_id in ("restaurant_food", "hotel_tourism"):
        form_tab = "Réserver"
    elif archetype_id in ("artisan_craft", "local_service"):
        form_tab = "Devis"
    else:
        form_tab = "Demande"

    has_events = bool(dated_events(bundle.osint_events))
    has_videos = any(extract_playable_video_embed(v.url) is not None for v in bundle.media_videos)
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
        "include_social": bool(social_profiles(bundle)),
        "page_order": ARCHETYPE_PAGE_ORDER.get(archetype_id, ARCHETYPE_PAGE_ORDER["local_service"]),
    }


# --- Build spec written by Gemini, validated here before the engine executes it -------------------

SPEC_PAGE_TYPES = {
    "articles": "articles", "news": "articles", "portfolio": "articles", "gallery": "photo_galleries",
    "events": "events", "videos": "videos", "form": "about_page", "map": "map", "about": "about_page",
}
SPEC_DEFAULT_TITLES = {
    "articles": "Produits", "news": "Actus", "portfolio": "Réalisations", "gallery": "Galerie", "events": "Agenda",
    "videos": "Vidéos", "form": "Demande", "map": "Contact", "about": "À propos",
}
_HOME_LISTABLE = ("articles", "news", "portfolio", "gallery", "events", "videos", "map")
MAX_PAGES = 7  # beyond this the tab bar hides pages under "Plus"


def _format_author(raw: str | None) -> str:
    txt = (raw or "").strip()
    if not txt:
        return ""
    if txt.isupper() or any(w.isupper() and len(w) > 2 for w in txt.split()):
        return " ".join(w.capitalize() if w.isupper() and len(w) > 1 else w for w in txt.split())
    return txt


def review_highlight(bundle: OsintBundle) -> dict[str, str] | None:
    """The home "Avis" block from real data: highlight strong rating (>= 4.0) or positive verbatim quote."""
    rating = next((r for r in bundle.ratings if r.rating), None)
    positive_review = next(
        (r for r in bundle.reviews if r.snippet and r.snippet.strip() and (r.rating is None or r.rating >= 4.0)),
        None,
    )
    quote = (
        (bundle.best_quotes[0] if bundle.best_quotes else "")
        or (positive_review.snippet if positive_review else "")
        or ""
    ).strip()
    strong_rating = rating if (rating and rating.rating >= 4.0) else None
    if not strong_rating and not quote:
        return None
    title, proof = "Avis clients", ""
    if strong_rating:
        platform = "Google" if "google" in strong_rating.platform.lower() else strong_rating.platform
        stars = round(strong_rating.rating)
        title = f"Avis clients · {strong_rating.rating:g}/5 sur {platform}"
        count = f" · {strong_rating.count:,} avis".replace(",", "\u202f") if strong_rating.count else ""
        proof = f"{'★' * stars}{'☆' * (5 - stars)}{count}"
    elif positive_review and positive_review.rating:
        stars = round(positive_review.rating)
        proof = f"{'★' * stars}{'☆' * (5 - stars)} · {positive_review.source_name or 'Google'}"
    source = next((r for r in bundle.reviews if r.snippet and r.snippet.strip() == quote), positive_review)
    if quote:
        clean_q = quote.rstrip(" .…")
        if len(clean_q) > 140:
            clean_q = clean_q[:140].rsplit(" ", 1)[0].rstrip(" ,;:.…") + "…"
        quote = f"« {clean_q} »"
        author_label = _format_author(source.author if source else None)
        if author_label:
            quote += f" — {author_label}"
    description = "\n".join(x for x in (proof, quote) if x) or "Merci à nos clients pour leur confiance."
    link = (strong_rating.url if strong_rating else None) or (source.url if source else None) or (rating.url if rating else None) or ""
    return {"title": title, "description": description, "link": link}


def build_spec(
    plan: dict[str, Any],
    available: dict[str, bool],
    default_order: list[str],
    default_titles: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Keep only what the engine can fill with real material; fall back to the archetype order.

    Returns {"pages": [(key, title)], "home": [block keys], "cta": page key}."""
    eff_defaults = {**SPEC_DEFAULT_TITLES, **(default_titles or {})}
    raw_pages = plan.get("pages") if isinstance(plan.get("pages"), list) else []
    pages: list[tuple[str, str]] = []
    for p in raw_pages:
        key = str((p.get("key") if isinstance(p, dict) else p) or "").strip()
        if key not in SPEC_PAGE_TYPES or not available.get(key) or key in dict(pages):
            continue
        title = str(p.get("title") or "").strip() if isinstance(p, dict) else ""
        if len(title) > 14:
            first_word = title.split()[0].rstrip(",;:-")
            title = first_word if 3 <= len(first_word) <= 14 else ""
        pages.append((key, title if 2 <= len(title) <= 14 else eff_defaults[key]))
    if not pages:
        pages = [(k, eff_defaults[k]) for k in default_order if available.get(k)]
    keys = [k for k, _ in pages]
    if "articles" not in keys:
        extra = next((k for k in keys if k in ("news", "portfolio")), None)
        if extra:  # Gemini made an extra article page its main content: it becomes the main page
            pages = [("articles", t) if k == extra else (k, t) for k, t in pages]
            main_from = extra
        else:
            pages.insert(0, ("articles", eff_defaults["articles"]))
            main_from = None
    else:
        main_from = None
    for must in ("map", "about"):
        if must not in dict(pages):
            pages.append((must, eff_defaults[must]))
    while len(pages) > MAX_PAGES:  # drop the last optional page
        drop = next(i for i in range(len(pages) - 1, -1, -1) if pages[i][0] not in ("articles", "map", "about"))
        pages.pop(drop)
    used: set[str] = set()
    for i, (key, title) in enumerate(pages):  # two tabs with the same name would be ambiguous (and break the id sync)
        if title.lower() in used:
            title = eff_defaults[key] if eff_defaults[key].lower() not in used else f"{title} ({key})"[:14]
        used.add(title.lower())
        pages[i] = (key, title)
    keys = [k for k, _ in pages]

    home: list[str] = []
    for k in plan.get("home") or []:
        k = "articles" if str(k).strip() == main_from else str(k).strip()
        if k not in home and (k in ("cover", "welcome", "social") or (k == "reviews" and available.get("reviews")) or (k in keys and k in _HOME_LISTABLE)):
            home.append(k)
    if not home:
        home = ["cover", "welcome", *[k for k in keys if k in _HOME_LISTABLE and k not in ("articles", "map")], "social", "map"]
    if "welcome" not in home:
        home.insert(1 if home[:1] == ["cover"] else 0, "welcome")
    # Real proof is the app's strength: real reviews and real social accounts always reach the home.
    if available.get("reviews") and "reviews" not in home:
        home.insert(home.index("welcome") + 1, "reviews")
    if available.get("social") and "social" not in home:
        home.insert(home.index("map") if "map" in home else len(home), "social")
    if "cover" in home and "articles" in home:
        home.remove("articles")  # the cover already shows the main page

    cta = str(plan.get("cta_page") or "")
    cta = "articles" if cta == main_from else cta
    if cta not in keys or cta in ("map", "about"):
        cta = "form" if "form" in keys else keys[0]
    return {"pages": pages, "home": home, "cta": cta, "main_from": main_from}

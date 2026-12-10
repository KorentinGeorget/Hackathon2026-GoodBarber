from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx

from app.config import Settings
from app.schemas.osint import (
    CompetitorItem,
    FactItem,
    OpenDataItem,
    OsintArticle,
    OsintBundle,
    OsintExpectedFeature,
    OsintInspiration,
    OsintPhoto,
    OsintPortfolioItem,
    OsintReferenceCompany,
    OsintService,
    OsintSocial,
    OsintVideo,
    SectorType,
    SourceSnippet,
)

logger = logging.getLogger("atelier.osint")

DEMO_CATALOG: list[dict[str, str]] = [
    {
        "id": "ajaccio_restaurant",
        "title": "A Cantina di u Portu",
        "subtitle": "Restaurant méditerranéen & pêche locale — Port Tino Rossi, Ajaccio",
        "badge": "Site + Avis + Contradiction horaires",
        "sector": "restaurant",
        "city": "Ajaccio",
    },
    {
        "id": "corti_boulangerie",
        "title": "Forno di a Piazzetta",
        "subtitle": "Boulangerie artisanale au feu de bois — Centre historique, Corte",
        "badge": "Sans site web · INSEE + Open Data",
        "sector": "artisan_commerce",
        "city": "Corte",
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_demo_bundle(demo_id: str) -> OsintBundle:
    if demo_id == "ajaccio_restaurant":
        return _build_ajaccio_restaurant_bundle()
    if demo_id == "corti_boulangerie":
        return _build_corti_boulangerie_bundle()
    raise ValueError(f"Unknown demo_id: {demo_id}")


def _build_ajaccio_restaurant_bundle() -> OsintBundle:
    now = _now_iso()
    return OsintBundle(
        bundle_id="osint_ajaccio_cantina_01",
        business_name="A Cantina di u Portu",
        sector_hint="restaurant",
        city="Ajaccio",
        department="2A",
        website_url="https://acantinadiuportu-ajaccio.corsica",
        siret="84291034500018",
        has_online_presence=True,
        facts=[
            FactItem(
                id="fact_name",
                category="identity",
                field="business_name",
                label="Nom de l'établissement",
                value="A Cantina di u Portu",
                source="Site officiel + INSEE SIRENE",
                confidence=0.99,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_tagline",
                category="identity",
                field="tagline",
                label="Positionnement",
                value="Cuisine corse de la mer, pêche du golfe d'Ajaccio & vins du domaine",
                source="Site officiel (page d'accueil)",
                confidence=0.94,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_address",
                category="contact",
                field="address",
                label="Adresse",
                value="14 Quai Napoléon, Port Tino Rossi, 20000 Ajaccio",
                source="Google Business Profile",
                confidence=0.98,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_phone",
                category="contact",
                field="phone",
                label="Téléphone",
                value="+33 4 95 21 48 90",
                source="Site officiel",
                confidence=0.97,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_hours_site",
                category="contact",
                field="opening_hours",
                label="Horaires d'ouverture (Site web)",
                value="Mar–Dim : 12h00–14h30 / 19h00–22h30 (Fermé lundi)",
                source="Site officiel",
                confidence=0.82,
                origin="collected",
                status="conflicting",
            ),
            FactItem(
                id="fact_hours_gbp",
                category="contact",
                field="opening_hours_alt",
                label="Horaires d'ouverture (Google Business)",
                value="7j/7 : 12h00–15h00 / 18h30–23h00",
                source="Google Business Profile",
                confidence=0.88,
                origin="collected",
                status="conflicting",
            ),
            FactItem(
                id="fact_menu",
                category="services",
                field="signature_dishes",
                label="Spécialités phares",
                value="Linguine à la langouste du golfe, loup grillé au fenouil sauvage, fiadone au brocciu AOP",
                source="Menu PDF + Avis clients",
                confidence=0.95,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_booking",
                category="services",
                field="reservation_mode",
                label="Réservation",
                value="Réservation par téléphone ou formulaire en ligne (terrasse port très demandée)",
                source="Site officiel",
                confidence=0.90,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_instagram",
                category="communication",
                field="social_instagram",
                label="Instagram",
                value="@acantinadiuportu (4 200 abonnés, publications pêche du jour)",
                source="Instagram public",
                confidence=0.91,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_brand_color",
                category="media",
                field="brand_color_primary",
                label="Couleur dominante actuelle",
                value="#58B7DD",
                source="Analyse CSS du site officiel",
                confidence=0.85,
                origin="collected",
                status="verified",
            ),
        ],
        reviews=[
            SourceSnippet(
                source_name="Google Reviews",
                url="https://maps.google.com/?q=A+Cantina+di+u+Portu+Ajaccio",
                snippet="Vue imprenable sur le port Tino Rossi et poisson ultra frais. Par contre difficile de savoir si la terrasse est ouverte le lundi soir et le menu change selon la pêche.",
                fetched_at=now,
                rating=4.7,
            ),
            SourceSnippet(
                source_name="TripAdvisor",
                url="https://tripadvisor.fr/a-cantina-di-u-portu",
                snippet="Excellent fiadone et service chaleureux. En plein mois d'août, impossible d'avoir une table sans réserver 48h à l'avance.",
                fetched_at=now,
                rating=4.6,
            ),
            SourceSnippet(
                source_name="Google Reviews",
                url="https://maps.google.com/?q=A+Cantina+di+u+Portu+Ajaccio",
                snippet="Le réseau 4G passe mal dans la salle voûtée en pierre, ce serait top d'avoir la carte consultable même sans connexion.",
                fetched_at=now,
                rating=4.5,
            ),
        ],
        open_data_corsica=[
            OpenDataItem(
                dataset="data.corsica — Fréquentation portuaire & croisières Ajaccio",
                title="Pic d'affluence escales croisières (Mai–Octobre)",
                insight="+62% de flux piéton sur le Quai Napoléon entre 11h30 et 14h00 les jours d'escale au Port d'Ajaccio.",
                source_url="https://data.corsica/explore/dataset/frequentation-ports-corse",
            ),
            OpenDataItem(
                dataset="data.corsica — Labels & Produits AOP/IGP Corse",
                title="Valorisation circuits courts & Brocciu AOP",
                insight="Ajaccio concentre 18 producteurs labellisés Vin d'Ajaccio AOP & Brocciu AOP dans un rayon de 25 km.",
                source_url="https://data.corsica/explore/dataset/produits-terroir-corse",
            ),
        ],
        competitors=[
            CompetitorItem(
                name="U Marinaghju",
                distance_km=0.3,
                rating=4.4,
                has_app=False,
                strengths=["Terrasse sur le port", "Menu traduit en anglais/italien"],
                gap_opportunity="Aucune app mobile ni alerte pêche du jour en temps réel.",
            ),
            CompetitorItem(
                name="La Table du Golfe",
                distance_km=0.6,
                rating=4.6,
                has_app=False,
                strengths=["Carte des vins corses primée", "Réservation TheFork"],
                gap_opportunity="Dépendance aux commissions TheFork, pas de fidélité directe.",
            ),
        ],
        raw_notes="Client souhaite réduire la dépendance aux plateformes tierces et fidéliser les locaux hors saison.",
        prompt_injection_flags=[],
    )


def _build_corti_boulangerie_bundle() -> OsintBundle:
    now = _now_iso()
    return OsintBundle(
        bundle_id="osint_corti_forno_02",
        business_name="Forno di a Piazzetta",
        sector_hint="artisan_commerce",
        city="Corte",
        department="2B",
        website_url=None,
        siret="79145281900024",
        has_online_presence=False,
        facts=[
            FactItem(
                id="fact_name",
                category="identity",
                field="business_name",
                label="Nom de l'établissement",
                value="Forno di a Piazzetta",
                source="INSEE SIRENE (API Recherche Entreprises)",
                confidence=0.99,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_naf",
                category="identity",
                field="activity_naf",
                label="Activité officielle",
                value="Boulangerie et boulangerie-pâtisserie artisanale (NAF 10.71C)",
                source="INSEE SIRENE",
                confidence=0.99,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_address",
                category="contact",
                field="address",
                label="Adresse",
                value="6 Place Paoli, 20250 Corte",
                source="INSEE SIRENE + Base Adresse Nationale",
                confidence=0.97,
                origin="collected",
                status="verified",
            ),
            FactItem(
                id="fact_hours",
                category="contact",
                field="opening_hours",
                label="Horaires d'ouverture",
                value="06h30–19h30 (donnée partielle, à confirmer)",
                source="Fiche annuaire PagesJaunes",
                confidence=0.62,
                origin="collected",
                status="missing",
            ),
            FactItem(
                id="fact_specialties",
                category="services",
                field="signature_products",
                label="Produits repérés",
                value="Canistrelli à la châtaigne AOP, migliacci, pain au levain cuit au feu de bois",
                source="Avis clients locaux",
                confidence=0.88,
                origin="collected",
                status="verified",
            ),
        ],
        reviews=[
            SourceSnippet(
                source_name="Google Reviews",
                url=None,
                snippet="Meilleurs migliacci de Corte ! Par contre ils sont souvent en rupture dès 11h le samedi et on ne sait pas quand sort la prochaine fournée.",
                fetched_at=now,
                rating=4.9,
            ),
            SourceSnippet(
                source_name="Google Reviews",
                url=None,
                snippet="Super accueil pour les étudiants de l'Université de Corse, des formules midi rapides seraient géniales en précommande.",
                fetched_at=now,
                rating=4.8,
            ),
        ],
        open_data_corsica=[
            OpenDataItem(
                dataset="data.corsica — Effectifs étudiants Université de Corse Pasquale Paoli",
                title="Bassin de 5 200 étudiants à Corte (Sept–Mai)",
                insight="Forte saisonnalité inversée : flux massif étudiant de septembre à mai + randonneurs GR20 / Restonica de juin à septembre.",
                source_url="https://data.corsica/explore/dataset/effectifs-universite-corse",
            ),
            OpenDataItem(
                dataset="data.corsica — Sentiers & Randonnées Centre Corse",
                title="Départ Vallée de la Restonica & GR20",
                insight="Pic de départs matinaux entre 06h30 et 08h30 : forte demande de paniers pique-nique corses à emporter.",
                source_url="https://data.corsica/explore/dataset/sentiers-randonnee-corse",
            ),
        ],
        competitors=[
            CompetitorItem(
                name="Boulangerie du Cours Paoli",
                distance_km=0.2,
                rating=4.3,
                has_app=False,
                strengths=["Emplacement central", "Large amplitude horaire"],
                gap_opportunity="Pas de précommande click & collect ni de carte fidélité étudiante.",
            ),
        ],
        raw_notes="Artisan sans site web ni réseaux actifs. Souhaite une app simple pour annoncer les fournées et proposer la précommande.",
        prompt_injection_flags=[],
    )


def _infer_sector_from_text(text: str) -> SectorType:
    lower = text.lower()
    if any(k in lower for k in ["restaurant", "cantina", "bistrot", "pizzeria", "table", "chef", "menu"]):
        return "restaurant"
    if any(k in lower for k in ["hôtel", "hotel", "gîte", "gite", "camping", "tourisme", "plage", "bateau"]):
        return "hotel_tourism"
    if any(k in lower for k in ["festival", "musée", "musee", "concert", "théâtre", "theatre", "expo", "culture"]):
        return "culture_event"
    if any(k in lower for k in ["mairie", "commune", "association", "club", "collectivité", "collectivite"]):
        return "association_collectivite"
    if any(k in lower for k in ["boulangerie", "patisserie", "pâtisserie", "épicerie", "artisan", "boutique", "commerce", "forno"]):
        return "artisan_commerce"
    return "local_service"


async def lookup_insee_fallback(query: str) -> dict[str, Any] | None:
    """Lightweight public INSEE lookup via recherche-entreprises.api.gouv.fr."""
    clean_q = query.strip()
    if not clean_q:
        return None
    url = "https://recherche-entreprises.api.gouv.fr/search"
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(url, params={"q": clean_q, "per_page": 1})
            if resp.status_code != 200:
                return None
            data = resp.json()
            results = data.get("results") or []
            if not results:
                return None
            return results[0]
    except Exception:
        return None


async def build_bundle_from_query(
    query: str | None = None,
    url: str | None = None,
    raw_notes: str | None = None,
) -> OsintBundle:
    """Build an OsintBundle from free-form query/URL with INSEE fallback."""
    url_match = re.search(r"https?://[^\s<>\"']+", query or "", re.I)
    if not url and url_match:
        url = url_match.group(0).rstrip(".,);")
    clean_query = re.sub(r"https?://[^\s<>\"']+", "", query or "", flags=re.I).strip()
    label = (clean_query or url or "Entreprise Locale Corse").strip()
    insee = await lookup_insee_fallback(clean_query) if clean_query else None

    business_name = label
    city = "Ajaccio"
    department = "2A"
    siret: str | None = None
    address = "Corse, France"

    if insee:
        business_name = insee.get("nom_complet") or business_name
        siege = insee.get("siege") or {}
        city = siege.get("libelle_commune") or city
        postal = str(siege.get("code_postal") or "")
        if postal.startswith("202"):
            department = "2B"
        elif postal.startswith("200") or postal.startswith("201"):
            department = "2A"
        elif len(postal) >= 2:
            department = postal[:2]
        siret = siege.get("siret")
        address = siege.get("adresse") or address

    sector = _infer_sector_from_text(f"{business_name} {query or ''} {url or ''} {raw_notes or ''}")
    has_online = bool(url and url.strip())

    facts: list[FactItem] = [
        FactItem(
            id="fact_name",
            category="identity",
            field="business_name",
            label="Nom de l'établissement",
            value=business_name,
            source="INSEE SIRENE" if insee else "Saisie utilisateur",
            confidence=0.95 if insee else 0.85,
            origin="collected",
            status="verified",
        ),
        FactItem(
            id="fact_address",
            category="contact",
            field="address",
            label="Adresse",
            value=address,
            source="INSEE SIRENE" if insee else "Estimation locale",
            confidence=0.90 if insee else 0.50,
            origin="collected",
            status="verified" if insee else "missing",
        ),
    ]
    if url:
        facts.append(
            FactItem(
                id="fact_website",
                category="communication",
                field="website_url",
                label="Site web",
                value=url,
                source="URL fournie",
                confidence=0.95,
                origin="collected",
                status="verified",
            )
        )

    return OsintBundle(
        bundle_id=f"osint_{uuid4().hex[:10]}",
        business_name=business_name,
        sector_hint=sector,
        city=city,
        department=department,
        website_url=url,
        siret=siret,
        has_online_presence=has_online,
        facts=facts,
        reviews=[],
        open_data_corsica=[
            OpenDataItem(
                dataset="data.corsica — Mobilité & Tourisme Corse",
                title=f"Dynamique territoriale — {city} ({department})",
                insight="Forte variation saisonnière été/hiver : recommander une stratégie hors-ligne et un mode Saison Haute/Basse.",
                source_url="https://data.corsica/explore/",
            )
        ],
        competitors=[
            CompetitorItem(
                name=f"Acteur local concurrent ({city})",
                distance_km=0.5,
                rating=4.3,
                has_app=False,
                strengths=["Présence Google Maps", "Notoriété de quartier"],
                gap_opportunity="Aucune application mobile native ni notification push directe.",
            )
        ],
        raw_notes=raw_notes,
        prompt_injection_flags=[],
    )


_POSTAL_CITY_RE = re.compile(r"\b(\d{5})\s+([A-Za-zÀ-ÖØ-öø-ÿ' -]{2,40})")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_brandkit_payload(payload: dict[str, Any]) -> bool:
    """Detect the colleague's OSINT BrandKit schema (raw or POST /api/v1/brandkit wrapper)."""
    if not isinstance(payload, dict):
        return False
    candidate = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(candidate, dict):
        return False
    if not isinstance(candidate.get("identity"), dict):
        return False
    markers = ("branding", "contact", "brand_guidelines", "media", "services", "hours")
    return any(k in candidate for k in markers)


def _infer_city_and_dept_from_address(address: str | None) -> tuple[str, str]:
    if not address:
        return "Ajaccio", "2A"
    m = _POSTAL_CITY_RE.search(address)
    if m:
        postal, city = m.group(1), m.group(2).strip(" ,")
        if postal.startswith("202"):
            return city, "2B"
        if postal.startswith(("200", "201")):
            return city, "2A"
        return city, postal[:2]
    lower = address.lower()
    if any(k in lower for k in ("bastia", "corte", "calvi", "ile-rousse", "île-rousse", "patrimonio")):
        return address.split(",")[-1].strip() or "Corte", "2B"
    return "Ajaccio", "2A"


def normalize_brandkit_json(payload: dict[str, Any]) -> OsintBundle:
    """Convert the colleague's OSINT BrandKit JSON (raw or /api/v1/brandkit response) into OsintBundle."""
    logo_block = payload.get("logo") if isinstance(payload.get("logo"), dict) else {}
    kit = payload.get("data") if isinstance(payload.get("data"), dict) and isinstance(payload["data"].get("identity"), dict) else payload

    identity = kit.get("identity") if isinstance(kit.get("identity"), dict) else {}
    branding = kit.get("branding") if isinstance(kit.get("branding"), dict) else {}
    contact = kit.get("contact") if isinstance(kit.get("contact"), dict) else {}
    guidelines = kit.get("brand_guidelines") if isinstance(kit.get("brand_guidelines"), dict) else {}
    media = kit.get("media") if isinstance(kit.get("media"), dict) else {}
    meta = kit.get("meta") if isinstance(kit.get("meta"), dict) else {}

    business_name = (
        str(identity.get("name") or identity.get("company") or "").strip()
        or "Entreprise Locale"
    )
    address = str(contact.get("address") or "").strip() or None
    city, department = _infer_city_and_dept_from_address(address)
    website_url = str(contact.get("website") or "").strip() or None
    tagline = str(identity.get("tagline") or "").strip() or None
    description = str(identity.get("description") or "").strip() or None

    services_raw = kit.get("services") if isinstance(kit.get("services"), list) else []
    services_text_parts: list[str] = []
    services_detail: list[OsintService] = []
    for svc in services_raw:
        if isinstance(svc, dict) and svc.get("title"):
            title = str(svc["title"]).strip()
            desc = str(svc.get("description") or "").strip() or None
            price = str(svc.get("price") or "").strip() or None
            services_detail.append(OsintService(title=title, description=desc, price=price))
            services_text_parts.append(f"{title} ({desc})" if desc else title)
        elif isinstance(svc, str) and svc.strip():
            services_detail.append(OsintService(title=svc.strip()))
            services_text_parts.append(svc.strip())

    # Offers (OSINT v3: public prices & packages merged into services_detail)
    seen_service_titles = {s.title.lower() for s in services_detail}
    for offer in (kit.get("offers") if isinstance(kit.get("offers"), list) else [])[:10]:
        if isinstance(offer, dict) and offer.get("title"):
            otitle = str(offer["title"]).strip()
            if otitle and otitle.lower() not in seen_service_titles:
                seen_service_titles.add(otitle.lower())
                services_detail.append(
                    OsintService(
                        title=otitle,
                        description=str(offer.get("details") or "").strip() or None,
                        price=str(offer.get("price") or "").strip() or None,
                    )
                )
                services_text_parts.append(otitle)

    # Portfolio items (OSINT v3: flagship products/projects/dishes/events)
    portfolio_items: list[OsintPortfolioItem] = []
    for pit in (kit.get("portfolio") if isinstance(kit.get("portfolio"), list) else [])[:10]:
        if isinstance(pit, dict) and pit.get("title"):
            portfolio_items.append(
                OsintPortfolioItem(
                    title=str(pit["title"]).strip(),
                    description=str(pit.get("description") or "").strip() or None,
                    category=str(pit.get("category") or "").strip() or None,
                    url=str(pit.get("url") or "").strip() or None,
                    image_url=str(pit.get("image_url") or "").strip() or None,
                )
            )

    # Scraped articles + OSINT v3 news (press articles, events, seasonality)
    scraped_articles: list[OsintArticle] = []
    seen_art_titles: set[str] = set()
    news_raw = kit.get("news") if isinstance(kit.get("news"), dict) else {}
    for art_key in ("articles", "posts", "blog", "news", "pages"):
        raw_arts = kit.get(art_key)
        if isinstance(raw_arts, list):
            for a in raw_arts[:12]:
                if isinstance(a, dict) and (a.get("title") or a.get("name")):
                    atitle = str(a.get("title") or a.get("name")).strip()
                    if atitle.lower() in seen_art_titles:
                        continue
                    seen_art_titles.add(atitle.lower())
                    scraped_articles.append(
                        OsintArticle(
                            title=atitle,
                            summary=str(a.get("summary") or a.get("description") or "").strip() or None,
                            content=str(a.get("content") or a.get("body") or a.get("text") or "").strip() or None,
                            url=str(a.get("url") or "").strip() or None,
                            date=str(a.get("date") or a.get("published_at") or "").strip() or None,
                            image_url=str(a.get("image_url") or a.get("image") or "").strip() or None,
                        )
                    )
    for na in (news_raw.get("articles") if isinstance(news_raw.get("articles"), list) else [])[:6]:
        if isinstance(na, dict) and na.get("title"):
            atitle = str(na["title"]).strip()
            if atitle.lower() in seen_art_titles:
                continue
            seen_art_titles.add(atitle.lower())
            scraped_articles.append(
                OsintArticle(
                    title=atitle,
                    summary=str(na.get("summary") or "").strip() or None,
                    content=None,
                    url=str(na.get("url") or "").strip() or None,
                    date=str(na.get("date") or "").strip() or None,
                    image_url=None,
                )
            )
    osint_events = [str(e).strip() for e in (news_raw.get("events") or []) if str(e or "").strip()][:8]
    seasonality = [str(s).strip() for s in (news_raw.get("seasonality") or []) if str(s or "").strip()][:6]

    # Audience, visual style, review analysis, SEO (OSINT v3)
    audience_raw = kit.get("audience") if isinstance(kit.get("audience"), dict) else {}
    audience_targets = [str(x).strip() for x in (audience_raw.get("target") or []) if str(x or "").strip()][:6]
    service_area = [str(x).strip() for x in (audience_raw.get("service_area") or []) if str(x or "").strip()][:6]

    visual_raw = kit.get("visual_style") if isinstance(kit.get("visual_style"), dict) else {}
    visual_mood = str(visual_raw.get("mood") or "").strip() or None
    photo_style = str(visual_raw.get("photo_style") or "").strip() or None

    rev_analysis_raw = kit.get("review_analysis") if isinstance(kit.get("review_analysis"), dict) else {}
    review_merits = [str(x).strip() for x in (rev_analysis_raw.get("merits") or []) if str(x or "").strip()][:6]
    best_quotes: list[str] = []
    for bq in (rev_analysis_raw.get("best_quotes") if isinstance(rev_analysis_raw.get("best_quotes"), list) else [])[:4]:
        if isinstance(bq, dict) and bq.get("text"):
            best_quotes.append(str(bq["text"]).strip())
        elif isinstance(bq, str) and bq.strip():
            best_quotes.append(bq.strip())

    seo_raw = kit.get("seo") if isinstance(kit.get("seo"), dict) else {}
    seo_keywords = list(
        dict.fromkeys(
            [str(k).strip() for k in (seo_raw.get("primary_keywords") or []) if str(k or "").strip()]
            + [str(k).strip() for k in (seo_raw.get("local_keywords") or []) if str(k or "").strip()]
        )
    )[:12]
    faq_questions = [str(q).strip() for q in (seo_raw.get("questions") or []) if str(q or "").strip()][:6]

    # Inspiration & Competitors (OSINT v2 BrandKit.inspiration + legacy fallback)
    def _clean_str_list(raw: Any, limit: int = 8) -> list[str]:
        if isinstance(raw, str):
            return [raw.strip()] if raw.strip() else []
        if not isinstance(raw, list):
            return []
        out: list[str] = []
        seen: set[str] = set()
        for item in raw:
            s = str(item or "").strip()
            if s and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
                if len(out) >= limit:
                    break
        return out

    def _merge_str_lists(*lists: Any, limit: int = 8) -> list[str]:
        merged: list[str] = []
        seen: set[str] = set()
        for raw in lists:
            for s in _clean_str_list(raw, limit=limit * 2):
                if s.lower() not in seen:
                    seen.add(s.lower())
                    merged.append(s)
                    if len(merged) >= limit:
                        return merged
        return merged

    insp_raw = kit.get("inspiration") if isinstance(kit.get("inspiration"), dict) else {}
    comp_block = insp_raw.get("competition") if isinstance(insp_raw.get("competition"), dict) else {}
    best_block = insp_raw.get("best_in_sector") if isinstance(insp_raw.get("best_in_sector"), dict) else {}
    comp_insights = comp_block.get("insights") if isinstance(comp_block.get("insights"), dict) else {}
    best_insights = best_block.get("insights") if isinstance(best_block.get("insights"), dict) else {}

    global_gaps = _merge_str_lists(
        comp_insights.get("gaps_opportunities"),
        best_insights.get("gaps_opportunities"),
        limit=6,
    )

    competitors: list[CompetitorItem] = []
    raw_comps = comp_block.get("competitors") or kit.get("competitors") or kit.get("concurrents")
    if isinstance(raw_comps, list):
        for idx_c, c in enumerate(raw_comps[:8]):
            if isinstance(c, dict) and c.get("name"):
                strengths = _clean_str_list(c.get("strengths") or c.get("forces"), limit=5)
                weaknesses = _clean_str_list(c.get("weaknesses") or c.get("faiblesses"), limit=5)
                gap_val = str(c.get("gap_opportunity") or c.get("avantage") or "").strip()
                if not gap_val and weaknesses:
                    gap_val = " ; ".join(weaknesses[:2])
                if not gap_val and global_gaps:
                    gap_val = global_gaps[idx_c % len(global_gaps)]
                if not gap_val:
                    gap_val = "Aucune application mobile native identifiée."
                competitors.append(
                    CompetitorItem(
                        name=str(c["name"]).strip(),
                        distance_km=float(c["distance_km"]) if isinstance(c.get("distance_km"), (int, float)) else 1.0,
                        rating=float(c["rating"]) if isinstance(c.get("rating"), (int, float)) else 4.2,
                        has_app=bool(c.get("has_app", False)),
                        strengths=strengths,
                        gap_opportunity=gap_val,
                        website=str(c.get("website") or "").strip() or None,
                        match=str(c.get("match") or "").strip() or None,
                        positioning=str(c.get("positioning") or "").strip() or None,
                        weaknesses=weaknesses,
                        price_level=str(c.get("price_level") or "").strip() or None,
                        tone=str(c.get("tone") or "").strip() or None,
                        site_features=_clean_str_list(c.get("site_features"), limit=6),
                        standout=_clean_str_list(c.get("standout"), limit=5),
                        rating_count=int(c["rating_count"]) if isinstance(c.get("rating_count"), int) else None,
                    )
                )

    best_in_sector: list[OsintReferenceCompany] = []
    raw_best = best_block.get("companies")
    if isinstance(raw_best, list):
        for b in raw_best[:5]:
            if isinstance(b, dict) and b.get("name"):
                best_in_sector.append(
                    OsintReferenceCompany(
                        name=str(b["name"]).strip(),
                        website=str(b.get("website") or "").strip() or None,
                        positioning=str(b.get("positioning") or "").strip() or None,
                        tone=str(b.get("tone") or "").strip() or None,
                        rating=float(b["rating"]) if isinstance(b.get("rating"), (int, float)) else None,
                        standout=_clean_str_list(b.get("standout"), limit=6),
                        site_features=_clean_str_list(b.get("site_features"), limit=6),
                    )
                )

    adv_raw = insp_raw.get("advantages") if isinstance(insp_raw.get("advantages"), dict) else {}
    unique_services = _clean_str_list(adv_raw.get("unique_services"), limit=6)
    better_topics = [
        str(a.get("topic") or "").strip()
        for a in (adv_raw.get("better_than_competitors") if isinstance(adv_raw.get("better_than_competitors"), list) else [])
        if isinstance(a, dict) and a.get("topic")
    ]
    advantages_to_highlight = _merge_str_lists(adv_raw.get("to_highlight"), better_topics, limit=8)
    expected_features: list[OsintExpectedFeature] = []
    for ef in (insp_raw.get("expected_features") if isinstance(insp_raw.get("expected_features"), list) else [])[:8]:
        if isinstance(ef, dict) and ef.get("feature"):
            expected_features.append(
                OsintExpectedFeature(
                    feature=str(ef["feature"]).strip(),
                    why=str(ef.get("why") or "").strip() or None,
                    priority=str(ef.get("priority") or "").strip() or None,
                )
            )

    inspiration: OsintInspiration | None = None
    if comp_block or best_block or insp_raw.get("notes") or advantages_to_highlight or expected_features:
        summary_parts = [
            str(comp_insights.get("summary") or "").strip(),
            str(best_insights.get("summary") or "").strip(),
        ]
        summary_text = " ".join(p for p in summary_parts if p) or None
        inspiration = OsintInspiration(
            area=str(comp_block.get("area") or "").strip() or None,
            summary=summary_text,
            tone_of_voice=(
                str(best_insights.get("tone_of_voice") or comp_insights.get("tone_of_voice") or "").strip()
                or None
            ),
            price_positioning=(
                str(comp_insights.get("price_positioning") or best_insights.get("price_positioning") or "").strip()
                or None
            ),
            client_color_position=(
                str(comp_insights.get("client_color_position") or best_insights.get("client_color_position") or "").strip()
                or None
            ),
            common_services=_merge_str_lists(
                comp_insights.get("common_services"), best_insights.get("common_services"), limit=8
            ),
            services_missing_for_client=_merge_str_lists(
                comp_insights.get("services_missing_for_client"),
                best_insights.get("services_missing_for_client"),
                limit=6,
            ),
            typical_site_sections=_merge_str_lists(
                comp_insights.get("typical_site_sections"),
                best_insights.get("typical_site_sections"),
                limit=8,
            ),
            design_trends=_merge_str_lists(
                best_insights.get("design_trends"), comp_insights.get("design_trends"), limit=6
            ),
            differentiators=_merge_str_lists(
                comp_insights.get("differentiators"), best_insights.get("differentiators"), limit=6
            ),
            gaps_opportunities=global_gaps,
            recommendations=_merge_str_lists(
                best_insights.get("recommendations"), comp_insights.get("recommendations"), limit=8
            ),
            font_trends=_merge_str_lists(
                best_insights.get("font_trends"), comp_insights.get("font_trends"), limit=6
            ),
            best_in_sector=best_in_sector,
            unique_services=unique_services,
            advantages_to_highlight=advantages_to_highlight,
            expected_features=expected_features,
            notes=str(insp_raw.get("notes") or "").strip() or None,
        )

    sector_hint = _infer_sector_from_text(
        " ".join(x for x in [business_name, tagline or "", description or "", " ".join(services_text_parts)] if x)
    )

    facts: list[FactItem] = [
        FactItem(
            id="fact_name",
            category="identity",
            field="business_name",
            label="Nom de l'établissement",
            value=business_name,
            source="OSINT BrandKit",
            confidence=0.96,
            origin="collected",
            status="verified",
        )
    ]
    if tagline:
        facts.append(
            FactItem(
                id="fact_tagline",
                category="identity",
                field="tagline",
                label="Positionnement",
                value=tagline,
                source="OSINT BrandKit",
                confidence=0.92,
                origin="collected",
                status="verified",
            )
        )
    if description:
        facts.append(
            FactItem(
                id="fact_description",
                category="identity",
                field="description",
                label="Présentation",
                value=description,
                source="OSINT BrandKit",
                confidence=0.90,
                origin="collected",
                status="verified",
            )
        )
    if address:
        facts.append(
            FactItem(
                id="fact_address",
                category="contact",
                field="address",
                label="Adresse",
                value=address,
                source="OSINT BrandKit",
                confidence=0.95,
                origin="collected",
                status="verified",
            )
        )
    if contact.get("phone"):
        facts.append(
            FactItem(
                id="fact_phone",
                category="contact",
                field="phone",
                label="Téléphone",
                value=str(contact["phone"]).strip(),
                source="OSINT BrandKit",
                confidence=0.95,
                origin="collected",
                status="verified",
            )
        )
    if contact.get("email"):
        facts.append(
            FactItem(
                id="fact_email",
                category="contact",
                field="email",
                label="Email",
                value=str(contact["email"]).strip(),
                source="OSINT BrandKit",
                confidence=0.93,
                origin="collected",
                status="verified",
            )
        )
    if website_url:
        facts.append(
            FactItem(
                id="fact_website",
                category="communication",
                field="website_url",
                label="Site web",
                value=website_url,
                source="OSINT BrandKit",
                confidence=0.96,
                origin="collected",
                status="verified",
            )
        )

    hours_raw = kit.get("hours") if isinstance(kit.get("hours"), list) else []
    hour_parts: list[str] = []
    for h in hours_raw:
        if isinstance(h, dict) and h.get("day"):
            day = str(h["day"]).strip()
            op = str(h.get("open") or "").strip()
            cl = str(h.get("close") or "").strip()
            if op and cl:
                hour_parts.append(f"{day} {op}–{cl}")
            elif op:
                hour_parts.append(f"{day} {op}")
            else:
                hour_parts.append(f"{day} fermé")
    if hour_parts:
        facts.append(
            FactItem(
                id="fact_hours",
                category="contact",
                field="opening_hours",
                label="Horaires d'ouverture",
                value=" · ".join(hour_parts),
                source="OSINT BrandKit",
                confidence=0.92,
                origin="collected",
                status="verified",
            )
        )

    if services_text_parts:
        facts.append(
            FactItem(
                id="fact_services",
                category="services",
                field="signature_products",
                label="Offre & Spécialités",
                value=", ".join(services_text_parts[:10]),
                source="OSINT BrandKit",
                confidence=0.92,
                origin="collected",
                status="verified",
            )
        )

    # Brand colors & fonts measured by OSINT brand_guidelines
    role_rank = {"primary": 0, "secondary": 1, "accent": 2, "neutral": 3}
    raw_colors = guidelines.get("colors") if isinstance(guidelines.get("colors"), list) else []
    ordered_colors = sorted(
        [c for c in raw_colors if isinstance(c, dict) and isinstance(c.get("hex"), str)],
        key=lambda c: (role_rank.get(str(c.get("role") or "").lower(), 4), -float(c.get("share") or 0.0)),
    )
    brand_colors = [
        str(c["hex"]).strip().upper()
        for c in ordered_colors
        if _HEX_RE.match(str(c["hex"]).strip())
    ]
    if brand_colors:
        facts.append(
            FactItem(
                id="fact_brand_color",
                category="media",
                field="brand_color_primary",
                label="Couleur dominante détectée",
                value=brand_colors[0],
                source=f"Charte mesurée ({guidelines.get('source') or 'OSINT'})",
                confidence=0.92,
                origin="collected",
                status="verified",
            )
        )
    brand_fonts = [
        str(f).strip()
        for f in (guidelines.get("fonts") if isinstance(guidelines.get("fonts"), list) else [])
        if isinstance(f, str) and f.strip()
    ]

    # Logo: when found online, prefer public https URL; when extracted from a local photo
    # (found_online=False), prefer self-contained png_base64 over internal Docker/localhost /uploads URLs.
    if logo_block.get("found_online"):
        logo_candidates = [
            logo_block.get("url"),
            branding.get("logo_url"),
            logo_block.get("png_base64"),
        ]
    else:
        logo_candidates = [
            branding.get("logo_url") if str(branding.get("logo_url") or "").startswith("https://") else None,
            logo_block.get("png_base64"),
            logo_block.get("url"),
            branding.get("logo_png_url"),
        ]
    logo_url: str | None = None
    for cand in logo_candidates:
        if isinstance(cand, str) and cand.strip().startswith(("https://", "http://", "data:image/")):
            logo_url = cand.strip()
            break
    logo_bg = str(logo_block.get("background_hex") or branding.get("logo_background_hex") or "").strip() or None

    # Photos
    media_photos: list[OsintPhoto] = []
    for p in (media.get("photos") if isinstance(media.get("photos"), list) else []):
        if isinstance(p, dict) and isinstance(p.get("url"), str) and p["url"].strip().startswith(("https://", "http://")):
            media_photos.append(
                OsintPhoto(
                    url=p["url"].strip(),
                    description=str(p.get("description") or "").strip() or None,
                    kind=str(p.get("kind") or "").strip() or None,
                    source_url=str(p.get("source_url") or "").strip() or None,
                )
            )

    # Social links
    social_links: list[OsintSocial] = []
    social_summary: list[str] = []
    for s in (kit.get("social") if isinstance(kit.get("social"), list) else []):
        if isinstance(s, dict) and s.get("network"):
            net = str(s["network"]).strip()
            surl = str(s.get("url") or "").strip() or None
            handle = str(s.get("handle") or "").strip() or None
            social_links.append(OsintSocial(network=net, url=surl, handle=handle))
            social_summary.append(f"{net}: {handle or surl or ''}".strip(": "))
    if social_summary:
        facts.append(
            FactItem(
                id="fact_social",
                category="communication",
                field="social_instagram",
                label="Réseaux sociaux",
                value=" · ".join(social_summary[:4]),
                source="OSINT BrandKit",
                confidence=0.90,
                origin="collected",
                status="verified",
            )
        )

    # Reviews
    now = _now_iso()
    reviews: list[SourceSnippet] = []
    for r in (kit.get("reviews") if isinstance(kit.get("reviews"), list) else [])[:10]:
        if isinstance(r, dict) and r.get("text"):
            reviews.append(
                SourceSnippet(
                    source_name=str(r.get("source") or r.get("author") or "Avis OSINT"),
                    url=None,
                    snippet=str(r["text"]).strip(),
                    fetched_at=now,
                    rating=float(r["rating"]) if isinstance(r.get("rating"), (int, float)) else None,
                )
            )

    notes_parts = [str(meta.get("notes") or "").strip()]
    conflicts = meta.get("conflicts") if isinstance(meta.get("conflicts"), list) else []
    if conflicts:
        notes_parts.append("Conflits détectés : " + " ; ".join(str(c) for c in conflicts if c))
    raw_notes = " | ".join(p for p in notes_parts if p) or description

    # Media videos (OSINT v3 media.videos)
    media_videos: list[OsintVideo] = []
    raw_videos = media.get("videos") if isinstance(media.get("videos"), list) else []
    for vid in raw_videos[:5]:
        if isinstance(vid, dict) and vid.get("url"):
            vurl = str(vid["url"]).strip()
            if vurl.startswith(("http://", "https://")):
                media_videos.append(
                    OsintVideo(
                        url=vurl,
                        title=str(vid.get("title") or "").strip() or None,
                        thumbnail=str(vid.get("thumbnail") or "").strip() or None,
                        description=str(vid.get("description") or "").strip() or None,
                    )
                )

    return OsintBundle(
        bundle_id=f"osint_bk_{uuid4().hex[:8]}",
        business_name=business_name,
        sector_hint=sector_hint,
        city=city,
        department=department,
        website_url=website_url,
        siret=None,
        has_online_presence=bool(website_url or social_links or media_photos),
        facts=facts,
        reviews=reviews,
        open_data_corsica=[],
        competitors=competitors,
        raw_notes=raw_notes,
        prompt_injection_flags=[],
        logo_url=logo_url,
        logo_background_hex=logo_bg,
        brand_colors=brand_colors,
        brand_fonts=brand_fonts,
        media_photos=media_photos,
        media_videos=media_videos,
        social_links=social_links,
        services_detail=services_detail,
        scraped_articles=scraped_articles,
        portfolio_items=portfolio_items,
        osint_events=osint_events,
        seasonality=seasonality,
        audience_targets=audience_targets,
        service_area=service_area,
        visual_mood=visual_mood,
        photo_style=photo_style,
        review_merits=review_merits,
        best_quotes=best_quotes,
        seo_keywords=seo_keywords,
        faq_questions=faq_questions,
        inspiration=inspiration,
    )


async def fetch_osint_brandkit(
    settings: Settings,
    query: str | None = None,
    url: str | None = None,
    media_base64: str | None = None,
    media_mime_type: str | None = None,
) -> OsintBundle | None:
    """Call the colleague's OSINT BrandKit API (POST /api/v1/brandkit) when OSINT_API_URL is set."""
    base = settings.osint_api_url.strip().rstrip("/")
    if not base:
        return None
    text = " ".join(p for p in [(query or "").strip(), (url or "").strip()] if p)
    if not text and not media_base64:
        return None

    headers: dict[str, str] = {"Content-Type": "application/json"}
    if settings.osint_api_key.strip():
        headers["X-API-Key"] = settings.osint_api_key.strip()

    body: dict[str, Any] = {"text": text}
    if media_base64:
        body["image_base64"] = media_base64
        if media_mime_type:
            body["image_mime"] = media_mime_type

    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            resp = await client.post(f"{base}/api/v1/brandkit", json=body, headers=headers)
            if resp.status_code != 200:
                logger.warning("OSINT BrandKit API returned HTTP %s", resp.status_code)
                return None
            data = resp.json()
            if isinstance(data, dict) and is_brandkit_payload(data):
                return normalize_brandkit_json(data)
    except Exception as exc:  # noqa: BLE001
        logger.warning("OSINT BrandKit API unreachable (%s): falling back to INSEE", exc)
    return None


def normalize_arbitrary_osint_json(payload: dict[str, Any]) -> OsintBundle:
    """
    Tolerant normalizer for arbitrary OSINT JSON payloads from teammates or external scrapers.
    Extracts name, city, department, website, sector, hours, phone, address, reviews, and facts
    without ever raising a Pydantic 422 validation error.
    """
    if is_brandkit_payload(payload):
        return normalize_brandkit_json(payload)
    def _pick(d: dict[str, Any], keys: list[str], default: str | None = None) -> str | None:
        for k in keys:
            val = d.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip()
        return default

    # Unwrap common nested roots like {"business": {...}} or {"data": {...}}
    root = payload
    for wrapper in ("business", "company", "establishment", "data", "entity"):
        if isinstance(payload.get(wrapper), dict):
            root = {**payload, **payload[wrapper]}
            break

    business_name = (
        _pick(root, ["business_name", "name", "nom", "title", "company_name", "raison_sociale"])
        or "Entreprise Locale"
    )
    city = _pick(root, ["city", "ville", "commune", "location", "locality"]) or "Ajaccio"
    department = _pick(root, ["department", "departement", "dept"]) or ("2B" if "bastia" in city.lower() or "corte" in city.lower() else "2A")
    website_url = _pick(root, ["website_url", "website", "url", "site", "site_web"])
    siret = _pick(root, ["siret", "siren"])
    raw_notes = _pick(root, ["raw_notes", "notes", "description", "summary", "about"])

    sector_raw = _pick(root, ["sector_hint", "sector", "secteur", "category", "type", "activity"]) or ""
    valid_sectors = {
        "restaurant",
        "artisan_commerce",
        "hotel_tourism",
        "culture_event",
        "association_collectivite",
        "local_service",
    }
    sector_hint: SectorType = (
        sector_raw  # type: ignore[assignment]
        if sector_raw in valid_sectors
        else _infer_sector_from_text(f"{business_name} {sector_raw} {raw_notes or ''}")
    )

    facts: list[FactItem] = [
        FactItem(
            id="fact_name",
            category="identity",
            field="business_name",
            label="Nom de l'établissement",
            value=business_name,
            source="Import JSON OSINT",
            confidence=0.95,
            origin="collected",
            status="verified",
        )
    ]

    field_mappings: list[tuple[list[str], str, str, str]] = [
        (["address", "adresse", "street"], "contact", "address", "Adresse"),
        (["phone", "telephone", "tel", "phone_number"], "contact", "phone", "Téléphone"),
        (["opening_hours", "hours", "horaires"], "contact", "opening_hours", "Horaires d'ouverture"),
        (["tagline", "slogan", "pitch"], "identity", "tagline", "Positionnement"),
        (["email", "mail"], "contact", "email", "Email"),
        (["instagram", "social", "facebook"], "communication", "social_instagram", "Réseaux sociaux"),
        (["specialties", "services", "menu", "products", "produits"], "services", "signature_products", "Offre & Spécialités"),
    ]
    for keys, cat, field_name, label in field_mappings:
        val = root.get(keys[0])
        if val is None:
            for k in keys[1:]:
                if k in root and root[k] is not None:
                    val = root[k]
                    break
        if isinstance(val, list):
            val = ", ".join(str(x) for x in val if x)
        if isinstance(val, str) and val.strip():
            facts.append(
                FactItem(
                    id=f"fact_{field_name}",
                    category=cat,  # type: ignore[arg-type]
                    field=field_name,
                    label=label,
                    value=val.strip(),
                    source="Import JSON OSINT",
                    confidence=0.90,
                    origin="collected",
                    status="verified",
                )
            )

    if website_url:
        facts.append(
            FactItem(
                id="fact_website",
                category="communication",
                field="website_url",
                label="Site web",
                value=website_url,
                source="Import JSON OSINT",
                confidence=0.95,
                origin="collected",
                status="verified",
            )
        )

    # Also ingest any pre-structured facts array if present
    raw_facts = root.get("facts")
    if isinstance(raw_facts, list):
        for idx, item in enumerate(raw_facts):
            if isinstance(item, dict) and item.get("value"):
                facts.append(
                    FactItem(
                        id=str(item.get("id") or f"fact_imp_{idx}"),
                        category=item.get("category") if item.get("category") in {"identity", "contact", "services", "communication", "media"} else "services",
                        field=str(item.get("field") or f"custom_{idx}"),
                        label=str(item.get("label") or item.get("field") or f"Fait {idx + 1}"),
                        value=str(item["value"]),
                        source=str(item.get("source") or "Import JSON OSINT"),
                        confidence=float(item.get("confidence", 0.85)),
                        origin=item.get("origin") if item.get("origin") in {"collected", "generated", "validated"} else "collected",
                        status=item.get("status") if item.get("status") in {"verified", "conflicting", "missing", "draft"} else "verified",
                    )
                )

    reviews: list[SourceSnippet] = []
    raw_reviews = root.get("reviews") or root.get("avis")
    if isinstance(raw_reviews, list):
        now = _now_iso()
        for r in raw_reviews[:10]:
            if isinstance(r, str) and r.strip():
                reviews.append(
                    SourceSnippet(
                        source_name="Avis importé",
                        url=None,
                        snippet=r.strip(),
                        fetched_at=now,
                        rating=None,
                    )
                )
            elif isinstance(r, dict):
                snip = _pick(r, ["snippet", "text", "comment", "content", "avis"])
                if snip:
                    reviews.append(
                        SourceSnippet(
                            source_name=str(r.get("source_name") or r.get("source") or "Avis importé"),
                            url=r.get("url"),
                            snippet=snip,
                            fetched_at=str(r.get("fetched_at") or now),
                            rating=float(r["rating"]) if isinstance(r.get("rating"), (int, float)) else None,
                        )
                    )

    return OsintBundle(
        bundle_id=str(root.get("bundle_id") or f"osint_imp_{uuid4().hex[:8]}"),
        business_name=business_name,
        sector_hint=sector_hint,
        city=city,
        department=department,
        website_url=website_url,
        siret=siret,
        has_online_presence=bool(website_url or root.get("has_online_presence", False)),
        facts=facts,
        reviews=reviews,
        open_data_corsica=[],
        competitors=[
            CompetitorItem(
                name=f"Concurrent local ({city})",
                distance_km=0.5,
                rating=4.3,
                has_app=False,
                strengths=["Présence annuaire local"],
                gap_opportunity="Aucune application mobile native ni push direct.",
            )
        ],
        raw_notes=raw_notes,
        prompt_injection_flags=[],
    )


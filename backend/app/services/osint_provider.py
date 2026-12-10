from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx

from app.schemas.osint import (
    CompetitorItem,
    FactItem,
    OpenDataItem,
    OsintBundle,
    SectorType,
    SourceSnippet,
)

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
    label = (query or url or "Entreprise Locale Corse").strip()
    insee = await lookup_insee_fallback(query or "") if query else None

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


def normalize_arbitrary_osint_json(payload: dict[str, Any]) -> OsintBundle:
    """
    Tolerant normalizer for arbitrary OSINT JSON payloads from teammates or external scrapers.
    Extracts name, city, department, website, sector, hours, phone, address, reviews, and facts
    without ever raising a Pydantic 422 validation error.
    """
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
        open_data_corsica=[
            OpenDataItem(
                dataset="data.corsica — Mobilité & Tourisme Corse",
                title=f"Contexte territorial — {city} ({department})",
                insight="Enrichissement automatique Open Data Corsica appliqué au dossier importé.",
                source_url="https://data.corsica/explore/",
            )
        ],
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


"""Hand-written OSINT bundles used only by the tests (the former Corsican demos)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.osint import (
    CompetitorItem,
    FactItem,
    OpenDataItem,
    OsintBundle,
    SourceSnippet,
)



def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def load_brandkit_fixture(name: str) -> dict:
    """A real research file saved in backend/dossiers (research runs are quota-limited: tests replay them)."""
    import json

    from app.services.osint_provider import DOSSIERS_DIR

    return json.loads((DOSSIERS_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _build_cappai_croisiere_bundle() -> OsintBundle:
    from app.services.osint_provider import normalize_brandkit_json

    return normalize_brandkit_json(load_brandkit_fixture("cappai-croisiere-ajaccio"))


BUNDLES = {
    "ajaccio_restaurant": _build_ajaccio_restaurant_bundle,
    "corti_boulangerie": _build_corti_boulangerie_bundle,
    "cappai_croisiere": _build_cappai_croisiere_bundle,
}


def get_test_bundle(name: str) -> OsintBundle:
    return BUNDLES[name]()

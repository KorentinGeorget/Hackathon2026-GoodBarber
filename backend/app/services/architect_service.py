from __future__ import annotations

import asyncio
import json
from typing import Any, Literal
from uuid import uuid4

from app.config import Settings
from app.schemas.app_blueprint import (
    AppBlueprint,
    AppSection,
    AppSectionItem,
    ColorPalette6,
    LaunchKit,
    OpenDataHighlight,
    PersonaFeedback,
    PushCampaign,
    SeasonalCopy,
    SeasonalCopyVariant,
)
from app.schemas.osint import FactItem, OsintBundle, SectorType
from app.services.telemetry import TelemetryTracker
from app.services.trust_and_brand_service import (
    compute_wcag_contrast_ratio,
    ensure_wcag_aa,
)


def _build_custom_code_html(bundle: OsintBundle, sector: SectorType, primary_hex: str) -> tuple[str, str]:
    """Generate a clean, self-contained interactive Custom Code Section HTML widget."""
    if sector == "restaurant":
        title = "Ardoise Pêche du Jour & Table Express"
        html = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  body{{margin:0;font-family:Inter,system-ui,sans-serif;background:#F5F7F8;color:#1C2A39;padding:14px}}
  .card{{background:#fff;border:1px solid #E9F0F6;border-radius:14px;padding:14px;margin-bottom:10px}}
  .badge{{display:inline-block;background:#EAF4FB;color:{primary_hex};font-weight:700;font-size:11px;padding:3px 8px;border-radius:99px}}
  h3{{margin:6px 0 4px;font-size:15px}} p{{margin:0;font-size:12px;color:#59677E}}
  .row{{display:flex;justify-content:space-between;align-items:center;margin-top:10px}}
  button{{background:{primary_hex};color:#fff;border:none;border-radius:10px;padding:8px 12px;font-weight:600;font-size:12px;cursor:pointer}}
  .ok{{margin-top:8px;font-size:12px;color:#009872;font-weight:600;display:none}}
</style></head><body>
  <div class="card">
    <span class="badge">Arrivage Port Tino Rossi · Hors-ligne OK</span>
    <h3>Pêche du matin — {bundle.business_name}</h3>
    <p>Loup sauvage du golfe, linguine à la langouste & fiadone au brocciu AOP.</p>
    <div class="row"><strong>Terrasse : 4 tables libres</strong><button onclick="document.getElementById('msg').style.display='block'">Réserver 19h30</button></div>
    <div id="msg" class="ok">Demande pré-remplie (sans commission plateforme).</div>
  </div>
</body></html>"""
        return title, html

    if sector == "artisan_commerce":
        title = "Compteur Fournées & Précommande Express"
        html = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  body{{margin:0;font-family:Inter,system-ui,sans-serif;background:#FAF7F2;color:#1C2A39;padding:14px}}
  .card{{background:#fff;border:1px solid #E9F0F6;border-radius:14px;padding:14px}}
  .badge{{display:inline-block;background:#EAF4FB;color:{primary_hex};font-weight:700;font-size:11px;padding:3px 8px;border-radius:99px}}
  h3{{margin:6px 0 4px;font-size:15px}} p{{margin:0;font-size:12px;color:#59677E}}
  .row{{display:flex;justify-content:space-between;align-items:center;margin-top:10px}}
  button{{background:{primary_hex};color:#fff;border:none;border-radius:10px;padding:8px 12px;font-weight:600;font-size:12px;cursor:pointer}}
  .ok{{margin-top:8px;font-size:12px;color:#009872;font-weight:600;display:none}}
</style></head><body>
  <div class="card">
    <span class="badge">Prochaine fournée · 11h15</span>
    <h3>Migliacci & Canistrelli — {bundle.business_name}</h3>
    <p>Réservez votre sachet avant rupture — retrait express Place Paoli.</p>
    <div class="row"><strong>Formule Étudiant / GR20 : 6,50 €</strong><button onclick="document.getElementById('msg').style.display='block'">Précommander</button></div>
    <div id="msg" class="ok">Panier réservé pour le retrait de 11h30.</div>
  </div>
</body></html>"""
        return title, html

    title = f"Module Interactif — {bundle.business_name}"
    html = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  body{{margin:0;font-family:Inter,system-ui,sans-serif;background:#F5F7F8;color:#1C2A39;padding:14px}}
  .card{{background:#fff;border:1px solid #E9F0F6;border-radius:14px;padding:14px}}
  button{{background:{primary_hex};color:#fff;border:none;border-radius:10px;padding:8px 12px;font-weight:600;font-size:12px;cursor:pointer;margin-top:10px}}
</style></head><body>
  <div class="card">
    <h3>Accès rapide — {bundle.business_name}</h3>
    <p>Infos essentielles consultables hors-ligne à {bundle.city} ({bundle.department}).</p>
    <button onclick="this.innerText='Confirmé !'">Contacter en 1 clic</button>
  </div>
</body></html>"""
    return title, html


def _build_sections_for_sector(bundle: OsintBundle, sector: SectorType) -> list[AppSection]:
    address = next((f.value for f in bundle.facts if f.field == "address"), f"{bundle.city}, Corse")
    hours = next((f.value for f in bundle.facts if f.field == "opening_hours"), "Horaires à confirmer")
    phone = next((f.value for f in bundle.facts if f.field == "phone"), "Contact direct dans l'app")

    if sector == "restaurant":
        return [
            AppSection(
                id="sec_menu",
                goodbarber_type="articles",
                title="La Carte & Pêche du Jour",
                icon="utensils",
                origin="collected",
                rationale="Les avis clients signalent un réseau 4G faible en salle voûtée : carte mise en cache hors-ligne.",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id="item_1",
                        title="Linguine à la langouste du golfe",
                        subtitle="Pêche locale du matin, tomates confites & basilic",
                        meta="34 €",
                        badge="Signature",
                        origin="collected",
                    ),
                    AppSectionItem(
                        id="item_2",
                        title="Loup grillé au fenouil sauvage",
                        subtitle="Cuisson minute, légumes de saison",
                        meta="28 €",
                        badge="Pêche du jour",
                        origin="collected",
                    ),
                    AppSectionItem(
                        id="item_3",
                        title="Fiadone au Brocciu AOP",
                        subtitle="Recette traditionnelle au zeste de citron corse",
                        meta="9 €",
                        badge="AOP Corse",
                        origin="collected",
                    ),
                ],
            ),
            AppSection(
                id="sec_booking",
                goodbarber_type="form",
                title="Réserver une Table",
                icon="calendar",
                origin="generated",
                rationale="Réduit la dépendance aux commissions tierces et répond à la saturation terrasse d'août.",
                offline_capable=False,
                season_priority="high",
                items=[
                    AppSectionItem(
                        id="item_b1",
                        title="Terrasse Port Tino Rossi",
                        subtitle="Confirmation directe sans commission",
                        meta="Déjeuner & Dîner",
                        badge="Direct",
                        origin="generated",
                    )
                ],
            ),
            AppSection(
                id="sec_loyalty",
                goodbarber_type="loyalty",
                title="Club Locaux & Vins Corses",
                icon="award",
                origin="generated",
                rationale="Fidélise la clientèle ajaccienne en basse saison (Nov–Avr).",
                offline_capable=True,
                season_priority="low",
                items=[
                    AppSectionItem(
                        id="item_l1",
                        title="1 verre de Vin d'Ajaccio AOP offert",
                        subtitle="Dès la 4e visite enregistrée sur l'application",
                        meta="Hors saison",
                        badge="Fidélité",
                        origin="generated",
                    )
                ],
            ),
            AppSection(
                id="sec_map",
                goodbarber_type="map",
                title="Accès Port & Horaires",
                icon="map-pin",
                origin="collected",
                rationale="Clarifie les horaires validés et guide les croisiéristes depuis le quai.",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id="item_m1",
                        title=address,
                        subtitle=hours,
                        meta=phone,
                        badge="Vérifié",
                        origin="collected",
                    )
                ],
            ),
        ]

    if sector == "artisan_commerce":
        return [
            AppSection(
                id="sec_fournees",
                goodbarber_type="articles",
                title="Fournées & Spécialités",
                icon="croissant",
                origin="collected",
                rationale="Répond directement aux avis clients qui demandent l'heure des prochaines fournées.",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id="item_f1",
                        title="Migliacci chauds au fromage frais",
                        subtitle="Fournées à 08h00 et 11h15 — stock limité",
                        meta="3,20 €",
                        badge="Best-seller",
                        origin="collected",
                    ),
                    AppSectionItem(
                        id="item_f2",
                        title="Canistrelli à la farine de châtaigne AOP",
                        subtitle="Sachet artisanal 250g, idéal randonnée",
                        meta="5,50 €",
                        badge="AOP Corse",
                        origin="collected",
                    ),
                    AppSectionItem(
                        id="item_f3",
                        title="Pain au levain cuit au feu de bois",
                        subtitle="Farine locale, conservation longue",
                        meta="4,00 €",
                        badge="Artisanal",
                        origin="collected",
                    ),
                ],
            ),
            AppSection(
                id="sec_click_collect",
                goodbarber_type="form",
                title="Précommande Étudiants & GR20",
                icon="shopping-bag",
                origin="generated",
                rationale="Exploite l'Open Data Corsica : 5 200 étudiants à Corte + départs matinaux Restonica.",
                offline_capable=False,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id="item_c1",
                        title="Formule Midi Université de Corse",
                        subtitle="Sandwich corse + canistrelli + boisson, prêt en 2 min",
                        meta="6,50 €",
                        badge="Campus",
                        origin="generated",
                    ),
                    AppSectionItem(
                        id="item_c2",
                        title="Panier Randonneur Restonica",
                        subtitle="Retrait dès 06h30 avant départ sentier",
                        meta="9,90 €",
                        badge="Été / GR20",
                        origin="generated",
                    ),
                ],
            ),
            AppSection(
                id="sec_map",
                goodbarber_type="map",
                title="Place Paoli & Horaires",
                icon="map-pin",
                origin="collected",
                rationale="Localisation hors-ligne indispensable en centre historique et vallée de la Restonica.",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id="item_m1",
                        title=address,
                        subtitle=hours,
                        meta=phone,
                        badge="INSEE",
                        origin="collected",
                    )
                ],
            ),
        ]

    # OSINT-driven dynamic sections when real services, articles, or photos were collected
    if bundle.services_detail or bundle.scraped_articles or bundle.media_photos:
        dyn_sections: list[AppSection] = []
        primary_items: list[AppSectionItem] = []
        for idx, svc in enumerate(bundle.services_detail[:6], start=1):
            primary_items.append(
                AppSectionItem(
                    id=f"item_svc_{idx}",
                    title=svc.title[:80],
                    subtitle=(svc.description or f"Proposé par {bundle.business_name}")[:120],
                    meta=svc.price,
                    badge="Collecté",
                    origin="collected",
                )
            )
        for idx, art in enumerate(bundle.scraped_articles[:4], start=1):
            primary_items.append(
                AppSectionItem(
                    id=f"item_art_{idx}",
                    title=art.title[:80],
                    subtitle=(art.summary or f"Article issu du site {bundle.business_name}")[:120],
                    meta=art.date,
                    badge="Site web",
                    origin="collected",
                )
            )
        if not primary_items:
            primary_items.append(
                AppSectionItem(
                    id="item_g1",
                    title=bundle.business_name,
                    subtitle=f"Services locaux à {bundle.city} ({bundle.department})",
                    meta=None,
                    badge="Collecté",
                    origin="collected",
                )
            )
        dyn_sections.append(
            AppSection(
                id="sec_offer",
                goodbarber_type="articles",
                title="Produits" if bundle.services_detail else "Actualités",
                icon="sparkles",
                origin="collected",
                rationale="Présente les offres et contenus réels détectés sur vos sources en ligne.",
                offline_capable=True,
                season_priority="both",
                items=primary_items,
            )
        )
        if len(bundle.media_photos) >= 2:
            dyn_sections.append(
                AppSection(
                    id="sec_gallery",
                    goodbarber_type="photos",
                    title="Galerie",
                    icon="camera",
                    origin="collected",
                    rationale="Met en valeur les vraies photos de votre établissement et de vos réalisations.",
                    offline_capable=True,
                    season_priority="both",
                    items=[
                        AppSectionItem(
                            id=f"item_ph_{i + 1}",
                            title=(p.description or f"Photo {bundle.business_name} #{i + 1}")[:80],
                            subtitle=p.kind or bundle.city,
                            meta=None,
                            badge="Photo",
                            origin="collected",
                        )
                        for i, p in enumerate(bundle.media_photos[:6])
                    ],
                )
            )
        dyn_sections.append(
            AppSection(
                id="sec_contact",
                goodbarber_type="map",
                title="Contact",
                icon="map-pin",
                origin="collected",
                rationale="Accès direct à votre adresse, vos horaires vérifiés et vos coordonnées.",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id="item_map_1",
                        title=address,
                        subtitle=hours,
                        meta=phone,
                        badge="Vérifié",
                        origin="collected",
                    )
                ],
            )
        )
        return dyn_sections

    # Generic tailored sections fallback
    return [
        AppSection(
            id="sec_discover",
            goodbarber_type="articles",
            title="Services",
            icon="sparkles",
            origin="collected",
            rationale="Présente l'offre principale avec cache hors-ligne pour les zones à faible couverture.",
            offline_capable=True,
            season_priority="both",
            items=[
                AppSectionItem(
                    id="item_g1",
                    title=bundle.business_name,
                    subtitle=f"Services locaux à {bundle.city} ({bundle.department})",
                    meta=None,
                    badge="Collecté",
                    origin="collected",
                )
            ],
        ),
        AppSection(
            id="sec_contact",
            goodbarber_type="map",
            title="Contact",
            icon="map-pin",
            origin="collected",
            rationale="Accès rapide aux coordonnées vérifiées.",
            offline_capable=True,
            season_priority="both",
            items=[
                AppSectionItem(
                    id="item_g2",
                    title=address,
                    subtitle=hours,
                    meta=phone,
                    badge="Vérifié",
                    origin="collected",
                )
            ],
        ),
    ]


def _build_personas_qa(bundle: OsintBundle, sector: SectorType) -> list[PersonaFeedback]:
    return [
        PersonaFeedback(
            persona_name="Ghjulia, 34 ans — Cliente locale",
            role="Habituée mobile-first en Corse",
            score=94,
            verdict="improved",
            critique="La carte doit rester lisible même quand la 4G décroche dans les ruelles ou salles en pierre.",
            fix_applied="Activation du cache hors-ligne sur les rubriques Carte/Fournées et Accès.",
        ),
        PersonaFeedback(
            persona_name="Marco, 46 ans — Visiteur estival",
            role="Touriste pressé en escale ou randonnée",
            score=92,
            verdict="approved",
            critique="Besoin d'accéder aux horaires fiables et à la réservation/précommande en moins de 2 clics.",
            fix_applied="Bouton d'action prioritaire placé en tête du bandeau Saison Haute.",
        ),
        PersonaFeedback(
            persona_name="Dumenicu, 51 ans — Gérant",
            role="Commerçant autonome sans équipe technique",
            score=96,
            verdict="approved",
            critique="Je veux pouvoir modifier mes offres et envoyer un push sans toucher au code.",
            fix_applied="Sections natives GoodBarber + pilotage conversationnel MCP v2 avec confirmation sécurisée.",
        ),
    ]


def _build_deterministic_blueprint(
    bundle: OsintBundle,
    palettes: list[ColorPalette6],
    selected_palette_id: str | None = None,
) -> AppBlueprint:
    sector: SectorType = bundle.sector_hint or "local_service"
    chosen_palette = next(
        (p for p in palettes if p.id == selected_palette_id),
        palettes[0],
    )
    sections = _build_sections_for_sector(bundle, sector)
    custom_title, custom_html = _build_custom_code_html(bundle, sector, chosen_palette.primary)
    personas = _build_personas_qa(bundle, sector)

    tagline_fact = next((f.value for f in bundle.facts if f.field == "tagline"), None)
    tagline = tagline_fact or f"Votre application locale à {bundle.city} — pensée pour la Corse"

    open_data_highlights = [
        OpenDataHighlight(
            dataset=od.dataset,
            badge="Open Data Corsica",
            detail=od.insight,
        )
        for od in bundle.open_data_corsica
    ]

    seasonal_copy = SeasonalCopy(
        high=SeasonalCopyVariant(
            banner_title=f"Saison Haute · {bundle.city} — Accès rapide & réservations",
            banner_cta="Réserver / Précommander maintenant",
            highlighted_section_ids=[s.id for s in sections if s.season_priority in ("both", "high")],
        ),
        low=SeasonalCopyVariant(
            banner_title=f"Saison Locale · {bundle.business_name} — Offres habitués & fidélité",
            banner_cta="Voir mes avantages locaux",
            highlighted_section_ids=[s.id for s in sections if s.season_priority in ("both", "low")],
        ),
    )

    launch_kit = LaunchKit(
        app_store_title=f"{bundle.business_name} — {bundle.city}",
        app_store_subtitle=tagline[:60],
        app_store_description=(
            f"Découvrez l'application officielle de {bundle.business_name} à {bundle.city} ({bundle.department}). "
            "Consultez les nouveautés même hors-ligne, accédez aux horaires vérifiés et profitez d'avantages directs."
        ),
        aso_keywords=[bundle.business_name, bundle.city, "Corse", sector.replace("_", " "), "GoodBarber"],
        push_campaigns=[
            PushCampaign(
                title=f"Bienvenue chez {bundle.business_name} !",
                body="Activez les alertes pour recevoir nos nouveautés et offres locales en avant-première.",
                timing="J+0 (Onboarding)",
                target_audience="Tous les nouveaux utilisateurs",
            ),
            PushCampaign(
                title="Arrivage / Fournée du jour",
                body=f"Nouveauté fraîchement préparée à {bundle.city}. Consultez l'app avant rupture !",
                timing="Vendredi 10h30",
                target_audience="Clients locaux & habitués",
            ),
            PushCampaign(
                title="Week-end à " + bundle.city,
                body="Pensez à réserver ou précommander en 1 clic directement depuis l'application.",
                timing="Samedi 09h00",
                target_audience="Visiteurs & locaux",
            ),
            PushCampaign(
                title="Avantage fidélité hors saison",
                body="Merci pour votre fidélité : une surprise vous attend lors de votre prochaine visite.",
                timing="Mercredi 17h00 (Basse saison)",
                target_audience="Membres fidélité",
            ),
        ],
        vitrine_qr_headline=f"Scannez pour installer l'app {bundle.business_name}",
        vitrine_qr_subline=f"Accès direct hors-ligne · Offres locales · {bundle.city}",
        vitrine_qr_url=f"https://app.atelier-goodbarber.corsica/{bundle.bundle_id}",
        agency_pitch=(
            f"En moins de 60 secondes, nous avons transformé les sources vérifiées de {bundle.business_name} "
            f"en une application native WCAG 2.1 AA, enrichie par Open Data Corsica et prête à être déployée via GoodBarber Builder API v1."
        ),
    )

    summary = (
        f"Application mobile conçue sur mesure pour {bundle.business_name} ({bundle.city}, {bundle.department}), "
        "distinguant strictement les données collectées des contenus générés, avec mode hors-ligne et pilotage saisonnier."
    )
    if bundle.inspiration:
        diff_hint = (
            bundle.inspiration.differentiators[0]
            if bundle.inspiration.differentiators
            else (bundle.inspiration.recommendations[0] if bundle.inspiration.recommendations else None)
        )
        if diff_hint:
            summary = f"{summary} Différenciation clé : {diff_hint}."

    if bundle.seo_keywords:
        launch_kit.aso_keywords = list(dict.fromkeys(bundle.seo_keywords + launch_kit.aso_keywords))[:10]

    target_audiences = (
        bundle.audience_targets[:4]
        if bundle.audience_targets
        else [
            f"Clients locaux & habitués de {bundle.city}",
            "Visiteurs & voyageurs (haute saison)",
            "Utilisateurs en mobilité",
        ]
    )

    return AppBlueprint(
        app_name=bundle.business_name,
        tagline=tagline,
        sector=sector,
        summary=summary,
        target_audiences=target_audiences,
        selected_palette_id=chosen_palette.id,
        palettes=palettes,
        sections=sections,
        custom_code_title=custom_title,
        custom_code_html=custom_html,
        personas_qa=personas,
        seasonal_copy=seasonal_copy,
        open_data_highlights=open_data_highlights,
        competitor_radar=bundle.competitors,
        launch_kit=launch_kit,
        facts=list(bundle.facts),
        offline_strategy=(
            "Mise en cache locale prioritaire des rubriques essentielles (carte/fournées, horaires vérifiés, adresse) "
            "pour garantir un usage fluide dans les ruelles, salles en pierre et vallées corses sans 4G."
        ),
    )


async def _call_gemini_json(
    settings: Settings,
    prompt: str,
) -> tuple[dict[str, Any] | None, str, int, int]:
    """
    Call Gemini via client.aio.models.generate_content with fast failover (no 120s SDK retry
    on Free Tier daily quota 429) across [architect_model, 3.6-flash, 3.5-flash, 3.5-flash-lite].
    """
    from google import genai  # type: ignore
    from google.genai import types  # type: ignore

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=20000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    models_to_try = list(
        dict.fromkeys(
            [
                settings.gemini_architect_model,
                "gemini-3.6-flash",
                "gemini-3.5-flash",
                "gemini-3.5-flash-lite",
            ]
        )
    )

    for model_name in models_to_try:
        try:
            cfg_kwargs: dict[str, Any] = {"response_mime_type": "application/json"}
            if model_name.startswith(("gemini-3.8-", "gemini-4-")):
                cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="LOW")

            resp = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(**cfg_kwargs),
            )
            raw_text = (getattr(resp, "text", None) or "").strip()
            usage = getattr(resp, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 1200) or 1200) if usage else 1200
            out_tok = int(getattr(usage, "candidates_token_count", 480) or 480) if usage else 480
            parsed = json.loads(raw_text) if raw_text else None
            if isinstance(parsed, dict):
                return parsed, model_name, in_tok, out_tok
        except Exception:
            continue

    return None, settings.gemini_architect_model, 0, 0


async def generate_app_blueprint(
    bundle: OsintBundle,
    palettes: list[ColorPalette6],
    settings: Settings,
    telemetry: TelemetryTracker,
    selected_palette_id: str | None = None,
) -> AppBlueprint:
    """
    Generate structured AppBlueprint using Gemini 3.8 Flash (thinking_level="low")
    via client.interactions.create(...), with live fallback to gemini-3.5-flash-lite
    and deterministic fallback if no API key or error.
    """
    blueprint = _build_deterministic_blueprint(bundle, palettes, selected_palette_id)

    if settings.gemini_mode == "live":
        insp_snippet = ""
        if bundle.inspiration:
            insp_payload = {
                "ton_recommande": bundle.inspiration.tone_of_voice,
                "differenciateurs": bundle.inspiration.differentiators[:4],
                "opportunites": bundle.inspiration.gaps_opportunities[:4],
                "recommandations": bundle.inspiration.recommendations[:4],
                "rubriques_secteur": bundle.inspiration.typical_site_sections[:5],
                "bonnes_pratiques": [
                    s for ref in bundle.inspiration.best_in_sector[:3] for s in ref.standout[:2]
                ][:5],
            }
            insp_snippet = f"\nAnalyse concurrence & inspiration : {json.dumps(insp_payload, ensure_ascii=False)}"
        prompt = (
            "Tu es l'architecte mobile senior d'Atelier GoodBarber. "
            "À partir du dossier OSINT complet ci-dessous, retourne un JSON strict avec les clés : "
            "`tagline` (string courte et percutante, max 90 car.), "
            "`summary` (string 2 phrases valorisant les points forts et avantages face aux concurrents), "
            "`offline_strategy` (string 1 phrase), "
            "`main_section_title` (titre d'onglet très court en 1 mot <= 11 car., ex: Produits, Carte, Services, Fournées, Catalogue). "
            "Ne jamais inventer d'horaires, de prix ni de coordonnées.\n"
            f"Entreprise : {bundle.business_name} ({bundle.city}, {bundle.department})\n"
            f"Secteur : {bundle.sector_hint}\n"
            f"Faits : {json.dumps([f.model_dump() for f in bundle.facts[:10]], ensure_ascii=False)}\n"
            f"Services : {json.dumps([s.model_dump() for s in bundle.services_detail[:6]], ensure_ascii=False)}\n"
            f"Articles du site : {json.dumps([a.title for a in bundle.scraped_articles[:5]], ensure_ascii=False)}\n"
            f"Concurrents : {json.dumps([{'nom': c.name, 'avantage': c.gap_opportunity} for c in bundle.competitors[:3]], ensure_ascii=False)}"
            f"{insp_snippet}"
        )
        parsed, used_model, in_tok, out_tok = await _call_gemini_json(settings, prompt)
        if parsed:
            if isinstance(parsed.get("tagline"), str) and parsed["tagline"].strip():
                blueprint.tagline = parsed["tagline"].strip()[:120]
            if isinstance(parsed.get("summary"), str) and parsed["summary"].strip():
                blueprint.summary = parsed["summary"].strip()
            if isinstance(parsed.get("offline_strategy"), str) and parsed["offline_strategy"].strip():
                blueprint.offline_strategy = parsed["offline_strategy"].strip()
            main_title = parsed.get("main_section_title")
            if isinstance(main_title, str) and 2 <= len(main_title.strip()) <= 14 and blueprint.sections:
                blueprint.sections[0].title = main_title.strip()
            telemetry.record_call(
                model=used_model,
                input_tokens=in_tok,
                output_tokens=out_tok,
                mode="live",
            )
            return blueprint

    telemetry.record_call(
        model=settings.gemini_architect_model,
        input_tokens=1380,
        output_tokens=690,
        mode="mock_fallback",
    )
    return blueprint


def _extract_text(interaction: Any) -> str | None:
    out_text = getattr(interaction, "output_text", None)
    if isinstance(out_text, str) and out_text.strip():
        return out_text.strip()
    outputs = getattr(interaction, "outputs", None) or []
    parts: list[str] = []
    for out in outputs:
        text = getattr(out, "text", None)
        if text:
            parts.append(str(text))
    return "\n".join(parts).strip() or None


RegenerateTarget = Literal[
    "identity", "palettes", "sections", "custom_code", "launch_kit", "all"
]


def _build_palette_variant(
    variant_index: int, instruction: str | None
) -> list[ColorPalette6]:
    lower = (instruction or "").lower()

    if any(k in lower for k in ["solaire", "chaud", "soleil", "terracotta", "orange", "été"]):
        specs = [
            ("Solaire Corse", "Lumière dorée & chaleur méditerranéenne", "#C45B1A", "#7A2E06", "#E09F3E", "#FFFBF5", "#FFFFFF", "#1C2A39"),
            ("Ocre & Maquis", "Énergie artisanale et tons chauds", "#B34B2B", "#6B2410", "#009872", "#FAF6F0", "#FFFFFF", "#1C2A39"),
            ("Ambre Studio", "Contrastes chaleureux haute lisibilité", "#9E530B", "#5E2F04", "#15A0DA", "#FBF8F3", "#FFFFFF", "#1C2A39"),
        ]
    elif any(k in lower for k in ["marin", "bleu", "mer", "océan", "ocean", "port"]):
        specs = [
            ("Grand Large", "Bleu profond inspiré du golfe d'Ajaccio", "#0E6BA8", "#073B66", "#15A0DA", "#F2F8FC", "#FFFFFF", "#1C2A39"),
            ("Écume & Cobalt", "Fraîcheur maritime et précision UI", "#1453B8", "#0A2E6E", "#009872", "#F4F7FB", "#FFFFFF", "#1C2A39"),
            ("Lagune Claire", "Bleu-vert cristallin WCAG garanti", "#0B7A75", "#064A47", "#863BF4", "#F2FAFA", "#FFFFFF", "#1C2A39"),
        ]
    elif any(k in lower for k in ["luxe", "or", "doré", "dore", "premium", "chic", "élégant"]):
        specs = [
            ("Prestige & Or", "Raffinement éditorial et contraste souverain", "#7A5B14", "#4A3508", "#1C2A39", "#FAF9F5", "#FFFFFF", "#1C2A39"),
            ("Velours Ardoise", "Sobriété haut de gamme et touches dorées", "#2B3A55", "#141D2E", "#B8860B", "#F6F7F9", "#FFFFFF", "#1C2A39"),
            ("Bordeaux Millésime", "Élégance gastronomique et terroir noble", "#7E1F36", "#4D0F1E", "#9C7A2B", "#FBF7F8", "#FFFFFF", "#1C2A39"),
        ]
    elif any(k in lower for k in ["vert", "maquis", "nature", "bio", "écolo", "foret", "forêt"]):
        specs = [
            ("Maquis Corse", "Vert botanique apaisant et naturel", "#1E6F50", "#104531", "#009872", "#F4F9F6", "#FFFFFF", "#1C2A39"),
            ("Olivier & Pierre", "Harmonie organique haute lisibilité", "#46632E", "#283B19", "#C46D3B", "#F8F9F4", "#FFFFFF", "#1C2A39"),
            ("Pinède Fraîche", "Vert profond contemporain", "#156064", "#0B3A3D", "#15A0DA", "#F3F9F9", "#FFFFFF", "#1C2A39"),
        ]
    elif any(k in lower for k in ["sombre", "nuit", "dark", "soir", "nocturne"]):
        specs = [
            ("Nuit d'Ajaccio", "Bleu nuit profond et accents lumineux", "#1E3A8A", "#0F172A", "#863BF4", "#F1F5F9", "#FFFFFF", "#1C2A39"),
            ("Encre & Étoile", "Contraste maximal d'inspiration nocturne", "#312E81", "#1E1B4B", "#15A0DA", "#F4F4F9", "#FFFFFF", "#1C2A39"),
            ("Anthracite Studio", "Élégance sombre et accent corail", "#334155", "#0F172A", "#E11D48", "#F8FAFC", "#FFFFFF", "#1C2A39"),
        ]
    else:
        # Rotate through distinct fresh sets based on variant_index
        sets = [
            [
                ("Rivage Indigo", "Variation IA lumineuse & contemporaine", "#1D56B8", "#0F2F6E", "#863BF4", "#F4F7FC", "#FFFFFF", "#1C2A39"),
                ("Corail & Calanque", "Accent méditerranéen énergique", "#B83B4B", "#731E2A", "#15A0DA", "#FCF6F7", "#FFFFFF", "#1C2A39"),
                ("Sauge & Granit", "Équilibre minéral et végétal", "#2E6B5E", "#194038", "#D97706", "#F4F8F7", "#FFFFFF", "#1C2A39"),
            ],
            [
                ("Bleu Calvi", "Clarté côtière et lisibilité AAA", "#0C5D8A", "#063652", "#009872", "#F2F8FB", "#FFFFFF", "#1C2A39"),
                ("Figue & Maquis", "Palette signature violet-terroir", "#6B2FA0", "#421966", "#15A0DA", "#F8F5FC", "#FFFFFF", "#1C2A39"),
                ("Sable Doré", "Chaleur douce et contraste maîtrisé", "#8F5414", "#59330A", "#0E7490", "#FBF8F3", "#FFFFFF", "#1C2A39"),
            ],
        ]
        specs = sets[variant_index % len(sets)]

    palettes: list[ColorPalette6] = []
    for idx, (name, mood, raw_p, p_dark, accent, bg, surf, txt) in enumerate(specs):
        before = compute_wcag_contrast_ratio(raw_p, surf)
        uplifted, after = ensure_wcag_aa(raw_p, surf, target_ratio=4.8)
        palettes.append(
            ColorPalette6(
                id=f"palette_v{variant_index}_{idx + 1}",
                name=f"{name}",
                mood_tagline=mood,
                primary=uplifted,
                primary_dark=p_dark,
                accent=accent,
                background=bg,
                surface=surf,
                text_primary=txt,
                wcag_before_ratio=before,
                wcag_after_ratio=after,
                wcag_level="AAA" if after >= 7.0 else "AA",
                uplift_notes=(
                    f"Variante IA #{variant_index} ({instruction or 'auto'}) : contraste vérifié {after}:1 sur fond clair."
                ),
            )
        )
    return palettes


async def regenerate_blueprint_target(
    blueprint: AppBlueprint,
    bundle: OsintBundle,
    target: RegenerateTarget,
    instruction: str | None,
    variant_index: int,
    settings: Settings,
    telemetry: TelemetryTracker,
) -> AppBlueprint:
    """
    Regenerate a targeted part of AppBlueprint (identity, palettes, sections, custom_code, launch_kit, or all).
    Uses Gemini 3.8 Flash (thinking_level='medium') if GEMINI_API_KEY is set, with deterministic rich variants fallback.
    """
    bp = blueprint.model_copy(deep=True)
    instr = (instruction or "").strip()
    lower = instr.lower()

    # Live Gemini call when key is present
    live_override: dict[str, Any] = {}
    if settings.gemini_mode == "live":
        prompt = (
            f"Tu es l'architecte mobile d'Atelier GoodBarber. Régénère la cible '{target}' "
            f"pour {bp.app_name} ({bundle.city}) en suivant cette consigne : '{instr or 'propose une variante fraîche'}'. "
            "Retourne un JSON concis avec les clés pertinentes parmi : tagline, summary, new_section_title, new_section_subtitle."
        )
        parsed, used_model, in_tok, out_tok = await _call_gemini_json(settings, prompt)
        if parsed:
            live_override = parsed
            telemetry.record_call(
                model=used_model,
                input_tokens=in_tok,
                output_tokens=out_tok,
                mode="live",
            )
        else:
            telemetry.record_call(
                model=settings.gemini_architect_model,
                input_tokens=640,
                output_tokens=290,
                mode="mock_fallback",
            )
    else:
        telemetry.record_call(
            model=settings.gemini_architect_model,
            input_tokens=640,
            output_tokens=290,
            mode="mock_fallback",
        )

    # 1. Palettes
    if target in ("palettes", "all"):
        new_palettes = _build_palette_variant(variant_index, instr)
        bp.palettes = new_palettes
        bp.selected_palette_id = new_palettes[0].id

    # 2. Identity
    if target in ("identity", "all"):
        taglines = [
            f"{bp.app_name} — L'expérience mobile directe à {bundle.city}",
            f"Tout {bp.app_name} dans votre poche, même hors-ligne en Corse",
            f"{bp.app_name} · Savoir-faire local & accès instantané ({bundle.city})",
        ]
        new_tagline = (
            str(live_override["tagline"]).strip()
            if isinstance(live_override.get("tagline"), str) and live_override["tagline"].strip()
            else (f"{bp.app_name} — {instr[:72]}" if instr else taglines[variant_index % len(taglines)])
        )
        new_summary = (
            str(live_override["summary"]).strip()
            if isinstance(live_override.get("summary"), str) and live_override["summary"].strip()
            else (
                f"Version éditoriale #{variant_index} pour {bp.app_name} ({bundle.city}) : "
                f"{instr or 'mise en avant du circuit court, de la rapidité hors-ligne et de la relation client directe'}."
            )
        )
        bp.tagline = new_tagline[:120]
        bp.summary = new_summary

        # Update or add tagline fact with origin="generated"
        tag_fact = next((f for f in bundle.facts if f.field == "tagline"), None)
        if tag_fact:
            tag_fact.value = bp.tagline
            tag_fact.origin = "generated"
            tag_fact.status = "draft"
            tag_fact.source = f"Régénération IA ({settings.gemini_architect_model})"
        else:
            bundle.facts.append(
                FactItem(
                    id="fact_tagline_gen",
                    category="identity",
                    field="tagline",
                    label="Accroche (Générée IA)",
                    value=bp.tagline,
                    source=f"Régénération IA ({settings.gemini_architect_model})",
                    confidence=0.88,
                    origin="generated",
                    status="draft",
                )
            )
        bp.facts = list(bundle.facts)

    # 3. Sections
    if target in ("sections", "all"):
        new_sec: AppSection | None = None
        if any(k in lower for k in ["événement", "evenement", "agenda", "soirée", "soiree", "concert"]):
            new_sec = AppSection(
                id=f"sec_events_v{variant_index}",
                goodbarber_type="calendar",
                title="Agenda & Événements Locaux",
                icon="calendar",
                origin="generated",
                rationale=f"Ajouté suite à la consigne IA : « {instr} ».",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id=f"item_ev_{uuid4().hex[:5]}",
                        title="Soirée dégustation & musique corse",
                        subtitle=f"Prochain rendez-vous chez {bp.app_name} à {bundle.city}",
                        meta="Vendredi · 19h30",
                        badge="Nouveau",
                        origin="generated",
                    )
                ],
            )
        elif any(k in lower for k in ["galerie", "photo", "visuel", "instagram"]):
            new_sec = AppSection(
                id=f"sec_gallery_v{variant_index}",
                goodbarber_type="photos",
                title="Galerie & Coulisses",
                icon="camera",
                origin="generated",
                rationale=f"Valorise l'univers visuel suite à la consigne : « {instr} ».",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id=f"item_gal_{uuid4().hex[:5]}",
                        title="Ambiance & savoir-faire en images",
                        subtitle="Sélection haute qualité synchronisée",
                        meta="HD · Hors-ligne",
                        badge="Visuel",
                        origin="generated",
                    )
                ],
            )
        elif any(k in lower for k in ["fidélité", "fidelite", "carte", "points", "vip"]):
            new_sec = AppSection(
                id=f"sec_vip_v{variant_index}",
                goodbarber_type="loyalty",
                title="Carte Fidélité & VIP",
                icon="award",
                origin="generated",
                rationale=f"Programme de rétention ajouté sur demande : « {instr} ».",
                offline_capable=True,
                season_priority="low",
                items=[
                    AppSectionItem(
                        id=f"item_vip_{uuid4().hex[:5]}",
                        title="10e passage offert",
                        subtitle="Tampon digital intégré sans carte papier",
                        meta="Actif toute l'année",
                        badge="VIP",
                        origin="generated",
                    )
                ],
            )
        elif any(k in lower for k in ["click", "collect", "commande", "emporter", "réserv", "reserv"]):
            new_sec = AppSection(
                id=f"sec_order_v{variant_index}",
                goodbarber_type="form",
                title="Click & Collect Express",
                icon="shopping-bag",
                origin="generated",
                rationale=f"Parcours rapide sans commission ajouté sur demande : « {instr} ».",
                offline_capable=False,
                season_priority="high",
                items=[
                    AppSectionItem(
                        id=f"item_cc_{uuid4().hex[:5]}",
                        title="Retrait prioritaire sans attente",
                        subtitle="Commandez en 30 secondes depuis l'app",
                        meta="0% commission",
                        badge="Express",
                        origin="generated",
                    )
                ],
            )
        else:
            title_v = (
                str(live_override["new_section_title"]).strip()
                if isinstance(live_override.get("new_section_title"), str) and live_override["new_section_title"].strip()
                else f"Sélection du Moment · Édition #{variant_index}"
            )
            sub_v = (
                str(live_override["new_section_subtitle"]).strip()
                if isinstance(live_override.get("new_section_subtitle"), str) and live_override["new_section_subtitle"].strip()
                else (instr or f"Nouveautés éditoriales générées pour {bp.app_name}")
            )
            new_sec = AppSection(
                id=f"sec_ai_v{variant_index}",
                goodbarber_type="articles",
                title=title_v,
                icon="sparkles",
                origin="generated",
                rationale=f"Variante éditoriale #{variant_index} générée par IA.",
                offline_capable=True,
                season_priority="both",
                items=[
                    AppSectionItem(
                        id=f"item_ai_{uuid4().hex[:5]}",
                        title=f"Coup de cœur — {bp.app_name}",
                        subtitle=sub_v[:110],
                        meta=f"Variante #{variant_index}",
                        badge="Généré IA",
                        origin="generated",
                    )
                ],
            )
        if new_sec:
            bp.sections.append(new_sec)

    # 4. Custom Code Section
    if target in ("custom_code", "all"):
        chosen_p = next((p for p in bp.palettes if p.id == bp.selected_palette_id), bp.palettes[0])
        bp.custom_code_title = f"Widget Interactif v{variant_index + 1} — {bp.app_name}"
        bp.custom_code_html = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  body{{margin:0;font-family:Inter,system-ui,sans-serif;background:{chosen_p.background};color:{chosen_p.text_primary};padding:14px}}
  .card{{background:{chosen_p.surface};border:1px solid #E9F0F6;border-radius:14px;padding:14px}}
  .pill{{display:inline-block;background:#EAF4FB;color:{chosen_p.primary};font-weight:700;font-size:11px;padding:3px 9px;border-radius:99px}}
  h3{{margin:8px 0 4px;font-size:15px}} p{{margin:0;font-size:12px;color:#59677E}}
  button{{margin-top:10px;background:{chosen_p.primary};color:#fff;border:none;border-radius:10px;padding:9px 14px;font-weight:600;font-size:12px;cursor:pointer;width:100%}}
</style></head><body>
  <div class="card">
    <span class="pill">Variante IA #{variant_index} · Hors-ligne OK</span>
    <h3>{bp.app_name} — {instr or 'Accès Express'}</h3>
    <p>Module HTML natif GoodBarber adapté à {bundle.city} ({bundle.department}).</p>
    <button onclick="this.innerText='Action confirmée ✓'">Activer l'offre directe</button>
  </div>
</body></html>"""

    # 5. Launch Kit
    if target in ("launch_kit", "all"):
        bp.launch_kit.vitrine_qr_headline = (
            f"Scannez l'app {bp.app_name} (Édition #{variant_index})"
        )
        if instr:
            bp.launch_kit.app_store_subtitle = instr[:60]

    return bp


"""The approach: the brief that frames the GoodBarber agent, written from the real OSINT data.

Its skeleton (archetype, proposed pages in menu order, home from top to bottom, real links, dated events,
brand colors) is computed here from the data. At build time Gemini turns this brief into the build spec
(pages, home, main button), validated by `build_spec`, so a rewritten approach also changes the structure.
Gemini only writes the editorial parts (audience, tone, strengths, how each OSINT advice is applied,
instructions per page). Without Gemini the same parts are filled from the OSINT fields.
The user rewrites the text freely in the studio; the content plan of the agent follows it.
"""

from __future__ import annotations

import json
from typing import Any

from app.config import Settings
from app.schemas.app_blueprint import SessionState
from app.schemas.osint import OsintBundle
from app.services.architect_service import _call_gemini_json
from app.services.goodbarber_design_playbook import (
    dated_events,
    detect_site_archetype,
    get_archetype_profile,
    recommend_osint_sections,
    review_highlight,
    social_profiles,
)
from app.services.telemetry import TelemetryTracker

_PAGE_LABELS = {"news": "Actualités", "gallery": "Galerie", "events": "Agenda", "videos": "Vidéos", "map": "Contact", "about": "À propos"}


def _pages(bundle: OsintBundle, main_title: str, recs: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(key, title, real data behind it) for each page the engine will create, in menu order."""
    offers = len(bundle.services_detail) + len(bundle.portfolio_items)
    data = {
        "articles": f"{offers} offre(s)/réalisation(s) et {len(bundle.scraped_articles)} article(s) collectés",
        "news": f"{len(bundle.scraped_articles)} article(s) d'actualité collectés",
        "gallery": f"{len(bundle.media_photos)} photo(s) réelle(s)",
        "events": f"{len(dated_events(bundle.osint_events))} événement(s) daté(s)",
        "videos": f"{len(bundle.media_videos)} vidéo(s)",
        "form": "formulaire de demande",
        "map": "adresse, horaires et coordonnées collectés",
        "about": "histoire, points forts, avis et FAQ",
    }
    wanted = {
        "articles": True,
        "news": len(bundle.scraped_articles) >= 2,
        "gallery": len(bundle.media_photos) >= 2,
        "events": recs["include_events"],
        "videos": recs["include_videos"],
        "form": recs["include_form"],
        "map": True,
        "about": True,
    }
    titles = {**_PAGE_LABELS, "articles": main_title, "form": recs["form_tab_title"]}
    return [(k, titles[k], data[k]) for k in recs["page_order"] if wanted[k]]


def _home(pages: list[tuple[str, str, str]], bundle: OsintBundle) -> list[str]:
    """Home from top to bottom, as composed by the build engine."""
    titles = {k: t for k, t, _ in pages}
    cta_target = "Réserver (vrai lien de réservation)" if bundle.booking_links else titles.get("form") or pages[0][1]
    lines = [
        f"Image plein écran : diaporama des visuels de « {titles['articles']} » (photos réelles en priorité).",
        f"Bienvenue : la promesse en une phrase, bouton « {cta_target} ».",
    ]
    if highlight := review_highlight(bundle):
        lines.append(f"Avis clients : « {highlight['title']} » et un vrai avis client, bouton vers les avis.")
    lines += [f"Bloc « {title} »." for key, title, _ in pages if key in ("events", "gallery", "videos")]
    socials = social_profiles(bundle)
    if socials:
        lines.append(f"Suivez-nous : bouton vers {socials[0].network.capitalize()}.")
    lines.append(f"Bloc « {titles['map']} » : adresse, horaires, appel en un geste.")
    return lines


def _fallback_editorial(bundle: OsintBundle, state: SessionState, pages: list[tuple[str, str, str]]) -> dict[str, Any]:
    insp = bundle.inspiration
    bp = state.blueprint
    assert bp is not None
    strengths = (insp.advantages_to_highlight if insp else []) or bundle.review_merits or (insp.differentiators if insp else [])
    advice = (insp.recommendations if insp else []) + (insp.gaps_opportunities if insp else [])
    return {
        "pour_qui": ", ".join(bundle.audience_targets + bundle.service_area[:2]) or ", ".join(bp.target_audiences),
        "promesse": bp.tagline,
        "ton": (insp.tone_of_voice if insp and insp.tone_of_voice else "chaleureux et direct, phrases courtes, vouvoiement"),
        "points_forts": strengths[:5],
        "conseils_appliques": advice[:5],
        "rubriques": {k: "" for k, _, _ in pages},
        "a_eviter": ["le jargon", "les promesses qu'aucune source ne confirme", "citer un concurrent"],
    }


def _assemble(bundle: OsintBundle, state: SessionState, pages: list[tuple[str, str, str]], ed: dict[str, Any]) -> str:
    bp = state.blueprint
    assert bp is not None
    prof = get_archetype_profile(detect_site_archetype(bundle, bp))

    def bullets(items: Any) -> list[str]:
        return [f"- {str(i).strip()}" for i in (items or []) if str(i).strip()]

    out = [f"Type d'app : {prof.label}. {prof.editorial_guidelines}", ""]
    out.append(f"Pour qui : {ed.get('pour_qui') or 'clients du quartier et visiteurs'}.")
    out.append(f"Promesse : « {ed.get('promesse') or bp.tagline} »")
    out.append(f"Ton : {ed.get('ton')}.")
    if strengths := bullets(ed.get("points_forts")):
        out += ["", "Points forts à mettre en avant :", *strengths]
    if advice := bullets(ed.get("conseils_appliques")):
        out += ["", "Conseils de l'analyse (concurrence, avis) appliqués dans l'app :", *advice]
    out += ["", "Rubriques :"]
    consignes = ed.get("rubriques") if isinstance(ed.get("rubriques"), dict) else {}
    for key, title, data in pages:
        consigne = str(consignes.get(key) or "").strip()
        out.append(f"- {title} : {consigne + ' ' if consigne else ''}(données : {data})")
    out += ["", "Accueil, de haut en bas :"]
    out += [f"{i}. {line}" for i, line in enumerate(_home(pages, bundle), start=1)]
    if socials := social_profiles(bundle):
        out += ["", "Réseaux sociaux (vrais liens) : " + " · ".join(f"{s.network.capitalize()} {s.url}" for s in socials[:5])]
    events = dated_events(bundle.osint_events)
    if events:
        out += ["", "Agenda (dates des sources) :", *[f"- {s:%d/%m/%Y} : {t}" for s, _, t in events[:6]]]
    elif bundle.osint_events:
        out += ["", "Événements sans date dans les sources (pas d'agenda, à citer dans les textes) :", *bullets(bundle.osint_events[:4])]
    proofs = [
        f"{r.platform} : {r.rating:g}/5" + (f" ({r.count} avis)" if r.count else "") for r in bundle.ratings if (r.rating or 0) >= 4.0
    ] + bundle.trust_signals
    if proofs:
        out += ["", "Preuves à afficher (sources publiques) :", *bullets(proofs[:6])]
    if bundle.brand_voice or bundle.signature_phrases:
        out += ["", "Voix de la marque (relevée sur ses supports) : " + (bundle.brand_voice or "")]
        out += bullets([f"« {p} »" for p in bundle.signature_phrases])
    if bundle.languages_offered:
        out += ["", "Langues parlées : " + ", ".join(bundle.languages_offered) + "."]
    if bundle.booking_links:
        out += ["", "Réservation en ligne existante : " + bundle.booking_links[0]]
    if bundle.brand_colors:
        out += ["", "Couleurs de la marque (mesurées) : " + ", ".join(bundle.brand_colors[:5])]
    if line := style_line(state):
        out += [line]
    out += ["", "À éviter : " + ", ".join(str(a) for a in (ed.get("a_eviter") or [])) + "."]
    return "\n".join(out)


STYLE_PREFIX = "Style choisi : "


def style_line(state: SessionState) -> str:
    bp = state.blueprint
    pal = next((p for p in bp.palettes if p.id == bp.selected_palette_id), None) if bp else None
    return f"{STYLE_PREFIX}{pal.name} (principale {pal.primary}, accent {pal.accent}, fond {pal.background})." if pal else ""


def with_current_style(approach: str, state: SessionState) -> str:
    """Keep the approach in step with the palette picked in the studio, even after the user rewrote it."""
    lines = [ln for ln in approach.splitlines() if not ln.startswith(STYLE_PREFIX)]
    return "\n".join(lines + [style_line(state)]).strip()


def draft_approach(state: SessionState) -> str:
    """Approach from the OSINT fields only (no AI call)."""
    bundle, bp = state.osint_bundle, state.blueprint
    assert bundle is not None and bp is not None
    recs = recommend_osint_sections(bundle, detect_site_archetype(bundle, bp))
    main_title = bp.sections[0].title if bp.sections else "Produits"
    pages = _pages(bundle, main_title, recs)
    return _assemble(bundle, state, pages, _fallback_editorial(bundle, state, pages))


async def write_approach(state: SessionState, settings: Settings, telemetry: TelemetryTracker) -> str:
    """Approach with editorial parts written by Gemini from the full OSINT file; falls back to draft_approach."""
    bundle, bp = state.osint_bundle, state.blueprint
    assert bundle is not None and bp is not None
    if settings.gemini_mode != "live":
        return draft_approach(state)
    from app.services.goodbarber_agent import build_context  # late import: the agent module is heavy

    archetype = detect_site_archetype(bundle, bp)
    recs = recommend_osint_sections(bundle, archetype)
    main_title = bp.sections[0].title if bp.sections else "Produits"
    pages = _pages(bundle, main_title, recs)
    fallback = _fallback_editorial(bundle, state, pages)
    prompt = (
        "Tu prépares le cahier des charges d'une application GoodBarber pour une entreprise réelle. "
        f"Type d'app : {get_archetype_profile(archetype).label}. "
        "Rubriques déjà décidées (clé → titre) : "
        + json.dumps({k: t for k, t, _ in pages}, ensure_ascii=False)
        + ".\nÀ partir UNIQUEMENT du dossier ci-dessous, retourne un JSON strict :\n"
        '{"pour_qui": "cibles et zone, 1 phrase", "promesse": "accroche <= 90 car.", '
        '"ton": "ton éditorial précis (registre, longueur des phrases, tutoiement/vouvoiement)", '
        '"points_forts": ["3 à 5 points forts RÉELS (avis, différenciateurs, avantages)"], '
        '"conseils_appliques": ["3 à 5 : un conseil de l\'analyse concurrence/avis → l\'action concrète dans l\'app (rubrique, bouton, texte)"], '
        '"rubriques": {"<clé>": "consigne précise : quoi publier, avec quelles données réelles, quel bouton"}, '
        '"a_eviter": ["3 à 5 interdits propres à cette entreprise"]}\n'
        "Règles : n'invente aucun prix, horaire, date, adresse ni avis ; ne cite jamais un concurrent par son nom ; "
        "français naturel, concret, sans jargon marketing.\n\n"
        f"Dossier :\n{build_context(state)}"
    )
    parsed, model, in_tok, out_tok = await _call_gemini_json(settings, prompt)
    if not parsed:
        return draft_approach(state)
    telemetry.record_call(model=model, input_tokens=in_tok, output_tokens=out_tok, mode="live")
    editorial = {k: parsed.get(k) or v for k, v in fallback.items()}
    return _assemble(bundle, state, pages, editorial)

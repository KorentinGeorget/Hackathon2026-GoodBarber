"""GoodBarber agent: deterministic Python MCP design & build engine + personalized AI content.

Why hybrid instead of a 126-call open-ended LLM loop:
- GoodBarber's palette, header layout, menu_type, card backgrounds (`main.color_4`), and home
  block templates have exact schema rules. Applying them deterministically in Python guarantees
  100% WCAG contrast, real brand logo, compact header, short French tab labels, and ZERO
  MAX_STEPS crashes in ~20 seconds — even on `gemini-3.5-flash-lite`.
- The LLM focuses 100% on what it does best: turning the full OSINT dossier (services, scraped
  articles, competitors, reviews, photos, approach) into rich, tailored French content.
- The `Ajustements` chat keeps the interactive MCP tool-calling loop (`run_agent`) with
  `generate_content_image` for arbitrary user requests.
"""

from __future__ import annotations

import asyncio
import base64
import copy
import html
import json
import logging
import re
from collections.abc import Callable
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

import httpx

from app.config import Settings
from app.schemas.app_blueprint import ColorPalette6, SessionState
from app.schemas.osint import OsintBundle
from app.services.goodbarber_design_playbook import (
    GOODBARBER_MCP_UX_RULES,
    SPEC_DEFAULT_TITLES,
    SPEC_PAGE_TYPES,
    _format_author,
    archetype_to_direction_defaults,
    build_spec,
    dated_events,
    detect_site_archetype,
    extract_playable_video_embed,
    get_archetype_profile,
    recommend_osint_sections,
    review_highlight,
    social_display_name,
    social_profiles,
)
from app.services.goodbarber_mcp import open_mcp_session
from app.services.research import research_gaps
from app.services.media_service import MediaPack, generate_ai_image_data_uri, photo_is_usable, prepare_media_pack
from app.services.trust_and_brand_service import compute_wcag_contrast_ratio, relative_luminance

logger = logging.getLogger("atelier.agent")

ALLOWED_TOOLS = {
    "myapp_get_app",
    "myapp_change",
    "myapp_add",
    "myapp_remove",
    "myapp_undo",
    "content_get",
    "content_add",
    "content_change",
    "content_remove",
}
SYNTHETIC_IMAGE_TOOL = "generate_content_image"

MAX_STEPS = 35
TOOL_RESULT_CHARS = 14000
OLD_RESULT_CHARS = 2400

BASE_RULES = """Tu es l'assistant de modification d'une app GoodBarber pour un commerce local.
Tu pilotes le brouillon de l'application grâce aux outils MCP GoodBarber.

Règles absolues :
- Lis toujours la cible avec myapp_get_app avant de la modifier. N'invente jamais un id.
- Tout le texte de l'app est en français naturel, écrit pour les clients du commerce.
- N'utilise que les informations fournies : n'invente ni prix, ni horaire, ni adresse, ni téléphone, ni avis.
- Ne publie rien dans les stores et n'envoie aucune notification push.
- RÈGLE COULEURS GOODBARBER : dans `palette`, `main.color_4` est la COULEUR DE FOND DES CARTES ET DES PAGES (toujours `#FFFFFF` en thème clair), `main.color_2` est la couleur des titres (`#1C2A39`), `main.color_3` est la couleur des métadonnées (`#59677E`). Ne mets JAMAIS une couleur sombre dans `main.color_4` sur un thème clair.
- Avance de façon autonome sans poser de question. Réponds en 2 à 4 phrases simples en français confirmant ce que tu as changé."""

# Editorial UI/UX charter shared by the plan writer and the finishing agent (layout rules are enforced in code).
UX_RULES = """Charte UI/UX (app mobile professionnelle, lue en 3 secondes) :
- Chaque bloc dit ce qu'il est : titre court et explicite (« Nos services », « Avis clients », « Nous trouver »), jamais un nom interne.
- Titres de 2 à 6 mots, sans majuscules partout ni point final ; textes de 1 à 2 phrases, verbe d'action en tête des boutons (« Demander un devis », « Appeler », « Réserver »).
- Une idée par bloc, du plus utile au client vers le moins utile : ce qu'on propose, la preuve (avis, chiffres réels), puis comment venir ou contacter.
- Chiffres et preuves réels uniquement (note, nombre d'avis, années d'expérience, labels) ; aucune formule creuse (« qualité », « passion », « savoir-faire » sans preuve).
- Pas de date de publication ni d'auteur sur une offre, un service ou un produit ; dates réservées aux actualités et à l'agenda.
- Contraste lisible : texte foncé sur fond clair, texte blanc seulement sur photo assombrie ou couleur foncée.
- Rien de vide ni de provisoire : pas de « Lorem ipsum », pas de question sans réponse, pas de lien vers l'ancien site quand l'app le remplace.
"""

FINISH_TASK = UX_RULES + """
L'app vient d'être construite par le moteur : elle est complète et propre. Ta mission : la rendre unique pour CETTE entreprise,
avec les meilleurs outils GoodBarber, à partir du cahier des charges, du dossier et de l'ÉTAT RÉEL DE L'APP ci-dessous (ids et noms exacts :
ne relis pas l'app entière, elle est déjà là).

Outils à envisager, selon ce que le dossier contient vraiment :
- blocs d'accueil (myapp_add, kind "home_block"), types qui marchent sur cette app : "about" (titre + texte + bouton : un avis réel,
  une preuve de confiance, la mission), "content" (défilement d'une rubrique : `add.source` = nom de la page), "social", "separator".
  "quotes" et "countdown" demandent des extensions inactives ; "shortcuts" et "title_break" sont des éléments de menu ;
  les types "ai_*" sont des PAGES, pas des blocs.
  N'ajoute jamais un bloc "content" pour une rubrique déjà présente sur l'accueil ;
- réglages (myapp_change) : mise en page des blocs et des listes, plein écran, alignements, tailles de titres, textes d'accroche.

Méthode, pour chaque ajout (arguments EXACTS, tout champ va dans son objet) :
1) myapp_add {"add": {"kind": "home_block", "type": "quotes", "name": "Avis clients", "where": {"after": "<id d'un bloc existant>"}}}
2) myapp_get_app {} pour trouver l'id du nouveau bloc, puis myapp_get_app {"target": {"scope": "home_block", "item": "<id>"}}
   pour lire ses réglages : chaque réglage a un `item` exact et ses valeurs permises.
3) myapp_change {"target": {"scope": "home_block", "item": "<id>"}, "changes": [{"intent": "texts", "item": "<item exact lu>", "value": "..."}]}
   (pas de `detail` pour les textes ; `detail: "color"` seulement pour les couleurs). Cible toujours un bloc par son id, jamais par son nom.
Contraintes : entre 3 et 8 changements utiles, jamais de suppression, aucune information inventée (avis, dates et chiffres du dossier
seulement), garde les couleurs de la marque. Si un ajout est refusé ou reste vide, annule-le avec myapp_undo.
Termine par 2 à 3 phrases simples listant ce que tu as ajouté."""
# OSINT network name -> value of link.network in GoodBarber's social home block (checked live).
SOCIAL_BLOCK_NETWORKS = {
    "instagram": "Instagram", "facebook": "Facebook", "youtube": "YouTube", "tiktok": "TikTok",
    "linkedin": "LinkedIn", "x": "X", "twitter": "X", "pinterest": "Pinterest", "whatsapp": "WhatsApp", "threads": "Threads",
}
# The finishing pass may add and tune, never delete: the engine's base stays intact.
FINISH_TOOLS = ALLOWED_TOOLS - {"myapp_remove", "content_remove"}
FINISH_TIMEOUT_S = 180

RESUME_TASK = """La construction a été interrompue. Relis l'app avec myapp_get_app, puis termine ce qui manque sans supprimer ce qui est déjà propre."""

CHAT_TASK = """L'app a déjà été construite dans GoodBarber. Applique précisément la demande de l'utilisateur à l'app.
Si l'utilisateur demande d'ajouter un contenu illustré ou une photo et qu'aucune image existante ne convient, utilise d'abord `generate_content_image` pour obtenir une clé `img://...`, puis passe cette clé dans `content_add`.
Vérifie toujours le contraste des couleurs que tu modifies, puis réponds en 2 à 4 phrases simples en français confirmant exactement ce que tu as changé."""


def build_context(state: SessionState, media_pack: MediaPack | None = None) -> str:
    bp = state.blueprint
    if bp is None:
        return ""
    palette = next((p for p in bp.palettes if p.id == bp.selected_palette_id), bp.palettes[0])
    facts = [{"info": f.label, "valeur": f.value} for f in bp.facts]
    bundle = state.osint_bundle
    payload: dict[str, Any] = {
        "nom_app": bp.app_name,
        "accroche": bp.tagline,
        "ville": bundle.city if bundle else "Corse",
        "departement": bundle.department if bundle else "2A",
        "secteur": bp.sector,
        "palette": {
            "nom": palette.name,
            "ambiance": palette.mood_tagline,
            "principale": palette.primary,
            "secondaire": palette.primary_dark,
            "accent": palette.accent,
            "fond": palette.background,
            "surface": palette.surface,
            "texte": palette.text_primary,
        },
        "informations": facts,
        "rubriques_proposees": [
            {
                "titre": s.title,
                "type": s.goodbarber_type,
                "elements": [{"titre": i.title, "sous_titre": i.subtitle, "meta": i.meta} for i in s.items],
            }
            for s in bp.sections
        ],
    }
    if bundle:
        if bundle.services_detail:
            payload["services_detailles"] = [s.model_dump(exclude_none=True) for s in bundle.services_detail[:8]]
        if bundle.scraped_articles:
            payload["articles_site"] = [a.model_dump(exclude_none=True) for a in bundle.scraped_articles[:6]]
        if bundle.competitors:
            payload["concurrents"] = [
                {
                    "nom": c.name,
                    "positionnement": c.positioning,
                    "forces": c.strengths[:3],
                    "faiblesses": c.weaknesses[:3],
                    "notre_avantage": c.gap_opportunity,
                }
                for c in bundle.competitors[:4]
            ]
        if bundle.inspiration:
            insp = bundle.inspiration
            best_practices = [
                s for ref in insp.best_in_sector[:3] for s in (ref.standout[:2] + ref.site_features[:2])
            ]
            payload["inspiration_concurrence"] = {
                "ton_recommande": insp.tone_of_voice,
                "positionnement_prix": insp.price_positioning,
                "differenciateurs": insp.differentiators[:5],
                "opportunites": insp.gaps_opportunities[:5],
                "recommandations": insp.recommendations[:5],
                "bonnes_pratiques_secteur": list(dict.fromkeys(best_practices))[:8],
                "services_manquants_a_mettre_en_avant": insp.services_missing_for_client[:4],
            }
        if bundle.brand_fonts:
            payload["polices_detectees"] = bundle.brand_fonts[:4]
        # OSINT v6: proof, voice and conversion data, to be used in the texts (never invented beyond this)
        v6 = {
            # A weak score (Corsica Ferries 3.7/5) must never be advertised in the brand's own app.
            "notes_publiques": [r.model_dump(exclude_none=True) for r in bundle.ratings if (r.rating or 0) >= 4.0],
            "preuves_de_confiance": bundle.trust_signals,
            "voix_de_marque": bundle.brand_voice,
            "phrases_signature_de_la_marque": bundle.signature_phrases,
            "liens_de_reservation": bundle.booking_links,
            "textes_de_boutons_du_site": bundle.cta_texts,
            "langues_parlees": bundle.languages_offered,
            "mission": bundle.mission,
            "hashtags": bundle.hashtags,
            "menu_du_site_actuel": bundle.site_nav,
            "points_forts_cites_dans_les_avis": bundle.review_merits,
            "questions_frequentes": bundle.faq_questions,
            "zone_et_publics": {"zone": bundle.service_area, "publics": bundle.audience_targets},
        }
        payload.update({k: v for k, v in v6.items() if v})
        if bundle.reviews:
            payload["avis_clients"] = [
                {"source": r.source_name, "note": r.rating, "texte": r.snippet}
                for r in bundle.reviews if r.rating is None or r.rating >= 4.0
            ][:4]
        if bundle.social_links:
            payload["reseaux_sociaux"] = [s.model_dump(exclude_none=True) for s in bundle.social_links[:5]]
        if bundle.portfolio_items:
            payload["portfolio_realisations"] = [p.model_dump(exclude_none=True) for p in bundle.portfolio_items[:6]]
        if bundle.osint_events:
            payload["evenements"] = bundle.osint_events[:5]
        if bundle.visual_mood or bundle.photo_style:
            payload["style_visuel"] = {"ambiance": bundle.visual_mood, "photo": bundle.photo_style}
        if bundle.best_quotes:
            payload["meilleurs_avis_verbatim"] = bundle.best_quotes[:3]
        if bundle.faq_questions:
            payload["questions_faq"] = bundle.faq_questions[:5]
        if bundle.inspiration and (bundle.inspiration.advantages_to_highlight or bundle.inspiration.expected_features):
            payload.setdefault("inspiration_concurrence", {})
            payload["inspiration_concurrence"]["avantages_a_valoriser"] = bundle.inspiration.advantages_to_highlight[:5]
            payload["inspiration_concurrence"]["fonctionnalites_attendues"] = [
                f.model_dump(exclude_none=True) for f in bundle.inspiration.expected_features[:5]
            ]
    if media_pack is not None:
        payload["medias"] = media_pack.to_prompt_manifest()
    return json.dumps(payload, ensure_ascii=False, indent=1)


def step_label(name: str, args: dict[str, Any]) -> str:
    if name == SYNTHETIC_IMAGE_TOOL:
        return "Génération d'un visuel sur mesure"
    # Gemini sometimes sends `target` (or `add`) as a bare string: a label must never crash the agent.
    raw_add, raw_target = args.get("add"), args.get("target")
    add = raw_add if isinstance(raw_add, dict) else {}
    target = raw_target if isinstance(raw_target, dict) else {}
    loose = raw_target if isinstance(raw_target, str) else raw_add if isinstance(raw_add, str) else ""
    title = args.get("title") or add.get("name") or target.get("page") or target.get("item") or loose or ""
    part = target.get("part") or ""
    labels = {
        "myapp_get_app": "Lecture de l'app" + (f" ({part})" if part else ""),
        "content_get": "Lecture du contenu",
        "myapp_add": f"Ajout : {add.get('kind', 'élément')} « {title} »" if title else "Ajout d'un élément",
        "myapp_change": f"Réglage : {part or target.get('scope', 'app')}" + (f" « {title} »" if title else ""),
        "myapp_remove": f"Nettoyage : « {title} »" if title else "Nettoyage d'un élément",
        "myapp_undo": "Annulation d'un changement",
        "content_add": f"Contenu ajouté : « {title} »" if title else "Ajout de contenu",
        "content_change": f"Contenu modifié : « {title} »" if title else "Modification de contenu",
        "content_remove": "Suppression d'un contenu",
    }
    return labels.get(name, name)


VALUE_HINT = (
    "The new value, always as a string: #RRGGBB, a name or a label as is; "
    "a number, true/false, null or an object (gradient, link, order {position}...) as JSON text."
)


def _gemini_schema(tool: Any) -> dict[str, Any]:
    schema = copy.deepcopy(tool.input_schema)
    if tool.name == "myapp_change":
        schema["properties"]["changes"]["items"]["properties"]["value"] = {"type": "string", "description": VALUE_HINT}
    return schema


def _decode_value(raw: Any) -> Any:
    if not isinstance(raw, str):
        return raw
    text = raw.strip()
    if text[:1] in "{[" or text in ("true", "false", "null") or text.lstrip("-").replace(".", "", 1).isdigit():
        try:
            return json.loads(text)
        except ValueError:
            return raw
    return raw


def _resolve_img_ref(value: Any, media_resolver: dict[str, str] | None) -> Any:
    if not media_resolver or not isinstance(value, str):
        return value
    key = value.strip()
    if key.startswith("img://") and key in media_resolver:
        return media_resolver[key]
    return value


def _prepare_args(
    name: str,
    args: dict[str, Any],
    media_resolver: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return a deep-copied, MCP-ready copy of args without ever mutating Gemini history."""
    out = copy.deepcopy(args)
    if name == "myapp_change":
        for change in out.get("changes") or []:
            if isinstance(change, dict) and "value" in change:
                change["value"] = _decode_value(change["value"])
    elif name in ("content_add", "content_change") and media_resolver:
        for block in out.get("blocks") or []:
            if isinstance(block, dict) and "image" in block:
                block["image"] = _resolve_img_ref(block["image"], media_resolver)
        for photo in out.get("photos") or []:
            if isinstance(photo, dict) and "image" in photo:
                photo["image"] = _resolve_img_ref(photo["image"], media_resolver)
        if "pin_icon" in out:
            out["pin_icon"] = _resolve_img_ref(out["pin_icon"], media_resolver)
    return out


def _extract_candidate_text(candidate: Any) -> str:
    """Extract non-thought text parts from a Gemini candidate."""
    content = getattr(candidate, "content", None)
    parts = getattr(content, "parts", None) or []
    texts: list[str] = []
    for part in parts:
        if getattr(part, "thought", False):
            continue
        txt = getattr(part, "text", None)
        if isinstance(txt, str) and txt.strip():
            texts.append(txt.strip())
    return "\n".join(texts).strip()


def _is_daily_or_zero_quota(exc: Exception) -> bool:
    """True when a 429 is a daily or zero-quota limit (retrying 5s later is pointless)."""
    msg = str(exc)
    return any(tok in msg for tok in ("PerDay", "limit: 0", "FreeTier"))


async def _generate(
    client: Any,
    settings: Settings,
    contents: list[Any],
    system_prompt: str,
    tool_declarations: list[Any],
) -> Any:
    """generate_content with instant failover on daily 429 and short backoff on transient 429/503."""
    from google.genai import errors, types

    models = list(
        dict.fromkeys(
            [
                settings.gemini_architect_model,
                "gemini-3.6-flash",
                "gemini-3.5-flash",
                "gemini-3.5-flash-lite",
            ]
        )
    )
    last: Exception | None = None
    for model in models:
        cfg_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "tools": [types.Tool(function_declarations=tool_declarations)],
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
        }
        if model.startswith(("gemini-3.8-", "gemini-4-")):
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="LOW")
        config = types.GenerateContentConfig(**cfg_kwargs)

        for delay in (0, 5, 15):
            await asyncio.sleep(delay)
            try:
                return await client.aio.models.generate_content(model=model, contents=contents, config=config)
            except errors.APIError as exc:
                if exc.code not in (429, 500, 503, 504):
                    raise
                last = exc
                if exc.code == 429 and _is_daily_or_zero_quota(exc):
                    break
            except httpx.TransportError as exc:
                last = exc
    raise last  # type: ignore[misc]


def _shrink_history(contents: list[Any]) -> None:
    for content in contents[:-1]:
        for part in content.parts or []:
            fr = part.function_response
            text = str((fr.response or {}).get("result", "")) if fr else ""
            if len(text) > OLD_RESULT_CHARS:
                fr.response = {"result": text[:OLD_RESULT_CHARS] + " …(coupé, relis si besoin)"}


def _result_text(result: Any) -> tuple[str, bool]:
    texts = [c.text for c in result.content if getattr(c, "type", "") == "text"]
    is_error = bool(getattr(result, "is_error", False) or getattr(result, "isError", False))
    return "\n".join(texts)[:TOOL_RESULT_CHARS], is_error


def _result_json(result: Any) -> dict[str, Any]:
    """Parse JSON from MCP tool text content (GoodBarber MCP puts the structured payload in text)."""
    # Some answers carry 2 text blocks (JSON + a note): joined, they are no longer JSON, so parse each one.
    for txt in [_result_text(result)[0], *(getattr(c, "text", "") for c in result.content)]:
        try:
            parsed = json.loads(txt)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            pass
    sc = getattr(result, "structured_content", None) or getattr(result, "structuredContent", None)
    return sc if isinstance(sc, dict) else {}


def _build_declarations(tools: list[Any], include_image_tool: bool) -> list[Any]:
    from google.genai import types

    decls = [
        types.FunctionDeclaration(
            name=t.name,
            description=t.description,
            parameters_json_schema=_gemini_schema(t),
        )
        for t in tools
    ]
    if include_image_tool:
        decls.append(
            types.FunctionDeclaration(
                name=SYNTHETIC_IMAGE_TOOL,
                description=(
                    "Génère une photographie éditoriale sur mesure et renvoie une clé `img://...` "
                    "utilisable directement dans `content_add` ou `content_change` (jamais dans `myapp_change`)."
                ),
                parameters_json_schema={
                    "type": "object",
                    "properties": {
                        "prompt": {
                            "type": "string",
                            "description": "Description photographique détaillée en français, sans texte ni logo.",
                        },
                        "aspect_ratio": {
                            "type": "string",
                            "enum": ["4:3", "16:9", "1:1", "3:4"],
                            "description": "Format de l'image (4:3 par défaut).",
                        },
                    },
                    "required": ["prompt"],
                },
            )
        )
    return decls


async def _run_loop_on_session(
    session: Any,
    settings: Settings,
    system_prompt: str,
    contents: list[Any],
    on_step: Callable[[str, str, str], str],
    media_resolver: dict[str, str] | None = None,
    allow_image_tool: bool = False,
    max_steps: int = MAX_STEPS,
    allowed_tools: set[str] = ALLOWED_TOOLS,
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)),
    )
    tools = [t for t in (await session.list_tools()).tools if t.name in allowed_tools]
    can_gen_img = allow_image_tool and settings.enable_image_generation and bool(settings.gemini_api_key.strip())
    declarations = _build_declarations(tools, include_image_tool=can_gen_img)
    chat_img_counter = 0

    for _ in range(max_steps):
        _shrink_history(contents)
        resp = await _generate(client, settings, contents, system_prompt, declarations)
        candidate = resp.candidates[0] if resp.candidates else None
        if candidate is None or candidate.content is None:
            return "Je n'ai pas pu terminer : le modèle n'a rien renvoyé."
        contents.append(candidate.content)
        calls = [p.function_call for p in candidate.content.parts or [] if p.function_call]
        if not calls:
            return _extract_candidate_text(candidate) or "Modifications appliquées dans GoodBarber."

        responses = []
        for call in calls:
            args = dict(call.args or {})
            step_id = on_step("", step_label(call.name, args), "")
            if call.name == SYNTHETIC_IMAGE_TOOL and can_gen_img:
                prompt = str(args.get("prompt") or "").strip()
                ratio = str(args.get("aspect_ratio") or "4:3")
                data_uri = await generate_ai_image_data_uri(settings, prompt, aspect_ratio=ratio)
                if data_uri and media_resolver is not None:
                    chat_img_counter += 1
                    key = f"img://chat_{chat_img_counter}"
                    media_resolver[key] = data_uri
                    text, failed = json.dumps({"image_key": key, "status": "ok"}), False
                else:
                    text, failed = "Impossible de générer l'image pour le moment.", True
            elif call.name not in allowed_tools:
                text, failed = f"Outil non autorisé : {call.name}", True
            else:
                try:
                    prepared = _prepare_args(call.name, args, media_resolver=media_resolver)
                    result = await session.call_tool(call.name, prepared)
                    text, failed = _result_text(result)
                except Exception as exc:  # noqa: BLE001
                    text, failed = f"Erreur : {exc}", True
            on_step(step_id, "failed" if failed else "done", text[:300] if failed else "")
            responses.append(
                types.Part.from_function_response(name=call.name, response={"result": text})
            )
        contents.append(types.Content(role="user", parts=responses))

    return "Modifications appliquées dans GoodBarber."


async def run_agent(
    settings: Settings,
    webzine_id: str,
    system_prompt: str,
    contents: list[Any],
    on_step: Callable[[str, str, str], str],
    media_resolver: dict[str, str] | None = None,
    allow_image_tool: bool = False,
) -> str:
    """Interactive MCP agent loop (used by the Ajustements chat and resume)."""
    async with open_mcp_session(webzine_id) as session:
        return await _run_loop_on_session(
            session=session,
            settings=settings,
            system_prompt=system_prompt,
            contents=contents,
            on_step=on_step,
            media_resolver=media_resolver,
            allow_image_tool=allow_image_tool,
        )


# =============================================================================
# Deterministic GoodBarber MCP Engine (Palette, Design, Reset, Content, Home)
# =============================================================================


VALID_MENU_TYPES = (
    "tab_bar",
    "clean_tab_bar",
    "minimal_tab_bar",
    "floating_tab_bar",
    "bold_tab_bar",
    "little_side_menu",
    "side_menu",
    "slate",
    "grid",
)
# A tab bar shows 5 entries (Accueil included); past that GoodBarber folds the rest behind a "Plus" tab.
TAB_BAR_MAX_PAGES = 4
VALID_BUTTON_SHAPES = ("Square", "Rounded", "Round")
VALID_HEADER_LAYOUTS = ("Small",)
VALID_ARTICLES_TEMPLATES = (
    "Visual Card",
    "Immersive",
    "Une Story",
    "Grid Visual",
    "Checkerboard",
    "Enriched Classic",
)
VALID_HOME_ARTICLES_TEMPLATES = (
    "Visual Cards",
    "Immersive Card Banner",
    "Slideshow",
    "Une Story",
    "Immersive Story",
    "Enriched",
)
VALID_GALLERY_LAYOUTS = ("Visual Card", "Square", "Ratio")
VALID_MAP_LAYOUTS = ("Enriched", "Visual", "Split Enriched")


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (28, 42, 57)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (28, 42, 57)


def _harmonized_muted_ink(text_hex: str, bg_hex: str) -> str:
    """Compute a secondary ink that harmonizes with the brand palette (warm on warm, cool on cool)
    while keeping WCAG AA contrast (>= 4.5:1) on white cards."""
    tr, tg, tb = _hex_to_rgb(text_hex)
    br, bg, bb = _hex_to_rgb(bg_hex)
    for weight in (0.62, 0.72, 0.82, 0.92, 1.0):
        r = int(round(tr * weight + br * (1.0 - weight)))
        g = int(round(tg * weight + bg * (1.0 - weight)))
        b = int(round(tb * weight + bb * (1.0 - weight)))
        candidate = f"#{r:02X}{g:02X}{b:02X}"
        if (1.05) / (relative_luminance(candidate) + 0.05) >= 4.6:
            return candidate
    return "#59677E"


def _extract_id(res: dict[str, Any]) -> str:
    """Extract created entity ID from GoodBarber MCP response shapes."""
    if not isinstance(res, dict):
        return ""
    for key in ("id", "page_id", "home_block_id"):
        val = res.get(key)
        if val is not None and str(val).strip():
            return str(val).strip()
    for nested_key in ("added", "page", "item", "home_block", "block"):
        nested = res.get(nested_key)
        if isinstance(nested, dict):
            for key in ("id", "page_id"):
                val = nested.get(key)
                if val is not None and str(val).strip():
                    return str(val).strip()
        elif isinstance(nested, (str, int)) and str(nested).strip():
            return str(nested).strip()
    return ""


def _choose_design_direction(
    sector: str,
    raw_dir: dict[str, Any] | None = None,
    tab_count: int = 4,
    archetype_id: str | None = None,
) -> dict[str, Any]:
    """Return a validated, archetype-tailored GoodBarber visual direction."""
    sector_to_archetype = {
        "restaurant": "restaurant_food",
        "artisan_commerce": "artisan_craft",
        "hotel_tourism": "hotel_tourism",
        "culture_event": "association_event",
        "association_collectivite": "association_event",
        "local_service": "local_service",
    }
    chosen_arch = archetype_id or sector_to_archetype.get(sector, "local_service")
    base = archetype_to_direction_defaults(chosen_arch)
    base["icon_keywords"] = dict(base["icon_keywords"])

    if isinstance(raw_dir, dict):
        if raw_dir.get("menu_type") in VALID_MENU_TYPES:
            base["menu_type"] = raw_dir["menu_type"]
        if raw_dir.get("button_shape") in VALID_BUTTON_SHAPES:
            base["button_shape"] = raw_dir["button_shape"]
        if raw_dir.get("header_layout") in VALID_HEADER_LAYOUTS:
            base["header_layout"] = raw_dir["header_layout"]
        if raw_dir.get("articles_list_template") in VALID_ARTICLES_TEMPLATES:
            base["articles_list_template"] = raw_dir["articles_list_template"]
        if raw_dir.get("home_articles_template") in VALID_HOME_ARTICLES_TEMPLATES:
            base["home_articles_template"] = raw_dir["home_articles_template"]
        if raw_dir.get("gallery_layout") in VALID_GALLERY_LAYOUTS:
            base["gallery_layout"] = raw_dir["gallery_layout"]
        if raw_dir.get("map_layout") in VALID_MAP_LAYOUTS:
            base["map_layout"] = raw_dir["map_layout"]
        raw_icons = raw_dir.get("icon_keywords")
        if isinstance(raw_icons, dict):
            for k in ("home", "articles", "gallery", "map", "about"):
                v = str(raw_icons.get(k) or "").strip()
                if 2 <= len(v) <= 24:
                    base["icon_keywords"][k] = v

    # Too many pages for a tab bar: never a "Plus" tab, use a menu that lists every page instead.
    if tab_count > TAB_BAR_MAX_PAGES and base["menu_type"].endswith("tab_bar"):
        wanted = raw_dir.get("menu_type_many_pages") if isinstance(raw_dir, dict) else None
        base["menu_type"] = wanted if wanted in ("little_side_menu", "side_menu", "slate", "grid") else "little_side_menu"

    return base


def build_goodbarber_palette_changes(
    palette: ColorPalette6,
    has_light_logo: bool = False,
) -> list[dict[str, Any]]:
    """Build the 20 GoodBarber palette changes with guaranteed WCAG contrast.

    GoodBarber's verified palette mapping:
    - main.color_1 : primary brand accent
    - main.color_2 : card & page titles (MUST be dark ink on light cards)
    - main.color_3 : metadata, dates, author, secondary links (harmonized muted ink)
    - main.color_4 : CARD & PAGE BODY BACKGROUND (MUST be #FFFFFF on light theme!)
    """
    is_light_primary = relative_luminance(palette.primary) > 0.42
    btn_fg = palette.text_primary if is_light_primary else "#FFFFFF"
    on_white_accent = (
        palette.primary_dark
        if (is_light_primary and relative_luminance(palette.primary_dark) <= 0.35)
        else (palette.text_primary if is_light_primary else palette.primary)
    )
    header_bg = "#FFFFFF" if has_light_logo else palette.primary
    header_fg = palette.text_primary if relative_luminance(header_bg) > 0.42 else "#FFFFFF"
    # A vivid second brand colour (Corsica Ferries yellow) carries the main call to action, in the primary colour.
    vivid_cta = (
        relative_luminance(palette.accent) > 0.35
        and palette.accent.upper() != palette.primary.upper()
        and compute_wcag_contrast_ratio(palette.primary, palette.accent) >= 4.5
    )
    cta_bg, cta_fg = (palette.accent, palette.primary) if vivid_cta else (palette.primary, btn_fg)
    muted_ink = _harmonized_muted_ink(palette.text_primary, palette.background)
    return [
        {"intent": "colors", "item": "header.title", "detail": "color", "value": header_fg},
        {"intent": "colors", "item": "header.background", "detail": "color", "value": header_bg},
        {"intent": "colors", "item": "main.color_1", "detail": "color", "value": on_white_accent},
        {"intent": "colors", "item": "main.color_2", "detail": "color", "value": palette.text_primary},
        {"intent": "colors", "item": "main.color_3", "detail": "color", "value": muted_ink},
        {"intent": "colors", "item": "main.color_4", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "basic.color_1", "detail": "color", "value": "#E6E2DC"},
        {"intent": "colors", "item": "basic.color_2", "detail": "color", "value": "#F7F5F2"},
        {"intent": "colors", "item": "app.background", "detail": "color", "value": palette.background},
        {"intent": "colors", "item": "menu.background", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "menu.enabled", "detail": "color", "value": on_white_accent},
        {"intent": "colors", "item": "menu.disabled", "detail": "color", "value": muted_ink},
        {"intent": "colors", "item": "list.separator", "detail": "color", "value": "#E6E2DC"},
        {"intent": "colors", "item": "buttons.level1_text", "detail": "color", "value": cta_fg},
        {"intent": "colors", "item": "buttons.level1_background", "detail": "color", "value": cta_bg},
        {"intent": "colors", "item": "buttons.level2_text", "detail": "color", "value": btn_fg},
        {"intent": "colors", "item": "buttons.level2_background", "detail": "color", "value": palette.primary},
        {"intent": "colors", "item": "buttons.level3_text", "detail": "color", "value": on_white_accent},
        {"intent": "colors", "item": "button.text", "detail": "color", "value": btn_fg},
        {"intent": "colors", "item": "button.background", "detail": "color", "value": palette.primary},
    ]


def menu_color_changes(options: list[Any], primary: str, ink: str, muted: str) -> list[dict[str, Any]]:
    """Menu colors from the addresses GoodBarber offers for the current menu type (white bars, brand selection)."""
    changes: list[dict[str, Any]] = []
    for o in options:
        if not isinstance(o, dict) or o.get("intent") != "colors" or o.get("detail") != "color":
            continue
        item, role = str(o.get("item") or ""), o.get("role")
        if "background" in item or role == "backgrounds":
            value = "#FFFFFF"  # a brand-coloured selected tab would hide its brand-coloured label
        elif "selected" in item or item.startswith("selection.") or role == "active_state":
            value = primary
        elif role == "titles":
            value = ink
        elif role in ("texts", "icons"):
            value = muted
        else:
            continue  # borders, shadows, effects: keep GoodBarber's defaults
        change = {"intent": "colors", "item": item, "detail": "color", "value": value}
        if role:
            change["role"] = role
        changes.append(change)
    return changes[:20]  # one myapp_change call holds 20 changes at most


async def _mcp_call(
    session: Any,
    name: str,
    args: dict[str, Any],
    on_step: Callable[[str, str, str], str],
    label: str | None = None,
) -> tuple[dict[str, Any], bool]:
    sid = on_step("", label or step_label(name, args), "")
    try:
        res = await session.call_tool(name, args)
        txt, failed = _result_text(res)
        on_step(sid, "failed" if failed else "done", txt[:250] if failed else "")
        return _result_json(res), failed
    except Exception as exc:  # noqa: BLE001
        on_step(sid, "failed", str(exc)[:250])
        return {}, True


async def _deterministic_reset(
    session: Any,
    on_step: Callable[[str, str, str], str],
) -> dict[str, Any]:
    """Clean existing home_blocks, non-system pages, and orphan CMS items in pure Python."""
    root, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, "Lecture de l'app (préparation)")

    for b in root.get("home_blocks") or []:
        if isinstance(b, dict) and b.get("id"):
            await _mcp_call(
                session,
                "myapp_remove",
                {"target": {"scope": "home_block", "item": str(b["id"])}},
                on_step,
                f"Nettoyage du bloc « {b.get('name') or b['id']} »",
            )

    for p in root.get("pages") or []:
        if not isinstance(p, dict):
            continue
        ptype = str(p.get("type") or "").lower()
        pid = str(p.get("id") or "")
        if not pid or ptype in ("home", "settings"):
            continue
        _, err = await _mcp_call(
            session,
            "myapp_remove",
            {"target": {"scope": "page", "page": pid}},
            on_step,
            f"Nettoyage de la page « {p.get('name') or pid} »",
        )
        if err:
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "page", "page": pid},
                    "changes": [{"intent": "visibility", "value": False}],
                },
                on_step,
                f"Masquage de la page « {p.get('name') or pid} »",
            )

    # Clean up old orphan CMS items so the app stays tidy
    for ctype in ("article", "photo", "map", "event", "video"):
        data, failed = await _mcp_call(
            session, "content_get", {"type": ctype, "per_page": 20}, on_step, f"Nettoyage anciens contenus ({ctype})"
        )
        if failed:
            continue
        for item in (data.get("items") or [])[:15]:
            cid = item.get("id")
            if isinstance(cid, int):
                await _mcp_call(
                    session,
                    "content_remove",
                    {"type": ctype, "target": "item", "content_id": cid},
                    on_step,
                    f"Suppression ancien {ctype} #{cid}",
                )

    return root


def header_title(name: str, limit: int = 16) -> str:
    """Whole words only: the Small header ellipsizes past ~16 characters ("GH Maçonnerie Gé...")."""
    if len(name) <= limit:
        return name
    name = re.sub(r"^(commune|mairie|ville)\s+d(e\s+|')", "", name, flags=re.IGNORECASE)
    words: list[str] = []
    for word in name.split():
        if len(" ".join([*words, word])) > limit:
            break
        words.append(word)
    while len(words) > 1 and words[-1].lower() in {"de", "du", "des", "d'", "la", "le", "les", "et", "&", "-", "·"}:
        words.pop()
    return " ".join(words) or name[:limit]


async def _host_logo(session: Any, data_uri: str, on_step: Callable[[str, str, str], str]) -> tuple[str | None, str]:
    """myapp_change only takes a public https image: upload the data: logo as a hidden (stock) photo of a
    temporary gallery and return its GoodBarber CDN URL with the gallery id, which the caller removes once
    the logos are applied (GoodBarber copies the image into the app)."""
    tmp_name = "Logo (temporaire)"
    _, failed = await _mcp_call(
        session,
        "myapp_add",
        {"add": {"kind": "page", "type": SPEC_PAGE_TYPES["gallery"], "name": tmp_name, "where": {"in_menu": False}}},
        on_step,
        "Hébergement du logo (galerie temporaire)",
    )
    # myapp_add answers in plain text: find the new page by its name, like the section re-sync does.
    app_read, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, None) if not failed else ({}, True)
    page_id = next(
        (str(pg["id"]) for pg in reversed(app_read.get("pages") or []) if isinstance(pg, dict) and pg.get("name") == tmp_name and pg.get("id")),
        "",
    )
    if not page_id.isdigit():
        return None, ""
    added, failed = await _mcp_call(
        session,
        "content_add",
        {"type": "photo", "section_id": int(page_id), "status": "stock", "photos": [{"image": data_uri, "title": "Logo"}]},
        on_step,
        "Envoi du logo vectorisé",
    )
    item = next((i for i in added.get("items") or [] if isinstance(i, dict)), {}) if not failed else {}
    url = ((item.get("images") or {}).get("original") or {}).get("url")
    return (url if isinstance(url, str) and url.startswith("https://") else None), page_id


async def _apply_design_system(
    session: Any,
    state: SessionState,
    media_pack: MediaPack,
    root_data: dict[str, Any],
    design_direction: dict[str, Any],
    on_step: Callable[[str, str, str], str],
) -> None:
    """Apply the complete brand charte, custom header, logo, buttons, bold typography, and tailored menu."""
    bp = state.blueprint
    bundle = state.osint_bundle
    assert bp is not None and bundle is not None
    palette = next((p for p in bp.palettes if p.id == bp.selected_palette_id), bp.palettes[0])
    muted_ink = _harmonized_muted_ink(palette.text_primary, palette.background)
    tmp_logo_page = ""
    if media_pack.logo_https_url and media_pack.logo_https_url.startswith("data:image/"):
        media_pack.logo_https_url, tmp_logo_page = await _host_logo(session, media_pack.logo_https_url, on_step)

    # 1. App name
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "app_name"},
            "changes": [{"intent": "name", "value": bp.app_name[:32]}],
        },
        on_step,
        f"Nom de l'app : « {bp.app_name} »",
    )

    # 2. All 20 palette colors (split into 2 clean batches of 10)
    has_light_logo = bool(media_pack.logo_https_url) and (
        not bundle.logo_background_hex or relative_luminance(bundle.logo_background_hex) > 0.5
    )
    pal_changes = build_goodbarber_palette_changes(palette, has_light_logo=has_light_logo)
    for batch_idx, chunk in enumerate((pal_changes[:10], pal_changes[10:]), start=1):
        await _mcp_call(
            session,
            "myapp_change",
            {"target": {"scope": "app", "part": "palette"}, "changes": chunk},
            on_step,
            f"Application de la charte graphique ({batch_idx}/2)",
        )

    # 3. Global background color + tailored button shape
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "background"},
            "changes": [{"intent": "colors", "role": "backgrounds", "item": "background", "detail": "color", "value": palette.background}],
        },
        on_step,
        "Fond global de l'application",
    )
    button_shape = str(design_direction.get("button_shape") or "Rounded")
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "buttons"},
            "changes": [{"intent": "style", "role": "image_shape", "item": "buttons.shape", "value": button_shape}],
        },
        on_step,
        f"Style des boutons : {button_shape}",
    )

    # 3B. UX Spacing (8pt grid) & Thumbnails shape (harmonized with archetype)
    spacing_density = str(design_direction.get("spacing_density") or "Standard")
    # GoodBarber refuses density + inner_spacing in one call: the density sets the inner spacing itself.
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "spacing"},
            "changes": [{"intent": "style", "role": "spacing", "item": "density", "value": spacing_density}],
        },
        on_step,
        f"Espacements UX : {spacing_density}",
    )
    thumb_shape = str(design_direction.get("thumbnail_shape") or "Rounded")
    pic_hover = str(design_direction.get("picture_hover") or "Zoom in")
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "thumbnails"},
            "changes": [
                {"intent": "style", "role": "image_shape", "item": "thumbnails.shape", "value": thumb_shape},
                {"intent": "style", "role": "effects", "item": "pictures.hover_effect", "value": pic_hover},
            ],
        },
        on_step,
        f"Vignettes : {thumb_shape} ({pic_hover})",
    )

    # 4. Header layout (always compact "Small" to avoid 120px empty white band) + texts + colors + real Logo
    header_bg = "#FFFFFF" if has_light_logo else palette.primary
    header_fg = palette.text_primary if relative_luminance(header_bg) > 0.42 else "#FFFFFF"
    header_layout = "Small"
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "header"},
            "changes": [
                {"intent": "layout", "item": "header", "value": header_layout},
                {"intent": "texts", "item": "title", "value": header_title(bp.app_name)},
                {"intent": "texts", "item": "description", "value": bp.tagline[:90]},
                {"intent": "colors", "role": "backgrounds", "item": "header.background", "detail": "color", "value": header_bg},
                {"intent": "colors", "role": "titles", "item": "title", "detail": "color", "value": header_fg},
                {"intent": "colors", "role": "texts", "item": "description", "detail": "color", "value": header_fg},
                {
                    "intent": "visibility",
                    "item": "title.strategy",
                    "value": "Logo" if media_pack.logo_https_url else "Dynamic title",
                },
            ],
        },
        on_step,
        f"En-tête ({header_layout}) & couleurs",
    )
    if media_pack.logo_https_url:
        # Logo change must go alone in its own myapp_change call per MCP spec
        _, logo_failed = await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "app", "part": "header"},
                "changes": [{"intent": "logo", "item": "logo", "value": media_pack.logo_https_url}],
            },
            on_step,
            "Application du logo officiel",
        )
        if logo_failed:
            # Fallback to Dynamic title (short whole-word title set above) if MCP rejected the logo
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "app", "part": "header"},
                    "changes": [{"intent": "visibility", "item": "title.strategy", "value": "Dynamic title"}],
                },
                on_step,
                "Titre d'en-tête (repli)",
            )

    # 5. Tailored Menu type + harmonized colors
    menu_type = str(design_direction.get("menu_type") or "clean_tab_bar")
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "menu"},
            "changes": [{"intent": "menu_type", "value": menu_type}],
        },
        on_step,
        f"Navigation : {menu_type}",
    )
    # Color addresses differ per menu type (bar.* for tab bars, link_title.* for side menus): read them first.
    is_light_primary = relative_luminance(palette.primary) > 0.42
    on_white_accent = (
        palette.primary_dark
        if (is_light_primary and relative_luminance(palette.primary_dark) <= 0.35)
        else (palette.text_primary if is_light_primary else palette.primary)
    )
    menu_opts, _ = await _mcp_call(
        session, "myapp_get_app", {"target": {"scope": "menu", "part": "menu"}, "intent": "colors"}, on_step, None
    )
    menu_changes = menu_color_changes(menu_opts.get("options") or [], on_white_accent, palette.text_primary, muted_ink)
    if menu_changes:
        await _mcp_call(
            session,
            "myapp_change",
            {"target": {"scope": "menu", "part": "menu"}, "changes": menu_changes},
            on_step,
            "Couleurs de la navigation",
        )

    # 5B. Clean side-menu header logo & footer copyright so old generations never leak into the drawer
    hdr_logo_val: Any = media_pack.logo_https_url or None
    if media_pack.logo_https_url:
        hdr_read, _ = await _mcp_call(
            session, "myapp_get_app", {"target": {"scope": "app", "part": "header"}, "intent": "logo"}, on_step, None
        )
        hdr_cur = next((o.get("current") for o in (hdr_read.get("options") or []) if isinstance(o, dict) and o.get("item") == "logo"), None)
        if isinstance(hdr_cur, dict) and hdr_cur.get("url"):
            hdr_logo_val = hdr_cur
    menu_state, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, None)
    menu_zones = (menu_state.get("menu") or {}).get("zones") or {}
    for hdr_item in menu_zones.get("header") or []:
        if isinstance(hdr_item, dict) and hdr_item.get("type") == "logo" and hdr_item.get("id"):
            hid = str(hdr_item["id"])
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "menu_item", "item": hid, "part": "menu_header"},
                    "changes": [
                        {"intent": "texts", "item": "title", "value": bp.app_name[:30]},
                        {"intent": "colors", "role": "titles", "item": "title", "detail": "color", "value": palette.text_primary},
                        {"intent": "visibility", "item": "title", "value": not bool(media_pack.logo_https_url)},
                    ],
                },
                on_step,
                "En-tête du menu latéral",
            )
            # Always clear the previous logo first so cached drawer assets from prior runs never linger.
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "menu_item", "item": hid, "part": "menu_header"},
                    "changes": [{"intent": "logo", "item": "logo", "value": None}],
                },
                on_step,
                None,
            )
            if hdr_logo_val:
                await _mcp_call(
                    session,
                    "myapp_change",
                    {
                        "target": {"scope": "menu_item", "item": hid, "part": "menu_header"},
                        "changes": [{"intent": "logo", "item": "logo", "value": hdr_logo_val}],
                    },
                    on_step,
                    "Logo du menu latéral",
                )
    for ftr_item in menu_zones.get("footer") or []:
        if isinstance(ftr_item, dict) and ftr_item.get("type") == "copyright" and ftr_item.get("id"):
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "menu_item", "item": str(ftr_item["id"]), "part": "menu_footer"},
                    "changes": [{"intent": "texts", "item": "copyright", "value": f"© {bp.app_name}"[:30]}],
                },
                on_step,
                "Mention de copyright du menu",
            )

    if tmp_logo_page:
        await _mcp_call(session, "myapp_remove", {"target": {"scope": "page", "page": tmp_logo_page}}, on_step, None)

    # 5C. Settings page: no empty mailto: support link, and clean credits content
    settings_page = next(
        (p for p in (root_data.get("pages") or []) if isinstance(p, dict) and str(p.get("type") or "").lower() == "settings" and p.get("id")),
        None,
    )
    if settings_page:
        sid_page = str(settings_page["id"])
        email = next((f.value for f in bundle.facts if f.field == "email" and f.value.strip()), None)
        addr = public_address(bundle)
        contact_changes: list[dict[str, Any]] = (
            [
                {"intent": "visibility", "item": "contact", "value": True},
                {"intent": "texts", "item": "contact.email", "value": email.strip()},
            ]
            if email
            else [{"intent": "visibility", "item": "contact", "value": False}]
        )
        await _mcp_call(
            session,
            "myapp_change",
            {"target": {"scope": "page", "page": sid_page, "part": "list"}, "changes": contact_changes},
            on_step,
            "Réglages de contact (Paramètres)",
        )
        phone_s = next((f.value.strip() for f in bundle.facts if f.field == "phone" and f.value.strip()), "")
        credit_lines = [bp.app_name]
        if bp.tagline:
            credit_lines.append(bp.tagline[:100])
        if addr:
            credit_lines.append(f"Adresse : {addr}")
        if phone_s:
            credit_lines.append(f"Téléphone : {phone_s}")
        if bundle.website_url:
            credit_lines.append(f"Site officiel : {bundle.website_url}")
        credit_lines.append(f"© {datetime.now().year} {bp.app_name}")
        credits_txt = "\n".join(credit_lines)
        await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "page", "page": sid_page, "part": "list"},
                "changes": [
                    {"intent": "visibility", "item": "credits", "value": True},
                    {"intent": "texts", "item": "credits.content", "value": credits_txt[:500]},
                ],
            },
            on_step,
            "Crédits de l'application",
        )

    # 6. Bold Typography (use real OSINT brand font if available, else Plus Jakarta Sans)
    title_font = bundle.brand_fonts[0] if bundle.brand_fonts else "Plus Jakarta Sans"
    body_font = bundle.brand_fonts[1] if len(bundle.brand_fonts) >= 2 else "Inter"
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "typography"},
            "changes": [
                {"intent": "fonts", "role": "titles", "item": "main_title", "detail": "family", "value": f"{title_font}:700"},
                {"intent": "fonts", "role": "titles", "item": "heading_1", "detail": "family", "value": f"{title_font}:700"},
                {"intent": "fonts", "role": "titles", "item": "heading_2", "detail": "family", "value": f"{title_font}:600"},
            ],
        },
        on_step,
        f"Typographie : {title_font} Bold / {body_font}",
    )


_EN_DAYS = (
    (r"\bMonday\b", "Lundi"),
    (r"\bTuesday\b", "Mardi"),
    (r"\bWednesday\b", "Mercredi"),
    (r"\bThursday\b", "Jeudi"),
    (r"\bFriday\b", "Vendredi"),
    (r"\bSaturday\b", "Samedi"),
    (r"\bSunday\b", "Dimanche"),
    (r"\bClosed\b", "Fermé"),
    (r"\bOpen 24 hours\b", "Ouvert 24h/24"),
)


def _fr_hours(raw: str) -> str:
    """Translate English weekday labels returned by Google Places into natural French."""
    out = raw.strip()
    for pat, repl in _EN_DAYS:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    return out


def public_address(bundle: OsintBundle) -> str:
    """Address shown to customers: OSINT notes in parentheses (sources, homonyms) never reach the app."""
    raw = next((f.value for f in bundle.facts if f.field == "address"), "")
    clean = re.sub(r"\s*\([^)]*\)", "", raw or "").strip(" ,;-")
    return clean or (f"{bundle.city}, France" if bundle.city else "")


async def _geocode_address(address: str, city: str) -> tuple[float, float]:
    """Geocode address via OpenStreetMap Nominatim (3.5s timeout) with sensible fallback."""
    query = address.strip() or f"{city}, France"
    try:
        async with httpx.AsyncClient(
            timeout=3.5,
            headers={"User-Agent": "AtelierGoodBarber/1.0 (Hackathon 2026)"},
        ) as client:
            r = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "json", "limit": "1"},
            )
            if r.status_code == 200:
                rows = r.json()
                if rows and rows[0].get("lat") and rows[0].get("lon"):
                    return float(rows[0]["lat"]), float(rows[0]["lon"])
    except Exception:  # noqa: BLE001
        pass
    low = f"{address} {city}".lower()
    if "corte" in low:
        return 42.3069, 9.1506
    if "bastia" in low:
        return 42.7028, 9.4500
    return 41.9192, 8.7386


async def _generate_content_plan(
    settings: Settings,
    state: SessionState,
    media_pack: MediaPack,
    available_pages: dict[str, str] | None = None,
    research_facts: list[str] | None = None,
) -> dict[str, Any]:
    """The build spec + content plan: Gemini picks pages, order, home and main button, and writes the content.

    `available_pages` maps each page key the engine can fill to the real data behind it."""
    bp = state.blueprint
    bundle = state.osint_bundle
    assert bp is not None and bundle is not None

    ctx_json = build_context(state, media_pack=media_pack)
    image_keys = list(media_pack.assets.keys())
    default_img = image_keys[0] if image_keys else None

    if settings.gemini_mode == "live":
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(
                timeout=25000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        arch_prof = get_archetype_profile(detect_site_archetype(bundle, bp))
        prompt = (
            "Tu es un directeur artistique et rédacteur éditorial senior pour GoodBarber.\n"
            "CAHIER DES CHARGES VALIDÉ PAR LE COMMERÇANT (il PRIME sur tout le reste : reprends ses titres de "
            "rubriques, son ton, sa promesse, ses points forts, ses conseils appliqués et ses interdits) :\n"
            f"{state.approach or '(aucun)'}\n\n"
            f"Archétype détecté : {arch_prof.label}.\n"
            f"Consignes éditoriales de cet archétype : {arch_prof.editorial_guidelines}\n\n"
            f"{GOODBARBER_MCP_UX_RULES}\n\n"
            "À partir de TOUTES les données OSINT ci-dessous (portfolio, offres/tarifs, services détaillés, "
            "articles de presse/site, concurrents, avis clients verbatim, FAQ, photos disponibles et approche), "
            "génère un plan de contenu 100 % personnalisé en JSON strict.\n\n"
            "RÈGLES STRICTES :\n"
            "- Tout en français naturel, chaleureux et professionnel.\n"
            "- N'invente JAMAIS un prix, un horaire, une adresse ou un numéro absent des données.\n"
            "- Utilise les `services_detailles`, `articles_site`, `concurrents` et `inspiration_concurrence` "
            "(adopte `ton_recommande`, mets en avant `differenciateurs` et `recommandations`, reprends les "
            "bonnes idées éditoriales de `bonnes_pratiques_secteur`, sans JAMAIS citer le nom d'un concurrent "
            "dans le texte public de l'application).\n"
            "- Les titres d'onglets (`tab_title`) DOIVENT faire 1 mot court <= 11 caractères (ex: Produits, Carte, Services, Galerie, Contact, À propos) pour ne jamais être tronqués.\n"
            "- Pour chaque `image_key`, choisis la clé exacte la plus cohérente dans `medias.content_images` (ou null si aucune).\n"
            "- Si `questions_faq` est fourni : termine `about.html_body` par `<h3>Questions fréquentes</h3>` et réponds à 2 à 4 de ces questions "
            "(`<p><strong>Question ?</strong><br>Réponse.</p>`) uniquement avec des faits du dossier ; saute toute question sans réponse dans le dossier, "
            "jamais de question sans sa réponse.\n"
            + UX_RULES
            + "- Le HTML (`html_body`) utilise uniquement `<p>`, `<h3>`, `<strong>`, `<ul><li>` et `<a href>` vers une source réelle (jamais de puces `·` manuelles, jamais de balise vide `<h3></h3>`).\n"
            + "- Chaque article (`articles_section.items` et `more_articles`) DOIT contenir un texte éditorial riche et concret de 2 à 3 paragraphes + un intertitre `<h3>` ou une liste `<ul><li>` (60 à 140 mots) basé uniquement sur les faits du dossier — jamais une fiche d'une seule phrase. Pour `more_articles.news` (Actualités), cite la source et la date réelles issues de `articles_site` et ajoute un lien `<a href=\"...\">Lire l'article source</a>` vers l'URL réelle.\n"
            + "- La rubrique `form` (Réserver / Devis / Signaler) est une page d'informations pratiques avec coordonnées directes et lien de réservation en ligne si disponible : ne promets JAMAIS dans la FAQ un « moteur de réservation intégré » inexistant.\n\n"
            "STRUCTURE DE L'APP (c'est TOI qui la décides, d'après le cahier des charges et les données) :\n"
            "- `pages` : les rubriques du menu, dans l'ordre (2 à 7). Clés possibles, avec les données réelles derrière : "
            f"{json.dumps(available_pages or {}, ensure_ascii=False)}. "
            "`articles` = rubrique principale (offre, carte, services). `news` et `portfolio` sont des rubriques d'articles "
            "en plus, à remplir dans `more_articles` (actus/presse avec lien vers l'article ; réalisations/produits phares). "
            "Ne prends que ce qui sert vraiment CETTE entreprise ; `form` = demande de réservation ou de devis.\n"
            "- `home` : les blocs de l'accueil de haut en bas parmi `cover` (visuels de la rubrique principale en plein écran), "
            "`welcome` (promesse + bouton), `reviews` (note publique réelle + un vrai avis client), "
            "`social` (bouton vers le réseau principal) et les clés de rubriques "
            "(`articles`, `news`, `portfolio`, `gallery`, `events`, `videos`, `map`).\n"
            "- `cta_page` : la clé de la rubrique vers laquelle mène le bouton de `welcome` (l'action la plus utile au client).\n"
            + (
                "\nRECHERCHES WEB COMPLÉMENTAIRES (vérifiées, avec source ; utilise-les) :\n- "
                + "\n- ".join(research_facts) + "\n"
                if research_facts else ""
            )
            + "\nFormat JSON attendu :\n"
            "{\n"
            '  "pages": [{"key": "articles", "title": "Carte"}, {"key": "form", "title": "Réserver"}, {"key": "map", "title": "Accès"}, {"key": "about", "title": "Histoire"}],\n'
            '  "home": ["cover", "welcome", "events", "social", "map"],\n'
            '  "cta_page": "form",\n'
            '  "more_articles": {"news": {"items": [{"title": "...", "summary": "1 phrase", "html_body": "<p>...</p>", "image_key": "img://..."}]}},\n'
            '  "design_direction": {\n'
            '    "menu_type": "tab_bar | clean_tab_bar | minimal_tab_bar | floating_tab_bar | bold_tab_bar (barre d\'onglets : 4 rubriques max + Accueil) | little_side_menu | side_menu | slate | grid",\n'
            '    "menu_type_many_pages": "little_side_menu | side_menu | slate | grid (utilisé si plus de 4 rubriques, pour ne jamais avoir d\'onglet « Plus »)",\n'
            '    "button_shape": "Square | Rounded | Round",\n'
            '    "header_layout": "Small | Medium",\n'
            '    "articles_list_template": "Visual Card | Immersive | Une Story | Grid Visual | Checkerboard | Enriched Classic",\n'
            '    "home_articles_template": "Visual Cards | Immersive Card Banner | Slideshow | Une Story | Enriched",\n'
            '    "gallery_layout": "Visual Card | Square | Ratio",\n'
            '    "map_layout": "Enriched | Visual | Split Enriched",\n'
            '    "icon_keywords": {"home": "house", "articles": "mot-clé anglais 1 mot ex: utensils/store/hammer/briefcase/calendar", "gallery": "camera", "map": "location", "about": "info"}\n'
            "  },\n"
            '  "hero": {"title": "...", "description": "2 phrases max", "cta": "Voir nos produits"},\n'
            '  "articles_section": {\n'
            '    "tab_title": "Produits",\n'
            '    "items": [\n'
            '      {"title": "...", "summary": "1 phrase", "html_body": "<p>...</p>", "image_key": "img://..."}\n'
            "    ]\n"
            "  },\n"
            '  "map_section": {\n'
            '    "tab_title": "Contact",\n'
            '    "title": "...", "summary": "1 phrase", "html_body": "<p>...</p>", "image_key": "img://..."\n'
            "  },\n"
            '  "about_section": {\n'
            '    "tab_title": "À propos",\n'
            '    "title": "À propos de ...", "html_body": "<p>...</p>", "quote": "avis client ou vide", "image_key": "img://..."\n'
            "  }\n"
            "}\n\n"
            f"Dossier OSINT complet :\n{ctx_json}"
        )
        models = list(
            dict.fromkeys(
                [settings.gemini_architect_model, "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]
            )
        )
        for model in models:
            try:
                resp = await client.aio.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                parsed = json.loads((getattr(resp, "text", None) or "").strip())
                if isinstance(parsed, dict) and parsed.get("articles_section"):
                    return parsed
            except Exception:  # noqa: BLE001
                continue

    # Rich deterministic fallback using real OSINT services/articles/facts
    address = public_address(bundle)
    hours = next((f.value for f in bundle.facts if f.field == "opening_hours"), "Horaires disponibles sur demande")
    desc = next((f.value for f in bundle.facts if f.field == "description"), bp.summary)
    items: list[dict[str, Any]] = []
    for idx, svc in enumerate(bundle.services_detail[:5]):
        items.append(
            {
                "title": svc.title,
                "summary": (svc.description or f"Découvrez {svc.title} chez {bp.app_name}.")[:140],
                "html_body": f"<p><strong>{svc.title}</strong></p><p>{svc.description or bp.summary}</p>",
                "image_key": image_keys[idx % len(image_keys)] if image_keys else None,
            }
        )
    if not items:
        for idx, sec_item in enumerate(bp.sections[0].items[:4] if bp.sections else []):
            items.append(
                {
                    "title": sec_item.title,
                    "summary": sec_item.subtitle,
                    "html_body": f"<p><strong>{sec_item.title}</strong></p><p>{sec_item.subtitle}</p>",
                    "image_key": image_keys[idx % len(image_keys)] if image_keys else None,
                }
            )
    quote = bundle.reviews[0].snippet if bundle.reviews else ""
    return {
        "hero": {"title": bp.tagline[:60], "description": desc[:180], "cta": "Découvrir"},
        "articles_section": {"tab_title": (bp.sections[0].title if bp.sections else "Produits")[:11], "items": items},
        "map_section": {
            "tab_title": "Contact",
            "title": bp.app_name,
            "summary": f"{address} — {hours}"[:140],
            "html_body": f"<p><strong>Adresse :</strong> {address}</p><p><strong>Horaires :</strong> {hours}</p>",
            "image_key": default_img,
        },
        "about_section": {
            "tab_title": "À propos",
            "title": f"À propos de {bp.app_name}",
            "html_body": f"<p>{desc}</p><p><strong>Horaires :</strong> {hours}</p>",
            "quote": quote,
            "image_key": default_img,
        },
    }


async def _fetch_as_data_uri(url: str) -> str | None:
    """Download an image URL and return a base64 data URI when GoodBarber rejects remote fetch."""
    import base64

    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200 or not r.content or len(r.content) > 6 * 1024 * 1024:
                return None
            ctype = (r.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
            if not ctype.startswith("image/"):
                ctype = "image/jpeg"
            return f"data:{ctype};base64,{base64.b64encode(r.content).decode()}"
    except Exception:  # noqa: BLE001
        return None


async def _usable_photo(candidates: list[str]) -> str | None:
    """First candidate as a data URI we checked ourselves. GoodBarber fetches https photos later and keeps
    the article without its photo when that fails: a grey slide in the home story."""
    for val in list(dict.fromkeys(c for c in candidates if c))[:4]:
        data_uri = val if val.startswith("data:image/") else await _fetch_as_data_uri(val)
        if data_uri and photo_is_usable(base64.b64decode(data_uri.split(",", 1)[1])):
            return data_uri
    return None


async def _polish_navigation_icons(
    session: Any,
    created_pages: dict[str, str],
    design_direction: dict[str, Any],
    on_step: Callable[[str, str, str], str],
) -> None:
    """Assign clean semantic v2 icons to every tab and translate Home/More to French."""
    app_state, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, "Vérification de la navigation")
    menu_zones = (app_state.get("menu") or {}).get("zones") or {}
    icon_kw = design_direction.get("icon_keywords") or {}

    page_role_by_id = {pid: role for role, pid in created_pages.items() if pid}
    for pg in app_state.get("pages") or []:
        if isinstance(pg, dict) and str(pg.get("type") or "") == "home" and pg.get("id"):
            page_role_by_id[str(pg["id"])] = "home"

    all_items: list[tuple[str, dict[str, Any]]] = []
    for zone_name, part_name in (("main", "menu_main"), ("body", "menu_body"), ("other", "menu_other")):
        for item in menu_zones.get(zone_name) or []:
            if isinstance(item, dict) and item.get("id"):
                all_items.append((part_name, item))

    for part_name, item in all_items:
        mid = str(item["id"])
        label = str(item.get("label") or "").strip()
        mtype = str(item.get("type") or "").lower()
        page_id = str(item.get("page") or "")
        role = page_role_by_id.get(page_id, "")

        if label.lower() == "home":
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "menu_item", "item": mid, "part": part_name},
                    "changes": [{"intent": "texts", "item": "item.title", "value": "Accueil"}],
                },
                on_step,
                "Onglet : Accueil",
            )
        elif label.lower() == "more" or mtype == "more_tab":
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "menu_item", "item": mid, "part": part_name},
                    "changes": [{"intent": "texts", "item": "item.title", "value": "Plus"}],
                },
                on_step,
                "Onglet : Plus",
            )
            continue

        default_role_icons = {
            "home": "house",
            "articles": "newspaper",
            "portfolio": "briefcase",
            "news": "newspaper",
            "gallery": "camera",
            "events": "calendar",
            "videos": "video",
            "form": "calendar",
            "map": "location",
            "about": "info",
        }
        query = str(
            icon_kw.get(role)
            or (icon_kw.get("articles") if role == "portfolio" else "")
            or default_role_icons.get(role, "")
        ).strip()
        if not query:
            continue
        res_ic, failed_ic = await _mcp_call(
            session,
            "myapp_get_app",
            {"target": {"scope": "menu_item", "item": mid}, "include": ["icons"], "query": query},
            on_step,
            f"Icône pour « {label or role} »",
        )
        if failed_ic:
            continue
        item_opts = res_ic.get("options")
        if isinstance(item_opts, list) and not any(isinstance(o, dict) and o.get("intent") == "icons" for o in item_opts):
            continue  # e.g. clean_tab_bar: main tabs show their label only, GoodBarber refuses an icon there
        icons = res_ic.get("icons") or []
        chosen = next((ic for ic in icons if isinstance(ic, dict) and ic.get("collection") == "v2"), None)
        if not chosen and icons and isinstance(icons[0], dict):
            chosen = icons[0]
        if chosen and chosen.get("icon_id"):
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "menu_item", "item": mid, "part": part_name},
                    "changes": [{"intent": "icons", "item": "item", "value": {"icon_id": chosen["icon_id"]}}],
                },
                on_step,
                f"Icône « {chosen.get('name') or query} »",
            )


async def _apply_content_and_home(
    session: Any,
    state: SessionState,
    plan: dict[str, Any],
    media_pack: MediaPack,
    media_resolver: dict[str, str],
    design_direction: dict[str, Any],
    on_step: Callable[[str, str, str], str],
) -> tuple[str, dict[str, str]]:
    """Create sections, publish verified content (zero empty tabs), and compose a bespoke Home."""
    bp = state.blueprint
    bundle = state.osint_bundle
    assert bp is not None and bundle is not None
    palette = next((p for p in bp.palettes if p.id == bp.selected_palette_id), bp.palettes[0])
    muted_ink = _harmonized_muted_ink(palette.text_primary, palette.background)

    address = public_address(bundle)
    phone = next((f.value for f in bundle.facts if f.field == "phone"), None)
    email = next((f.value for f in bundle.facts if f.field == "email"), None)

    all_asset_values = [a.source_value for a in media_pack.assets.values() if a.source_value]
    fallback_idx = 0

    def _resolve(key: Any, *, allow_fallback: bool = True) -> str | None:
        nonlocal fallback_idx
        if isinstance(key, str) and key in media_resolver:
            return media_resolver[key]
        if isinstance(key, str) and key.startswith(("https://", "data:image/")):
            return key
        if allow_fallback and all_asset_values:
            val = all_asset_values[fallback_idx % len(all_asset_values)]
            fallback_idx += 1
            return val
        return None

    created_pages: dict[str, str] = {}

    spec = plan.get("_spec") or build_spec(plan, {"articles": True, "map": True, "about": True}, ["articles", "map", "about"])
    titles = dict(spec["pages"])
    art_sec = plan.get("articles_section") or {}
    art_tab = titles["articles"]
    map_sec = plan.get("map_section") or {}
    map_tab = titles["map"]
    about_sec = plan.get("about_section") or {}
    about_tab = titles["about"]
    form_tab = titles.get("form", "")
    more_articles = plan.get("more_articles") if isinstance(plan.get("more_articles"), dict) else {}
    osint_or_all_photos = list(media_pack.assets.values())[:6]

    # Pages in the order of the build spec (= menu order).
    new_ids: dict[str, str] = {}
    for key, pname in spec["pages"]:
        res_page, _ = await _mcp_call(
            session,
            "myapp_add",
            {"add": {"kind": "page", "type": SPEC_PAGE_TYPES[key], "name": pname, "where": {"in_menu": True}}},
            on_step,
            f"Création de la rubrique « {pname} »",
        )
        new_ids[key] = _extract_id(res_page)

    # Authoritative re-sync of the created page IDs (by name: several pages may share a type).
    synced_app, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, "Synchronisation des rubriques")
    id_by_name = {
        str(pg.get("name") or "").strip().lower(): str(pg["id"])
        for pg in synced_app.get("pages") or []
        if isinstance(pg, dict) and pg.get("id")
    }
    for key, pname in spec["pages"]:
        if not new_ids.get(key, "").isdigit():
            new_ids[key] = id_by_name.get(pname.lower(), new_ids.get(key) or "")
    art_page_id = new_ids.get("articles") or art_tab
    gal_page_id = new_ids.get("gallery", "")
    map_page_id = new_ids.get("map") or map_tab
    about_page_id = new_ids.get("about", "")
    form_page_id = new_ids.get("form", "")
    events_page_id = new_ids.get("events", "")
    videos_page_id = new_ids.get("videos", "")
    created_pages.update({k: v for k, v in new_ids.items() if v})
    created_pages["articles"] = art_page_id
    created_pages["map"] = map_page_id
    # Pages are removed when they stay empty; the home only links to pages still present.

    for auto_hb in synced_app.get("home_blocks") or []:
        if isinstance(auto_hb, dict) and auto_hb.get("id"):
            await _mcp_call(
                session,
                "myapp_remove",
                {"target": {"scope": "home_block", "item": str(auto_hb["id"])}},
                on_step,
                "Nettoyage des blocs automatiques",
            )

    # Apply tailored list layouts on each page
    art_layout = str(design_direction.get("articles_list_template") or "Visual Card")
    article_pages = [(k, new_ids.get(k) or t) for k, t in spec["pages"] if SPEC_PAGE_TYPES[k] == "articles"]
    for key, page_id in article_pages:
        await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "page", "page": page_id, "part": "list"},
                "changes": [{"intent": "layout", "value": art_layout}],
            },
            on_step,
            f"Mise en page {art_layout} ({titles[key]})",
        )
    if gal_page_id:
        gal_layout = str(design_direction.get("gallery_layout") or "Square")
        await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "page", "page": gal_page_id, "part": "list"},
                "changes": [{"intent": "layout", "value": gal_layout}],
            },
            on_step,
            f"Mise en page {gal_layout} (Galerie)",
        )
    map_layout = str(design_direction.get("map_layout") or "Enriched")
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "page", "page": map_page_id, "part": "list"},
            "changes": [{"intent": "layout", "value": map_layout}],
        },
        on_step,
        f"Mise en page {map_layout} ({map_tab})",
    )

    # Publish Articles on every article page (NEVER pass show_summary_in_list with blocks!)
    sec_data, _ = await _mcp_call(
        session, "content_get", {"type": "section", "section_type": "article"}, on_step, "Lecture catégories articles"
    )
    article_sections = [x for x in sec_data.get("sections") or sec_data.get("items") or [] if isinstance(x, dict)]

    def _article_category(page_id: str, tab: str) -> int | None:
        fallback: int | None = None
        for sec in article_sections:
            cats = sec.get("categories") or []
            if cats and isinstance(cats[0], dict) and cats[0].get("id"):
                if str(sec.get("id") or "") == page_id or str(sec.get("title") or "").strip().lower() == tab.lower():
                    return int(cats[0]["id"])
                fallback = int(cats[0]["id"])
        return fallback if len(article_pages) == 1 else None  # never publish into another page's category

    now = datetime.now(timezone.utc)

    unillustrated_pages: set[str] = set()  # pages with a photo-less article: never shown as the full-screen story

    async def _publish_articles(page_id: str, tab: str, items: list[Any]) -> int:
        cat_id = _article_category(page_id, tab)
        if not cat_id:
            return 0
        published = 0
        for idx, item in enumerate([x for x in items if isinstance(x, dict)][:5]):
            title = str(item.get("title") or f"Article {idx + 1}")[:200]
            summary_txt = str(item.get("summary") or "")[:240]
            html_body = re.sub(r"<h3>\s*</h3>", "", str(item.get("html_body") or f"<p>{summary_txt or title}</p>"), flags=re.IGNORECASE)
            pub_date = (now - timedelta(days=idx * 2)).strftime("%Y-%m-%dT10:00:00+01:00")
            img_val = await _usable_photo([_resolve(item.get("image_key"), allow_fallback=True) or "", *all_asset_values])
            if not img_val:
                unillustrated_pages.add(page_id)
            blocks: list[dict[str, Any]] = []
            if img_val:
                blocks.append(
                    {
                        "kind": "photo",
                        "image": img_val,
                        "is_thumbnail": True,
                        "alt_text": title[:120],
                    }
                )
            blocks.append({"kind": "text", "text": html_body})
            base_payload: dict[str, Any] = {
                "type": "article",
                "title": title,
                "category_ids": [cat_id],
                "summary": summary_txt,
                "author": bp.app_name[:80],
                "date": pub_date,
                "blocks": blocks,
            }
            _, failed_art = await _mcp_call(
                session,
                "content_add",
                base_payload,
                on_step,
                f"Publication : « {title[:40]} »",
            )
            if not failed_art:
                published += 1
        return published

    main_items = art_sec.get("items") or []
    if spec.get("main_from"):  # the main page was promoted from an extra article page: take its articles too
        promoted = more_articles.get(spec["main_from"])
        main_items = main_items or (promoted.get("items") if isinstance(promoted, dict) else None) or []
    published_articles = await _publish_articles(art_page_id, art_tab, main_items)
    if published_articles == 0:  # zero empty tab: the main page goes if nothing could be published in it
        await _mcp_call(
            session, "myapp_remove", {"target": {"scope": "page", "page": art_page_id}}, on_step,
            f"Suppression de la rubrique vide « {art_tab} »",
        )
        created_pages.pop("articles", None)
    published_by_page: dict[str, int] = {"articles": published_articles}
    for key, page_id in article_pages:
        if key == "articles":
            continue
        extra = more_articles.get(key) if isinstance(more_articles.get(key), dict) else {}
        published_by_page[key] = await _publish_articles(page_id, titles[key], extra.get("items") or [])
        if published_by_page[key] == 0:
            await _mcp_call(
                session, "myapp_remove", {"target": {"scope": "page", "page": page_id}}, on_step,
                f"Suppression de la rubrique vide « {titles[key]} »",
            )
            created_pages.pop(key, None)

    # Publish Gallery Photos (with per-photo base64 fallback, and auto-remove empty gallery!)
    uploaded_photos = 0
    if gal_page_id:
        gal_sec_data, _ = await _mcp_call(
            session, "content_get", {"type": "section", "section_type": "photo"}, on_step, "Lecture galerie photo"
        )
        gal_sec_id: int | None = None
        for sec in gal_sec_data.get("sections") or gal_sec_data.get("items") or []:
            if isinstance(sec, dict) and sec.get("id"):
                gal_sec_id = int(sec["id"])
                if str(sec["id"]) == gal_page_id:
                    break
        if gal_sec_id:
            photos_payload = [
                {"image": a.source_value, "title": a.subject[:80], "description": a.subject[:180]}
                for a in osint_or_all_photos
            ]
            _, failed_batch = await _mcp_call(
                session,
                "content_add",
                {"type": "photo", "section_id": gal_sec_id, "photos": photos_payload},
                on_step,
                f"Ajout de {len(photos_payload)} photos dans la Galerie",
            )
            if not failed_batch:
                uploaded_photos = len(photos_payload)
            else:
                for a in osint_or_all_photos:
                    img_src = a.source_value
                    if img_src.startswith("https://"):
                        converted = await _fetch_as_data_uri(img_src)
                        if converted:
                            img_src = converted
                    _, f_one = await _mcp_call(
                        session,
                        "content_add",
                        {
                            "type": "photo",
                            "section_id": gal_sec_id,
                            "photos": [{"image": img_src, "title": a.subject[:80], "description": a.subject[:180]}],
                        },
                        on_step,
                        f"Photo : « {a.subject[:34]} »",
                    )
                    if not f_one:
                        uploaded_photos += 1
        if uploaded_photos == 0:
            await _mcp_call(
                session,
                "myapp_remove",
                {"target": {"scope": "page", "page": gal_page_id}},
                on_step,
                "Suppression de la galerie vide",
            )
            created_pages.pop("gallery", None)
            gal_page_id = ""

    # Publish Map / Contact place
    map_sec_data, _ = await _mcp_call(
        session, "content_get", {"type": "section", "section_type": "map"}, on_step, "Lecture catégories carte"
    )
    map_cat_id: int | None = None
    for sec in map_sec_data.get("sections") or map_sec_data.get("items") or []:
        if isinstance(sec, dict):
            cats = sec.get("categories") or []
            if cats and isinstance(cats[0], dict) and cats[0].get("id"):
                map_cat_id = int(cats[0]["id"])
                if str(sec.get("id") or "") == map_page_id:
                    break
    if map_cat_id and address:  # no known address: no invented place on the map
        lat, lon = await _geocode_address(address, bundle.city)
        map_blocks: list[dict[str, Any]] = []
        map_img = _resolve(map_sec.get("image_key"), allow_fallback=True)
        if map_img:
            map_blocks.append({"kind": "photo", "image": map_img, "is_thumbnail": True, "alt_text": bp.app_name})
        map_html = re.sub(r"<h3>\s*</h3>", "", str(map_sec.get("html_body") or f"<p>{bp.tagline}</p>"), flags=re.IGNORECASE)
        hours_fr = _fr_hours(next((f.value for f in bundle.facts if f.field == "opening_hours" and f.value.strip()), ""))
        if hours_fr and "horaire" not in map_html.lower():
            map_html += f"<p><strong>Horaires :</strong> {html.escape(hours_fr)}</p>"
        if phone and phone not in map_html:
            map_html += f'<p><strong>Téléphone :</strong> <a href="tel:{re.sub(r"[^0-9+]", "", phone)}">{html.escape(phone)}</a></p>'
        map_blocks.append({"kind": "text", "text": map_html})
        map_summary = _fr_hours(str(map_sec.get("summary") or address))
        if phone and phone not in map_summary:
            map_summary = f"{map_summary} · {phone}"
        map_payload: dict[str, Any] = {
            "type": "map",
            "title": str(map_sec.get("title") or bp.app_name)[:120],
            "category_ids": [map_cat_id],
            "summary": map_summary[:200],
            "address": address,
            "latitude": lat,
            "longitude": lon,
            "pin_color": palette.primary,
            "blocks": map_blocks,
        }
        if phone:
            map_payload["phone"] = phone
        if email:
            map_payload["email"] = email
        await _mcp_call(session, "content_add", map_payload, on_step, f"Ajout du lieu « {bp.app_name} »")

    # Publish About page (using the real numeric about_page_id + OSINT advantages/FAQ/explicit reviews/socials)
    if about_page_id.isdigit():
        about_blocks: list[dict[str, Any]] = []
        about_img = _resolve(about_sec.get("image_key"), allow_fallback=True)
        if about_img:
            about_blocks.append({"kind": "photo", "image": about_img, "is_thumbnail": True, "alt_text": bp.app_name})
        about_html = re.sub(r"<h3>\s*</h3>", "", str(about_sec.get("html_body") or f"<p>{bp.summary}</p>"), flags=re.IGNORECASE)
        merits = (
            (bundle.inspiration.advantages_to_highlight if bundle.inspiration else [])
            or bundle.review_merits
        )
        if merits and "<ul>" not in about_html:
            items_html = "".join(f"<li>{html.escape(m)}</li>" for m in merits[:4])
            about_html += f"<h3>Pourquoi nous choisir</h3><ul>{items_html}</ul>"
        # Explicit, clearly titled customer review section (never an unlabelled orphan quote at the bottom)
        pos_rev = next(
            (r for r in bundle.reviews if r.snippet and r.snippet.strip() and (r.rating is None or r.rating >= 4.0)),
            bundle.reviews[0] if bundle.reviews else None,
        )
        raw_quote = str(
            about_sec.get("quote")
            or (pos_rev.snippet if pos_rev else "")
            or (bundle.best_quotes[0] if bundle.best_quotes else "")
            or ""
        ).strip()
        if raw_quote:
            clean_q = raw_quote.rstrip(" .…")
            if len(clean_q) > 220:
                clean_q = clean_q[:220].rsplit(" ", 1)[0].rstrip(" ,;:.…") + "…"
            src_name = (pos_rev.source_name if pos_rev and pos_rev.source_name else "Google").strip()
            author_clean = _format_author(pos_rev.author if pos_rev else None)
            if pos_rev and pos_rev.rating and pos_rev.rating >= 4.0:
                st = round(pos_rev.rating)
                stars_line = f"<p><strong>{'★' * st}{'☆' * (5 - st)}</strong> · Avis vérifié sur {html.escape(src_name)}</p>"
            else:
                stars_line = f"<p><strong>Avis vérifié sur {html.escape(src_name)}</strong></p>"
            attrib = f" — {html.escape(author_clean)}" if author_clean else ""
            about_html += f"<h3>Avis clients</h3>{stars_line}<p><em>« {html.escape(clean_q)} »</em>{attrib}</p>"
        socials = social_profiles(bundle)
        if socials:
            soc_items: list[str] = []
            for so in socials[:5]:
                net_label = social_display_name(so.network)
                raw_h = (so.handle or "").strip()
                show_handle = bool(raw_h) and not re.match(r"^UC[A-Za-z0-9_-]{18,}$", raw_h)
                label_txt = f"{net_label} · {raw_h}" if show_handle else net_label
                soc_items.append(
                    f'<li><a href="{html.escape(so.url or "", quote=True)}">{html.escape(label_txt)}</a></li>'
                )
            about_html += f"<h3>Retrouvez-nous</h3><ul>{''.join(soc_items)}</ul>"
        about_blocks.append({"kind": "text", "text": about_html})
        await _mcp_call(
            session,
            "content_add",
            {"type": "page", "content_id": int(about_page_id), "blocks": about_blocks},
            on_step,
            f"Rédaction de la page « {about_tab} »",
        )

    # Request page: GoodBarber's MCP cannot add form fields, so it is a visual content page with hero photo & direct contact links.
    if form_page_id.isdigit():
        form_blocks: list[dict[str, Any]] = []
        form_img = all_asset_values[1] if len(all_asset_values) >= 2 else (all_asset_values[0] if all_asset_values else None)
        if form_img:
            form_blocks.append({"kind": "photo", "image": form_img, "is_thumbnail": True, "alt_text": f"{form_tab} — {bp.app_name}"[:120]})
        form_blocks.append({"kind": "text", "text": request_page_html(bp.app_name, form_tab, phone, email, bundle)})
        await _mcp_call(
            session,
            "content_add",
            {"type": "page", "content_id": int(form_page_id), "blocks": form_blocks},
            on_step,
            f"Rédaction de la page « {form_tab} »",
        )

    published_events = 0
    published_videos = 0
    # Publish OSINT Events if Agenda page was created
    if events_page_id:
        ev_sec_data, _ = await _mcp_call(
            session, "content_get", {"type": "section", "section_type": "event"}, on_step, "Lecture catégories agenda"
        )
        ev_cat_id: int | None = None
        for sec in ev_sec_data.get("sections") or ev_sec_data.get("items") or []:
            if isinstance(sec, dict):
                cats = sec.get("categories") or []
                if cats and isinstance(cats[0], dict) and cats[0].get("id"):
                    ev_cat_id = int(cats[0]["id"])
                    if str(sec.get("id") or "") == events_page_id:
                        break
        if ev_cat_id:
            paris = ZoneInfo("Europe/Paris")
            # Only events whose source gives a real date; the source gives no hour, so all-day events.
            for ev_start, ev_end, ev_title in dated_events(bundle.osint_events)[:4]:
                _, f_ev = await _mcp_call(
                    session,
                    "content_add",
                    {
                        "type": "event",
                        "title": ev_title[:180],
                        "category_ids": [ev_cat_id],
                        "starts_at": datetime.combine(ev_start, time(0, 0), paris).isoformat(),
                        "ends_at": datetime.combine(ev_end, time(23, 59), paris).isoformat(),
                        "all_day": True,
                        "blocks": [{"kind": "text", "text": f"<p>{ev_title}</p>"}],
                    },
                    on_step,
                    f"Événement : « {ev_title[:36]} »",
                )
                if not f_ev:
                    published_events += 1
        if published_events == 0:
            await _mcp_call(
                session,
                "myapp_remove",
                {"target": {"scope": "page", "page": events_page_id}},
                on_step,
                "Suppression de l'agenda vide",
            )
            created_pages.pop("events", None)
            events_page_id = ""

    # Publish OSINT Videos if Videos page was created
    if videos_page_id:
        vid_sec_data, _ = await _mcp_call(
            session, "content_get", {"type": "section", "section_type": "video"}, on_step, "Lecture catégories vidéos"
        )
        vid_cat_id: int | None = None
        for sec in vid_sec_data.get("sections") or vid_sec_data.get("items") or []:
            if isinstance(sec, dict):
                cats = sec.get("categories") or []
                if cats and isinstance(cats[0], dict) and cats[0].get("id"):
                    vid_cat_id = int(cats[0]["id"])
                    if str(sec.get("id") or "") == videos_page_id:
                        break
        if vid_cat_id:
            for v in bundle.media_videos[:4]:
                embed_info = extract_playable_video_embed(v.url)
                if not embed_info:
                    continue
                embed_url, _thumb = embed_info
                iframe = f'<iframe width="100%" height="315" src="{embed_url}" frameborder="0" allowfullscreen></iframe>'
                _, f_vid = await _mcp_call(
                    session,
                    "content_add",
                    {
                        "type": "video",
                        "title": (v.title or f"Vidéo {bp.app_name}")[:180],
                        "author": bp.app_name[:80],
                        "category_ids": [vid_cat_id],
                        "player_embed": iframe,
                    },
                    on_step,
                    f"Vidéo : « {(v.title or bp.app_name)[:36]} »",
                )
                if not f_vid:
                    published_videos += 1
        if published_videos == 0:
            await _mcp_call(
                session,
                "myapp_remove",
                {"target": {"scope": "page", "page": videos_page_id}},
                on_step,
                "Suppression de la rubrique vidéos vide",
            )
            created_pages.pop("videos", None)
            videos_page_id = ""

    # 5. Compose a bespoke, clean Home screen (with verified real block IDs — ZERO Lorem ipsum!)
    async def _add_home_block_and_get_id(add_payload: dict[str, Any], label: str) -> str:
        before_state, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, None)
        before_ids = {str(b.get("id")) for b in (before_state.get("home_blocks") or []) if isinstance(b, dict) and b.get("id")}
        res_hb, _ = await _mcp_call(session, "myapp_add", {"add": add_payload}, on_step, label)
        direct_id = _extract_id(res_hb)
        if direct_id and direct_id.isdigit():
            return direct_id
        after_state, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, None)
        for b in reversed(after_state.get("home_blocks") or []):
            if isinstance(b, dict) and b.get("id") and str(b["id"]) not in before_ids:
                return str(b["id"])
        return direct_id

    live_pages = {key: created_pages.get(key, "") for key, _ in spec["pages"]}
    cta_key = spec["cta"] if live_pages.get(spec["cta"]) else next(
        (k for k, _ in spec["pages"] if live_pages.get(k) and k not in ("map", "about")), "map"
    )
    cta_page_id = live_pages.get(cta_key) or map_page_id
    published_by_page.update({"gallery": uploaded_photos, "events": published_events, "videos": published_videos})
    is_light_primary = relative_luminance(palette.primary) > 0.42
    btn_fg = palette.text_primary if is_light_primary else "#FFFFFF"
    on_white_accent = (
        palette.primary_dark
        if (is_light_primary and relative_luminance(palette.primary_dark) <= 0.35)
        else (palette.text_primary if is_light_primary else palette.primary)
    )
    title_color = {"intent": "colors", "role": "titles", "item": "header", "detail": "color", "value": palette.text_primary}
    view_all_color = {"intent": "colors", "item": "view_all", "detail": "color", "value": on_white_accent}

    async def _content_block(
        page_id: str, name: str, changes: list[dict[str, Any]], label: str, *, header: str = "", hide_meta: bool = False
    ) -> None:
        """Readability rules: a visible title says what the block is; offers never show a post date or an author."""
        hb_id = await _add_home_block_and_get_id(
            {"kind": "home_block", "type": "content", "source": page_id, "name": name},
            f"Bloc d'accueil : « {name} »",
        )
        if not hb_id:
            return
        target = {"scope": "home_block", "item": hb_id, "part": "block"}
        if header:
            changes = [*changes, {"intent": "visibility", "item": "header", "value": True}, {"intent": "texts", "item": "header.title", "value": header[:40]}]
        await _mcp_call(session, "myapp_change", {"target": target, "changes": changes}, on_step, label)
        if hide_meta:  # separate call: a layout without these items must not lose the changes above
            await _mcp_call(
                session, "myapp_change",
                {"target": target, "changes": [{"intent": "visibility", "item": "author", "value": False}, {"intent": "visibility", "item": "info_above", "value": False}]},
                on_step, f"Sans date ni auteur ({name})",
            )

    async def _text_block(name: str, title: str, description: str, button: str, link: dict[str, str]) -> None:
        hb_id = await _add_home_block_and_get_id({"kind": "home_block", "type": "about", "name": name}, f"Bloc d'accueil : {name}")
        if hb_id:
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "home_block", "item": hb_id, "part": "block"},
                    "changes": [
                        {"intent": "texts", "item": "title", "value": title[:70]},
                        {"intent": "texts", "item": "description", "value": description[:220]},
                        {"intent": "texts", "item": "button", "value": button[:22]},
                        {"intent": "link", "item": "button.link", "value": link},
                        {"intent": "colors", "role": "backgrounds", "item": "widget.background", "detail": "color", "value": "#FFFFFF"},
                        {"intent": "colors", "role": "titles", "item": "title", "detail": "color", "value": palette.text_primary},
                        {"intent": "colors", "role": "texts", "item": "description", "detail": "color", "value": muted_ink},
                        {"intent": "colors", "role": "buttons", "item": "button.background", "detail": "color", "value": palette.primary},
                        {"intent": "colors", "role": "buttons", "item": "button.text", "detail": "color", "value": btn_fg},
                    ],
                },
                on_step,
                f"Personnalisation du bloc {name}",
            )

    async def _social_block(profiles: list[Any]) -> bool:
        """Native GoodBarber social block: one icon per real account (links are set one element at a time)."""
        links = [(SOCIAL_BLOCK_NETWORKS[so.network.lower()], so.url) for so in profiles if so.network.lower() in SOCIAL_BLOCK_NETWORKS and so.url]
        links = list(dict.fromkeys(links))[:5]
        if len(links) < 1:
            return False
        hb_id = await _add_home_block_and_get_id({"kind": "home_block", "type": "social", "name": "Suivez-nous"}, "Bloc d'accueil : réseaux sociaux")
        if not hb_id:
            return False
        block = {"scope": "home_block", "item": hb_id}
        await _mcp_call(
            session, "myapp_change",
            {"target": block, "changes": [
                {"intent": "visibility", "item": "header", "value": True},
                {"intent": "texts", "item": "header.title", "value": "Suivez-nous"},
                title_color,  # GoodBarber's default is white on a white block
            ]},
            on_step, "Titre du bloc « Suivez-nous »",
        )
        for _ in links:
            await _mcp_call(session, "myapp_add", {"add": {"kind": "block_link", "in": hb_id}}, on_step, None)
        # intent="link" is required so GoodBarber returns `elements` with the real link refs.
        refs = element_refs(
            _result_json(await session.call_tool("myapp_get_app", {"target": block, "intent": "link"})),
            "link",
        )
        if not refs:
            await _mcp_call(session, "myapp_remove", {"target": block}, on_step, "Nettoyage bloc social non configuré")
            return False
        for ref, (network, url) in zip(refs, links):
            await _mcp_call(
                session, "myapp_change",
                {"target": {**block, "element": ref}, "changes": [
                    {"intent": "link", "item": "link.network", "value": network},
                    {"intent": "texts", "item": "link.url", "value": url[:255]},
                ]},
                on_step, f"Lien {network}",
            )
        return True

    cover_layout = str(design_direction.get("home_articles_template") or "")
    # Only these templates accept fullscreen.enabled on a content block (checked live; Slideshow refuses it).
    if cover_layout not in ("Immersive Story", "Immersive Card Banner", "Une Story"):
        cover_layout = "Immersive Story"
    list_layout = str(design_direction.get("home_articles_template") or "Visual Cards")
    if list_layout == cover_layout:
        list_layout = "Visual Cards"
    hero = plan.get("hero") or {}
    socials = social_profiles(bundle)

    async def _home_block(key: str) -> None:
        if key == "cover" and published_articles > 0 and art_page_id not in unillustrated_pages:
            # Arrival: the main page's visuals full screen (edge_to_edge exists only on card templates).
            await _content_block(
                art_page_id,
                art_tab,
                [
                    {"intent": "layout", "value": cover_layout},
                    {"intent": "style", "item": "fullscreen.enabled", "value": True},
                    {"intent": "visibility", "item": "header", "value": False},
                ],
                "Accueil plein écran",
                hide_meta=True,
            )
        elif key == "welcome":
            booking = bundle.booking_links[0] if bundle.booking_links else ""
            await _text_block(
                "Bienvenue",
                str(hero.get("title") or bp.tagline),
                str(hero.get("description") or bp.summary),
                "Réserver" if booking else str(hero.get("cta") or titles.get(cta_key, art_tab)),
                {"url": booking} if booking else {"page": cta_page_id},  # the real booking tool beats our form
            )
        elif key == "reviews" and (highlight := review_highlight(bundle)):
            target_page = about_page_id or cta_page_id
            await _text_block(
                "Avis clients",
                highlight["title"],
                highlight["description"],
                "Voir les avis" if about_page_id else titles.get(cta_key, art_tab),
                {"page": target_page},  # internal page link always works in GoodBarber preview & app
            )
        elif key == "social" and socials and await _social_block(socials):
            pass
        elif key == "social" and socials:  # native block refused: one button to the main network
            names = ", ".join(dict.fromkeys(social_display_name(so.network) for so in socials[:4]))
            await _text_block(
                "Suivez-nous",
                "Suivez-nous",
                f"Nos nouveautés au quotidien sur {names}.",
                social_display_name(socials[0].network),
                {"url": socials[0].url or ""},
            )
        elif key == "map":
            await _content_block(
                map_page_id, map_tab, [{"intent": "layout", "value": "Enriched"}, title_color, view_all_color],
                f"Template pleine largeur ({map_tab})", header="Nous trouver",
            )
        elif key == "gallery" and gal_page_id and uploaded_photos >= 2:
            await _content_block(
                gal_page_id, titles["gallery"], [{"intent": "layout", "value": "Grid"}, title_color],  # Grid has no "view all" colour
                "Template Galerie sur l'accueil", header=titles["gallery"],
            )
        elif key in ("articles", "news", "portfolio") and published_by_page.get(key) and live_pages.get(key):
            await _content_block(
                live_pages[key], titles[key], [{"intent": "layout", "value": list_layout}, title_color, view_all_color],
                f"Template {list_layout} ({titles[key]})", header=titles[key], hide_meta=key != "news",
            )
        elif key in ("events", "videos") and published_by_page.get(key) and live_pages.get(key):
            await _content_block(live_pages[key], titles[key], [title_color, view_all_color], f"Couleurs du bloc « {titles[key]} »", header=titles[key])

    for key in spec["home"]:
        await _home_block(key)

    # 6. Polish navigation icons (v2 semantic icons) + French labels ("Accueil", "Plus")
    await _polish_navigation_icons(session, created_pages, design_direction, on_step)

    rubriques = [t for k, t in spec["pages"] if k in created_pages]
    summary = (
        f"Votre application {bp.app_name} a été construite dans GoodBarber avec une direction artistique "
        f"sur mesure ({palette.name}, navigation {design_direction.get('menu_type')}, boutons {design_direction.get('button_shape')}), "
        f"{published_articles} contenus illustrés dans « {art_tab} »"
        f"{f', {uploaded_photos} photos en Galerie' if uploaded_photos else ''}, "
        f"et {len(rubriques)} rubriques complètes ({', '.join(rubriques)}). "
        f"Vérifiez l'aperçu GoodBarber et demandez-moi n'importe quel ajustement ici."
    )
    return summary, created_pages

def request_page_html(name: str, title: str, phone: str | None, email: str | None, bundle: OsintBundle) -> str:
    """Body of the quote/booking page: what to send and how, with tap-to-call / tap-to-write / booking links."""
    clean_name = name.strip()
    low_title = title.lower()
    asks = "devis" in low_title
    reports = "signal" in low_title
    books = "réserv" in low_title or "reserv" in low_title
    if reports:
        intro = (
            f"Un problème sur l'espace public (voirie, éclairage, propreté, dépôt sauvage) ? "
            f"Signalez-le à <strong>{html.escape(clean_name)}</strong>."
        )
    elif asks:
        intro = f"Un projet ? Recevez votre devis de <strong>{html.escape(clean_name)}</strong>."
    elif books:
        intro = f"Préparez votre réservation auprès de <strong>{html.escape(clean_name)}</strong> en quelques instants."
    else:
        intro = f"Une demande ? Réponse rapide de <strong>{html.escape(clean_name)}</strong>."
    parts = [f"<p>{intro}</p>"]
    if asks:
        parts.append("<h3>Pour un devis précis, indiquez</h3><ul><li>la nature des travaux</li><li>les dimensions ou la surface</li>"
                     "<li>l'adresse du chantier</li><li>quelques photos si possible</li></ul>")
    elif reports:
        parts.append("<h3>Pour un signalement utile, indiquez</h3><ul><li>le lieu précis (adresse ou repère)</li>"
                     "<li>ce que vous constatez</li><li>une photo si possible</li><li>vos coordonnées si vous souhaitez une réponse</li></ul>")
    elif books:
        parts.append(
            "<h3>Pour réserver facilement, préparez</h3><ul>"
            "<li>la date et le créneau souhaités</li>"
            "<li>le nombre de personnes et vos éventuelles options</li>"
            "<li>vos coordonnées de contact pour la confirmation</li></ul>"
        )
    hours_raw = next((f.value.strip() for f in bundle.facts if f.field == "opening_hours" and f.value.strip()), "")
    if hours_raw:
        parts.append(f"<p><strong>Horaires :</strong> {html.escape(_fr_hours(hours_raw))}</p>")
    addr = public_address(bundle)
    if addr:
        parts.append(f"<p><strong>Adresse :</strong> {html.escape(addr)}</p>")
    links: list[str] = []
    booking_url = bundle.booking_links[0] if bundle.booking_links else (bundle.website_url if books and bundle.website_url else None)
    if booking_url:
        links.append(f'<li><a href="{html.escape(booking_url, quote=True)}">Réserver en ligne</a></li>')
    if phone:
        links.append(f'<li><a href="tel:{re.sub(r"[^0-9+]", "", phone)}">Appeler le {html.escape(phone.strip())}</a></li>')
    if email:
        links.append(f'<li><a href="mailto:{html.escape(email.strip(), quote=True)}?subject={html.escape(title, quote=True)}">Écrire à {html.escape(email.strip())}</a></li>')
    if links:
        parts.append(f"<h3>Nous contacter</h3><ul>{''.join(links)}</ul>")
    return "".join(parts)


def element_refs(read: dict[str, Any], kind: str) -> list[str]:
    """Refs ("link:123") of a block's elements; myapp_get_app groups them: [{"kind", "elements": [{"ref"}]}]."""
    return [
        str(e["ref"])
        for group in read.get("elements") or []
        if isinstance(group, dict) and group.get("kind") == kind
        for e in group.get("elements") or []
        if isinstance(e, dict) and e.get("ref")
    ]


# Home blocks that show a page or a fixed widget are never "empty"; text blocks are when no text was set.
_SELF_FILLED_BLOCKS = {"content", "social", "separator", "navigation", "logo", "copyright", "login_button", "shortcuts", "ads"}


def block_is_empty(block_type: str, options: list[Any]) -> bool:
    if block_type in _SELF_FILLED_BLOCKS:
        return False
    texts = [str(o.get("current") or "").strip() for o in options if isinstance(o, dict) and o.get("intent") == "texts"]
    # GoodBarber fills a new text block with "Lorem ipsum" placeholders: still empty for a customer.
    return bool(texts) and (not any(texts) or any("lorem ipsum" in t.lower() for t in texts))


async def _drop_empty_new_blocks(session: Any, before: set[str], on_step: Callable[[str, str, str], str]) -> None:
    """Remove home blocks the finishing pass added but left without any text."""
    app_state = _result_json(await session.call_tool("myapp_get_app", {}))
    for b in app_state.get("home_blocks") or []:
        if not isinstance(b, dict) or str(b.get("id")) in before:
            continue
        target = {"scope": "home_block", "item": str(b["id"])}
        opts = _result_json(await session.call_tool("myapp_get_app", {"target": target})).get("options") or []
        if block_is_empty(str(b.get("type") or ""), opts):
            await _mcp_call(session, "myapp_remove", {"target": target}, on_step, f"Retrait d'un bloc resté vide « {b.get('name')} »")


async def _free_finish(
    session: Any,
    settings: Settings,
    state: SessionState,
    plan: dict[str, Any],
    media_pack: MediaPack,
    media_resolver: dict[str, str],
    on_step: Callable[[str, str, str], str],
) -> str:
    """Free MCP pass on top of the engine's build; budgeted, no deletion, never fails the build."""
    from google.genai import types

    if settings.gemini_mode != "live" or not settings.gemini_api_key.strip():
        return ""
    spec = plan.get("_spec") or {}
    app_state, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, "Lecture de l'app (finitions)")
    brief = (
        f"{FINISH_TASK}\n\nÉTAT RÉEL DE L'APP :\n{json.dumps(app_state, ensure_ascii=False)[:6000]}\n\n"
        f"Cahier des charges :\n{state.approach or ''}\n\n"
        f"Structure posée par le moteur : rubriques {[t for _, t in spec.get('pages', [])]}, accueil {spec.get('home')}.\n\n"
        f"Dossier & médias :\n{build_context(state, media_pack=media_pack)}"
    )
    labels: dict[str, str] = {}
    writes: list[str] = []

    def track(step_id: str, label_or_status: str, detail: str) -> str:
        # Count applied changes: a pass that only read the app must not claim it changed anything.
        if step_id and label_or_status == "failed" and labels.get(step_id, "").startswith("Lecture"):
            label_or_status, detail = "done", "Élément déjà modifié : l'agent relit l'app."  # a stale read harms nothing
        sid = on_step(step_id, label_or_status, detail)
        if not step_id:
            labels[sid] = label_or_status
        elif label_or_status == "done" and not labels.get(step_id, "Lecture").startswith(("Lecture", "Génération")):
            writes.append(labels[step_id])
        return sid

    before = {str(b.get("id")) for b in app_state.get("home_blocks") or [] if isinstance(b, dict)}
    try:
        reply = await asyncio.wait_for(
            _run_loop_on_session(
                session=session,
                settings=settings,
                system_prompt=BASE_RULES,
                contents=[types.Content(role="user", parts=[types.Part.from_text(text=brief)])],
                on_step=track,
                media_resolver=media_resolver,
                max_steps=14,
                allowed_tools=FINISH_TOOLS,
            ),
            timeout=FINISH_TIMEOUT_S,
        )
        await _drop_empty_new_blocks(session, before, on_step)
        if not writes:
            return ""
        if reply.strip() == "Modifications appliquées dans GoodBarber.":  # loop ran out of turns: report what really changed
            return f"{len(writes)} ajustement(s) : " + ", ".join(writes[:4])
        return reply
    except Exception as exc:  # noqa: BLE001 - the base app is already complete
        logger.warning("Free finishing pass stopped: %s", exc)
        try:
            await _drop_empty_new_blocks(session, before, on_step)
        except Exception:  # noqa: BLE001
            pass
        return f"{len(writes)} ajustement(s) appliqué(s) avant l'arrêt" if writes else ""


async def build_goodbarber_app(
    settings: Settings,
    webzine_id: str,
    state: SessionState,
    on_milestone: Callable[[str, str, str, str], None],
    on_step: Callable[[str, str, str], str],
    media_resolver: dict[str, str],
) -> tuple[str, list[Any]]:
    """Run the fast deterministic GoodBarber build pipeline + 1-shot personalized AI content."""
    from google.genai import types

    bundle = state.osint_bundle
    blueprint = state.blueprint
    if blueprint is None or bundle is None:
        raise ValueError("Plan ou dossier de recherche manquant.")

    on_milestone("reset", "Préparation de l'espace", "running", "Mise au propre du brouillon GoodBarber…")
    on_milestone("media", "Création des visuels", "running", "Validation des photos et du logo…")
    on_milestone("design", "Identité visuelle & navigation", "pending", "Charte graphique, logo, polices et menu")
    on_milestone("research", "Recherches complémentaires", "running", "Ce qui manque à l'analyse : agenda, réseaux, carte…")
    on_milestone("content", "Rubriques & contenus", "pending", "Rédaction personnalisée et publication")
    on_milestone("home", "Page d'accueil & vérification", "pending", "Composition de l'accueil")
    on_milestone("finish", "Finitions sur mesure", "pending", "Touches propres à l'entreprise")

    media_task = asyncio.create_task(prepare_media_pack(bundle, blueprint, settings))
    research_task = asyncio.create_task(research_gaps(settings, bundle, build_context(state)))

    async with open_mcp_session(webzine_id) as session:
        # 1. Deterministic Reset (pure Python, 0 tokens)
        root_data = await _deterministic_reset(session, on_step)
        on_milestone("reset", "Préparation de l'espace", "done", "Brouillon prêt")

        # 2. Media Pack
        media_pack = await media_task
        media_resolver.clear()
        media_resolver.update(media_pack.resolver_map())
        nb_img = len(media_pack.assets)
        logo_note = " + logo officiel" if media_pack.logo_https_url else ""
        on_milestone("media", "Création des visuels", "done", f"{nb_img} visuel(s) prêt(s){logo_note}")

        # 3. Personalized Content Plan & Creative Direction (1 fast AI JSON call)
        on_milestone("design", "Identité visuelle & navigation", "running", "Choix de la direction artistique et des contenus…")
        research_facts, research_note = await research_task
        on_milestone("research", "Recherches complémentaires", "done", research_note)
        archetype_id = detect_site_archetype(bundle, blueprint)
        recs = recommend_osint_sections(bundle, archetype_id)
        n_events = len(dated_events(bundle.osint_events))
        page_data = {
            "articles": f"{len(bundle.services_detail)} offre(s)/service(s), {len(bundle.portfolio_items)} réalisation(s)",
            "news": f"{len(bundle.scraped_articles)} article(s) du site ou de la presse" if len(bundle.scraped_articles) >= 2 else "",
            "portfolio": f"{len(bundle.portfolio_items)} réalisation(s)/produit(s) phare(s)" if len(bundle.portfolio_items) >= 2 else "",
            "gallery": f"{len(media_pack.assets)} visuel(s)" if len(media_pack.assets) >= 2 else "",
            "events": f"{n_events} événement(s) daté(s)" if n_events else "",
            "videos": f"{len(bundle.media_videos)} vidéo(s)" if recs["include_videos"] else "",
            "form": "formulaire de réservation ou de devis",
            "map": "adresse, horaires, téléphone",
            "about": "histoire, points forts, avis, FAQ",
        }
        page_data = {k: v for k, v in page_data.items() if v}
        plan = await _generate_content_plan(
            settings, state, media_pack, available_pages=page_data, research_facts=research_facts
        )
        more = plan.get("more_articles") if isinstance(plan.get("more_articles"), dict) else {}
        available = {k: True for k in page_data}
        for extra in ("news", "portfolio"):  # an extra article page needs articles written for it
            available[extra] = extra in page_data and bool(((more.get(extra) or {}) if isinstance(more.get(extra), dict) else {}).get("items"))
        available["reviews"] = review_highlight(bundle) is not None
        available["social"] = bool(social_profiles(bundle))
        default_order = [k for k in recs["page_order"] if k != "form" or recs["include_form"]]
        arch_prof = get_archetype_profile(archetype_id)
        default_titles = {
            **SPEC_DEFAULT_TITLES,
            "articles": arch_prof.default_tab_title,
            "form": recs["form_tab_title"],
        }
        plan["_spec"] = build_spec(plan, available, default_order, default_titles=default_titles)
        plan_step = on_step("", f"Plan : {' · '.join(t for _, t in plan['_spec']['pages'])} — accueil : {', '.join(plan['_spec']['home'])}", "")
        on_step(plan_step, "done", "")
        design_direction = _choose_design_direction(
            sector=blueprint.sector,
            raw_dir=plan.get("design_direction") if isinstance(plan, dict) else None,
            tab_count=len(plan["_spec"]["pages"]),
            archetype_id=archetype_id,
        )

        # 4. Tailored Design System (palette, buttons, header, logo, menu, bold typography)
        await _apply_design_system(session, state, media_pack, root_data, design_direction, on_step)
        on_milestone("design", "Identité visuelle & navigation", "done", "Charte, en-tête, polices et menu personnalisés")

        # 5. Create sections, publish content, build Home, and polish icons
        on_milestone("content", "Rubriques & contenus", "running", "Création des rubriques et publication des contenus…")
        on_milestone("home", "Page d'accueil & vérification", "running", "Mise en page de l'accueil et des icônes…")
        final_summary, _ = await _apply_content_and_home(
            session=session,
            state=state,
            plan=plan,
            media_pack=media_pack,
            media_resolver=media_resolver,
            design_direction=design_direction,
            on_step=on_step,
        )
        on_milestone("content", "Rubriques & contenus", "done", "Rubriques et contenus illustrés en ligne")
        on_milestone("home", "Page d'accueil & vérification", "done", "Accueil composé et prêt")

        on_milestone("finish", "Finitions sur mesure", "running", "L'agent choisit les meilleurs outils GoodBarber…")
        finish_note = await _free_finish(session, settings, state, plan, media_pack, media_resolver, on_step)
        on_milestone("finish", "Finitions sur mesure", "done", finish_note or "Base conservée telle quelle")
        if finish_note:
            final_summary = f"{final_summary}\n\nFinitions : {finish_note}"

    context_json = build_context(state, media_pack=media_pack)
    chat_memory = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=f"{CHAT_TASK}\n\nApproche :\n{state.approach or ''}\n\nDonnées & médias :\n{context_json}"
                )
            ],
        ),
        types.Content(role="model", parts=[types.Part.from_text(text=final_summary)]),
    ]
    return final_summary, chat_memory


async def fetch_preview(webzine_id: str) -> tuple[str | None, str | None]:
    """Real GoodBarber preview link of the draft (valid one hour) and its expiry."""
    async with open_mcp_session(webzine_id) as session:
        result = await session.call_tool("myapp_get_preview", {})
    sc = getattr(result, "structured_content", None) or getattr(result, "structuredContent", None) or {}
    text, _ = _result_text(result)
    url = next((w for w in text.split() if w.startswith("https://")), None)
    return url, sc.get("expires_at")


async def fetch_menu_pages(webzine_id: str) -> list[tuple[str, str]]:
    """(page_id, label) of every page in the app menu, in menu order (Accueil first)."""
    async with open_mcp_session(webzine_id) as session:
        app = _result_json(await session.call_tool("myapp_get_app", {}))
    zones = (app.get("menu") or {}).get("zones") or {}
    items = [i for zone in zones.values() for i in (zone or []) if isinstance(i, dict)]
    return list(dict.fromkeys((str(i["page"]), str(i.get("label") or "")) for i in items if i.get("type") == "link" and i.get("page")))

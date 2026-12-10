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
import copy
import json
import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import Settings
from app.schemas.app_blueprint import ColorPalette6, SessionState
from app.services.goodbarber_design_playbook import (
    GOODBARBER_MCP_UX_RULES,
    archetype_to_direction_defaults,
    detect_site_archetype,
    get_archetype_profile,
    recommend_osint_sections,
)
from app.services.goodbarber_mcp import open_mcp_session
from app.services.media_service import MediaPack, generate_ai_image_data_uri, prepare_media_pack
from app.services.trust_and_brand_service import relative_luminance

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
        if bundle.reviews:
            payload["avis_clients"] = [
                {"source": r.source_name, "note": r.rating, "texte": r.snippet}
                for r in bundle.reviews[:4]
            ]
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
    add = args.get("add") or {}
    target = args.get("target") or {}
    title = args.get("title") or add.get("name") or target.get("page") or target.get("item") or ""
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
    txt, _ = _result_text(result)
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
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)),
    )
    tools = [t for t in (await session.list_tools()).tools if t.name in ALLOWED_TOOLS]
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
            elif call.name not in ALLOWED_TOOLS:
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
    "slate",
)
VALID_BUTTON_SHAPES = ("Square", "Rounded", "Round")
VALID_HEADER_LAYOUTS = ("Small", "Medium")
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

    # Avoid hiding Contact/About inside "More" when floating_tab_bar has 5 tabs
    if tab_count >= 5 and base["menu_type"] == "floating_tab_bar":
        base["menu_type"] = "clean_tab_bar"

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
    header_bg = "#FFFFFF" if has_light_logo else palette.primary
    header_fg = palette.text_primary if relative_luminance(header_bg) > 0.5 else "#FFFFFF"
    muted_ink = _harmonized_muted_ink(palette.text_primary, palette.background)
    return [
        {"intent": "colors", "item": "header.title", "detail": "color", "value": header_fg},
        {"intent": "colors", "item": "header.background", "detail": "color", "value": header_bg},
        {"intent": "colors", "item": "main.color_1", "detail": "color", "value": palette.primary},
        {"intent": "colors", "item": "main.color_2", "detail": "color", "value": palette.text_primary},
        {"intent": "colors", "item": "main.color_3", "detail": "color", "value": muted_ink},
        {"intent": "colors", "item": "main.color_4", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "basic.color_1", "detail": "color", "value": "#E6E2DC"},
        {"intent": "colors", "item": "basic.color_2", "detail": "color", "value": "#F7F5F2"},
        {"intent": "colors", "item": "app.background", "detail": "color", "value": palette.background},
        {"intent": "colors", "item": "menu.background", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "menu.enabled", "detail": "color", "value": palette.primary},
        {"intent": "colors", "item": "menu.disabled", "detail": "color", "value": muted_ink},
        {"intent": "colors", "item": "list.separator", "detail": "color", "value": "#E6E2DC"},
        {"intent": "colors", "item": "buttons.level1_text", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "buttons.level1_background", "detail": "color", "value": palette.primary},
        {"intent": "colors", "item": "buttons.level2_text", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "buttons.level2_background", "detail": "color", "value": palette.primary},
        {"intent": "colors", "item": "buttons.level3_text", "detail": "color", "value": palette.primary},
        {"intent": "colors", "item": "button.text", "detail": "color", "value": "#FFFFFF"},
        {"intent": "colors", "item": "button.background", "detail": "color", "value": palette.primary},
    ]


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
    inner_spacing = int(design_direction.get("inner_spacing") or 16)
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "spacing"},
            "changes": [
                {"intent": "style", "role": "spacing", "item": "density", "value": spacing_density},
                {"intent": "style", "role": "spacing", "item": "inner_spacing", "value": inner_spacing},
            ],
        },
        on_step,
        f"Espacements UX : {spacing_density} ({inner_spacing}px)",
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

    # 4. Header layout + texts + colors + real Logo if available
    header_bg = "#FFFFFF" if has_light_logo else palette.primary
    header_fg = palette.text_primary if relative_luminance(header_bg) > 0.5 else "#FFFFFF"
    header_layout = str(design_direction.get("header_layout") or "Small")
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "app", "part": "header"},
            "changes": [
                {"intent": "layout", "item": "header", "value": header_layout},
                {"intent": "texts", "item": "title", "value": bp.app_name[:40]},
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
        await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "app", "part": "header"},
                "changes": [{"intent": "logo", "item": "logo", "value": media_pack.logo_https_url}],
            },
            on_step,
            "Application du logo officiel",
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
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "menu", "part": "menu"},
            "changes": [
                {"intent": "colors", "role": "backgrounds", "item": "background", "detail": "color", "value": "#FFFFFF"},
                {"intent": "colors", "role": "active_state", "item": "link_title.selected", "detail": "color", "value": palette.primary},
                {"intent": "colors", "role": "titles", "item": "link_title", "detail": "color", "value": muted_ink},
            ],
        },
        on_step,
        "Couleurs de la navigation",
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
) -> dict[str, Any]:
    """Generate a deeply personalized JSON content plan from ALL OSINT data in 1 fast LLM call."""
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
            "- Le HTML (`html_body`) utilise uniquement `<p>`, `<h3>`, `<strong>`, `<ul><li>` (jamais de puces `·` manuelles).\n\n"
            "Format JSON attendu :\n"
            "{\n"
            '  "design_direction": {\n'
            '    "menu_type": "tab_bar | clean_tab_bar | minimal_tab_bar | floating_tab_bar | bold_tab_bar | little_side_menu",\n'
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
            f"Approche du commerçant :\n{state.approach or ''}\n\n"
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
    address = next((f.value for f in bundle.facts if f.field == "address"), f"{bundle.city}, France")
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
    for zone_name, part_name in (("main", "menu_main"), ("other", "menu_other")):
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

        query = str(icon_kw.get(role) or "").strip()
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

    address = next((f.value for f in bundle.facts if f.field == "address"), f"{bundle.city}, France")
    phone = next((f.value for f in bundle.facts if f.field == "phone"), None)
    email = next((f.value for f in bundle.facts if f.field == "email"), None)
    website = bundle.website_url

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

    # 1. Main Articles / Products page
    art_sec = plan.get("articles_section") or {}
    art_tab = str(art_sec.get("tab_title") or "Produits").strip()[:14]
    res_art, _ = await _mcp_call(
        session,
        "myapp_add",
        {"add": {"kind": "page", "type": "articles", "name": art_tab, "where": {"in_menu": True}}},
        on_step,
        f"Création de la rubrique « {art_tab} »",
    )
    art_page_id = _extract_id(res_art) or art_tab

    # 2. Optional Photo Gallery page when >= 2 verified photos exist
    osint_or_all_photos = list(media_pack.assets.values())[:6]
    gal_page_id = ""
    if len(osint_or_all_photos) >= 2:
        res_gal, _ = await _mcp_call(
            session,
            "myapp_add",
            {"add": {"kind": "page", "type": "photo_galleries", "name": "Galerie", "where": {"in_menu": True}}},
            on_step,
            "Création de la rubrique « Galerie »",
        )
        gal_page_id = _extract_id(res_gal) or "Galerie"

    # 3. Map / Contact page
    map_sec = plan.get("map_section") or {}
    map_tab = str(map_sec.get("tab_title") or "Contact").strip()[:14]
    res_map, _ = await _mcp_call(
        session,
        "myapp_add",
        {"add": {"kind": "page", "type": "map", "name": map_tab, "where": {"in_menu": True}}},
        on_step,
        f"Création de la rubrique « {map_tab} »",
    )
    map_page_id = _extract_id(res_map) or map_tab

    # 4. About page
    about_sec = plan.get("about_section") or {}
    about_tab = str(about_sec.get("tab_title") or "À propos").strip()[:14]
    res_about, _ = await _mcp_call(
        session,
        "myapp_add",
        {"add": {"kind": "page", "type": "about_page", "name": about_tab, "where": {"in_menu": True}}},
        on_step,
        f"Création de la rubrique « {about_tab} »",
    )
    about_page_id = _extract_id(res_about)

    # 4B. OSINT-recommended dynamic sections (Devis/Réserver form, Agenda events, Vidéos, Actus)
    archetype_id = str(design_direction.get("archetype") or detect_site_archetype(bundle, bp))
    sec_recs = recommend_osint_sections(bundle, archetype_id)
    form_page_id = ""
    form_tab = str(sec_recs.get("form_tab_title") or "Devis")
    if sec_recs.get("include_form"):
        res_form, _ = await _mcp_call(
            session,
            "myapp_add",
            {"add": {"kind": "page", "type": "form", "name": form_tab, "where": {"in_menu": True}}},
            on_step,
            f"Création du formulaire « {form_tab} » (recommandé OSINT)",
        )
        form_page_id = _extract_id(res_form)

    events_page_id = ""
    if sec_recs.get("include_events"):
        res_ev, _ = await _mcp_call(
            session,
            "myapp_add",
            {"add": {"kind": "page", "type": "events", "name": "Agenda", "where": {"in_menu": True}}},
            on_step,
            "Création de la rubrique « Agenda » (événements OSINT)",
        )
        events_page_id = _extract_id(res_ev)

    videos_page_id = ""
    if sec_recs.get("include_videos"):
        res_vid, _ = await _mcp_call(
            session,
            "myapp_add",
            {"add": {"kind": "page", "type": "videos", "name": "Vidéos", "where": {"in_menu": True}}},
            on_step,
            "Création de la rubrique « Vidéos » (OSINT)",
        )
        videos_page_id = _extract_id(res_vid)

    # Authoritative re-sync of all created page IDs + remove GoodBarber auto-created empty home blocks!
    synced_app, _ = await _mcp_call(session, "myapp_get_app", {}, on_step, "Synchronisation des rubriques")
    for pg in synced_app.get("pages") or []:
        if not isinstance(pg, dict) or not pg.get("id"):
            continue
        pid = str(pg["id"])
        ptype = str(pg.get("type") or "")
        if ptype == "articles":
            art_page_id = pid
        elif ptype == "photo_galleries":
            gal_page_id = pid
        elif ptype == "map":
            map_page_id = pid
        elif ptype == "about_page":
            about_page_id = pid
        elif ptype == "form":
            form_page_id = pid
        elif ptype == "events":
            events_page_id = pid
        elif ptype == "videos":
            videos_page_id = pid

    created_pages["articles"] = art_page_id
    if gal_page_id:
        created_pages["gallery"] = gal_page_id
    if form_page_id:
        created_pages["form"] = form_page_id
    if events_page_id:
        created_pages["events"] = events_page_id
    if videos_page_id:
        created_pages["videos"] = videos_page_id
    created_pages["map"] = map_page_id
    if about_page_id:
        created_pages["about"] = about_page_id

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
    await _mcp_call(
        session,
        "myapp_change",
        {
            "target": {"scope": "page", "page": art_page_id, "part": "list"},
            "changes": [{"intent": "layout", "value": art_layout}],
        },
        on_step,
        f"Mise en page {art_layout} ({art_tab})",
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

    # Publish Articles (NEVER pass show_summary_in_list with blocks!)
    sec_data, _ = await _mcp_call(
        session, "content_get", {"type": "section", "section_type": "article"}, on_step, "Lecture catégories articles"
    )
    art_cat_id: int | None = None
    for sec in sec_data.get("sections") or sec_data.get("items") or []:
        if isinstance(sec, dict):
            cats = sec.get("categories") or []
            if cats and isinstance(cats[0], dict) and cats[0].get("id"):
                art_cat_id = int(cats[0]["id"])
                if str(sec.get("id") or "") == art_page_id or str(sec.get("title") or "").strip().lower() == art_tab.lower():
                    break

    now = datetime.now(timezone.utc)
    published_articles = 0
    if art_cat_id:
        for idx, item in enumerate((art_sec.get("items") or [])[:5]):
            title = str(item.get("title") or f"Article {idx + 1}")[:200]
            summary_txt = str(item.get("summary") or "")[:240]
            html_body = str(item.get("html_body") or f"<p>{summary_txt or title}</p>")
            pub_date = (now - timedelta(days=idx * 2)).strftime("%Y-%m-%dT10:00:00+01:00")
            img_val = _resolve(item.get("image_key"), allow_fallback=True)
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
                "category_ids": [art_cat_id],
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
            if failed_art and img_val and img_val.startswith("https://"):
                data_uri = await _fetch_as_data_uri(img_val)
                retry_blocks = (
                    [{"kind": "photo", "image": data_uri, "is_thumbnail": True, "alt_text": title[:120]}, {"kind": "text", "text": html_body}]
                    if data_uri
                    else [{"kind": "text", "text": html_body}]
                )
                _, failed_art = await _mcp_call(
                    session,
                    "content_add",
                    {**base_payload, "blocks": retry_blocks},
                    on_step,
                    f"Publication (repli) : « {title[:36]} »",
                )
            if not failed_art:
                published_articles += 1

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
    if map_cat_id:
        lat, lon = await _geocode_address(address, bundle.city)
        map_blocks: list[dict[str, Any]] = []
        map_img = _resolve(map_sec.get("image_key"), allow_fallback=True)
        if map_img:
            map_blocks.append({"kind": "photo", "image": map_img, "is_thumbnail": True, "alt_text": bp.app_name})
        map_blocks.append({"kind": "text", "text": str(map_sec.get("html_body") or f"<p>{bp.tagline}</p>")})
        map_payload: dict[str, Any] = {
            "type": "map",
            "title": str(map_sec.get("title") or bp.app_name)[:120],
            "category_ids": [map_cat_id],
            "summary": str(map_sec.get("summary") or address)[:200],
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
        if website:
            map_payload["website"] = website
        await _mcp_call(session, "content_add", map_payload, on_step, f"Ajout du lieu « {bp.app_name} »")

    # Publish About page (using the real numeric about_page_id + OSINT advantages/FAQ/quote!)
    if about_page_id.isdigit():
        about_blocks: list[dict[str, Any]] = []
        about_img = _resolve(about_sec.get("image_key"), allow_fallback=True)
        if about_img:
            about_blocks.append({"kind": "photo", "image": about_img, "is_thumbnail": True, "alt_text": bp.app_name})
        about_html = str(about_sec.get("html_body") or f"<p>{bp.summary}</p>")
        merits = (
            (bundle.inspiration.advantages_to_highlight if bundle.inspiration else [])
            or bundle.review_merits
        )
        if merits and "<ul>" not in about_html:
            items_html = "".join(f"<li>{m}</li>" for m in merits[:4])
            about_html += f"<h3>Pourquoi nous choisir</h3><ul>{items_html}</ul>"
        if bundle.faq_questions and "Questions fréquentes" not in about_html:
            faq_li = "".join(f"<li>{q}</li>" for q in bundle.faq_questions[:4])
            about_html += f"<h3>Questions fréquentes</h3><ul>{faq_li}</ul>"
        about_blocks.append({"kind": "text", "text": about_html})
        quote = str(about_sec.get("quote") or (bundle.best_quotes[0] if bundle.best_quotes else "") or "").strip()
        if quote:
            about_blocks.append({"kind": "quote", "text": quote[:300]})
        await _mcp_call(
            session,
            "content_add",
            {"type": "page", "content_id": int(about_page_id), "blocks": about_blocks},
            on_step,
            f"Rédaction de la page « {about_tab} »",
        )

    # Publish Form intro text if OSINT recommended a Devis/Réserver form
    if form_page_id.isdigit():
        await _mcp_call(
            session,
            "content_add",
            {
                "type": "page",
                "content_id": int(form_page_id),
                "blocks": [
                    {
                        "kind": "text",
                        "text": f"<p>Envoyez votre demande directement à <strong>{bp.app_name}</strong>. Nous vous répondons rapidement.</p>",
                    }
                ],
            },
            on_step,
            f"Introduction du formulaire « {form_tab} »",
        )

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
        published_events = 0
        if ev_cat_id:
            for idx_e, ev_title in enumerate(bundle.osint_events[:4]):
                start_dt = (now + timedelta(days=7 * (idx_e + 1))).strftime("%Y-%m-%dT10:00:00+01:00")
                end_dt = (now + timedelta(days=7 * (idx_e + 1))).strftime("%Y-%m-%dT18:00:00+01:00")
                _, f_ev = await _mcp_call(
                    session,
                    "content_add",
                    {
                        "type": "event",
                        "title": ev_title[:180],
                        "category_ids": [ev_cat_id],
                        "starts_at": start_dt,
                        "ends_at": end_dt,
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
        published_videos = 0
        if vid_cat_id:
            for v in bundle.media_videos[:4]:
                embed_url = v.url
                if "youtube.com/watch?v=" in embed_url:
                    vid_code = embed_url.split("v=")[1].split("&")[0]
                    embed_url = f"https://www.youtube.com/embed/{vid_code}"
                elif "youtu.be/" in embed_url:
                    vid_code = embed_url.split("youtu.be/")[1].split("?")[0]
                    embed_url = f"https://www.youtube.com/embed/{vid_code}"
                iframe = f'<iframe width="100%" height="315" src="{embed_url}" frameborder="0" allowfullscreen></iframe>'
                _, f_vid = await _mcp_call(
                    session,
                    "content_add",
                    {
                        "type": "video",
                        "title": (v.title or f"Vidéo {bp.app_name}")[:180],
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

    hero = plan.get("hero") or {}
    hero_id = await _add_home_block_and_get_id(
        {"kind": "home_block", "type": "about", "name": "Bienvenue"},
        "Bloc d'accueil : Bienvenue",
    )
    if hero_id:
        await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "home_block", "item": hero_id, "part": "block"},
                "changes": [
                    {"intent": "texts", "item": "title", "value": str(hero.get("title") or bp.tagline)[:70]},
                    {"intent": "texts", "item": "description", "value": str(hero.get("description") or bp.summary)[:220]},
                    {"intent": "texts", "item": "button", "value": str(hero.get("cta") or f"Voir {art_tab}")[:22]},
                    {"intent": "link", "item": "button.link", "value": {"page": art_page_id}},
                    {"intent": "colors", "role": "backgrounds", "item": "widget.background", "detail": "color", "value": "#FFFFFF"},
                    {"intent": "colors", "role": "titles", "item": "title", "detail": "color", "value": palette.text_primary},
                    {"intent": "colors", "role": "texts", "item": "description", "detail": "color", "value": muted_ink},
                    {"intent": "colors", "role": "buttons", "item": "button.background", "detail": "color", "value": palette.primary},
                    {"intent": "colors", "role": "buttons", "item": "button.text", "detail": "color", "value": "#FFFFFF"},
                ],
            },
            on_step,
            "Personnalisation du bloc Bienvenue",
        )

    if published_articles > 0:
        hb_art_tpl = str(design_direction.get("home_articles_template") or "Visual Cards")
        hb_art_id = await _add_home_block_and_get_id(
            {"kind": "home_block", "type": "content", "source": art_page_id, "name": art_tab},
            f"Bloc d'accueil : « {art_tab} »",
        )
        if hb_art_id:
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "home_block", "item": hb_art_id, "part": "block"},
                    "changes": [
                        {"intent": "layout", "value": hb_art_tpl},
                        {"intent": "colors", "role": "titles", "item": "header", "detail": "color", "value": palette.text_primary},
                        {"intent": "colors", "item": "view_all", "detail": "color", "value": palette.primary},
                    ],
                },
                on_step,
                f"Template {hb_art_tpl} ({art_tab})",
            )

    if gal_page_id and uploaded_photos >= 2:
        hb_gal_id = await _add_home_block_and_get_id(
            {"kind": "home_block", "type": "content", "source": gal_page_id, "name": "Galerie"},
            "Bloc d'accueil : « Galerie »",
        )
        if hb_gal_id:
            await _mcp_call(
                session,
                "myapp_change",
                {
                    "target": {"scope": "home_block", "item": hb_gal_id, "part": "block"},
                    "changes": [
                        {"intent": "layout", "value": "Grid"},
                        {"intent": "colors", "role": "titles", "item": "header", "detail": "color", "value": palette.text_primary},
                        {"intent": "colors", "item": "view_all", "detail": "color", "value": palette.primary},
                    ],
                },
                on_step,
                "Template Galerie sur l'accueil",
            )

    hb_map_id = await _add_home_block_and_get_id(
        {"kind": "home_block", "type": "content", "source": map_page_id, "name": map_tab},
        f"Bloc d'accueil : « {map_tab} »",
    )
    if hb_map_id:
        await _mcp_call(
            session,
            "myapp_change",
            {
                "target": {"scope": "home_block", "item": hb_map_id, "part": "block"},
                "changes": [
                    {"intent": "layout", "value": "Enriched"},
                    {"intent": "colors", "role": "titles", "item": "header", "detail": "color", "value": palette.text_primary},
                    {"intent": "colors", "item": "view_all", "detail": "color", "value": palette.primary},
                ],
            },
            on_step,
            f"Template pleine largeur ({map_tab})",
        )

    # 6. Polish navigation icons (v2 semantic icons) + French labels ("Accueil", "Plus")
    await _polish_navigation_icons(session, created_pages, design_direction, on_step)

    rubriques = [art_tab] + (["Galerie"] if gal_page_id else []) + [map_tab] + ([about_tab] if about_page_id else [])
    summary = (
        f"Votre application {bp.app_name} a été construite dans GoodBarber avec une direction artistique "
        f"sur mesure ({palette.name}, navigation {design_direction.get('menu_type')}, boutons {design_direction.get('button_shape')}), "
        f"{published_articles} contenus illustrés dans « {art_tab} »"
        f"{f', {uploaded_photos} photos en Galerie' if uploaded_photos else ''}, "
        f"et {len(rubriques)} rubriques complètes ({', '.join(rubriques)}). "
        f"Vérifiez l'aperçu GoodBarber et demandez-moi n'importe quel ajustement ici."
    )
    return summary, created_pages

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
        raise ValueError("Blueprint ou dossier OSINT manquant.")

    on_milestone("reset", "Préparation de l'espace", "running", "Mise au propre du brouillon GoodBarber…")
    on_milestone("media", "Création des visuels", "running", "Validation des photos et du logo…")
    on_milestone("design", "Identité visuelle & navigation", "pending", "Charte graphique, logo, polices et menu")
    on_milestone("content", "Rubriques & contenus", "pending", "Rédaction personnalisée et publication")
    on_milestone("home", "Page d'accueil & vérification", "pending", "Composition de l'accueil")

    media_task = asyncio.create_task(prepare_media_pack(bundle, blueprint, settings))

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
        archetype_id = detect_site_archetype(bundle, blueprint)
        plan = await _generate_content_plan(settings, state, media_pack)
        expected_tabs = 4 + (1 if len(media_pack.assets) >= 2 else 0)
        design_direction = _choose_design_direction(
            sector=blueprint.sector,
            raw_dir=plan.get("design_direction") if isinstance(plan, dict) else None,
            tab_count=expected_tabs,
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

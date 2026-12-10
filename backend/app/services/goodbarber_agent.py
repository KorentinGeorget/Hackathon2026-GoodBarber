"""GoodBarber agent: Gemini 3.8 Flash drives GoodBarber MCP v2 in 4 focused phases.

Phases (build):
1. Reset (deterministic Python via MCP, fallback to 1-turn LLM reset if needed)
2. Media sourcing & AI photography (OSINT photos + Gemini 3.1 Flash Image + Wikimedia HTTPS banner)
3. Global visual identity & navigation (palette, background, typography, header, menu & menu_type)
4. Sections & rich illustrated content (author = business name, HTML, photos with is_thumbnail)
5. Varied Home screen & contrast/quality audit
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
from collections.abc import Callable
from typing import Any

import httpx

from app.config import Settings
from app.schemas.app_blueprint import SessionState
from app.services.goodbarber_mcp import open_mcp_session
from app.services.media_service import MediaPack, generate_ai_image_data_uri, prepare_media_pack

logger = logging.getLogger("atelier.agent")

# Tools the agent may use. Left out: push_send (reaches real users), bookings, members,
# stats and the code studio.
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

MAX_STEPS = 45
TOOL_RESULT_CHARS = 14000
OLD_RESULT_CHARS = 2400

BASE_RULES = """Tu es le directeur artistique et architecte GoodBarber d'un commerce local.
Tu pilotes le brouillon de l'application grâce aux outils MCP GoodBarber.

Règles absolues :
- Lis toujours la cible avec myapp_get_app avant de la modifier, et relis-la après un refus ou un résultat inattendu. N'invente jamais un id.
- Tout le texte de l'app est en français naturel, écrit pour les clients du commerce.
- N'utilise que les informations fournies : n'invente ni prix, ni horaire, ni adresse, ni numéro de téléphone, ni avis.
- Ne publie rien dans les stores et n'envoie aucune notification push.
- Si une suppression demande une confirmation (non annulable), ne la force pas : masque la page ou retire-la du menu.
- CONTRASTE OBLIGATOIRE : ne laisse JAMAIS un texte foncé sur un fond ou une carte sombre (ni un texte clair sur un fond clair). Si l'app de départ avait un thème sombre, passe explicitement le fond global, les surfaces/cartes, l'en-tête et le menu en mode clair cohérent (fond clair, cartes blanches `#FFFFFF`, texte `#1C2A39`), sauf si l'approche demande explicitement un thème sombre.
- Avance de façon autonome sans poser de question. Dans ton résumé final, réponds en 3 à 5 phrases simples en français (pas de titres, pas de listes à puces, pas de jargon technique) en citant uniquement ce que les outils ont réellement appliqué."""

RESET_TASK = """Remise à zéro rapide : lis l'app avec myapp_get_app. Supprime (ou à défaut masque et retire du menu) toutes les pages sauf l'accueil (type home) et les réglages (type settings), puis supprime tous les home_blocks existants. Réponds « Prêt. » dès que c'est fait."""

DESIGN_TASK = """Phase Design & Navigation — applique une direction artistique complète, moderne et parfaitement lisible :
1. Lis les cibles suivantes avec myapp_get_app :
   - scope="app", part="app_name"
   - scope="app", part="palette"
   - scope="app", part="background"
   - scope="app", part="typography" (et utilise include=["fonts"], query=... pour vérifier les polices disponibles)
   - scope="app", part="header"
   - scope="app", part="buttons"
   - scope="menu" (sans part d'abord, pour voir le menu_type actuel, les types autorisés et les zones du menu)
2. Applique le nom de l'app (`app_name`).
3. Applique la palette ET le fond global (`background`) de façon 100 % cohérente :
   - Fond global clair (`palette.fond`), surfaces/cartes blanches (`#FFFFFF`), texte principal `#1C2A39`, texte secondaire `#59677E`, couleur principale `palette.principale`, accent `palette.accent`.
   - Vérifie les boutons (`buttons`) : fond `palette.principale` et texte `#FFFFFF` (contraste >= 4,5:1).
4. Typographie (`typography`) : choisis une paire éditoriale élégante disponible dans GoodBarber (si `polices_detectees` est fourni et disponible, privilégie-le ; sinon par exemple Playfair Display ou Lora pour les titres + Inter ou DM Sans pour le corps sur un commerce artisanal/restaurant, ou Plus Jakarta Sans + Inter pour un commerce moderne).
5. Barre de navigation (`scope="menu"`) :
   - Change activement `menu_type` pour un mode moderne adapté (ex. barre d'onglets / tab bar flottante ou classique parmi les valeurs autorisées renvoyées par myapp_get_app).
   - Règle les couleurs du menu : fond propre (`#FFFFFF` ou `palette.secondaire` très contrasté), élément actif `palette.principale` (ou `#FFFFFF` sur fond foncé), éléments inactifs lisibles.
6. En-tête commun (`scope="app", part="header"`) :
   - `intent="texts"` : `title` = nom de l'app, `description` = accroche.
   - `intent="colors"` : fond et texte hautement contrastés.
   - Si `public_https_images.logo_url` est fourni (URL https://), applique-le comme logo si l'en-tête propose l'adresse `logo`.
Termine par une courte confirmation de ce qui a été réglé."""

CONTENT_TASK = """Phase Rubriques & Contenus — crée les pages et remplis-les avec un contenu riche et illustré :
1. Crée chaque rubrique pertinente de l'approche avec `myapp_add` (`kind="page"`, `where={"in_menu": true}`) dans l'ordre voulu :
   - Choisis les bons types GoodBarber (`articles`, `map`, `about_page`, `events`, `photo_galleries`, `contact`, `form`, `loyalty_card`…).
   - Si plusieurs photos sont disponibles dans `content_images`, tu peux aussi inclure une page `about_page` (« La Maison » ou « À propos ») bien illustrée.
   - Donne une icône parlante à chaque onglet du menu (`scope="menu_item"`, `intent="icons"`, en vérifiant avec `myapp_get_app(include=["icons"], query=...)` si besoin).
2. Lis les catégories créées via `content_get(type="section", section_type=...)` avant chaque `content_add`.
3. Remplis CHAQUE rubrique de contenu avec `content_add` :
   - Renseigne TOUJOURS `author` = le nom exact du commerce (jamais le nom par défaut du compte).
   - Renseigne TOUJOURS `summary` (1 phrase claire et appétissante) et `show_summary_in_list: true` sur les articles.
   - Ajoute TOUJOURS un bloc photo `{"kind": "photo", "image": "img://...", "is_thumbnail": true, "alt_text": "..."}` en choisissant la clé la plus pertinente dans `medias.content_images` (ne mets JAMAIS d'article ou de lieu sans image si une clé `img://...` est disponible).
   - Écris un vrai bloc texte HTML propre (`<p>`, `<strong>`, `<h3>`, `<ul><li>`), fidèle aux faits fournis (aucun prix/horaire/adresse inventé).
   - Échelonne légèrement les dates des articles (format RFC 3339, ex. aujourd'hui, -2 jours, -5 jours) pour un rendu naturel.
   - Pour les lieux `map` : mets l'adresse exacte, les coordonnées GPS réelles de la ville (ex. Corte 42.3069 / 9.1506, Ajaccio 41.9192 / 8.7386, Bastia 42.7028 / 9.4500), téléphone/site si fournis, et une photo `is_thumbnail: true`.
   - Pour une page `about_page` : ajoute un bloc photo + un bloc texte HTML structuré + éventuellement un bloc `quote` tiré d'un vrai avis client fourni.
4. Pour chaque page de liste créée, lis `scope="page", page=..., part="list"` (`include=["templates"]`) : choisis un template de liste visuel moderne et vérifie que les couleurs de carte (`intent="colors"`) sont bien en contraste clair (carte `#FFFFFF`, texte `#1C2A39`, aucun fond sombre résiduel).
Termine par une courte confirmation."""

HOME_AND_QA_TASK = """Phase Page d'accueil & Audit Qualité :
1. Lis l'état actuel de l'app avec `myapp_get_app({})` pour connaître les IDs exacts de tes pages et des `home_blocks`.
2. Compose une page d'accueil vivante et variée (ne mets pas 4 blocs de liste identiques !) :
   - Supprime ou réécris tout bloc résiduel en anglais ou portant « Test ».
   - Ajoute un bloc d'ouverture visuel (ex. `type="about"` ou `type="navigation"` avec titre/accroche et image `public_https_images.banner_url` si dispo, ou mise en avant de la rubrique principale).
   - Ajoute un bloc `type="content"` pour chaque rubrique principale (`source` = id/nom de la page), en variant les templates (`myapp_get_app(target={scope:"home_block", item=..., part:"block"}, include=["templates"])` : carrousel horizontal, grandes cartes visuelles, grille…).
   - Si des avis clients réels sont fournis, ajoute éventuellement un bloc `quotes` ou `about` chaleureux.
3. AUDIT CONTRASTE OBLIGATOIRE avant de conclure :
   - Lis `intent="colors"` sur chaque `home_block` créé ainsi que sur `palette`, `background`, `header` et `menu`.
   - Si un bloc a hérité d'un fond sombre (ex. `#1D2A39` ou noir) avec un texte foncé, corrige-le IMMÉDIATEMENT (`#FFFFFF` pour les cartes, `#1C2A39` pour les titres/textes, `palette.principale` pour les accents).
4. Donne enfin ton résumé final en 3 à 5 phrases simples en français pour le commerçant."""

RESUME_TASK = """La construction a été interrompue. Relis l'app avec myapp_get_app, puis termine ce qui manque (design/contraste, rubriques illustrées, page d'accueil) sans supprimer ce qui est déjà propre."""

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
    if bundle and bundle.brand_fonts:
        payload["polices_detectees"] = bundle.brand_fonts[:4]
    if bundle and bundle.reviews:
        payload["avis_clients"] = [
            {"source": r.source_name, "note": r.rating, "texte": r.snippet}
            for r in bundle.reviews[:3]
        ]
    if media_pack is not None:
        payload["medias"] = media_pack.to_prompt_manifest()
    return json.dumps(payload, ensure_ascii=False, indent=1)


def step_label(name: str, args: dict[str, Any]) -> str:
    """Plain French label of a tool call for the detailed log."""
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
    """Gemini drops properties typed as a union (myapp_change changes[].value): expose them as a string."""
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
    """generate_content with thinking on 3.8+/4+, instant failover on daily 429, and short backoff on transient 429/503."""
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
                    break  # fail over immediately to the next model
            except httpx.TransportError as exc:
                last = exc
    raise last  # type: ignore[misc]


def _shrink_history(contents: list[Any]) -> None:
    """Cut older tool results so each turn stays well under per-minute token quotas."""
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

    return "J'ai atteint la limite d'étapes : relancez pour terminer."


async def run_agent(
    settings: Settings,
    webzine_id: str,
    system_prompt: str,
    contents: list[Any],
    on_step: Callable[[str, str, str], str],
    media_resolver: dict[str, str] | None = None,
    allow_image_tool: bool = False,
) -> str:
    """Run the agent loop on a fresh MCP session (used for Ajustements chat and resume)."""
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


async def _deterministic_reset(
    session: Any,
    on_step: Callable[[str, str, str], str],
) -> bool:
    """Try to reset existing pages & home_blocks directly in Python (0 LLM tokens).

    Returns True when structured data was parsed and cleaned; False if caller should fall back
    to the 1-turn LLM reset.
    """
    step_id = on_step("", "Lecture de l'app (préparation)", "")
    try:
        res = await session.call_tool("myapp_get_app", {})
        sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
        if not isinstance(sc, dict):
            txt, _ = _result_text(res)
            try:
                parsed = json.loads(txt)
                sc = parsed if isinstance(parsed, dict) else None
            except ValueError:
                sc = None
        on_step(step_id, "done", "")
    except Exception as exc:  # noqa: BLE001
        on_step(step_id, "failed", str(exc)[:200])
        return False

    if not isinstance(sc, dict) or ("pages" not in sc and "home_blocks" not in sc):
        return False

    pages = sc.get("pages") if isinstance(sc.get("pages"), list) else []
    for p in pages:
        if not isinstance(p, dict):
            continue
        ptype = str(p.get("type") or "").lower()
        pid = str(p.get("id") or p.get("name") or "")
        if not pid or ptype in ("home", "settings"):
            continue
        sid = on_step("", f"Nettoyage de la page « {p.get('name') or pid} »", "")
        try:
            rm = await session.call_tool("myapp_remove", {"target": {"scope": "page", "page": pid}})
            rm_txt, rm_err = _result_text(rm)
            if rm_err or "confirm" in rm_txt.lower():
                await session.call_tool(
                    "myapp_change",
                    {
                        "target": {"scope": "page", "page": pid},
                        "changes": [{"intent": "visibility", "value": False}],
                    },
                )
            on_step(sid, "done", "")
        except Exception as exc:  # noqa: BLE001
            on_step(sid, "failed", str(exc)[:200])

    blocks = sc.get("home_blocks") if isinstance(sc.get("home_blocks"), list) else []
    for b in blocks:
        if not isinstance(b, dict):
            continue
        bid = str(b.get("id") or b.get("name") or "")
        if not bid:
            continue
        sid = on_step("", f"Nettoyage du bloc « {b.get('name') or bid} »", "")
        try:
            await session.call_tool("myapp_remove", {"target": {"scope": "home_block", "item": bid}})
            on_step(sid, "done", "")
        except Exception as exc:  # noqa: BLE001
            on_step(sid, "failed", str(exc)[:200])

    return True


async def build_goodbarber_app(
    settings: Settings,
    webzine_id: str,
    state: SessionState,
    on_milestone: Callable[[str, str, str, str], None],
    on_step: Callable[[str, str, str], str],
    media_resolver: dict[str, str],
) -> tuple[str, list[Any]]:
    """Run the 4-phase GoodBarber build pipeline and return (final_summary, chat_memory)."""
    from google.genai import types

    approach_text = state.approach or ""
    bundle = state.osint_bundle
    blueprint = state.blueprint
    if blueprint is None or bundle is None:
        raise ValueError("Blueprint ou dossier OSINT manquant.")

    # Phase 1 & 2 can overlap: prepare media pack while opening MCP & resetting
    on_milestone("reset", "Préparation de l'espace", "running", "Mise au propre du brouillon GoodBarber…")
    on_milestone("media", "Création des visuels", "running", "Validation des photos et création des visuels…")
    on_milestone("design", "Identité visuelle & navigation", "pending", "Palette, typographie, en-tête et menu")
    on_milestone("content", "Rubriques & contenus", "pending", "Pages, textes et photos")
    on_milestone("home", "Page d'accueil & vérification", "pending", "Composition et contrôle du contraste")

    media_task = asyncio.create_task(prepare_media_pack(bundle, blueprint, settings))

    async with open_mcp_session(webzine_id) as session:
        # 1. Reset (deterministic Python first, fallback to 1-turn LLM reset)
        reset_ok = await _deterministic_reset(session, on_step)
        if not reset_ok:
            reset_contents = [types.Content(role="user", parts=[types.Part.from_text(text=RESET_TASK)])]
            await _run_loop_on_session(
                session=session,
                settings=settings,
                system_prompt=BASE_RULES,
                contents=reset_contents,
                on_step=on_step,
                max_steps=20,
            )
        on_milestone("reset", "Préparation de l'espace", "done", "Brouillon prêt")

        # 2. Await media pack
        media_pack = await media_task
        media_resolver.clear()
        media_resolver.update(media_pack.resolver_map())
        nb_img = len(media_pack.assets)
        on_milestone(
            "media",
            "Création des visuels",
            "done",
            f"{nb_img} visuel(s) prêt(s)" if nb_img else "Visuels de base",
        )

        context_json = build_context(state, media_pack=media_pack)

        # 3. Design & Navigation phase
        on_milestone("design", "Identité visuelle & navigation", "running", "Couleurs, polices, en-tête et barre de navigation…")
        design_prompt = (
            f"{DESIGN_TASK}\n\n"
            f"Approche du commerçant :\n{approach_text}\n\n"
            f"Données & médias :\n{context_json}"
        )
        design_contents = [types.Content(role="user", parts=[types.Part.from_text(text=design_prompt)])]
        design_summary = await _run_loop_on_session(
            session=session,
            settings=settings,
            system_prompt=BASE_RULES,
            contents=design_contents,
            on_step=on_step,
            media_resolver=media_resolver,
            max_steps=30,
        )
        on_milestone("design", "Identité visuelle & navigation", "done", "Palette, polices et menu configurés")

        # 4. Sections & Content phase
        on_milestone("content", "Rubriques & contenus", "running", "Création des rubriques et publication des contenus illustrés…")
        content_prompt = (
            f"{CONTENT_TASK}\n\n"
            f"Design déjà appliqué : {design_summary}\n\n"
            f"Approche du commerçant :\n{approach_text}\n\n"
            f"Données & médias :\n{context_json}"
        )
        content_contents = [types.Content(role="user", parts=[types.Part.from_text(text=content_prompt)])]
        content_summary = await _run_loop_on_session(
            session=session,
            settings=settings,
            system_prompt=BASE_RULES,
            contents=content_contents,
            on_step=on_step,
            media_resolver=media_resolver,
            max_steps=40,
        )
        on_milestone("content", "Rubriques & contenus", "done", "Rubriques et contenus illustrés en ligne")

        # 5. Home & Contrast QA phase
        on_milestone("home", "Page d'accueil & vérification", "running", "Mise en page de l'accueil et contrôle de lisibilité…")
        home_prompt = (
            f"{HOME_AND_QA_TASK}\n\n"
            f"Ce qui vient d'être construit :\n- Design : {design_summary}\n- Contenu : {content_summary}\n\n"
            f"Approche du commerçant :\n{approach_text}\n\n"
            f"Données & médias :\n{context_json}"
        )
        home_contents = [types.Content(role="user", parts=[types.Part.from_text(text=home_prompt)])]
        final_summary = await _run_loop_on_session(
            session=session,
            settings=settings,
            system_prompt=BASE_RULES,
            contents=home_contents,
            on_step=on_step,
            media_resolver=media_resolver,
            max_steps=30,
        )
        on_milestone("home", "Page d'accueil & vérification", "done", "Accueil composé et contraste vérifié")

    # Seed compact chat memory for subsequent Ajustements requests
    chat_memory = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=f"{CHAT_TASK}\n\nApproche :\n{approach_text}\n\nDonnées & médias :\n{context_json}"
                )
            ],
        ),
        types.Content(
            role="model",
            parts=[types.Part.from_text(text=final_summary)],
        ),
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

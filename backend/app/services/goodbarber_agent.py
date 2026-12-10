"""GoodBarber agent: Gemini drives the GoodBarber MCP tools to build and adjust the app.

Manual function-calling loop (not automatic) so each tool call can be shown live
in the studio through `on_step`.
"""

from __future__ import annotations

import asyncio
import copy
import json
from collections.abc import Callable
from typing import Any

import httpx

from app.config import Settings
from app.schemas.app_blueprint import SessionState
from app.services.goodbarber_mcp import open_mcp_session

# Tools the agent may use. Left out: push_send (reaches real users), bookings, members,
# stats and the code studio, which have nothing to do with setting up the app.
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
MAX_STEPS = 80
TOOL_RESULT_CHARS = 12000
OLD_RESULT_CHARS = 1200  # older tool results are cut so each turn stays under the per-minute token quota

BASE_RULES = """Tu es l'agent de mise en place d'une app GoodBarber pour un commerce local.
Tu travailles sur le brouillon de l'app existante grâce aux outils MCP GoodBarber.

Règles :
- Lis l'app avec myapp_get_app avant d'agir, et relis-la après un refus ou un résultat inattendu. N'invente jamais un id.
- Pour connaître ce qu'on peut changer sur une cible (palette, typographie, menu, page...), appelle myapp_get_app avec cette cible.
- Tout le texte de l'app est en français, écrit pour les clients du commerce. N'utilise que les informations fournies : n'invente ni prix, ni horaire, ni adresse, ni avis.
- Ne publie rien dans les stores et n'envoie aucune notification.
- Si une suppression demande une confirmation (elle n'est pas annulable), ne la force pas : masque la page ou retire-la du menu à la place.
- Dans ton résumé, ne cite que ce que les outils ont réellement accepté.
- Avance sans poser de question. À la fin, réponds en 3 à 6 phrases simples en français : ce que tu as fait et ce qu'il reste à faire à la main s'il y en a. Pas de titres, pas de listes à puces, pas de jargon technique."""

RESET_TASK = """Étape 1 sur 2, remise à zéro : retire tout ce qui ne vient pas de nous. Supprime (ou à défaut masque et retire du menu) toutes les pages sauf la page d'accueil (type home) et les réglages (type settings), puis supprime un par un tous les blocs de la page d'accueil listés par myapp_get_app (home_blocks), y compris le bandeau du haut ; un bloc qui ne peut pas être supprimé sera réécrit à l'étape 2. Les informations du commerce sont plus bas : tu t'en serviras à l'étape 2, qui suivra juste après."""

BUILD_TASK = """Étape 2 sur 2, construction : l'app est vide, construis-la maintenant avec l'approche et les données déjà fournies, sans rien redemander.
- nom de l'app ;
- couleurs : lis la cible palette (scope app, part palette) et applique la palette fournie (couleur principale, secondaire, accent, fond, texte) ; si l'app a un thème sombre, passe le fond et les textes aux couleurs fournies ;
- pages : crée chaque rubrique de l'approche avec le type GoodBarber le plus adapté (articles, events, map, about_page, form, contact, photo_galleries, booking, loyalty_card...), mets-les dans le menu dans l'ordre de l'approche, avec une icône parlante ;
- contenu : remplis chaque rubrique avec content_add (articles avec un vrai texte, lieux de la carte avec adresse, événements...) à partir des informations fournies ;
- en-tête : le bandeau en haut de l'accueil est l'en-tête commun de l'app (myapp_change, target scope app et part header, intent texts) : item title = le nom de l'app, item description = l'accroche ;
- accueil : relis les blocs de l'accueil ; aucun texte en anglais ni du modèle ne doit rester ; puis ajoute avec myapp_add (kind home_block, type content, source = la page) un bloc par rubrique principale, dans l'ordre de l'approche.
Ne t'arrête qu'une fois tout cela fait."""

CHECK_TASK = """Vérification finale : relis l'app (myapp_get_app, et la cible palette) et compare-la à cette liste. Corrige tout point qui manque, puis donne ton résumé.
1. Le nom de l'app est le nom fourni.
2. Les couleurs de la palette de l'app sont celles fournies.
3. Chaque rubrique de l'approche existe, est dans le menu, et contient du contenu quand son type le permet.
4. L'en-tête de l'app (scope app, part header, intent texts) affiche le nom et l'accroche, et l'accueil n'a plus aucun texte du modèle (« Test », anglais) et montre les rubriques principales."""

RESUME_TASK = """La construction a été interrompue (coupure réseau ou surcharge). Relis l'app, puis reprends l'étape 2 là où elle s'est arrêtée, sans rien supprimer de ce qui a déjà été construit."""

CHAT_TASK = """L'app a déjà été construite. Applique la demande de l'utilisateur à l'app, puis résume ce que tu as changé."""


def build_context(state: SessionState) -> str:
    bp = state.blueprint
    if bp is None:
        return ""
    palette = next((p for p in bp.palettes if p.id == bp.selected_palette_id), bp.palettes[0])
    facts = [{"info": f.label, "valeur": f.value} for f in bp.facts]
    return json.dumps(
        {
            "nom_app": bp.app_name,
            "accroche": bp.tagline,
            "palette": {
                "nom": palette.name,
                "principale": palette.primary,
                "secondaire": palette.primary_dark,
                "accent": palette.accent,
                "fond": palette.background,
                "surface": palette.surface,
                "texte": palette.text_primary,
            },
            "informations": facts,
            "rubriques_proposees": [
                {"titre": s.title, "type": s.goodbarber_type, "elements": [i.title for i in s.items]}
                for s in bp.sections
            ],
        },
        ensure_ascii=False,
        indent=1,
    )


def step_label(name: str, args: dict[str, Any]) -> str:
    """Plain French label of a tool call for the live log."""
    add = args.get("add") or {}
    target = args.get("target") or {}
    title = args.get("title") or add.get("name") or target.get("page") or target.get("item") or ""
    part = target.get("part") or ""
    labels = {
        "myapp_get_app": "Lecture de l'app" + (f" ({part})" if part else ""),
        "content_get": "Lecture du contenu",
        "myapp_add": f"Ajout : {add.get('kind', 'élément')} « {title} »" if title else "Ajout d'un élément",
        "myapp_change": f"Réglage : {part or target.get('scope', 'app')}" + (f" « {title} »" if title else ""),
        "myapp_remove": f"Suppression : « {title} »" if title else "Suppression d'un élément",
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


def _prepare_args(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "myapp_change":
        for change in args.get("changes") or []:
            if isinstance(change, dict) and "value" in change:
                change["value"] = _decode_value(change["value"])
    return args


async def _generate(client: Any, settings: Settings, contents: list[Any], config: Any) -> Any:
    """generate_content with retries on overload (503/429), then the lite model as a fallback."""
    from google.genai import errors

    models = [settings.gemini_architect_model, "gemini-3.5-flash-lite"]
    last: Exception | None = None
    for model in dict.fromkeys(models):
        for delay in (0, 5, 20, 45):  # 429 asks to wait ~35 s
            await asyncio.sleep(delay)
            try:
                return await client.aio.models.generate_content(model=model, contents=contents, config=config)
            except errors.APIError as exc:
                if exc.code not in (429, 500, 503, 504):
                    raise
                last = exc
            except httpx.TransportError as exc:  # network drop or timeout
                last = exc
    raise last  # type: ignore[misc]


def _shrink_history(contents: list[Any]) -> None:
    """Cut the tool results of past turns: the model already acted on them."""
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


async def run_agent(
    settings: Settings,
    webzine_id: str,
    system_prompt: str,
    contents: list[Any],
    on_step: Callable[[str, str, str], str],
) -> str:
    """Run the loop until the model answers in text. `contents` is extended in place (chat memory).

    on_step(step_id, label_or_status, detail) -> step_id: called with step_id "" to open a step,
    then with the returned id and "done" / "failed".
    """
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    async with open_mcp_session(webzine_id) as session:
        tools = [t for t in (await session.list_tools()).tools if t.name in ALLOWED_TOOLS]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t.name,
                            description=t.description,
                            parameters_json_schema=_gemini_schema(t),
                        )
                        for t in tools
                    ]
                )
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        for _ in range(MAX_STEPS):
            _shrink_history(contents)
            resp = await _generate(client, settings, contents, config)
            candidate = resp.candidates[0] if resp.candidates else None
            if candidate is None or candidate.content is None:
                return "Je n'ai pas pu terminer : le modèle n'a rien renvoyé."
            contents.append(candidate.content)  # keeps thought signatures for the next turn
            calls = [p.function_call for p in candidate.content.parts or [] if p.function_call]
            if not calls:
                return (resp.text or "").strip() or "Terminé."

            responses = []
            for call in calls:
                args = dict(call.args or {})
                step_id = on_step("", step_label(call.name, args), "")
                if call.name not in ALLOWED_TOOLS:
                    text, failed = f"Outil non autorisé : {call.name}", True
                else:
                    try:
                        result = await session.call_tool(call.name, _prepare_args(call.name, args))
                        text, failed = _result_text(result)
                    except Exception as exc:  # report to the model, it can retry differently
                        text, failed = f"Erreur : {exc}", True
                on_step(step_id, "failed" if failed else "done", text[:300] if failed else "")
                responses.append(
                    types.Part.from_function_response(name=call.name, response={"result": text})
                )
            contents.append(types.Content(role="user", parts=responses))

    return "J'ai atteint la limite d'étapes : relancez pour terminer."


async def fetch_preview(webzine_id: str) -> tuple[str | None, str | None]:
    """Real GoodBarber preview link of the draft (valid one hour) and its expiry."""
    async with open_mcp_session(webzine_id) as session:
        result = await session.call_tool("myapp_get_preview", {})
    sc = getattr(result, "structured_content", None) or getattr(result, "structuredContent", None) or {}
    text, _ = _result_text(result)
    url = next((w for w in text.split() if w.startswith("https://")), None)
    return url, sc.get("expires_at")

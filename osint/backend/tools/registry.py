"""Liste des outils proposés à l'IA + exécution."""
import json
from schema import simplified_json_schema
from .search_web import search_web
from .scrape_page import scrape_page
from .places_lookup import places_lookup
from .video_info import video_info
from .vision import describe_photos


def _fn(name, description, properties, required):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required}}}


TOOLS = [
    _fn("search_web",
        "Recherche web (SearXNG). Sert à retrouver site officiel, pages Instagram/Facebook/LinkedIn, vidéos YouTube, mentions du fondateur. "
        "category: general | images | videos | social media | news (articles de presse). "
        "language: code de langue de la recherche (fr, en, es, de, it, pt...), à adapter au pays.",
        {"query": {"type": "string"}, "category": {"type": "string"}, "language": {"type": "string"}}, ["query"]),
    _fn("scrape_page",
        "Lit une page web (texte, logo/favicon, images, liens réseaux sociaux trouvés).",
        {"url": {"type": "string"}}, ["url"]),
    _fn("places_lookup",
        "Trouve adresse, téléphone, horaires, site, note et avis d'un établissement. Mets le nom + la ville dans la requête.",
        {"query": {"type": "string"}, "language": {"type": "string"}}, ["query"]),
    _fn("video_info",
        "Titre, description et miniature d'une vidéo (YouTube, etc.) à partir de son URL.",
        {"url": {"type": "string"}}, ["url"]),
    _fn("describe_photos",
        "Décrit en quelques mots chaque photo (max 6) à partir de leurs URLs.",
        {"urls": {"type": "array", "items": {"type": "string"}}}, ["urls"]),
    {"type": "function", "function": {
        "name": "submit_brandkit",
        "description": "À appeler UNE SEULE FOIS quand tu as fini : remet la fiche finale. Ne remplis que ce qui est confirmé par une source ; laisse null/[] sinon.",
        "parameters": simplified_json_schema()}},
]

_IMPL = {
    "search_web": lambda a: search_web(a.get("query", ""), a.get("category", "general"), language=a.get("language") or "fr"),
    "scrape_page": lambda a: scrape_page(a.get("url", "")),
    "places_lookup": lambda a: places_lookup(a.get("query", ""), a.get("language") or "fr"),
    "video_info": lambda a: video_info(a.get("url", "")),
    "describe_photos": lambda a: describe_photos(a.get("urls", [])),
}


async def run_tool(name: str, args: dict) -> dict:
    if name not in _IMPL:
        return {"error": f"Outil inconnu : {name}"}
    try:
        return await _IMPL[name](args)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {str(e)[:200]}"}


def to_text(result: dict, limit: int = 7000) -> str:
    return json.dumps(result, ensure_ascii=False)[:limit]

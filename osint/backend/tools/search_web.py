"""Recherche web via SearXNG (API JSON)."""
import re
import httpx
from llm import SEARXNG_URL, USER_AGENT


async def search_web(query: str, category: str = "general", max_results: int = 8, language: str = "fr") -> dict:
    lang = language if isinstance(language, str) and re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2})?", language or "") else "fr"
    params = {"q": query, "format": "json", "language": lang}
    if category in ("general", "images", "videos", "social media", "files", "news"):
        params["categories"] = category
    try:
        async with httpx.AsyncClient(timeout=25, headers={"User-Agent": USER_AGENT}) as client:
            r = await client.get(f"{SEARXNG_URL}/search", params=params)
        if r.status_code == 403:
            return {"error": "SearXNG refuse le format JSON : ajoute 'json' dans search.formats de settings.yml"}
        r.raise_for_status()
        results = r.json().get("results", [])[: max(1, min(int(max_results), 12))]
    except Exception as e:  # noqa: BLE001
        return {"error": f"Recherche impossible : {e}"}
    out = []
    for x in results:
        item = {"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:250]}
        if x.get("img_src"):
            item["image_url"] = x["img_src"]
        if x.get("publishedDate"):
            item["date"] = x["publishedDate"]
        if x.get("thumbnail"):
            item["thumbnail"] = x["thumbnail"]
        out.append(item)
    return {"query": query, "results": out}

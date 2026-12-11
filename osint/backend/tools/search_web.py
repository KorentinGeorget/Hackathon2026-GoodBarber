"""Recherche web : plusieurs moteurs, du plus fiable au plus simple.

  1. Serper (Google)      si SERPER_API_KEY est renseignée   (gratuit : 2 500 requêtes, serper.dev)
  2. Brave Search API     si BRAVE_API_KEY est renseignée    (gratuit : ~2 000 requêtes / mois, brave.com/search/api)
  3. SearXNG              (local, gratuit) : les moteurs qu'il interroge sont souvent bloqués (captcha) -> on le dit
  4. DuckDuckGo / Bing    via la bibliothèque `ddgs` (sans clé) quand les précédents donnent trop peu de résultats

Le résultat indique `provider` et, si SearXNG a des moteurs en panne, `engines_failed`."""
import asyncio
import os
import re

import httpx

from llm import SEARXNG_URL, USER_AGENT

_warned: set[str] = set()
LAST_ENGINE_FAILURES: dict[str, str] = {}   # moteur SearXNG -> raison (affiché par /api/health)


def _lang(language: str) -> str:
    return language if isinstance(language, str) and re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2})?", language or "") else "fr"


def _item(title, url, snippet, date=None, image=None, thumb=None) -> dict:
    d = {"title": title, "url": url, "snippet": (snippet or "")[:250]}
    if image:
        d["image_url"] = image
    if date:
        d["date"] = date
    if thumb:
        d["thumbnail"] = thumb
    return d


async def _serper(q, category, n, lang) -> list[dict] | None:
    key = os.environ.get("SERPER_API_KEY", "").strip()
    if not key:
        return None
    ep = {"news": "news", "images": "images"}.get(category, "search")
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"https://google.serper.dev/{ep}", headers={"X-API-KEY": key}, json={"q": q, "num": n, "hl": lang, "gl": lang if lang != "en" else "us"})
        r.raise_for_status()
        j = r.json()
    except Exception:  # noqa: BLE001
        return None
    if ep == "news":
        return [_item(x.get("title"), x.get("link"), x.get("snippet"), x.get("date")) for x in j.get("news", [])]
    if ep == "images":
        return [_item(x.get("title"), x.get("link"), "", image=x.get("imageUrl")) for x in j.get("images", [])]
    return [_item(x.get("title"), x.get("link"), x.get("snippet"), x.get("date")) for x in j.get("organic", [])]


async def _brave(q, category, n, lang) -> list[dict] | None:
    key = os.environ.get("BRAVE_API_KEY", "").strip()
    if not key:
        return None
    ep = {"news": "news/search", "images": "images/search"}.get(category, "web/search")
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get(f"https://api.search.brave.com/res/v1/{ep}", headers={"X-Subscription-Token": key, "Accept": "application/json"},
                            params={"q": q, "count": min(n, 20), "search_lang": lang, "country": "ALL"})
        r.raise_for_status()
        j = r.json()
    except Exception:  # noqa: BLE001
        return None
    rows = j.get("results") if ep != "web/search" else (j.get("web") or {}).get("results", [])
    return [_item(x.get("title"), x.get("url"), x.get("description"), x.get("age") or x.get("page_age"),
                  image=((x.get("properties") or {}).get("url") if ep.startswith("images") else None)) for x in rows or []]


def _ddgs_sync(q, category, n, lang) -> list[dict]:
    try:
        from ddgs import DDGS
    except Exception:  # noqa: BLE001
        try:
            from duckduckgo_search import DDGS  # ancien nom du paquet
        except Exception:  # noqa: BLE001
            return []
    region = {"fr": "fr-fr", "en": "wt-wt", "es": "es-es", "de": "de-de", "it": "it-it", "pt": "pt-pt", "nl": "nl-nl"}.get(lang, "wt-wt")
    try:
        with DDGS() as d:
            if category == "news":
                rows = list(d.news(q, region=region, max_results=n))
                return [_item(x.get("title"), x.get("url"), x.get("body"), x.get("date")) for x in rows]
            if category == "images":
                rows = list(d.images(q, region=region, max_results=n))
                return [_item(x.get("title"), x.get("url"), "", image=x.get("image")) for x in rows]
            rows = list(d.text(q, region=region, max_results=n))
            return [_item(x.get("title"), x.get("href"), x.get("body")) for x in rows]
    except Exception:  # noqa: BLE001
        return []


async def _ddgs(q, category, n, lang) -> list[dict]:
    return await asyncio.to_thread(_ddgs_sync, q, category, n, lang)


async def _searxng(q, category, n, lang) -> tuple[list[dict] | None, str | None, list[str]]:
    params = {"q": q, "format": "json", "language": lang}
    if category in ("general", "images", "videos", "social media", "files", "news"):
        params["categories"] = category
    try:
        async with httpx.AsyncClient(timeout=25, headers={"User-Agent": USER_AGENT}) as client:
            r = await client.get(f"{SEARXNG_URL}/search", params=params)
        if r.status_code == 403:
            return None, "SearXNG refuse le format JSON : ajoute 'json' dans search.formats de settings.yml", []
        r.raise_for_status()
        j = r.json()
    except Exception as e:  # noqa: BLE001
        return None, f"Recherche impossible : {e}", []
    failed = []
    for u in j.get("unresponsive_engines", []) or []:
        try:
            name, why = u[0], u[1]
        except Exception:  # noqa: BLE001
            continue
        failed.append(f"{name} ({why})")
        LAST_ENGINE_FAILURES[name] = str(why)
    out = [_item(x.get("title"), x.get("url"), x.get("content"), x.get("publishedDate"), x.get("img_src"), x.get("thumbnail")) for x in j.get("results", [])]
    return out, None, failed


async def search_web(query: str, category: str = "general", max_results: int = 8, language: str = "fr") -> dict:
    lang = _lang(language)
    n = max(1, min(int(max_results), 12))
    results: list[dict] = []
    provider, error, failed = None, None, []

    for name, fn in (("serper", _serper), ("brave", _brave)):
        r = await fn(query, category, n, lang)
        if r:
            results, provider = r, name
            print(f"paid_call api={name}_search", flush=True)  # free tier first, then billed per query
            break
    if not results:
        r, error, failed = await _searxng(query, category, n, lang)
        if r:
            results, provider = r, "searxng"
    if len(results) < 3:  # SearXNG vide ou moteurs bloqués : DuckDuckGo / Bing sans clé
        extra = await _ddgs(query, category, n, lang)
        if extra:
            seen = {x["url"] for x in results}
            results += [x for x in extra if x["url"] not in seen]
            provider = (provider + "+ddgs") if provider else "ddgs"
    if not results and error:
        return {"error": error}
    out = [x for x in results if x.get("url")][:n]
    res = {"query": query, "provider": provider, "results": out}
    if failed:
        res["engines_failed"] = failed
    return res

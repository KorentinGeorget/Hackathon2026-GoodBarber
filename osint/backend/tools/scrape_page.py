"""Lecture d'une page : Crawl4AI en premier choix, Jina Reader en secours."""
import re
from urllib.parse import urljoin, urlparse
import httpx
from llm import JINA_API_KEY, USER_AGENT

SOCIAL_DOMAINS = {
    "facebook.com": "Facebook", "instagram.com": "Instagram", "linkedin.com": "LinkedIn",
    "twitter.com": "X", "x.com": "X", "tiktok.com": "TikTok", "youtube.com": "YouTube",
    "youtu.be": "YouTube", "pinterest.": "Pinterest", "threads.net": "Threads", "wa.me": "WhatsApp",
}
URL_RE = re.compile(r"https?://[^\s)\]>\"']+")


def _social_links(urls) -> list[dict]:
    found, seen = [], set()
    for u in urls:
        host = urlparse(u).netloc.lower()
        for dom, name in SOCIAL_DOMAINS.items():
            if dom in host and u not in seen and len(urlparse(u).path.strip("/")) > 0:
                seen.add(u)
                found.append({"network": name, "url": u})
    return found[:15]


def _favicon(html: str, base: str):
    m = re.search(r'<link[^>]+rel=["\'](?:shortcut )?icon["\'][^>]*href=["\']([^"\']+)', html or "", re.I)
    if not m:
        m = re.search(r'<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\'](?:shortcut )?icon', html or "", re.I)
    return urljoin(base, m.group(1)) if m else None


async def _crawl4ai(url: str) -> dict:
    from crawl4ai import AsyncWebCrawler  # import tardif : plus rapide au démarrage
    async with AsyncWebCrawler() as crawler:
        r = await crawler.arun(url=url)
    md = getattr(r.markdown, "raw_markdown", None) or str(r.markdown or "")
    meta = r.metadata or {}
    images = []
    for img in (r.media or {}).get("images", [])[:40]:
        src = img.get("src")
        if src and not src.startswith("data:"):
            images.append({"url": urljoin(url, src), "alt": (img.get("alt") or "")[:100]})
    links = [urljoin(url, l.get("href", "")) for k in ("internal", "external") for l in (r.links or {}).get(k, [])]
    og_image = meta.get("og:image") or meta.get("twitter:image")
    return {
        "markdown": md, "title": meta.get("title"), "description": meta.get("description") or meta.get("og:description"),
        "og_image": urljoin(url, og_image) if og_image else None,
        "favicon": _favicon(getattr(r, "html", "") or "", url),
        "images": images[:15], "links": links,
    }


async def _jina(url: str) -> dict:
    headers = {"User-Agent": USER_AGENT, "Accept": "text/plain"}
    if JINA_API_KEY:
        headers["Authorization"] = f"Bearer {JINA_API_KEY}"
    async with httpx.AsyncClient(timeout=40, follow_redirects=True, headers=headers) as client:
        r = await client.get(f"https://r.jina.ai/{url}")
    r.raise_for_status()
    md = r.text
    return {"markdown": md, "title": None, "description": None, "og_image": None, "favicon": None,
            "images": [{"url": u, "alt": ""} for u in URL_RE.findall(md)
                       if re.search(r"\.(jpe?g|png|webp|gif|svg)(\?|$)", u, re.I)][:15],
            "links": URL_RE.findall(md)}


async def scrape_page(url: str, max_chars: int = 5000) -> dict:
    if not url.startswith(("http://", "https://")):
        return {"error": "URL invalide (doit commencer par http:// ou https://)"}
    data, engine, err = None, None, None
    try:
        data, engine = await _crawl4ai(url), "crawl4ai"
        if len((data["markdown"] or "").strip()) < 200:
            raise ValueError("contenu vide")
    except Exception as e:  # noqa: BLE001
        err = str(e)[:150]
        try:
            data, engine = await _jina(url), "jina"
        except Exception as e2:  # noqa: BLE001
            return {"error": f"Lecture impossible (crawl4ai: {err} ; jina: {str(e2)[:150]})"}
    return {
        "url": url, "engine": engine, "title": data["title"], "description": data["description"],
        "og_image": data["og_image"], "favicon": data["favicon"],
        "social_links_found": _social_links(data["links"]),
        "images": data["images"],
        "text": (data["markdown"] or "")[:max_chars],
    }

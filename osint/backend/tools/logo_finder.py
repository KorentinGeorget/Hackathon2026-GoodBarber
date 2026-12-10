"""Trouve le logo d'une entreprise EN LIGNE, sans dépendre de l'IA (qui oublie ou invente des URLs).

Sources, de la plus fiable à la moins fiable : données structurées du site (JSON-LD « logo »), image « logo » de l'en-tête,
icône Apple/SVG, rendu complet de la page (sites en JavaScript), Wikidata (logo officiel), recherche d'images restreinte
au site officiel. Chaque candidat est TÉLÉCHARGÉ et vérifié (vraie image, taille correcte, pas une bannière) avant d'être retenu."""
import asyncio, io, json, re
from html import unescape
from urllib.parse import urljoin, urlparse, quote

import httpx

from llm import USER_AGENT

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36")
BAD_WORDS = re.compile(r"sprite|banner|bandeau|hero|slider|slide|background|bg[-_]|cover|header-img|footer-img|placeholder|"
                       r"avatar|payment|visa|mastercard|paypal|badge|star|rating|flag|arrow|loader|spinner|pixel|tracking|1x1", re.I)
LOGO_WORD = re.compile(r"logo|brand|marque|wordmark|logotype", re.I)
MAX_BYTES = 4_000_000


def _tokens(s: str | None) -> set[str]:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return {t for t in re.sub(r"[^a-z0-9 ]+", " ", s).split() if len(t) > 2}


def _attrs(tag: str) -> dict:
    return {m.group(1).lower(): unescape(m.group(3) if m.group(3) is not None else (m.group(4) or ""))
            for m in re.finditer(r'([a-zA-Z_:-]+)\s*=\s*(?:(["\'])(.*?)\2|([^\s>]+))', tag, re.S)}


def _first_src(a: dict) -> str | None:
    for k in ("src", "data-src", "data-lazy-src", "data-original", "data-lazy"):
        if a.get(k) and not a[k].startswith("data:"):
            return a[k]
    ss = a.get("srcset") or a.get("data-srcset")
    if ss:
        parts = [p.strip().split(" ")[0] for p in ss.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return None


def _jsonld_logos(html: str) -> list[str]:
    out = []
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            data = json.loads(m.group(1).strip())
        except Exception:  # noqa: BLE001
            continue
        stack = [data]
        while stack:
            n = stack.pop()
            if isinstance(n, list):
                stack += n
            elif isinstance(n, dict):
                for k in ("logo", "image"):
                    v = n.get(k)
                    if k == "logo" and v:
                        for x in (v if isinstance(v, list) else [v]):
                            u = x.get("url") or x.get("contentUrl") if isinstance(x, dict) else x
                            if isinstance(u, str):
                                out.append(u)
                stack += [v for v in n.values() if isinstance(v, (dict, list))]
    return out


def extract_candidates(html: str, base: str, name: str | None = None) -> list[tuple[int, str, str]]:
    """-> [(score, url, origine)] triés."""
    cands: dict[str, tuple[int, str]] = {}

    def add(url, score, why):
        if not url or url.startswith("data:"):
            return
        u = urljoin(base, url.strip())
        if not u.lower().startswith(("http://", "https://")):
            return
        if u not in cands or cands[u][0] < score:
            cands[u] = (score, why)

    ntok = _tokens(name)
    for u in _jsonld_logos(html):
        add(u, 100, "données structurées du site")
    for m in re.finditer(r'<meta[^>]+>', html, re.I):
        a = _attrs(m.group(0))
        if (a.get("property") or a.get("name") or "").lower() in ("og:logo", "twitter:image:logo"):
            add(a.get("content"), 92, "balise og:logo")

    head_end = html.lower().find("</header>")
    nav_end = html.lower().find("</nav>")
    top = max(head_end, nav_end, 6000)
    for m in re.finditer(r"<img\b[^>]*>", html, re.I | re.S):
        a = _attrs(m.group(0))
        src = _first_src(a)
        if not src:
            continue
        hay = " ".join([src, a.get("class", ""), a.get("id", ""), a.get("alt", ""), a.get("title", ""), a.get("name", "")])
        in_top = m.start() < top
        if BAD_WORDS.search(urlparse(src).path) and not LOGO_WORD.search(urlparse(src).path):
            continue
        score = 0
        if LOGO_WORD.search(hay):
            score = 88
            if LOGO_WORD.search(urlparse(src).path):
                score += 4
        elif ntok and ntok & _tokens(a.get("alt", "")) and in_top:
            score = 70
        elif in_top and m.start() < 2500:  # première image de l'en-tête
            score = 45
        if score:
            if in_top:
                score += 5
            if urlparse(src).path.lower().endswith(".svg"):
                score += 2
            if a.get("class", "").lower().find("footer") >= 0 or m.start() > 0.8 * len(html):
                score -= 15
            add(src, score, "image « logo » de la page")
    # logo dans un <a class="logo"> / <div class="logo"> avec une image de fond ou un <svg><image>
    for m in re.finditer(r'<(?:a|div|span|h1)\b[^>]*(?:class|id)=["\'][^"\']*logo[^"\']*["\'][^>]*style=["\'][^"\']*url\(([^)]+)\)', html, re.I):
        add(m.group(1).strip("'\" "), 80, "image de fond « logo »")
    for m in re.finditer(r"<link\b[^>]*>", html, re.I):
        a = _attrs(m.group(0))
        rel, href = (a.get("rel") or "").lower(), a.get("href")
        if "apple-touch-icon" in rel:
            sz = re.match(r"(\d+)", a.get("sizes", "") or "")
            add(href, 52 + min(10, int(sz.group(1)) // 40 if sz else 0), "icône Apple")
        elif "icon" in rel and (href or "").lower().split("?")[0].endswith(".svg"):
            add(href, 50, "icône SVG")
        elif "icon" in rel:
            add(href, 30, "favicon")
        elif "image_src" in rel:
            add(href, 25, "image_src")
    for m in re.finditer(r'<meta[^>]+>', html, re.I):
        a = _attrs(m.group(0))
        if (a.get("property") or "").lower() == "og:image":
            add(a.get("content"), 35 + (25 if LOGO_WORD.search(a.get("content", "")) else 0), "image de partage (og:image)")
    return sorted(((sc, u, why) for u, (sc, why) in cands.items()), reverse=True)


async def _get(client: httpx.AsyncClient, url: str, as_text=False):
    r = await client.get(url)
    r.raise_for_status()
    if len(r.content) > MAX_BYTES:
        raise ValueError("trop gros")
    return r


async def validate_image(client: httpx.AsyncClient, url: str) -> dict | None:
    """Télécharge et vérifie. -> {"url", "kind": svg|raster, "w", "h", "bytes"} ou None."""
    try:
        r = await _get(client, url)
    except Exception:  # noqa: BLE001
        return None
    data, ctype = r.content, r.headers.get("content-type", "").lower()
    final = str(r.url)
    head = data[:600].lstrip().lower()
    if "svg" in ctype or b"<svg" in head or (head.startswith(b"<?xml") and b"<svg" in data[:3000].lower()):
        txt = data.decode("utf-8", "ignore").lower()
        if "<script" in txt or len(data) < 120:
            return None
        return {"url": final, "kind": "svg", "w": None, "h": None, "bytes": len(data)}
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
    except Exception:  # noqa: BLE001
        return None
    if min(w, h) < 24 or max(w, h) > 6000 or len(data) < 300:
        return None
    ratio = max(w / h, h / w)
    if ratio > 9:  # bandeau
        return None
    return {"url": final, "kind": "raster", "w": w, "h": h, "bytes": len(data)}


async def _wikidata_logo(client: httpx.AsyncClient, name: str) -> str | None:
    """Logo officiel (propriété P154) d'une entité Wikidata dont le nom correspond exactement."""
    try:
        r = await client.get("https://www.wikidata.org/w/api.php", params={
            "action": "wbsearchentities", "search": name, "language": "fr", "uselang": "fr", "format": "json", "limit": 5, "type": "item"})
        want = _tokens(name)
        for it in r.json().get("search", []):
            if _tokens(it.get("label")) != want:
                continue
            e = await client.get("https://www.wikidata.org/w/api.php", params={
                "action": "wbgetclaims", "entity": it["id"], "property": "P154", "format": "json"})
            claims = e.json().get("claims", {}).get("P154") or []
            for c in claims:
                v = (c.get("mainsnak", {}).get("datavalue") or {}).get("value")
                if v:
                    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + quote(v.replace(" ", "_")) + "?width=800"
    except Exception:  # noqa: BLE001
        return None
    return None


async def find_logo(site: str | None, name: str | None, extra_pages: list[str] | None = None, search_images=None) -> dict | None:
    """-> {"url", "source", "kind"} ou None. `search_images(query)` : fonction de recherche d'images (facultative)."""
    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": BROWSER_UA, "Accept-Language": "fr,en;q=0.8"}) as client:
        pool: list[tuple[int, str, str]] = []
        host = urlparse(site).netloc.lower().removeprefix("www.") if site else ""
        pages = [p for p in ([site] if site else []) + list(extra_pages or []) if p]
        for page in pages[:3]:
            try:
                r = await _get(client, page)
                pool += extract_candidates(r.text, str(r.url), name)
            except Exception:  # noqa: BLE001
                continue
        # sites en JavaScript : la page rendue contient les images que le HTML brut n'a pas
        if site and not any(sc >= 80 for sc, _, _ in pool):
            try:
                from tools.scrape_page import scrape_page
                res = await asyncio.wait_for(scrape_page(site, 200), 60)
                for im in res.get("images", []) or []:
                    hay = f"{im.get('url', '')} {im.get('alt', '')}"
                    if LOGO_WORD.search(hay) and not BAD_WORDS.search(urlparse(im["url"]).path):
                        pool.append((78, im["url"], "page rendue"))
                if res.get("og_image"):
                    pool.append((35, res["og_image"], "image de partage (og:image)"))
            except Exception:  # noqa: BLE001
                pass
        seen, ordered = set(), []
        for sc, u, why in sorted(pool, reverse=True):
            if u not in seen:
                seen.add(u)
                ordered.append((sc, u, why))
        # validation par ordre de score ; on s'arrête au premier bon candidat « fort », sinon on garde le meilleur
        best = None
        for sc, u, why in ordered[:10]:
            v = await validate_image(client, u)
            if not v:
                continue
            if v["kind"] == "raster" and sc < 60 and min(v["w"], v["h"]) < 64:
                continue  # favicon minuscule : pas un logo exploitable
            cand = {"url": v["url"], "source": why, "kind": v["kind"], "score": sc}
            if sc >= 60:
                return cand
            if best is None:
                best = cand
        if best and best["score"] >= 45:  # en dessous : simple favicon / image de partage, trop incertain
            return best
        # --- Wikidata
        if name:
            u = await _wikidata_logo(client, name)
            if u:
                v = await validate_image(client, u)
                if v:
                    return {"url": u, "source": "Wikidata (logo officiel)", "kind": v["kind"], "score": 60}
        # --- recherche d'images, uniquement si l'image provient du site officiel ou d'un nom de fichier explicite
        if search_images and name:
            try:
                results = await search_images(f"{name} logo")
            except Exception:  # noqa: BLE001
                results = []
            ntok = _tokens(name)
            for it in results or []:
                img = it.get("image_url") or ""
                page = it.get("url") or ""
                if not img.startswith(("http://", "https://")):
                    continue
                official = bool(host) and (urlparse(page).netloc.lower().removeprefix("www.").endswith(host) or urlparse(img).netloc.lower().removeprefix("www.").endswith(host))
                explicit = LOGO_WORD.search(urlparse(img).path) and ntok & _tokens(urlparse(img).path + " " + (it.get("title") or ""))
                if not (official or explicit):
                    continue
                v = await validate_image(client, img)
                if v:
                    return {"url": v["url"], "source": "recherche d'images", "kind": v["kind"], "score": 40}
        return None

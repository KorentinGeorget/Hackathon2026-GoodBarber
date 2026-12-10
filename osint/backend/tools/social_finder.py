"""Retrouve les profils sociaux d'une entreprise (Instagram, Facebook, YouTube, TikTok, LinkedIn, X, Pinterest).

Sources, de la plus sûre à la moins sûre :
  1. les liens présents sur le SITE OFFICIEL (pied de page, en-tête...) : acceptés d'office ;
  2. les profils déjà trouvés par l'agent ;
  3. les moteurs de recherche (requêtes `site:instagram.com "nom"`...) : acceptés si le titre / l'extrait cite l'entreprise ;
  4. des identifiants DÉDUITS (le même que sur une autre plateforme, ou le nom collé) : acceptés seulement si la page du profil
     cite bien l'entreprise.
Pour chaque profil retenu on lit les balises de partage (og:title / og:description), qui contiennent souvent abonnés et publications
même sans connexion. Rien n'est inventé : un profil non confirmé est écarté."""
import asyncio
import json
import re
import sys
from html import unescape
from urllib.parse import urlparse, unquote

import httpx

from tools.names import mentions, name_variants, norm, slug_variants
from tools.search_web import search_web

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")

_IG_BAD = {"p", "reel", "reels", "explore", "accounts", "stories", "tv", "directory", "about", "legal", "developer", "web", "direct", "challenge"}
_FB_BAD = {"sharer", "sharer.php", "share.php", "tr", "plugins", "dialog", "groups", "events", "watch", "marketplace", "login", "login.php", "help",
           "policies", "privacy", "pages", "public", "people", "hashtag", "photo", "photos", "posts", "permalink.php", "story.php", "stories",
           "reel", "reels", "video", "videos", "gaming", "business", "ads", "legal", "about", "recover", "r.php", "l.php", "home.php"}
_X_BAD = {"intent", "share", "home", "search", "hashtag", "i", "login", "explore", "settings", "tos", "privacy", "widgets.js"}
_PIN_BAD = {"pin", "ideas", "search", "today", "business", "about"}

NETWORKS = {
    "Instagram": {"host": "instagram.com", "rx": re.compile(r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]{2,30})/?$"), "bad": _IG_BAD,
                  "make": lambda h: f"https://www.instagram.com/{h}/"},
    "Facebook": {"host": "facebook.com", "rx": re.compile(r"^https?://(?:www\.|fr-fr\.|m\.)?facebook\.com/(?:pg/)?([A-Za-z0-9.\-]{3,80})/?$"), "bad": _FB_BAD,
                 "make": lambda h: f"https://www.facebook.com/{h}/"},
    "YouTube": {"host": "youtube.com", "rx": re.compile(r"^https?://(?:www\.|m\.)?youtube\.com/(@[A-Za-z0-9._\-%]+|channel/UC[\w\-]+|c/[\w\-%]+|user/[\w\-%]+)/?$"), "bad": set(),
                "make": lambda h: f"https://www.youtube.com/@{h}"},
    "TikTok": {"host": "tiktok.com", "rx": re.compile(r"^https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9._]{2,30})/?$"), "bad": set(),
               "make": lambda h: f"https://www.tiktok.com/@{h}"},
    "LinkedIn": {"host": "linkedin.com", "rx": re.compile(r"^https?://(?:[a-z]{2,3}\.|www\.)?linkedin\.com/((?:company|school)/[A-Za-z0-9\-_%]+)/?$"), "bad": set(),
                 "make": lambda h: f"https://www.linkedin.com/company/{h}/"},
    "X": {"host": "x.com", "rx": re.compile(r"^https?://(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{2,15})/?$"), "bad": _X_BAD,
          "make": lambda h: f"https://x.com/{h}"},
    "Pinterest": {"host": "pinterest.com", "rx": re.compile(r"^https?://(?:[a-z]{2}\.|www\.)?pinterest\.[a-z.]+/([A-Za-z0-9_]{3,30})/?$"), "bad": _PIN_BAD,
                  "make": lambda h: f"https://www.pinterest.com/{h}/"},
}
URL_IN_HTML = re.compile(r"https?://[^\s\"'<>\\)]+", re.I)


def normalize_profile(url: str) -> tuple[str, str, str] | None:
    """-> (réseau, url canonique, identifiant) ou None si ce n'est pas la page d'un profil (publication, partage, etc.)."""
    if not url:
        return None
    u = unescape(url.strip()).split("#")[0]
    m = re.match(r"^(https?://(?:www\.|m\.)?facebook\.com/profile\.php\?id=\d+)", u)
    if m:
        return "Facebook", m.group(1), re.search(r"id=(\d+)", m.group(1)).group(1)
    u = u.split("?")[0].rstrip("/")
    # FB : garder seulement le 1er segment (…/page/posts/123 -> …/page)
    host = urlparse(u).netloc.lower()
    if "facebook.com" in host or "instagram.com" in host or "pinterest" in host or "twitter.com" in host or host in ("x.com", "www.x.com"):
        parts = urlparse(u).path.strip("/").split("/")
        if parts and parts[0] and not (parts[0] in ("pg",) and len(parts) > 1):
            u = f"{urlparse(u).scheme}://{urlparse(u).netloc}/{parts[0]}"
        elif parts and parts[0] == "pg" and len(parts) > 1:
            u = f"{urlparse(u).scheme}://{urlparse(u).netloc}/{parts[1]}"
    if "tiktok.com" in host:
        parts = urlparse(u).path.strip("/").split("/")
        u = f"{urlparse(u).scheme}://{urlparse(u).netloc}/{parts[0]}" if parts and parts[0].startswith("@") else u
    if "youtube.com" in host:
        parts = urlparse(u).path.strip("/").split("/")
        if parts and (parts[0].startswith("@")):
            u = f"{urlparse(u).scheme}://{urlparse(u).netloc}/{parts[0]}"
        elif len(parts) >= 2 and parts[0] in ("channel", "c", "user"):
            u = f"{urlparse(u).scheme}://{urlparse(u).netloc}/{parts[0]}/{parts[1]}"
    if "linkedin.com" in host:
        parts = urlparse(u).path.strip("/").split("/")
        if len(parts) >= 2 and parts[0] in ("company", "school"):
            u = f"{urlparse(u).scheme}://{urlparse(u).netloc}/{parts[0]}/{parts[1]}"
    for net, cfg in NETWORKS.items():
        m = cfg["rx"].match(u)
        if m:
            h = unquote(m.group(1))
            if h.lower() in cfg["bad"] or h.lower().startswith(("sharer", "share")):
                return None
            return net, u, h.split("/")[-1]
    return None


def links_from_html(html: str) -> list[str]:
    return list(dict.fromkeys(unescape(u).rstrip(".,;") for u in URL_IN_HTML.findall(html or "") if any(c["host"] in u or "twitter.com" in u for c in NETWORKS.values())))


# ------------------------------------------------------------------ lecture des balises de partage
def _meta(html: str, prop: str) -> str | None:
    for m in re.finditer(r"<meta\b[^>]*>", html, re.I):
        tag = m.group(0)
        if re.search(rf'(?:property|name)=["\']{re.escape(prop)}["\']', tag, re.I):
            c = re.search(r'content=["\']([^"\']*)["\']', tag, re.I)
            if c:
                return unescape(c.group(1)).strip()
    return None


NUM = r"([\d][\d\s.,  ]*\s?[kKmM]?)"


def _stats(network: str, html: str, desc: str) -> dict:
    s = {}
    blob = f"{desc} {html[:400000]}" if network in ("YouTube", "TikTok") else desc
    if network == "Instagram":
        m = re.search(NUM + r"\s*(?:Followers|abonnés)", blob, re.I)
        p = re.search(NUM + r"\s*(?:Posts|publications)", blob, re.I)
        s["followers"] = m.group(1).strip() + " abonnés" if m else None
        s["posts"] = p.group(1).strip() if p else None
    elif network == "Facebook":
        m = re.search(NUM + r"\s*(?:J[’']aime|likes|Gefällt|Me gusta|Mi piace)", blob, re.I)
        f = re.search(NUM + r"\s*(?:abonnés|followers|personnes suivent|seguidores)", blob, re.I)
        s["followers"] = (f.group(1).strip() + " abonnés") if f else (m.group(1).strip() + " J'aime" if m else None)
    elif network == "YouTube":
        m = re.search(r'"subscriberCountText":\{[^}]*?"simpleText":"([^"]+)"', blob) or re.search(r'"subscriberCountText"[^}]*?"label":"([^"]+)"', blob)
        s["followers"] = m.group(1) if m else None
        v = re.search(r'"videosCountText":\{[^}]*?"runs":\[\{"text":"([^"]+)"', blob)
        s["posts"] = v.group(1) if v else None
    elif network == "TikTok":
        m = re.search(r'"followerCount":(\d+)', blob)
        s["followers"] = f"{int(m.group(1)):,}".replace(",", " ") + " abonnés" if m else None
        v = re.search(r'"videoCount":(\d+)', blob)
        s["posts"] = v.group(1) if v else None
    else:
        m = re.search(NUM + r"\s*(?:followers|abonnés)", desc, re.I)
        s["followers"] = m.group(1).strip() + " abonnés" if m else None
    return s


async def fetch_profile_meta(client: httpx.AsyncClient, network: str, url: str) -> dict:
    """-> {"title", "description", "followers", "posts", "wall": bool, "ok": bool}"""
    try:
        r = await client.get(url)
    except Exception:  # noqa: BLE001
        return {"ok": False, "wall": True}
    if r.status_code >= 400 and r.status_code != 429:
        return {"ok": False, "wall": r.status_code in (401, 403), "status": r.status_code}
    html = r.text
    title = _meta(html, "og:title") or (re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I).group(1).strip() if re.search(r"<title", html, re.I) else "")
    desc = _meta(html, "og:description") or _meta(html, "description") or ""
    title, desc = unescape(re.sub(r"\s+", " ", title)), unescape(re.sub(r"\s+", " ", desc))
    generic = norm(title) in ("instagram", "facebook", "log in or sign up", "connexion ou inscription", "tiktok", "linkedin", "x", "youtube", "") or "login" in str(r.url).lower()
    st = _stats(network, html, desc)
    return {"ok": True, "title": title, "description": desc, "wall": generic and not desc, "final_url": str(r.url), **st}


# ------------------------------------------------------------------ recherche
async def find_social_profiles(kit, pages_html: dict | None, emit=None) -> tuple[list, dict]:
    """-> (liste de Social, méta par URL : {"followers", "posts", "description", "wall"})"""
    from schema import Social
    variants = name_variants(kit)
    slugs = slug_variants(kit)
    city = None
    try:
        from inspiration import _city
        city = _city(kit)
    except Exception:  # noqa: BLE001
        pass
    cands: dict[str, list[dict]] = {n: [] for n in NETWORKS}

    def add(net, url, handle, via, evidence=False):
        if any(c["url"].lower() == url.lower() for c in cands[net]):
            return
        cands[net].append({"url": url, "handle": handle, "via": via, "evidence": evidence})

    # 1) site officiel
    own = urlparse(kit.contact.website or "").netloc.lower().removeprefix("www.")
    for html in (pages_html or {}).values():
        for u in links_from_html(html):
            n = normalize_profile(u)
            if n:
                add(n[0], n[1], n[2], "site officiel")
    # 2) trouvés par l'agent
    for s in kit.social:
        n = normalize_profile(s.url or "")
        if n:
            add(n[0], n[1], n[2], "agent")
    # 3) moteurs de recherche, pour les réseaux sans profil « sûr »
    sem = asyncio.Semaphore(4)

    async def search(net):
        cfg = NETWORKS[net]
        qs = []
        for v in variants[:2]:
            qs.append(f'site:{cfg["host"]} "{v}"' + (f" {city}" if city and net != "LinkedIn" else ""))
            qs.append(f'"{v}" {city or ""} {net}'.strip())
        found = []
        for q in qs:
            async with sem:
                r = await search_web(q, "general", 10)
            for x in (r.get("results") or []) if isinstance(r, dict) else []:
                n = normalize_profile(x.get("url", ""))
                if n and n[0] == net:
                    ev = mentions(f"{x.get('title', '')} {x.get('snippet', '')}", variants)
                    found.append((n, ev))
        return net, found
    need = [n for n in NETWORKS if not any(c["via"] == "site officiel" for c in cands[n])]
    for net, found in await asyncio.gather(*[search(n) for n in need]):
        for n, ev in found:
            add(net, n[1], n[2], "recherche", ev)
    # 4) identifiants déduits (même identifiant que sur une autre plateforme, ou nom collé)
    known = {c["handle"].lstrip("@").lower() for lst in cands.values() for c in lst}
    guess = list(dict.fromkeys([*known, *slugs]))[:4]
    for net in NETWORKS:
        if net == "LinkedIn":
            continue
        if not cands[net]:
            for h in guess:
                add(net, NETWORKS[net]["make"](h), h, "identifiant déduit")
    # 5) validation + statistiques
    out, meta = [], {}
    async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": UA, "Accept-Language": "fr,en;q=0.8"}) as client:
        async def validate(net):
            order = sorted(cands[net], key=lambda c: (c["via"] != "site officiel", c["via"] == "identifiant déduit", not c["evidence"]))[:3]
            for c in order:
                m = await fetch_profile_meta(client, net, c["url"])
                text = f"{m.get('title', '')} {m.get('description', '')}"
                confirmed = mentions(text, variants) or (city and slugs and any(sl in norm(c["handle"]).replace(" ", "") for sl in slugs[:2]) and m.get("ok") and not m.get("wall") and norm(city) in norm(text))
                if c["via"] == "site officiel" or (c["via"] in ("recherche", "agent") and (c["evidence"] or confirmed)) or confirmed:
                    return net, c, m
            return net, None, None
        for net, c, m in await asyncio.gather(*[validate(n) for n in NETWORKS if cands[n]]):
            if not c:
                continue
            out.append(Social(network=net, url=(m or {}).get("final_url") if net == "Facebook" and (m or {}).get("final_url", "").startswith("http") and "login" not in (m or {}).get("final_url", "") else c["url"],
                              handle=c["handle"] if net != "YouTube" else c["handle"], found_via=c["via"]))
            meta[out[-1].url] = {"followers": (m or {}).get("followers"), "posts": (m or {}).get("posts"), "description": (m or {}).get("description"),
                                 "wall": bool((m or {}).get("wall", True)), "title": (m or {}).get("title")}
    # YouTube : titres des dernières vidéos (rythme et thèmes), si yt-dlp est installé
    for s in out:
        if s.network == "YouTube":
            titles = await _youtube_titles(s.url)
            if titles:
                meta[s.url]["recent_titles"] = titles
    return out, meta


async def _youtube_titles(url: str, n: int = 8) -> list[str]:
    try:
        p = await asyncio.create_subprocess_exec(sys.executable, "-m", "yt_dlp", "--flat-playlist", "-J", "--playlist-end", str(n), "--no-warnings",
                                                 url.rstrip("/") + "/videos", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(p.communicate(), 45)
        j = json.loads(out.decode("utf-8", "ignore") or "{}")
        return [e.get("title") for e in j.get("entries", []) if e.get("title")][:n]
    except Exception:  # noqa: BLE001
        return []

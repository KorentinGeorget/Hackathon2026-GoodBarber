"""Actualité : articles de la PRESSE LOCALE qui parlent réellement du client.

1) on repère les journaux locaux de la ville / région (dans la langue du pays) ;
2) on cherche le client dans l'actualité générale, puis directement sur le site de chaque journal local (site:domaine) ;
3) on garde les résultats qui mentionnent bien le client (vérifié dans le titre, l'extrait ou la page) ;
4) l'IA résume et trie, mais ne peut choisir QUE parmi les résultats trouvés : aucune URL inventée."""
import asyncio, json, os, re
from collections import Counter
from urllib.parse import urlparse

from openai import RateLimitError

from llm import agent_client, AGENT_MODEL
from schema import Article, BrandKit, News
from tools.scrape_page import scrape_page
from tools.search_web import search_web

NOT_PRESS = ("facebook.", "instagram.", "linkedin.", "twitter.", "x.com", "youtube.", "tiktok.", "pinterest.", "wikipedia.", "google.",
             "tripadvisor.", "yelp.", "pagesjaunes.", "societe.com", "pappers.", "infogreffe.", "verif.com", "manageo.", "kompass.",
             "annuaire", "yellowpages", "trustpilot.", "booking.", "amazon.", "leboncoin.", "mappy.", "waze.", "indeed.", "glassdoor.")

# requêtes de découverte de la presse locale, par langue
LOCAL_PRESS_Q = {
    "fr": ["journal local {place}", "quotidien régional {place} actualités", "presse locale {place}"],
    "en": ["local newspaper {place}", "{place} local news", "{place} regional newspaper"],
    "es": ["periódico local {place}", "noticias {place} diario regional"],
    "de": ["Lokalzeitung {place}", "Nachrichten {place} Tageszeitung"],
    "it": ["giornale locale {place}", "notizie {place} quotidiano"],
    "pt": ["jornal local {place}", "notícias {place} jornal regional"],
    "nl": ["lokale krant {place}", "nieuws {place} regionale krant"],
}
ARTICLE_WORDS = {"fr": ["article", "interview", "ouverture", "inauguration"], "en": ["article", "interview", "opening"],
                 "es": ["artículo", "entrevista", "inauguración"], "de": ["Artikel", "Interview", "Eröffnung"],
                 "it": ["articolo", "intervista", "inaugurazione"], "pt": ["artigo", "entrevista", "inauguração"], "nl": ["artikel", "interview", "opening"]}


# Presse régionale française par département (préfixe de code postal) : domaines à interroger en direct.
_R = {
    "corsematin.com": ["20"], "corsenetinfos.corsica": ["20"],
    "ouest-france.fr": ["14", "22", "29", "35", "44", "49", "50", "53", "56", "61", "72", "85"],
    "letelegramme.fr": ["22", "29", "35", "56"], "actu.fr": ["14", "22", "29", "35", "44", "49", "50", "53", "56", "61", "72", "85", "27", "76", "60", "62", "59", "80", "02"],
    "ladepeche.fr": ["09", "11", "12", "31", "32", "46", "65", "81", "82"], "midilibre.fr": ["11", "12", "30", "34", "48", "66"],
    "lindependant.fr": ["11", "66", "34"], "laprovence.com": ["04", "05", "13", "83", "84"], "nicematin.com": ["06", "83"], "varmatin.com": ["83"],
    "sudouest.fr": ["16", "17", "19", "24", "33", "40", "47", "64", "79", "86"], "ledauphine.com": ["01", "05", "07", "26", "38", "73", "74"],
    "leprogres.fr": ["01", "03", "42", "69", "71"], "lyonmag.com": ["69"], "lamontagne.fr": ["03", "15", "19", "23", "43", "63"],
    "lavoixdunord.fr": ["59", "62"], "lunion.fr": ["02", "08", "10", "51", "52"], "estrepublicain.fr": ["25", "39", "54", "55", "57", "70", "88", "90"],
    "dna.fr": ["67", "68"], "republicain-lorrain.fr": ["54", "55", "57"], "lalsace.fr": ["68", "67"], "leberry.fr": ["18", "36", "41"],
    "larep.fr": ["18", "28", "36", "37", "41", "45"], "lanouvellerepublique.fr": ["37", "41", "49", "72", "79", "86"], "paris-normandie.fr": ["27", "76"],
    "liberation-champagne.fr": ["10"], "leparisien.fr": ["75", "77", "78", "91", "92", "93", "94", "95"], "lejsl.com": ["21", "39", "58", "70", "71", "89"],
    "bienpublic.com": ["21", "52"], "lyonne.fr": ["89"], "centrepresseaveyron.fr": ["12"], "lerepublicainlorrain.fr": ["57"],
    "lareunion.re": ["97"], "clicanoo.re": ["97"], "la1ere.francetvinfo.fr": ["97", "98"],
}


def regional_press(postal: str | None, address: str | None) -> list[str]:
    code = None
    m = re.search(r"\b(\d{5})\b", f"{postal or ''} {address or ''}")
    if m:
        code = m.group(1)[:3] if m.group(1).startswith("97") else m.group(1)[:2]
        if code == "20":
            code = "20"
    if not code:
        return []
    return [d for d, deps in _R.items() if code[:2] in deps or code in deps]


SEARCH_PATHS = ["/?s={q}", "/search?q={q}", "/recherche?q={q}", "/recherche/{q}", "/recherche?search={q}", "/?q={q}", "/search/{q}"]


async def _press_site_search(domain: str, variants: list[str], limit: int = 6) -> list[dict]:
    """Interroge la recherche interne d'un journal et garde les liens dont le texte cite le client."""
    import httpx
    from html import unescape
    from urllib.parse import quote, urljoin
    from tools.names import mentions
    out, seen = [], set()
    qs = [quote(v) for v in variants[:2]]
    async with httpx.AsyncClient(timeout=12, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}) as c:
        for q, path in [(q, p) for q in qs for p in SEARCH_PATHS]:
            if out:
                break
            url = f"https://{domain}" + path.format(q=q)
            try:
                r = await c.get(url)
            except Exception:  # noqa: BLE001
                continue
            if r.status_code != 200 or len(r.text) < 800:
                continue
            for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r.text, re.S | re.I):
                href, label = m.group(1), unescape(re.sub(r"<[^>]+>", " ", m.group(2)))
                label = " ".join(label.split())
                if len(label) < 12 or not mentions(label, variants):
                    continue
                full = urljoin(url, href).split("#")[0]
                if domain.split(".")[-2] not in full or full in seen or "?s=" in full or "/search" in full or "/recherche" in full:
                    continue
                seen.add(full)
                out.append({"title": label[:180], "url": full, "snippet": "", "_cat": "site", "_q": url})
                if len(out) >= limit:
                    return out
    return out


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def _domain(u: str) -> str:
    return urlparse(u).netloc.lower().removeprefix("www.")


def _mentions(text: str, name: str) -> bool:
    n, t = " ".join(_norm(name).split()), " ".join(_norm(text).split())
    if not n:
        return False
    if n in t:
        return True
    toks = [x for x in n.split() if len(x) > 2]
    return len(toks) >= 2 and all(x in t for x in toks)


def _place(kit: BrandKit) -> tuple[str | None, str | None]:
    from inspiration import _city
    return _city(kit), None


async def _search_many(queries: list[tuple[str, str]], lang: str) -> list[dict]:
    sem = asyncio.Semaphore(4)

    async def one(q, cat):
        async with sem:
            r = await search_web(q, cat, 10, lang)
            return [{**x, "_cat": cat, "_q": q} for x in (r.get("results") or [])] if isinstance(r, dict) else []

    out = await asyncio.gather(*[one(q, c) for q, c in queries], return_exceptions=True)
    return [x for chunk in out if isinstance(chunk, list) for x in chunk if x.get("url")]


async def _discover_press(place: str, lang: str) -> list[str]:
    tpl = LOCAL_PRESS_Q.get(lang, LOCAL_PRESS_Q["en"])
    res = await _search_many([(t.format(place=place), c) for t in tpl for c in ("news", "general")], lang)
    cnt: Counter = Counter()
    for x in res:
        d = _domain(x["url"])
        if not d or any(b in d for b in NOT_PRESS) or d.count(".") > 3:
            continue
        cnt[d] += 2 if x["_cat"] == "news" else 1
    return [d for d, _ in cnt.most_common(4)]


NEWS_TOOL = {"type": "function", "function": {
    "name": "submit_news", "description": "Remet le tri des résultats.",
    "parameters": {"type": "object", "properties": {
        "articles": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "integer"}, "summary": {"type": "string"}, "date": {"type": "string"}, "local_press": {"type": "boolean"}},
            "required": ["id", "summary"]}},
        "seasonality": {"type": "array", "items": {"type": "string"}},
        "events": {"type": "array", "items": {"type": "string"}}}, "required": ["articles"]}}}

PROMPT = """Tu tries des résultats de recherche (numérotés) pour trouver les ARTICLES DE PRESSE qui parlent réellement du client décrit.
Garde un résultat seulement s'il concerne CE client (même nom, même lieu / même activité) : écarte homonymes, annuaires, pages commerciales, réseaux sociaux.
Pour chaque article gardé : id, summary (1 à 2 phrases fidèles à l'extrait, en français), date (si elle figure dans les données), local_press (vrai si le journal est local ou régional).
seasonality : périodes fortes / saisonnalité UNIQUEMENT si un extrait l'indique. events : ouvertures, projets, événements annoncés dans les extraits. N'invente rien."""


async def find_news(kit: BrandKit, country_lang: str | None, emit) -> News | None:
    from tools.names import name_variants, mentions as vmentions
    variants = name_variants(kit)
    name = variants[0] if variants else (kit.identity.name or kit.identity.company)
    if not name:
        return None
    place, _ = _place(kit)
    lang = country_lang or "fr"
    await emit({"type": "tool_call", "tool": "local_news", "args": {"query": f"{name} {place or ''}".strip()}})
    press = await _discover_press(place, lang) if place else []
    if lang == "fr":
        reg = regional_press(None, kit.contact.address)
        press = list(dict.fromkeys(reg[:4] + press))[:7]
    words = ARTICLE_WORDS.get(lang, ARTICLE_WORDS["en"])
    qs: list[tuple[str, str]] = []
    for v in variants[:3]:
        qs += [(f'"{v}" {place or ""}'.strip(), "news"), (f'"{v}" {place or ""}'.strip(), "general")]
    qs += [(f'"{name}" {w}', "general") for w in words[:2]]
    for d in press:
        for v in variants[:2]:
            qs.append((f'site:{d} "{v}"', "general"))
        qs.append((f'{name} {place or ""} {d.split(".")[0]}'.strip(), "news"))
    results = await _search_many(qs, lang)
    # recherche interne des journaux locaux (indépendante des moteurs, souvent bloqués)
    site_hits = await asyncio.gather(*[_press_site_search(d, variants) for d in press[:6]], return_exceptions=True)
    for hits in site_hits:
        if isinstance(hits, list):
            results += hits

    seen, cands = set(), []
    for x in results:
        u = x["url"].split("#")[0]
        d = _domain(u)
        if u in seen or any(b in d for b in NOT_PRESS) or (kit.contact.website and _domain(kit.contact.website) == d):
            continue
        seen.add(u)
        blob = f"{x.get('title', '')} {x.get('snippet', '')}"
        x["_mention"] = vmentions(blob, variants) or x["_cat"] == "site"
        x["_press"] = d in press
        cands.append(x)
    # on vérifie dans la page les résultats dont l'extrait ne cite pas le client (limité)
    unsure = [x for x in cands if not x["_mention"] and (x["_press"] or x["_cat"] == "news")][:6]

    async def check(x):
        try:
            r = await asyncio.wait_for(scrape_page(x["url"], 3500), 45)
            if isinstance(r, dict) and vmentions(r.get("text", ""), variants):
                x["_mention"], x["_text"] = True, r["text"][:1200]
        except Exception:  # noqa: BLE001
            pass
    await asyncio.gather(*[check(x) for x in unsure])
    cands = [x for x in cands if x["_mention"]]
    cands.sort(key=lambda x: (not x["_press"], x["_cat"] != "news"))
    cands = cands[:14]
    if not cands:
        await emit({"type": "tool_result", "tool": "local_news", "summary": f"Aucun article trouvé (presse locale consultée : {', '.join(press) or 'non identifiée'})"})
        return News(notes=f"Aucun article retrouvé. Presse locale cherchée : {', '.join(press) or 'non identifiée'}.")

    listing = [{"id": i, "title": x.get("title"), "journal": _domain(x["url"]), "date": x.get("date"),
                "extrait": (x.get("_text") or x.get("snippet") or "")[:900]} for i, x in enumerate(cands)]
    client = {"nom": name, "autres_noms": variants[1:4], "lieu": place, "activité": [s.title for s in kit.services][:6]}
    messages = [{"role": "system", "content": PROMPT},
                {"role": "user", "content": json.dumps({"client": client, "resultats": listing}, ensure_ascii=False)}]
    chosen = None
    for _ in range(3):
        try:
            resp = await agent_client.chat.completions.create(model=AGENT_MODEL, messages=messages, tools=[NEWS_TOOL], temperature=0.1,
                                                              tool_choice={"type": "function", "function": {"name": "submit_news"}})
            call = (resp.choices[0].message.tool_calls or [None])[0]
            if call:
                chosen = json.loads(call.function.arguments or "{}")
                break
        except RateLimitError:
            await asyncio.sleep(25)
        except Exception:  # noqa: BLE001
            break
    news = News(articles=[], seasonality=[], events=[], notes=f"Presse locale consultée : {', '.join(press) or 'non identifiée'}.")
    if chosen is None:  # repli sans IA : on garde ce qui cite le client, sans résumé inventé
        chosen = {"articles": [{"id": i, "summary": ""} for i in range(min(8, len(cands)))]}
    local_flags = []
    for a in chosen.get("articles", []):
        try:
            x = cands[int(a["id"])]
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        local_flags.append(x["_press"] or bool(a.get("local_press")))
        news.articles.append(Article(title=(x.get("title") or x["url"])[:200], url=x["url"], source=_domain(x["url"]),
                                     date=a.get("date") or x.get("date"), summary=(a.get("summary") or None)))
    # presse locale d'abord
    order = sorted(range(len(news.articles)), key=lambda i: not local_flags[i])
    news.articles = [news.articles[i] for i in order]
    news.seasonality = [str(s) for s in chosen.get("seasonality", [])][:8]
    news.events = [str(s) for s in chosen.get("events", [])][:8]
    await emit({"type": "tool_result", "tool": "local_news", "summary": f"{len(news.articles)} article(s) ; presse locale : {', '.join(press) or 'non identifiée'}"})
    return news


async def enrich_news(kit: BrandKit, emit) -> None:
    """Fusionne la recherche d'actualité dans kit.news (ne lève jamais)."""
    if os.environ.get("NEWS_SEARCH", "1").strip().lower() in ("0", "false", "non", "no"):
        return
    try:
        lang = None
        try:
            from inspiration import _client_origin, _reverse_country
            c = await _reverse_country(await _client_origin(kit))
            lang = (c or {}).get("language")
        except Exception:  # noqa: BLE001
            pass
        found = await find_news(kit, lang, emit)
    except Exception as e:  # noqa: BLE001
        await emit({"type": "info", "msg": f"Recherche d'actualité impossible : {type(e).__name__}: {str(e)[:120]}"})
        return
    if not found:
        return
    cur = kit.news or News()
    have = {a.url.split("#")[0] for a in found.articles}
    for a in cur.articles:  # les articles trouvés par l'agent restent, sans doublon
        if a.url.split("#")[0] not in have:
            found.articles.append(a)
    found.seasonality = list(dict.fromkeys(found.seasonality + cur.seasonality))
    found.events = list(dict.fromkeys(found.events + cur.events))
    kit.news = found

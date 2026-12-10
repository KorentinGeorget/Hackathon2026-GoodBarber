"""État des lieux d'un site existant + parcours de contact : tout est MESURÉ dans le HTML, rien n'est deviné par l'IA."""
import asyncio, re, time
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
KEY_PAGES = re.compile(r"propos|about|qui-sommes|qui-est|histoire|equipe|team|notre|nous|service|prestation|tarif|prix|price|offre|"
                       r"contact|faq|realisation|projet|portfolio|avis|temoignage|process|fonctionnement|comment|garantie|engagement|"
                       r"actualite|blog|menu|carte|produit|boutique|reservation|rdv|devis", re.I)
BOOKING = ("calendly.com", "doctolib.", "resalib.", "planity.", "thefork.", "lafourchette.", "zenchef.", "reservio.", "setmore.", "simplybook.",
           "booksy.", "treatwell.", "mindbody", "square.site", "squareup.com/appointments", "acuityscheduling.", "timify.", "bookingkit", "fresha.com",
           "opentable.", "tock.", "libcal", "tidycal.", "cal.com", "hubspot.com/meetings", "koalendar.", "appointlet.", "reservations.", "airbnb.", "booking.com", "mapado.")
CHAT = ("tawk.to", "crisp.chat", "intercom", "drift.com", "tidio", "livechat", "zdassets", "zendesk", "hubspot", "messenger", "smartsupp", "jivo")
ANALYTICS = {"googletagmanager.com": "Google Tag Manager", "google-analytics.com": "Google Analytics", "gtag/js": "Google Analytics",
             "matomo": "Matomo", "plausible.io": "Plausible", "connect.facebook.net": "Pixel Facebook", "hotjar": "Hotjar", "clarity.ms": "Clarity"}
CTA_RE = re.compile(r"devis|réserv|reserv|contact|appel|rendez|rdv|commander|acheter|ajouter au panier|prendre|demander|inscri|essai|télécharger|"
                    r"book|call|quote|order|buy|get in touch|schedule|subscribe|sign up|reservar|solicitar|contactar|bestell|anfrage|buchen|prenota|richied", re.I)
COOKIE_RE = re.compile(r"cookie|rgpd|gdpr|consentement|consent", re.I)
RESPONSE_RE = re.compile(r"[^.\n]{0,60}(?:sous\s+\d+\s*(?:h|heures?|jours?|min)|24\s?h|48\s?h|dans les meilleurs délais|within\s+\d+|same[- ]day|réponse (?:rapide|garantie))[^.\n]{0,60}", re.I)


class _Page(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.title = self.h1 = self.meta_desc = self.lang = self.generator = self.viewport = self.canonical = None
        self.h1s: list[str] = []
        self.links: list[tuple[str, str]] = []      # (href, texte)
        self.nav_labels: list[str] = []
        self.buttons: list[str] = []
        self.imgs = self.imgs_noalt = 0
        self.scripts: list[str] = []
        self.iframes: list[str] = []
        self.forms: list[list[str]] = []
        self.jsonld: list[str] = []
        self.hreflang: list[str] = []
        self.text: list[str] = []
        self._tag_stack: list[str] = []
        self._cur_a = None
        self._cur_btn = None
        self._buf = ""
        self._in = {"title": False, "h1": False, "script": False, "style": False, "nav": 0, "ld": False}
        self._form: list[str] | None = None
        self.raw_has_cookie = False

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang") or None
        elif tag == "title":
            self._in["title"] = True
        elif tag == "h1":
            self._in["h1"] = True
            self._buf = ""
        elif tag in ("script", "style"):
            self._in[tag] = True
            if tag == "script":
                if a.get("src"):
                    self.scripts.append(urljoin(self.base, a["src"]))
                if "ld+json" in a.get("type", ""):
                    self._in["ld"] = True
                    self._ld = ""
        elif tag == "meta":
            n = (a.get("name") or a.get("property") or "").lower()
            if n == "description":
                self.meta_desc = a.get("content")
            elif n == "generator":
                self.generator = a.get("content")
            elif n == "viewport":
                self.viewport = a.get("content")
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if rel == "canonical":
                self.canonical = a.get("href")
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append(a["hreflang"])
        elif tag == "nav":
            self._in["nav"] += 1
        elif tag == "a":
            self._cur_a = {"href": urljoin(self.base, a.get("href", "")) if a.get("href") else "", "text": ""}
            self._raw_href = a.get("href", "")
        elif tag in ("button",) or (tag == "input" and a.get("type", "").lower() in ("submit", "button")):
            if tag == "input" and a.get("value"):
                self.buttons.append(a["value"].strip())
            else:
                self._cur_btn = ""
        elif tag == "img":
            self.imgs += 1
            if not a.get("alt", "").strip():
                self.imgs_noalt += 1
        elif tag == "iframe":
            if a.get("src"):
                self.iframes.append(urljoin(self.base, a["src"]))
        elif tag == "form":
            self._form = []
        elif tag in ("input", "textarea", "select") and self._form is not None:
            if a.get("type", "").lower() not in ("hidden", "submit", "button"):
                self._form.append(a.get("name") or a.get("placeholder") or a.get("type") or tag)
        if tag in ("div", "section", "aside") and re.search(r"cookie|consent|rgpd|gdpr", a.get("class", "") + a.get("id", ""), re.I):
            self.raw_has_cookie = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in["title"] = False
        elif tag == "h1":
            self._in["h1"] = False
            t = " ".join(self._buf.split())
            if t:
                self.h1s.append(t)
                self.h1 = self.h1 or t
        elif tag in ("script", "style"):
            if tag == "script" and self._in["ld"]:
                self.jsonld.append(getattr(self, "_ld", ""))
                self._in["ld"] = False
            self._in[tag] = False
        elif tag == "nav":
            self._in["nav"] = max(0, self._in["nav"] - 1)
        elif tag == "a" and self._cur_a is not None:
            txt = " ".join(self._cur_a["text"].split())
            self.links.append((self._cur_a["href"], txt))
            if self._in["nav"] and txt and len(txt) < 40:
                self.nav_labels.append(txt)
            self._cur_a = None
        elif tag == "button" and self._cur_btn is not None:
            if self._cur_btn.strip():
                self.buttons.append(" ".join(self._cur_btn.split()))
            self._cur_btn = None
        elif tag == "form" and self._form is not None:
            self.forms.append(self._form)
            self._form = None

    def handle_data(self, data):
        if self._in["title"]:
            self.title = (self.title or "") + data
        if self._in["ld"]:
            self._ld = getattr(self, "_ld", "") + data
            return
        if self._in["script"] or self._in["style"]:
            return
        if self._in["h1"]:
            self._buf += data
        if self._cur_a is not None:
            self._cur_a["text"] += data
        if self._cur_btn is not None:
            self._cur_btn += data
        if data.strip():
            self.text.append(data.strip())


def parse(html: str, base: str) -> _Page:
    p = _Page(base)
    try:
        p.feed(html)
    except Exception:  # noqa: BLE001 - HTML cassé : on garde ce qui a été lu
        pass
    return p


def _same_site(u: str, host: str) -> bool:
    return urlparse(u).netloc.lower().removeprefix("www.") == host


async def _fetch(client, url):
    t = time.perf_counter()
    r = await client.get(url)
    return r, int((time.perf_counter() - t) * 1000)


def _jsonld_types(blobs: list[str]) -> list[str]:
    out = []
    for b in blobs:
        out += re.findall(r'"@type"\s*:\s*"([A-Za-z]+)"', b)
    return sorted(set(out))


def _cms(html: str, gen: str | None) -> str | None:
    if gen:
        return gen.split(" ")[0][:40] if "wordpress" in gen.lower() else gen[:40]
    low = html.lower()
    for k, v in (("wp-content", "WordPress"), ("wixstatic", "Wix"), ("squarespace", "Squarespace"), ("shopify", "Shopify"),
                 ("webflow", "Webflow"), ("jimdo", "Jimdo"), ("prestashop", "PrestaShop"), ("joomla", "Joomla"), ("drupal", "Drupal"),
                 ("godaddy", "GoDaddy"), ("weebly", "Weebly"), ("_next/", "Next.js"), ("framer", "Framer")):
        if k in low:
            return v
    return None


async def audit_site(url: str, max_pages: int = 12) -> dict | None:
    """-> {"audit": dict(SiteAudit), "contact": dict, "corpus": {url: texte}, "pages_html": {url: html}} ou None si injoignable."""
    async with httpx.AsyncClient(timeout=25, follow_redirects=True, headers={"User-Agent": BROWSER_UA, "Accept-Language": "fr,en;q=0.8"}) as c:
        try:
            r, ms = await _fetch(c, url)
        except Exception as e:  # noqa: BLE001
            return {"audit": {"url": url, "reachable": False, "issues": [f"Site injoignable : {type(e).__name__}"]}, "contact": {}, "corpus": {}, "pages_html": {}}
        final = str(r.url)
        host = urlparse(final).netloc.lower().removeprefix("www.")
        home_html = r.text
        pages_html = {final: home_html}
        home = parse(home_html, final)
        weight = len(r.content)
        # --- pages à lire : liens internes utiles puis sitemap
        cand: list[str] = []
        for href, txt in home.links:
            if href.startswith("http") and _same_site(href, host) and "#" not in href.split("?")[0][-1:]:
                path = urlparse(href).path
                if path in ("", "/") or re.search(r"\.(pdf|jpe?g|png|gif|zip|docx?)$", path, re.I):
                    continue
                if KEY_PAGES.search(path) or KEY_PAGES.search(txt):
                    cand.append(href.split("#")[0])
        has_sitemap = False
        try:
            sm = await c.get(urljoin(final, "/sitemap.xml"))
            if sm.status_code == 200 and "<loc>" in sm.text:
                has_sitemap = True
                for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm.text)[:60]:
                    if _same_site(loc, host) and KEY_PAGES.search(urlparse(loc).path) and not loc.endswith(".xml"):
                        cand.append(loc)
        except Exception:  # noqa: BLE001
            pass
        seen, todo = {final.split("#")[0]}, []
        for u in cand:
            if u not in seen:
                seen.add(u)
                todo.append(u)
        todo = todo[: max_pages - 1]
        sem = asyncio.Semaphore(4)

        async def get(u):
            async with sem:
                try:
                    rr = await c.get(u)
                    if rr.status_code == 200 and "html" in rr.headers.get("content-type", "html"):
                        return str(rr.url), rr.text
                except Exception:  # noqa: BLE001
                    pass
                return None
        for res in await asyncio.gather(*[get(u) for u in todo]):
            if res:
                pages_html[res[0]] = res[1]
        # --- analyse de chaque page
        parsed = {u: parse(h, u) for u, h in pages_html.items()}
        pages, corpus = [], {}
        all_links, imgs, noalt = [], 0, 0
        for u, p in parsed.items():
            text = "\n".join(p.text)
            corpus[u] = text[:12000]
            pages.append({"url": u, "title": " ".join((p.title or "").split()) or None, "h1": p.h1, "meta_description": (p.meta_desc or None), "words": len(text.split())})
            imgs += p.imgs
            noalt += p.imgs_noalt
            all_links += [(h, t) for h, t in p.links if h]
        js_rendered = len(" ".join(home.text).split()) < 15 and len(home.scripts) >= 3
        # --- liens cassés (internes, échantillon)
        internal = list(dict.fromkeys(h.split("#")[0] for h, _ in all_links if h.startswith("http") and _same_site(h, host)))[:25]

        async def status(u):
            async with sem:
                try:
                    rr = await c.head(u)
                    if rr.status_code in (405, 403, 501):
                        rr = await c.get(u)
                    return u, rr.status_code
                except Exception:  # noqa: BLE001
                    return u, 0
        broken = [u for u, st in await asyncio.gather(*[status(u) for u in internal]) if st == 404 or st >= 500]
        # --- signaux techniques
        scripts = home.scripts + [s for p in parsed.values() for s in p.scripts]
        analytics = sorted({v for k, v in ANALYTICS.items() if any(k in s for s in scripts) or k in home_html})
        ld = _jsonld_types([b for p in parsed.values() for b in p.jsonld])
        years = [int(y) for y in re.findall(r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})", home_html, re.I)]
        year = max(years) if years else None
        cookie = home.raw_has_cookie or bool(COOKIE_RE.search(home_html[:200000]) and re.search(r"(accepter|accept all|tout accepter|refuser|reject)", home_html, re.I))
        now = datetime.now().year
        issues, strengths = [], []
        https = final.startswith("https://")
        (strengths if https else issues).append("Site en HTTPS" if https else "Le site n'est pas en HTTPS (navigateurs : « non sécurisé »)")
        if ms > 2500:
            issues.append(f"Réponse lente du serveur ({ms} ms)")
        if weight > 3_000_000:
            issues.append(f"Page d'accueil lourde ({weight // 1024} Ko)")
        if not home.viewport:
            issues.append("Pas de balise « viewport » : site probablement non adapté au mobile")
        else:
            strengths.append("Balise viewport présente (adapté au mobile)")
        if not (home.meta_desc or "").strip():
            issues.append("Page d'accueil sans meta description")
        if not home.h1s:
            issues.append("Page d'accueil sans titre principal (h1)")
        elif len(home.h1s) > 1:
            issues.append(f"{len(home.h1s)} titres h1 sur l'accueil")
        miss = [x for x in pages if not x["meta_description"]]
        if len(miss) > 1:
            issues.append(f"{len(miss)} pages sur {len(pages)} sans meta description")
        if imgs and noalt / imgs > 0.3:
            issues.append(f"{noalt} images sur {imgs} sans texte alternatif")
        if broken:
            issues.append(f"{len(broken)} lien(s) interne(s) cassé(s) (échantillon de {len(internal)})")
        if year and year < now - 1:
            issues.append(f"Mention © {year} : contenu peut-être ancien")
        if not ld:
            issues.append("Aucune donnée structurée (schema.org)")
        else:
            strengths.append("Données structurées : " + ", ".join(ld[:5]))
        if not has_sitemap:
            issues.append("Pas de sitemap.xml")
        if js_rendered:
            issues.append("Contenu chargé en JavaScript : peu de texte dans le HTML brut (référencement plus difficile)")
        if not analytics:
            issues.append("Aucun outil de mesure d'audience détecté")
        # --- parcours de contact
        phones, emails, wa, booking, chat, forms, ctas = set(), set(), set(), set(), set(), [], {}
        for u, p in parsed.items():
            for h, t in p.links:
                hl = h.lower()
                if hl.startswith("tel:"):
                    phones.add(h[4:].strip())
                elif hl.startswith("mailto:"):
                    _e = h[7:].split("?")[0].strip()
                    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", _e):
                        emails.add(_e)
                elif "wa.me" in hl or "api.whatsapp.com" in hl or "whatsapp://" in hl:
                    wa.add(h)
                if any(b in hl for b in BOOKING):
                    booking.add(h)
                if t and CTA_RE.search(t) and len(t) < 40:
                    ctas[t] = ctas.get(t, 0) + 1
            for f in p.iframes:
                if any(b in f.lower() for b in BOOKING):
                    booking.add(f)
            for b in p.buttons:
                if CTA_RE.search(b) and len(b) < 40:
                    ctas[b] = ctas.get(b, 0) + 1
            for s in p.scripts:
                if any(k in s.lower() for k in CHAT):
                    chat.add(next(k for k in CHAT if k in s.lower()))
                if any(b in s.lower() for b in BOOKING):
                    booking.add(s)
            for f in p.forms:
                if len(f) >= 2:
                    forms.append(f"formulaire ({', '.join(dict.fromkeys(x[:25] for x in f[:8]))}) sur {urlparse(u).path or '/'}")
        text_all = " ".join(corpus.values())
        claims = list(dict.fromkeys(m.group(0).strip() for m in RESPONSE_RE.finditer(text_all)))[:5]
        channels = []
        if phones:
            channels.append("téléphone")
        if emails:
            channels.append("e-mail")
        if forms:
            channels.append("formulaire de contact")
        if wa:
            channels.append("WhatsApp")
        if booking:
            channels.append("réservation / prise de RDV en ligne")
        if chat:
            channels.append("chat en ligne")
        if not (phones or emails or forms or wa or booking):
            issues.append("Aucun moyen de contact cliquable détecté (tel:, e-mail, formulaire, réservation)")
        elif not phones:
            issues.append("Pas de numéro de téléphone cliquable (tel:)")
        langs = sorted({(home.lang or "").split("-")[0].lower()} - {""} | {h.split("-")[0].lower() for h in home.hreflang if h != "x-default"})
        audit = {
            "url": final, "reachable": True, "https": https, "response_ms": ms, "page_weight_kb": weight // 1024,
            "mobile_viewport": bool(home.viewport), "language": home.lang, "cms": (_cms(home_html, home.generator) or "").split(";")[0].strip() or None, "analytics": analytics,
            "structured_data": ld, "has_sitemap": has_sitemap, "cookie_banner": cookie, "copyright_year": year,
            "nav": list(dict.fromkeys(home.nav_labels))[:20], "pages": pages, "images_total": imgs, "images_without_alt": noalt,
            "broken_links": broken[:10], "strengths": strengths, "issues": issues, "javascript_rendered": js_rendered,
            "notes": f"{len(pages)} page(s) lue(s) sur le site.",
        }
        contact = {"channels": channels, "phones": sorted(phones)[:5], "emails": sorted(emails)[:5], "booking_links": sorted(booking)[:6],
                   "forms": forms[:5], "cta_texts": [t for t, _ in sorted(ctas.items(), key=lambda kv: -kv[1])][:8], "response_time_claims": claims,
                   "_site_languages": langs}
        return {"audit": audit, "contact": contact, "corpus": corpus, "pages_html": pages_html}

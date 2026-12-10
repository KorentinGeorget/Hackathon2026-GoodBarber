"""Recherche approfondie sur le CLIENT, après l'agent principal. Outils (exécutés par l'application, pas par l'IA) :

  site_audit          état des lieux du site existant (mesuré dans le HTML)
  contact_journey     moyens de contact / réservation réellement présents sur le site
  directory_presence  présence sur les annuaires et plateformes + cohérence nom / adresse / téléphone
  social_activity     abonnés, hashtags, rythme et thèmes des publications (quand la page est publique)
  extract_profile     éléments de confiance, fonctionnement, histoire / équipe / valeurs, voix de marque, langues et clientèle

L'IA n'intervient que pour lire du texte déjà collecté ; chaque citation est ensuite VÉRIFIÉE dans la source (sinon supprimée)."""
import asyncio, json, os, re
from collections import Counter
from urllib.parse import urlparse

from openai import RateLimitError
from pydantic import ValidationError

from llm import agent_client, AGENT_MODEL
from schema import (BrandKit, ClientProfile, ContactJourney, Listing, Presence, SiteAudit, SocialActivity, client_profile_schema)
from tools.scrape_page import scrape_page
from tools.search_web import search_web
from tools.site_audit import audit_site
from tools.site_palette import is_own_website

PLATFORMS = {
    "fr": [("pagesjaunes.fr", "PagesJaunes"), ("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot"), ("mappy.com", "Mappy"),
           ("houzz.", "Houzz"), ("travaux.com", "Travaux.com"), ("doctolib.", "Doctolib"), ("thefork.", "TheFork"), ("cylex", "Cylex"), ("118712.fr", "118 712")],
    "en": [("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot"), ("yellowpages.", "Yellow Pages"), ("bbb.org", "BBB"),
           ("foursquare.", "Foursquare"), ("houzz.", "Houzz"), ("checkatrade.", "Checkatrade"), ("thomsonlocal.", "Thomson Local")],
    "de": [("gelbeseiten.de", "Gelbe Seiten"), ("11880.com", "11880"), ("dasoertliche.de", "Das Örtliche"), ("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot")],
    "es": [("paginasamarillas.es", "Páginas Amarillas"), ("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot"), ("habitissimo.", "Habitissimo")],
    "it": [("paginegialle.it", "Pagine Gialle"), ("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot")],
    "pt": [("pai.pt", "Páginas Amarelas"), ("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot")],
    "nl": [("goudengids.nl", "Gouden Gids"), ("yelp.", "Yelp"), ("tripadvisor.", "Tripadvisor"), ("trustpilot.", "Trustpilot")],
}
SECTOR_SPECIFIC = {"Doctolib", "TheFork", "Houzz", "Travaux.com", "Habitissimo", "Checkatrade"}  # utiles seulement pour certains métiers
FOLLOW_RE = re.compile(r"([\d][\d\s.,  ]*\s?[kKmM]?)\s*(abonnés|followers|j['’]aime|likes|subscribers|abonnements|suivis|seguidores|abonnenten|iscritti)", re.I)
RATING_RE = re.compile(r"(\d(?:[.,]\d)?)\s*(?:/|sur|out of)\s*5", re.I)
COUNT_RE = re.compile(r"(\d[\d\s.  ]*)\s*(?:avis|reviews|ratings|évaluations|opiniones|bewertungen|recensioni)", re.I)
PHONE_RE = re.compile(r"(?:\+|00)?\d[\d .\-() ]{7,}\d")
LOGIN_RE = re.compile(r"(log ?in|se connecter|connexion|sign ?up|créer un compte|inscrivez|iniciar sesión|anmelden)", re.I)


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def _dom(u: str) -> str:
    return urlparse(u).netloc.lower().removeprefix("www.")


def _mentions(text: str, name: str) -> bool:
    n, t = _norm(name), _norm(text)
    if not n:
        return False
    if n in t:
        return True
    toks = [x for x in n.split() if len(x) > 2]
    return len(toks) >= 2 and all(x in t for x in toks)


async def _country(kit: BrandKit) -> dict | None:
    try:
        from inspiration import _client_origin, _reverse_country
        return await _reverse_country(await _client_origin(kit))
    except Exception:  # noqa: BLE001
        return None


# ============================================================ présence sur les annuaires
async def directory_presence(kit: BrandKit, country: dict | None) -> Presence:
    from inspiration import _city
    from tools.names import name_variants, mentions as _vm
    variants = name_variants(kit)
    name = variants[0] if variants else (kit.identity.name or kit.identity.company or "")
    city = _city(kit) or ""
    lang = (country or {}).get("language") or "fr"
    plats = PLATFORMS.get(lang, PLATFORMS["en"])
    ref_phones = {_digits(p)[-9:] for p in [kit.contact.phone] if p and len(_digits(p)) >= 9}
    queries = [f'"{name}" {city}', f"{name} {city} avis" if lang == "fr" else f"{name} {city} reviews"]
    if len(variants) > 1:
        queries.append(f'"{variants[1]}" {city}')
    if kit.contact.phone:
        queries.append(f'"{kit.contact.phone}"')
    queries += [f'site:{d.rstrip(".")} "{name}" {city}' if "." in d.rstrip(".") else f'"{name}" {d}' for d, _ in plats[:6]]
    sem = asyncio.Semaphore(4)

    async def one(q):
        async with sem:
            r = await search_web(q, "general", 10, lang)
            return r.get("results", []) if isinstance(r, dict) else []
    results = [x for chunk in await asyncio.gather(*[one(q) for q in queries], return_exceptions=True) if isinstance(chunk, list) for x in chunk]

    found: dict[str, dict] = {}
    own = _dom(kit.contact.website) if kit.contact.website else None
    for x in results:
        u = x.get("url") or ""
        d = _dom(u)
        if not u or d == own:
            continue
        for key, label in plats:
            if key in d and label not in found and _vm(f"{x.get('title', '')} {x.get('snippet', '')} {u}", variants):
                found[label] = {"url": u, "snippet": x.get("snippet") or ""}
    listings, notes = [], []

    async def check(label, info):
        async with sem:
            text = info["snippet"]
            try:
                r = await asyncio.wait_for(scrape_page(info["url"], 5000), 45)
                if isinstance(r, dict) and r.get("text"):
                    text = r["text"] + " " + text
            except Exception:  # noqa: BLE001
                pass
        if not _vm(text, variants):
            return None
        rating = RATING_RE.search(text)
        count = COUNT_RE.search(text)
        phones = [_digits(m.group(0)) for m in PHONE_RE.finditer(text)]
        phones = [p for p in phones if 9 <= len(p) <= 13]
        match = None
        if ref_phones and phones:
            match = any(p[-9:] in ref_phones for p in phones)
        addr = None
        if kit.contact.address:
            ntoks = [t for t in _norm(kit.contact.address).split() if len(t) > 2][:6]
            addr = sum(t in _norm(text) for t in ntoks) / max(1, len(ntoks)) >= 0.5
        return Listing(platform=label, url=info["url"], rating=float(rating.group(1).replace(",", ".")) if rating else None,
                       rating_count=int(_digits(count.group(1))) if count and _digits(count.group(1)) else None,
                       phone_seen=phones[0] if phones else None, phone_matches=match, address_matches=addr)
    got = await asyncio.gather(*[check(l, i) for l, i in found.items()], return_exceptions=True)
    listings = [g for g in got if isinstance(g, Listing)]
    for l in listings:
        if l.phone_matches is False:
            notes.append(f"Téléphone différent sur {l.platform} ({l.phone_seen}) de celui retenu ({kit.contact.phone}).")
        if l.address_matches is False:
            notes.append(f"Adresse absente ou différente sur {l.platform}.")
    # fiche Google Maps (mesurée par Places, pas déduite)
    try:
        from tools.places_lookup import places_lookup
        pl = await places_lookup(f"{name} {city}".strip(), lang, 3)
        for p in pl.get("places", []):
            if p.get("name") and _vm(p["name"], variants) and p.get("maps_url") and "google" in (pl.get("source") or ""):
                listings.insert(0, Listing(platform="Google Maps", url=p["maps_url"], rating=p.get("rating"), rating_count=p.get("rating_count"),
                                           phone_seen=p.get("phone"), phone_matches=None, address_matches=None))
                break
    except Exception:  # noqa: BLE001
        pass
    have = {l.platform for l in listings}
    return Presence(listings=listings, nap_notes=notes, not_found_on=[lab for _, lab in plats if lab not in have and lab not in SECTOR_SPECIFIC][:6])


# ============================================================ réseaux sociaux
_SOCIAL_META: dict = {}


async def social_activity(kit: BrandKit, emit) -> list[SocialActivity]:
    profiles = [s for s in kit.social if s.url and s.url.startswith("http")][:6]
    if not profiles:
        return []
    sem = asyncio.Semaphore(3)
    texts: dict[str, str] = {}

    async def read(sn):
        async with sem:
            text, snippet = "", ""
            try:
                r = await asyncio.wait_for(scrape_page(sn.url, 8000), 50)
                if isinstance(r, dict):
                    text = (r.get("text") or "")
            except Exception:  # noqa: BLE001
                pass
            try:
                sr = await search_web(sn.url, "general", 6)
                for x in (sr.get("results") or []) if isinstance(sr, dict) else []:
                    if _dom(x.get("url", "")) == _dom(sn.url):
                        snippet += f" {x.get('title', '')}. {x.get('snippet', '')}"
            except Exception:  # noqa: BLE001
                pass
            return sn, text, snippet
    out, ai_input = [], []
    for sn, text, snippet in await asyncio.gather(*[read(s) for s in profiles]):
        blob = f"{text} {snippet}"
        login_wall = len(text) < 400 or (len(LOGIN_RE.findall(text)) >= 3 and len(text) < 1500)
        meta = _SOCIAL_META.get(sn.url) or {}
        if meta.get("description"):
            blob += f" {meta['description']}"
        fm = FOLLOW_RE.search(blob)
        tags = [t for t, _ in Counter(re.findall(r"#\w{3,30}", blob)).most_common(8)]
        sa = SocialActivity(network=sn.network, url=sn.url, followers=" ".join(fm.group(0).split()) if fm else None, hashtags=tags,
                            accessible=not login_wall,
                            notes=("Mur de connexion : le contenu des publications n'est pas lisible ; " + ("statistiques lues dans la balise de partage." if meta.get("followers") else "seules des informations de recherche ont pu être lues.")) if login_wall else None)
        if not sa.followers and meta.get("followers"):
            sa.followers = meta["followers"]
        if meta.get("posts") and login_wall:
            sa.notes = (sa.notes or "") + f" Publications : {meta['posts']}."
        if meta.get("recent_titles"):
            sa.themes = meta["recent_titles"][:6]
        out.append(sa)
        if not login_wall:
            texts[sn.url] = blob[:6000]
            ai_input.append({"url": sn.url, "réseau": sn.network, "texte": blob[:5000]})
    if ai_input:
        tool = {"type": "function", "function": {"name": "submit_social", "description": "Remet l'analyse.", "parameters": {
            "type": "object", "properties": {"profiles": {"type": "array", "items": {"type": "object", "properties": {
                "url": {"type": "string"}, "content_types": {"type": "array", "items": {"type": "string"}},
                "themes": {"type": "array", "items": {"type": "string"}}, "posting_frequency": {"type": "string"},
                "last_post_date": {"type": "string"}}, "required": ["url"]}}}, "required": ["profiles"]}}}
        msgs = [{"role": "system", "content": "À partir du texte de pages de réseaux sociaux d'une entreprise, relève UNIQUEMENT ce qui y figure : "
                 "content_types (photos, vidéos, réels, avant/après, offres...), themes (sujets récurrents), posting_frequency (estimation prudente "
                 "si plusieurs dates sont visibles, sinon vide), last_post_date (copiée telle qu'écrite dans le texte, sinon vide). N'invente rien."},
                {"role": "user", "content": json.dumps(ai_input, ensure_ascii=False)}]
        try:
            resp = await agent_client.chat.completions.create(model=AGENT_MODEL, messages=msgs, tools=[tool], temperature=0.1,
                                                              tool_choice={"type": "function", "function": {"name": "submit_social"}})
            call = (resp.choices[0].message.tool_calls or [None])[0]
            data = json.loads(call.function.arguments or "{}") if call else {}
            for p in data.get("profiles", []):
                sa = next((o for o in out if o.url == p.get("url")), None)
                if not sa:
                    continue
                sa.content_types = [str(x) for x in p.get("content_types", [])][:6]
                sa.themes = [str(x) for x in p.get("themes", [])][:6]
                sa.posting_frequency = (p.get("posting_frequency") or None)
                d = p.get("last_post_date") or ""
                sa.last_post_date = d if d and _norm(d) in _norm(texts.get(sa.url, "")) else None  # la date doit figurer dans la page
        except Exception:  # noqa: BLE001
            pass
    return out


# ============================================================ profil (confiance, fonctionnement, histoire, voix, langues)
PROFILE_PROMPT = """Tu lis des textes publics d'une entreprise (ses pages, avec leur URL) et tu en extrais des FAITS pour préparer un site web. Tu ne rédiges rien de nouveau.
Remets le résultat via submit_profile. Règles strictes :
- trust_signals : labels, certifications, récompenses, garanties, assurances, chiffres clés (clients, projets, années d'expérience), partenaires, mentions presse. Pour CHAQUE élément,
  `quote` = extrait EXACT et court recopié du texte (sinon ne l'inclus pas) et `source_url` = l'URL de la page.
- how_it_works : étapes décrites (title + description courte) et conditions annoncées (délais, paiement, garanties) ; source_url.
- about : history (résumé fidèle en 2 à 4 phrases), founded_year, mission, values, team (name, role) ; seulement ce qui est écrit.
- brand_voice : tone (adjectifs justes), address_form (tutoiement / vouvoiement / « nous »), style_notes (phrases courtes ou longues, vocabulaire, humour...),
  taglines et signature_phrases = citations MOT POUR MOT (avec source_url), 3 à 6 au plus.
- languages_clientele : languages_offered (langues dans lesquelles l'entreprise dit accueillir ses clients), clientele (types de clients cités : particuliers, touristes, entreprises, étrangers...), evidence (extraits).
- response_time_claims : délais de réponse annoncés, tels qu'écrits.
Ce qui n'est pas dans les textes : liste vide ou null. Réponds en français (les citations restent dans leur langue)."""


def _build_corpus(kit: BrandKit, audit_res: dict | None, extra: dict[str, str]) -> dict[str, str]:
    corpus: dict[str, str] = {}
    if audit_res:
        order = sorted(audit_res["corpus"].items(), key=lambda kv: (not re.search(r"propos|about|histoire|equipe|qui|notre", kv[0], re.I), len(kv[0])))
        corpus.update({u: t for u, t in order})
    corpus.update(extra)
    if kit.identity.description:
        corpus["(description collectée)"] = kit.identity.description
    return corpus


async def extract_profile(kit: BrandKit, corpus: dict[str, str], emit) -> ClientProfile | None:
    if not corpus:
        return None
    budget, parts = 45000, []
    for u, t in corpus.items():
        chunk = f"=== {u} ===\n{t[:9000]}"
        if budget - len(chunk) < 0:
            break
        budget -= len(chunk)
        parts.append(chunk)
    tools = [{"type": "function", "function": {"name": "submit_profile", "description": "Remet les faits extraits.", "parameters": client_profile_schema()}}]
    messages = [{"role": "system", "content": PROFILE_PROMPT}, {"role": "user", "content": "\n\n".join(parts)}]
    for _ in range(4):
        try:
            resp = await agent_client.chat.completions.create(model=AGENT_MODEL, messages=messages, tools=tools, temperature=0.1,
                                                              tool_choice={"type": "function", "function": {"name": "submit_profile"}})
        except RateLimitError:
            await emit({"type": "info", "msg": "Quota de l'IA atteint : nouvelle tentative dans 25 s…"})
            await asyncio.sleep(25)
            continue
        msg = resp.choices[0].message
        call = (msg.tool_calls or [None])[0]
        if not call:
            continue
        try:
            return ClientProfile.model_validate(json.loads(call.function.arguments or "{}"))
        except (ValidationError, json.JSONDecodeError) as e:
            messages.append(msg.model_dump(exclude_none=True))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": f"JSON invalide, corrige : {str(e)[:400]}"})
    return None


def _verify(profile: ClientProfile, corpus: dict[str, str]) -> dict:
    """Supprime tout ce qui n'est pas retrouvable dans les textes lus. -> compteur des éléments écartés."""
    big = _norm(" ".join(corpus.values()))
    urls = set(corpus)
    dropped = 0

    def present(q: str | None, minlen=6) -> bool:
        n = _norm(q or "")
        return len(n) >= minlen and n in big

    keep = []
    for t in profile.trust_signals:
        if present(t.quote):
            if t.source_url not in urls:
                t.source_url = next((u for u, tx in corpus.items() if _norm(t.quote) in _norm(tx)), None)
            keep.append(t)
        else:
            dropped += 1
    profile.trust_signals = keep
    if profile.brand_voice:
        bv = profile.brand_voice
        for attr in ("taglines", "signature_phrases"):
            ok = [q for q in getattr(bv, attr) if present(q.text, 8)]
            dropped += len(getattr(bv, attr)) - len(ok)
            for q in ok:
                if q.source_url not in urls:
                    q.source_url = next((u for u, tx in corpus.items() if _norm(q.text) in _norm(tx)), None)
            setattr(bv, attr, ok)
    if profile.about:
        ab = profile.about
        if ab.founded_year and ab.founded_year not in " ".join(corpus.values()):
            ab.founded_year = None
            dropped += 1
        okteam = [p for p in ab.team if present(p.name, 4)]
        dropped += len(ab.team) - len(okteam)
        ab.team = okteam
        if ab.source_url and ab.source_url not in urls:
            ab.source_url = None
    if profile.how_it_works and profile.how_it_works.source_url not in urls:
        profile.how_it_works.source_url = None
    profile.response_time_claims = [c for c in profile.response_time_claims if present(c, 8)]
    return {"dropped": dropped}


# ============================================================ orchestration
async def research_client(kit: BrandKit, emit) -> None:
    """Remplit les sections client. Ne lève jamais."""
    if os.environ.get("CLIENT_RESEARCH", "1").strip().lower() in ("0", "false", "non", "no"):
        return
    if not (kit.identity.name or kit.identity.company):
        return
    try:
        await _research(kit, emit)
    except Exception as e:  # noqa: BLE001
        await emit({"type": "info", "msg": f"Recherche approfondie sur le client interrompue : {type(e).__name__}: {str(e)[:150]}"})


async def _research(kit: BrandKit, emit) -> None:
    site = kit.contact.website if is_own_website(kit.contact.website) else None
    country = await _country(kit)
    audit_res = None

    # ---- site existant + parcours de contact
    if site:
        await emit({"type": "tool_call", "tool": "site_audit", "args": {"url": site}})
        try:
            audit_res = await asyncio.wait_for(audit_site(site), 150)
        except Exception as e:  # noqa: BLE001
            audit_res = None
            await emit({"type": "tool_result", "tool": "site_audit", "summary": f"Erreur : {type(e).__name__}"})
        if audit_res:
            kit.existing_site = SiteAudit(**audit_res["audit"])
            if kit.existing_site.reachable:
                c = {k: v for k, v in audit_res["contact"].items() if not k.startswith("_")}
                kit.contact_journey = ContactJourney(**c)
                await emit({"type": "tool_result", "tool": "site_audit",
                            "summary": f"{len(kit.existing_site.pages)} page(s) lue(s), {len(kit.existing_site.issues)} point(s) à corriger, {len(kit.contact_journey.channels)} moyen(s) de contact"})
            else:
                await emit({"type": "tool_result", "tool": "site_audit", "summary": "Site injoignable"})
                audit_res = None
    else:
        await emit({"type": "info", "msg": "Pas de site officiel : état des lieux et parcours de contact du site ignorés."})
    if kit.contact_journey is None and (kit.contact.phone or kit.contact.email):
        kit.contact_journey = ContactJourney(
            channels=[x for x, v in (("téléphone", kit.contact.phone), ("e-mail", kit.contact.email)) if v],
            phones=[kit.contact.phone] if kit.contact.phone else [], emails=[kit.contact.email] if kit.contact.email else [],
            notes="Pas de site analysable : moyens de contact tirés des coordonnées publiques trouvées.")

    # ---- recherche explicite des profils sociaux (site officiel, moteurs, identifiants déduits)
    social_meta: dict = {}
    await emit({"type": "tool_call", "tool": "social_finder", "args": {"query": kit.identity.name or kit.identity.company}})
    try:
        from tools.social_finder import find_social_profiles
        found, social_meta = await asyncio.wait_for(find_social_profiles(kit, (audit_res or {}).get("pages_html")), 120)
        have = {s.network: s for s in kit.social}
        added = []
        for f in found:
            cur = have.get(f.network)
            if cur is None:
                kit.social.append(f); added.append(f.network)
            elif not cur.found_via:
                cur.found_via = f.found_via
        await emit({"type": "tool_result", "tool": "social_finder",
                    "summary": f"{len(found)} profil(s) confirmé(s) ({', '.join(f.network for f in found) or 'aucun'}) ; nouveaux : {', '.join(added) or 'aucun'}"})
    except Exception as e:  # noqa: BLE001
        await emit({"type": "tool_result", "tool": "social_finder", "summary": f"Erreur : {type(e).__name__}: {str(e)[:120]}"})
    _SOCIAL_META.clear(); _SOCIAL_META.update(social_meta)

    # ---- plateformes + réseaux sociaux en parallèle
    await emit({"type": "tool_call", "tool": "directory_presence", "args": {"query": kit.identity.name or kit.identity.company}})
    if kit.social:
        await emit({"type": "tool_call", "tool": "social_activity", "args": {"url": f"{len(kit.social)} profil(s)"}})
    pres, soc = await asyncio.gather(directory_presence(kit, country), social_activity(kit, emit), return_exceptions=True)
    if isinstance(pres, Presence):
        kit.presence = pres
        await emit({"type": "tool_result", "tool": "directory_presence",
                    "summary": f"{len(pres.listings)} fiche(s) trouvée(s) ; {len(pres.nap_notes)} incohérence(s) nom/adresse/téléphone"})
    else:
        await emit({"type": "tool_result", "tool": "directory_presence", "summary": f"Erreur : {type(pres).__name__}"})
    if isinstance(soc, list) and soc:
        kit.social_activity = soc
        await emit({"type": "tool_result", "tool": "social_activity",
                    "summary": f"{sum(s.accessible for s in soc)}/{len(soc)} profil(s) lisible(s) publiquement"})

    # ---- extraction de faits (confiance, fonctionnement, histoire, voix, langues)
    extra = {}
    if not audit_res:  # sans site : on lit les fiches de plateformes trouvées
        for l in (kit.presence.listings if kit.presence else [])[:4]:
            try:
                r = await asyncio.wait_for(scrape_page(l.url, 4000), 40)
                if isinstance(r, dict) and r.get("text"):
                    extra[l.url] = r["text"]
            except Exception:  # noqa: BLE001
                pass
    corpus = _build_corpus(kit, audit_res, extra)
    if len(corpus) <= 1 and not audit_res:
        await emit({"type": "info", "msg": "Peu de texte public disponible : éléments de confiance, histoire et voix de marque non extraits."})
        profile = None
    else:
        await emit({"type": "tool_call", "tool": "extract_profile", "args": {"url": f"{len(corpus)} page(s) de texte"}})
        try:
            profile = await extract_profile(kit, corpus, emit)
        except Exception as e:  # noqa: BLE001
            profile = None
            await emit({"type": "tool_result", "tool": "extract_profile", "summary": f"Erreur : {type(e).__name__}"})
    if profile:
        info = _verify(profile, corpus)
        kit.trust_signals, kit.how_it_works, kit.about, kit.brand_voice = profile.trust_signals, profile.how_it_works, profile.about, profile.brand_voice
        if kit.contact_journey and profile.response_time_claims:
            kit.contact_journey.response_time_claims = list(dict.fromkeys(kit.contact_journey.response_time_claims + profile.response_time_claims))[:6]
        lc = profile.languages_clientele or None
        if lc is not None:
            kit.languages_clientele = lc
        await emit({"type": "tool_result", "tool": "extract_profile",
                    "summary": f"{len(kit.trust_signals)} élément(s) de confiance vérifiés ; {info['dropped']} affirmation(s) non retrouvée(s) dans les textes écartée(s)"})
    # langues détectées sur le site (mesurées) : prioritaires
    if audit_res and audit_res["contact"].get("_site_languages"):
        from schema import LanguagesClientele
        kit.languages_clientele = kit.languages_clientele or LanguagesClientele()
        kit.languages_clientele.site_languages = audit_res["contact"]["_site_languages"]

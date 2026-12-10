"""Phase « inspiration » (après l'agent principal) : concurrence directe + meilleures entreprises du secteur.

Principe : l'IA cherche et analyse (services, positionnement, ton, rubriques du site...), puis l'APPLICATION mesure
elle-même ce qui se mesure : note et nombre d'avis, distance, couleurs et polices des sites, tendances communes.
Le classement des concurrents (popularité x proximité) est donc calculé, jamais deviné par l'IA."""
import asyncio, colorsys, json, math, os, re, unicodedata
import httpx
from collections import Counter

from openai import RateLimitError
from pydantic import ValidationError

from llm import agent_client, AGENT_MODEL, USER_AGENT
from schema import (BestInSector, BrandKit, Competition, Competitor, Inspiration, Review, SectorInsights, Synthesis, SERVER_COMPETITOR_FIELDS, SERVER_INSIGHT_FIELDS,
                    inspiration_draft_schema, synthesis_schema)
from tools.color_utils import hex_to_rgb, is_neutral
from tools.places_lookup import places_lookup
from tools.registry import TOOLS, run_tool, to_text
from tools.site_palette import extract_site_palette, is_own_website

MAX_STEPS = 16
MAX_COMPETITORS, MAX_BEST = 8, 5

PROMPT_HEAD = """Tu prépares la phase « inspiration » d'un projet : créer un site vitrine / des supports pour le CLIENT décrit ci-dessous.
Tu ne t'occupes QUE de recherche d'informations.

PAYS : le client est dans le pays indiqué dans le brief. Ne retiens QUE des entreprises de CE pays :
cherche dans la langue du pays (paramètre language de search_web / places_lookup : fr, en, es, de, it, pt...), avec les termes locaux du métier.
Le client peut être n'importe quel type d'organisation (artisan, commerce, pâtisserie, mairie, association, cabinet...) : adapte le vocabulaire
(« concurrents » = structures comparables ; pour une mairie ou une association, prends des collectivités / associations comparables).
"""

PART_A = """TA TÂCHE : CONCURRENCE (competition.competitors) : 5 à 8 concurrents DIRECTS du client, proches de lui géographiquement
(même ville, puis alentours / même région du pays), qui proposent les mêmes services (match = "direct") ou des services
proches (match = "similar"). Méthode : search_web ("<métier> <ville>", "<service> <ville>"), places_lookup pour confirmer
que l'établissement existe, scrape_page sur leur site officiel (accueil, puis « services » / « à propos » si utile).
Écarte le client lui-même, les annuaires, les marketplaces et les réseaux sociaux (ce ne sont pas des concurrents)."""

PART_B = """TA TÂCHE : MEILLEURS DU SECTEUR (best_in_sector.companies) : 3 à 5 entreprises de référence du même métier, DANS LE MÊME PAYS
(n'importe où dans ce pays) : les mieux notées, les plus réputées, primées, ou au meilleur site / à la meilleure communication.
Dans "standout", note ce qui est RÉUTILISABLE pour le client (structure du site, preuves de confiance, arguments, offres, formulations,
parcours de contact, contenus). Méthode : search_web ("meilleur <métier> <pays>", classements, distinctions), places_lookup pour les notes,
scrape_page sur leur site officiel."""

PART_END = """
Pour chaque entreprise : name, website (site officiel uniquement), address si trouvée, match (concurrents), services (libellés COURTS et
normalisés, ex. « rénovation de salle de bain », pour pouvoir les comparer), positioning, strengths, weaknesses, price_level (€/€€/€€€ ou
« non communiqué »), tone, site_features (rubriques et fonctions réellement présentes : devis en ligne, galerie avant/après, prise de RDV, avis, FAQ, blog,
paiement, WhatsApp, carte, espace client...), target_audience, service_area (zone d'intervention), offers (offres / tarifs PUBLICS tels qu'écrits),
portfolio_examples (réalisations, produits ou projets mis en avant), photo_style (style des photos / ambiance visuelle), typography_notes (style typographique),
page_title, meta_description, trust_signals (labels, certifications, garanties, récompenses, ancienneté annoncés), contact_channels (moyens de contact /
réservation proposés), keywords_seen (mots-clés visibles dans le titre, la description, les intertitres : utile au SEO local), social, sources (URLs réellement consultées).
Puis "insights" de ta partie : summary, common_services, typical_site_sections, tone_of_voice, price_positioning, design_trends
(ambiance visuelle observée), photo_style_trends, differentiators (ce qui pourrait distinguer le client), gaps_opportunities (ce que personne ne fait bien),
recommendations (idées CONCRÈTES et actionnables pour le site / les supports du client). Reste factuel et utile au projet du client.
Ne remplis PAS les couleurs, polices, notes, avis, distances ni les champs advantages / expected_features / country : l'application les mesure ou les calcule ensuite.

Règles : n'invente rien (inconnu = null / liste vide) ; ne cite que des entreprises dont tu as vu une source ; pas d'infos administratives ;
sois économe en appels (un scrape par site au plus). Réponds en français. Termine OBLIGATOIREMENT par submit_inspiration."""

PROMPTS = {"competition": PROMPT_HEAD + "\n" + PART_A + "\n" + PART_END, "best_in_sector": PROMPT_HEAD + "\n" + PART_B + "\n" + PART_END}

_NAMES = {"search_web", "scrape_page", "places_lookup"}
_BASE_TOOLS = [t for t in TOOLS if t["function"]["name"] in _NAMES]


def _tools(part: str) -> list:
    return _BASE_TOOLS + [{"type": "function", "function": {
        "name": "submit_inspiration", "description": "À appeler UNE SEULE FOIS à la fin : remet ta partie de la section inspiration.",
        "parameters": inspiration_draft_schema(part)}}]


# ------------------------------------------------------------------ utilitaires
def _norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)


_STOP = {"de", "du", "la", "le", "les", "des", "et", "sarl", "sas", "eurl", "sa", "ets", "entreprise", "societe", "cabinet", "groupe", "the", "and"}


def _tokens(s: str | None) -> set[str]:
    return {t for t in _norm(s).split() if len(t) > 2 and t not in _STOP}


def _same_name(a: str | None, b: str | None) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    if min(len(ta), len(tb)) == 1:  # un seul mot (souvent générique : « maçonnerie ») : il faut le même nom
        return ta == tb
    return len(ta & tb) / max(len(ta), len(tb)) >= 0.5


def _km(a, b) -> float | None:
    try:
        la1, lo1, la2, lo2 = (math.radians(float(x)) for x in (a[0], a[1], b[0], b[1]))
    except (TypeError, ValueError, IndexError):
        return None
    d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return round(6371 * 2 * math.asin(math.sqrt(d)), 1)


def _coords(place: dict):
    try:
        return float(place["latitude"]), float(place["longitude"])
    except (KeyError, TypeError, ValueError):
        return None


def _http(u) -> bool:
    return isinstance(u, str) and u.lower().startswith(("http://", "https://"))


async def _find_place(name: str, hint: str | None) -> dict | None:
    r = await places_lookup(f"{name} {hint or ''}".strip())
    for p in (r.get("places") or []) if isinstance(r, dict) else []:
        if _same_name(p.get("name"), name):
            return p
    return None


# ------------------------------------------------------------------ mesures côté application
def popularity(rating, count) -> float | None:
    """0..1 : une bonne note ne vaut que si elle repose sur assez d'avis (échelle log, plafond ~1000 avis)."""
    if rating is None or not count:
        return None
    return round(min(1.0, (float(rating) / 5.0) ** 2 * min(1.0, math.log10(1 + count) / 3.0)), 3)


def proximity(km) -> float | None:
    return None if km is None else round(1.0 / (1.0 + km / 12.0), 3)


def rank_score(c: Competitor) -> float:
    pop = c.popularity_score if c.popularity_score is not None else 0.25
    prox = c.proximity_score if c.proximity_score is not None else 0.35
    w = 1.0 if (c.match or "").lower().startswith("direct") else 0.7
    return round(w * (0.55 * prox + 0.45 * pop), 3)


_FAMILIES = [(15, "rouge"), (45, "orange"), (70, "jaune"), (165, "vert"), (200, "turquoise"),
             (255, "bleu"), (290, "violet"), (345, "rose"), (361, "rouge")]


def color_family(hexv: str) -> str:
    rgb = hex_to_rgb(hexv)
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in rgb))
    if is_neutral(rgb) or s < 0.18 or v < 0.15:
        return "noir" if v < 0.25 else ("blanc" if v > 0.9 and s < 0.1 else "gris / neutre")
    deg = h * 360
    for lim, name in _FAMILIES:
        if deg < lim:
            return "brun / beige" if name in ("orange", "jaune") and v < 0.6 else name
    return "rouge"


def color_trends(companies: list[Competitor]) -> list[dict]:
    """Familles de couleurs de marque (hors neutres) : combien d'entreprises les utilisent."""
    fam: dict[str, dict] = {}
    n = 0
    for c in companies:
        if not c.colors:
            continue
        n += 1
        seen = set()
        for col in c.colors[:5]:
            try:
                f = color_family(col.hex)
            except ValueError:
                continue
            if f in ("noir", "blanc", "gris / neutre"):
                continue
            seen.add(f)
            d = fam.setdefault(f, {"family": f, "hex_counter": Counter(), "used_by": 0})
            d["hex_counter"][col.hex.upper()] += col.share
        for f in seen:
            fam[f]["used_by"] += 1
    out = []
    for f, d in sorted(fam.items(), key=lambda kv: -kv[1]["used_by"]):
        out.append({"family": f, "typical_hex": d["hex_counter"].most_common(1)[0][0],
                    "used_by": d["used_by"], "out_of": n})
    return out[:5]


def _client_position(kit: BrandKit, trends: list[dict]) -> str | None:
    g = kit.brand_guidelines
    if not g or not g.colors or not trends:
        return None
    try:
        fam = color_family(g.colors[0].hex)
    except ValueError:
        return None
    if fam in ("noir", "blanc", "gris / neutre"):
        fam = next((color_family(c.hex) for c in g.colors if color_family(c.hex) not in ("noir", "blanc", "gris / neutre")), fam)
    top = trends[0]
    for t in trends:
        if t["family"] == fam:
            share = t["used_by"] / max(1, t["out_of"])
            return (f"La couleur principale du client ({fam}) est aussi utilisée par {t['used_by']}/{t['out_of']} entreprises : "
                    + ("il s'aligne sur les codes du secteur." if share >= 0.4 else "elle reste peu courante : un point de différenciation."))
    return (f"La couleur principale du client ({fam}) n'est utilisée par aucune des entreprises analysées "
            f"(la plus courante : {top['family']}, {top['used_by']}/{top['out_of']}) : forte différenciation, à assumer ou à rapprocher des codes du secteur.")


def _service_gap(kit: BrandKit, companies: list[Competitor]) -> list[str]:
    mine = [_tokens(s.title) for s in kit.services]
    count, label = Counter(), {}
    for c in companies:
        for s in {_norm(x).strip(): x for x in c.services}.items():
            count[s[0]] += 1
            label.setdefault(s[0], s[1])
    out = []
    for k, n in count.most_common():
        if n < 2:
            break
        t = _tokens(label[k])
        if t and not any(len(t & m) / len(t) >= 0.5 for m in mine if m):
            out.append(f"{label[k]} ({n} entreprises)")
    return out[:8]


def _common_services(companies: list[Competitor]) -> list[str]:
    count, label = Counter(), {}
    for c in companies:
        for x in {_norm(x).strip(): x for x in c.services}.items():
            count[x[0]] += 1
            label.setdefault(x[0], x[1])
    return [f"{label[k]} ({n}/{len(companies)})" for k, n in count.most_common(10) if n >= 2]


async def _measure(c: Competitor, origin, city_hint: str | None, sem: asyncio.Semaphore, country: dict | None = None) -> None:
    async with sem:
        place = await _find_place(c.name, c.address or city_hint)
        if place:
            if country and country.get("code") and _coords(place):  # un établissement d'un autre pays ne doit pas passer
                cc = await _reverse_country(_coords(place))
                if cc and cc["code"] != country["code"]:
                    c.match = "_hors_pays"
                    return
            c.reviews = [Review(**{k: v for k, v in rv.items() if k in Review.model_fields})
                         for rv in (place.get("reviews") or []) if rv.get("text")][:5]
            c.rating = place.get("rating")
            c.rating_count = place.get("rating_count")
            c.maps_url = place.get("maps_url") if _http(place.get("maps_url")) else None
            c.address = c.address or place.get("address")
            c.website = c.website if _http(c.website) else (place.get("website") if _http(place.get("website")) else None)
            if c.website and not is_own_website(c.website):  # le « site » donné est un réseau social / annuaire : on le range et on prend le site du lieu
                c.sources = list(dict.fromkeys([*c.sources, c.website]))
                c.website = place.get("website") if _http(place.get("website")) and is_own_website(place.get("website")) else None
            c.distance_km = _km(origin, _coords(place)) if origin and _coords(place) else None
        if not _http(c.website):
            c.website = None
        elif not is_own_website(c.website):
            c.sources = list(dict.fromkeys([*c.sources, c.website]))
            c.website = None
        if c.match and c.match not in ("direct", "similar", "_hors_pays"):
            c.match = "direct" if "direct" in c.match.lower() else "similar"
        if c.website and is_own_website(c.website):
            try:
                pal = await extract_site_palette(c.website)
            except Exception:  # noqa: BLE001
                pal = None
            if pal:
                from schema import GuidelineColor
                c.colors = [GuidelineColor(**x) for x in pal["colors"][:6]]
                c.fonts = pal.get("fonts") or []
        c.popularity_score = popularity(c.rating, c.rating_count)
        c.proximity_score = proximity(c.distance_km)
        c.rank_score = rank_score(c)


def _dedupe(items: list[Competitor], exclude: list[str | None], limit: int) -> list[Competitor]:
    out: list[Competitor] = []
    for c in items:
        if not c.name or any(_same_name(c.name, e) for e in exclude if e):
            continue
        if any(_same_name(c.name, o.name) for o in out):
            continue
        out.append(c)
    return out[:limit]


def _fonts_trend(companies: list[Competitor]) -> list[str]:
    cnt = Counter(f for c in companies for f in set(c.fonts))
    return [f"{f} ({n}/{len(companies)})" for f, n in cnt.most_common(5) if n >= 2 or len(companies) < 3]


async def _client_origin(kit: BrandKit):
    name = kit.identity.name or kit.identity.company
    query = f"{name or ''} {kit.contact.address or ''}".strip()
    if not query:
        return None
    r = await places_lookup(query)
    for p in (r.get("places") or []) if isinstance(r, dict) else []:
        if _coords(p) and (not name or _same_name(p.get("name"), name) or kit.contact.address):
            return _coords(p)
    return None


def _city(kit: BrandKit) -> str | None:
    a = kit.contact.address or ""
    m = re.search(r"\b(\d{5})\s+([A-Za-zÀ-ÿ' -]+)", a)
    return f"{m.group(2).strip()}" if m else (a.split(",")[-1].strip() if a else None)



# ------------------------------------------------------------------ pays
_CC_LANG = {"fr": "fr", "be": "fr", "ch": "fr", "lu": "fr", "ca": "fr", "gb": "en", "us": "en", "ie": "en", "au": "en", "nz": "en",
            "es": "es", "mx": "es", "ar": "es", "co": "es", "cl": "es", "de": "de", "at": "de", "it": "it", "pt": "pt", "br": "pt", "nl": "nl"}
_geo_cache: dict = {}


async def _reverse_country(coords) -> dict | None:
    if not coords:
        return None
    key = (round(coords[0], 1), round(coords[1], 1))
    if key in _geo_cache:
        return _geo_cache[key]
    out = None
    try:
        async with httpx.AsyncClient(timeout=15, headers={"User-Agent": USER_AGENT}) as c:
            r = await c.get("https://nominatim.openstreetmap.org/reverse", params={
                "lat": coords[0], "lon": coords[1], "zoom": 3, "format": "jsonv2", "accept-language": "fr"})
        a = r.json().get("address") or {}
        if a.get("country_code"):
            code = a["country_code"].lower()
            out = {"code": code, "name": a.get("country"), "language": _CC_LANG.get(code, "en")}
    except Exception:  # noqa: BLE001
        out = None
    _geo_cache[key] = out
    return out


# ------------------------------------------------------------------ boucle IA
def _brief(kit: BrandKit, country: dict | None = None) -> str:
    d = {"pays": (country or {}).get("name"), "code_pays": (country or {}).get("code"),"nom": kit.identity.name or kit.identity.company, "type": kit.identity.type, "metier_ou_poste": kit.identity.job_title,
         "description": (kit.identity.description or "")[:600], "adresse": kit.contact.address, "ville": _city(kit),
         "site": kit.contact.website, "services": [s.title for s in kit.services][:15],
         "note_et_avis": [r.rating for r in kit.reviews if r.rating][:8]}
    return "CLIENT :\n" + json.dumps({k: v for k, v in d.items() if v}, ensure_ascii=False)


async def _ask_ai(kit: BrandKit, emit, country: dict | None = None, part: str = "competition", exclude: list[str] | None = None) -> Inspiration | None:
    tools = _tools(part)
    messages = [{"role": "system", "content": PROMPTS[part]}, {"role": "user", "content": _brief(kit, country)
                 + (("\n\nDÉJÀ TROUVÉS (ne les répète pas, cherche d'AUTRES entreprises) : " + ", ".join(exclude)) if exclude else "")}]
    repairs = nudges = 0
    for step in range(MAX_STEPS + 1):
        force = step >= MAX_STEPS
        kwargs = dict(model=AGENT_MODEL, messages=messages, tools=tools, temperature=0.2,
                      tool_choice={"type": "function", "function": {"name": "submit_inspiration"}} if force else "auto")
        try:
            resp = await agent_client.chat.completions.create(**kwargs)
        except RateLimitError:
            await emit({"type": "info", "msg": "Quota de l'IA atteint : nouvelle tentative dans 25 s…"})
            await asyncio.sleep(25)
            continue
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))
        if msg.content and msg.content.strip():
            await emit({"type": "thinking", "text": msg.content.strip()[:400]})
        if not msg.tool_calls:
            nudges += 1
            if nudges > 3:
                return None
            messages.append({"role": "user", "content": "Continue avec les outils, ou appelle submit_inspiration si tu as terminé."})
            continue
        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if name == "submit_inspiration":
                try:
                    return Inspiration.model_validate(args)
                except ValidationError as e:
                    repairs += 1
                    if repairs > 2:
                        return None
                    text = f"JSON invalide, corrige et renvoie submit_inspiration : {e.errors()[:5]}"
            elif name in _NAMES:
                await emit({"type": "tool_call", "tool": name, "args": args})
                result = await run_tool(name, args)
                text = to_text(result, 3500)
                await emit({"type": "tool_result", "tool": name,
                            "summary": ("Erreur : " + str(result["error"])[:160]) if "error" in result else f"{len(text)} caractères reçus"})
            else:
                text = f"Outil inconnu : {name}"
            messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
    return None


# ------------------------------------------------------------------ secours

async def _seeds(kit: BrandKit, country: dict | None, best: bool) -> list[Competitor]:
    """Secours sans IA : établissements trouvés par Google Places / OSM autour du métier du client."""
    city = _city(kit) or ""
    lang = (country or {}).get("language") or "fr"
    topics = [x for x in [*(s.title for s in kit.services[:2]), kit.identity.job_title] if x][:3] or [kit.identity.name or ""]
    out: list[Competitor] = []
    for t in topics:
        q = f"{t} {(country or {}).get('name') or ''}" if best else f"{t} {city}"
        try:
            r = await places_lookup(q.strip(), lang, 10 if best else 15)
        except Exception:  # noqa: BLE001
            continue
        for p in (r.get("places") or []) if isinstance(r, dict) else []:
            if not p.get("name"):
                continue
            if best and (p.get("rating") or 0) < 4.3:
                continue
            out.append(Competitor(name=p["name"], website=p.get("website") if _http(p.get("website")) else None, address=p.get("address"),
                                  match=None if best else "similar", services=[t], sources=[p["maps_url"]] if _http(p.get("maps_url")) else []))
    return out


# ------------------------------------------------------------------ point d'entrée
SYNTH_PROMPT = """Tu es analyste marketing. À partir des DONNÉES ci-dessous (client + concurrents + références, avec leurs avis publics VERBATIM et leurs sites),
remets la synthèse via submit_synthesis. N'utilise que ces données : n'invente ni avis ni chiffres.
- review_analysis (le CLIENT) : merits = mérites à mettre en avant, formulés avec le vocabulaire des clients ; weaknesses ; themes ; best_quotes =
  avis du client copiés MOT POUR MOT (author, rating, text, source) qui vendent le mieux l'entreprise ; expected_features = ce que ses clients apprécient ou demandent.
- advantages : unique_services = services du client que les autres ne proposent pas (ou peu) ; better_than_competitors = points où le client fait mieux
  d'après les avis (topic + evidence + sources) ; competitors_stronger = où d'autres font mieux (à combler) ; to_highlight = arguments à mettre en avant.
  Si les avis sont insuffisants pour affirmer, dis-le dans evidence plutôt que d'inventer.
- expected_features : fonctionnalités attendues pour le site / l'application, tirées (1) des avis du client, (2) des avis des concurrents et références,
  (3) des fonctions présentes sur leurs sites (site_features). feature, why, evidence (sources précises), priority (essentiel si présent chez la majorité ou demandé
  par les clients ; utile ; bonus).
- seo : primary_keywords, local_keywords (métier/service + lieu, dans la langue du pays), long_tail, questions (FAQ des clients), competitor_keywords
  (d'après keywords_seen / titres), suggested_title (< 60 car.), suggested_meta_description (< 155 car.), notes (précise que les volumes de recherche ne sont pas mesurés).
- competition_insights (concurrents) et best_insights (références) : summary, typical_site_sections (rubriques qu'on retrouve sur leurs sites), tone_of_voice,
  price_positioning, design_trends, photo_style_trends, differentiators (ce qui pourrait distinguer le client), gaps_opportunities, recommendations ;
  uniquement d'après les données fournies (laisse vide ce qui n'est pas observable). Ne remplis PAS color_trends, font_trends ni client_color_position (mesurés par l'application).
Réponds en français pour l'analyse ; les mots-clés sont dans la langue du pays. Ce métier peut être n'importe quel type d'organisation."""


def _synth_input(kit: BrandKit, comp: list[Competitor], best: list[Competitor]) -> str:
    def co(c: Competitor) -> dict:
        d = {"name": c.name, "site": c.website, "match": c.match, "services": c.services, "offers": [o.model_dump(exclude_none=True) for o in c.offers],
             "site_features": c.site_features, "keywords_seen": c.keywords_seen, "page_title": c.page_title, "positioning": c.positioning,
             "rating": c.rating, "rating_count": c.rating_count,
             "reviews": [{"rating": r.rating, "text": (r.text or "")[:350]} for r in c.reviews]}
        return {k: v for k, v in d.items() if v not in (None, [], "")}
    client = {"identité": kit.identity.model_dump(exclude_none=True), "adresse": kit.contact.address, "site": kit.contact.website,
              "services": [s.title for s in kit.services], "offres": [o.model_dump(exclude_none=True) for o in kit.offers][:8],
              "audience": kit.audience.model_dump(exclude_none=True) if kit.audience else None,
              "avis": [r.model_dump(exclude_none=True) for r in kit.reviews][:25]}
    data = {"CLIENT": client, "CONCURRENTS": [co(c) for c in comp], "REFERENCES": [co(c) for c in best]}
    return json.dumps(data, ensure_ascii=False)[:60000]


async def _synthesize(kit: BrandKit, comp, best, emit) -> Synthesis | None:
    messages = [{"role": "system", "content": SYNTH_PROMPT}, {"role": "user", "content": _synth_input(kit, comp, best)}]
    tools = [{"type": "function", "function": {"name": "submit_synthesis", "description": "Remet la synthèse finale.", "parameters": synthesis_schema()}}]
    for attempt in range(4):
        try:
            resp = await agent_client.chat.completions.create(
                model=AGENT_MODEL, messages=messages, tools=tools, temperature=0.2,
                tool_choice={"type": "function", "function": {"name": "submit_synthesis"}})
        except RateLimitError:
            await emit({"type": "info", "msg": "Quota de l'IA atteint : nouvelle tentative dans 25 s…"})
            await asyncio.sleep(25)
            continue
        msg = resp.choices[0].message
        call = (msg.tool_calls or [None])[0]
        if call is None:
            continue
        try:
            return Synthesis.model_validate(json.loads(call.function.arguments or "{}"))
        except (ValidationError, json.JSONDecodeError) as e:
            messages.append(msg.model_dump(exclude_none=True))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": f"JSON invalide, corrige : {str(e)[:400]}"})
    return None


async def build_inspiration(kit: BrandKit, emit) -> None:
    """Remplit kit.inspiration (+ kit.seo, kit.review_analysis). Ne lève jamais : sinon la fiche est livrée sans ces sections."""
    if os.environ.get("INSPIRATION", "1").strip().lower() in ("0", "false", "non", "no"):
        return
    if not (kit.identity.name or kit.identity.company or kit.identity.job_title or kit.services):
        await emit({"type": "info", "msg": "Inspiration ignorée : pas assez d'informations sur le client (métier, services)."})
        return
    origin, country = None, None
    try:
        origin = await _client_origin(kit)
        country = await _reverse_country(origin)
    except Exception:  # noqa: BLE001
        pass
    await emit({"type": "info", "msg": "Phase « inspiration » : recherche des concurrents et des meilleures entreprises du secteur"
                + (f" ({country['name']})…" if country and country.get("name") else "…")})
    parts: dict[str, Inspiration | None] = {}
    problems: list[str] = []
    for part, label in (("competition", "concurrents"), ("best_in_sector", "meilleures entreprises du secteur")):
        await emit({"type": "info", "msg": f"Inspiration · {label}…"})
        try:
            parts[part] = await _ask_ai(kit, emit, country, part)
            if parts[part] is None:
                problems.append(f"{label} : l'IA n'a pas remis de résultat exploitable")
        except Exception as e:  # noqa: BLE001
            parts[part] = None
            problems.append(f"{label} : {type(e).__name__}: {str(e)[:300]}")
    for pb in problems:
        await emit({"type": "info", "msg": "Inspiration, analyse IA impossible (" + pb + ") : je bascule sur une recherche de secours (Google Places / OpenStreetMap)."})
    dc, db = parts.get("competition"), parts.get("best_in_sector")
    draft = Inspiration(competition=dc.competition if dc and dc.competition else None,
                        best_in_sector=db.best_in_sector if db and db.best_in_sector else None,
                        notes=" ".join(x for x in [(dc.notes if dc else None), (db.notes if db else None)] if x) or None)
    if not (draft.competition and draft.competition.competitors):
        seeds_c = await _seeds(kit, country, False)
        if seeds_c:
            draft.competition = Competition(competitors=seeds_c)
            draft.notes = ((draft.notes or "") + " Concurrents trouvés par recherche de lieux (sans analyse IA) : services, positionnement et rubriques à compléter.").strip()
    if not (draft.best_in_sector and draft.best_in_sector.companies):
        seeds_b = await _seeds(kit, country, True)
        if seeds_b:
            draft.best_in_sector = BestInSector(companies=seeds_b)
            draft.notes = ((draft.notes or "") + " Références trouvées par recherche de lieux (mieux notées), sans analyse IA.").strip()
    if not (draft.competition or draft.best_in_sector):
        await emit({"type": "info", "msg": "Inspiration non calculée : ni l'IA ni la recherche de lieux n'ont trouvé d'entreprise comparable."})
        return

    me = [kit.identity.name, kit.identity.company]
    city = _city(kit)
    # deuxième passage si la moisson est maigre
    for part, label, attr, wanted in (("competition", "concurrents", "competition", 4), ("best_in_sector", "meilleures entreprises", "best_in_sector", 3)):
        cur = getattr(draft, attr)
        items = (cur.competitors if attr == "competition" else cur.companies) if cur else []
        if len(items) >= wanted:
            continue
        try:
            await emit({"type": "info", "msg": f"Inspiration · seulement {len(items)} {label} : deuxième recherche…"})
            more = await _ask_ai(kit, emit, country, part, exclude=[i.name for i in items] + [x for x in me if x])
            extra = ((more.competition.competitors if more and more.competition else []) if attr == "competition"
                     else (more.best_in_sector.companies if more and more.best_in_sector else []))
            if extra:
                if cur is None:
                    setattr(draft, attr, Competition(competitors=extra) if attr == "competition" else BestInSector(companies=extra))
                elif attr == "competition":
                    cur.competitors = items + extra
                else:
                    cur.companies = items + extra
        except Exception:  # noqa: BLE001
            pass
    comp = draft.competition.competitors if draft.competition else []
    best = draft.best_in_sector.companies if draft.best_in_sector else []
    for c in comp + best:  # l'IA ne fixe aucun champ mesuré
        for f in SERVER_COMPETITOR_FIELDS:
            setattr(c, f, [] if f in ("colors", "fonts", "reviews") else None)
    comp = _dedupe(comp, me, MAX_COMPETITORS * 2)
    best = _dedupe(best, me + [c.name for c in comp], MAX_BEST)

    await emit({"type": "info", "msg": f"Mesures : notes, avis, distances et couleurs de {len(comp) + len(best)} sites…"})
    sem = asyncio.Semaphore(3)
    await asyncio.gather(*[_measure(c, origin, city, sem, country) for c in comp + best], return_exceptions=True)
    dropped = [c.name for c in comp + best if c.match == "_hors_pays"]
    if dropped:
        await emit({"type": "info", "msg": "Écartés (hors du pays du client) : " + ", ".join(dropped)})
    comp = [c for c in comp if c.match != "_hors_pays"]
    best = [c for c in best if c.match != "_hors_pays"]

    comp = sorted(comp, key=lambda c: -(c.rank_score or 0))[:MAX_COMPETITORS]
    for i, c in enumerate(comp, 1):
        c.rank = i
    best = sorted(best, key=lambda c: -(c.popularity_score or 0))
    for i, c in enumerate(best, 1):
        c.rank = i

    insp = Inspiration(notes=draft.notes, country=(country or {}).get("name"))
    if draft.competition:
        ins = draft.competition.insights
        for f in SERVER_INSIGHT_FIELDS:
            setattr(ins, f, [] if f != "client_color_position" else None)
        ins.color_trends = color_trends(comp)
        ins.font_trends = _fonts_trend(comp)
        ins.client_color_position = _client_position(kit, ins.color_trends)
        ins.services_missing_for_client = _service_gap(kit, comp)
        ins.common_services = ins.common_services or _common_services(comp)
        draft.competition.competitors = comp
        draft.competition.area = draft.competition.area or city
        draft.competition.criteria = ("Classés par proximité géographique et popularité (note x nombre d'avis), "
                                      "les concurrents directs passant avant les services proches.")
        insp.competition = draft.competition
    if draft.best_in_sector:
        ins = draft.best_in_sector.insights
        for f in SERVER_INSIGHT_FIELDS:
            setattr(ins, f, [] if f != "client_color_position" else None)
        ins.color_trends = color_trends(best)
        ins.font_trends = _fonts_trend(best)
        ins.client_color_position = _client_position(kit, ins.color_trends)
        draft.best_in_sector.companies = best
        draft.best_in_sector.criteria = draft.best_in_sector.criteria or "Entreprises de référence du secteur (réputation, notes, qualité du site et de la communication)."
        insp.best_in_sector = draft.best_in_sector
    kit.inspiration = insp

    await emit({"type": "info", "msg": "Synthèse : avantages, fonctionnalités attendues, avis et mots-clés…"})
    try:
        syn = await _synthesize(kit, comp, best, emit)
    except Exception as e:  # noqa: BLE001
        syn = None
        await emit({"type": "info", "msg": f"Synthèse non calculée : {type(e).__name__}: {str(e)[:150]}"})
    if syn:
        # les citations doivent être de vrais avis : on ne garde que celles qui figurent dans les avis collectés du client
        known = [" ".join(_norm(r.text).split()) for r in kit.reviews if r.text]
        syn.review_analysis.best_quotes = [q for q in syn.review_analysis.best_quotes
                                           if len(_norm(q.text).strip()) >= 8 and any(" ".join(_norm(q.text).split()) in k for k in known)]
        kit.review_analysis, kit.seo = syn.review_analysis, syn.seo
        insp.advantages, insp.expected_features = syn.advantages, syn.expected_features
        TEXT = [f for f in SectorInsights.model_fields if f not in SERVER_INSIGHT_FIELDS and f != "common_services" and f != "services_missing_for_client"]
        for src, dst in ((syn.competition_insights, insp.competition), (syn.best_insights, insp.best_in_sector)):
            if src and dst:
                for f in TEXT:
                    v = getattr(src, f, None)
                    if v:
                        setattr(dst.insights, f, v)
                if not dst.insights.common_services and src.common_services:
                    dst.insights.common_services = src.common_services
    await emit({"type": "info", "msg": f"Inspiration : {len(comp)} concurrent(s), {len(best)} entreprise(s) de référence."})

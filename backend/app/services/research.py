"""Complementary web research before the build: Gemini + Google Search fills what the OSINT missed.

Gemini answers in plain lines (a grounded call cannot force JSON). Only items with an https source
are kept: dated events go to the agenda, social profiles to the links, other facts to the content plan.
"""

from __future__ import annotations

import re
from typing import Any

from app.config import Settings
from app.schemas.osint import OsintBundle, OsintSocial

_LINE = re.compile(r"^\s*-?\s*(EVENT|SOCIAL|FACT)\s*\|(.+)$", re.IGNORECASE)

PROMPT = """Tu complètes le dossier d'une entreprise réelle avant de construire son application mobile.
Repère ce qui MANQUE dans le dossier et qui servirait à l'app (carte/menu et prix publics, prochains événements datés,
comptes officiels sur les réseaux sociaux, horaires, spécialités, récompenses), puis cherche-le sur le web.

Réponds UNIQUEMENT par des lignes, au plus 10, sans autre texte :
EVENT | AAAA-MM-JJ | titre de l'événement | url de la page source
SOCIAL | réseau (instagram, facebook, tiktok, youtube, linkedin) | url du compte officiel
FACT | information utile, courte | url de la page source

Règles : uniquement ce qu'une page web affirme sur CETTE entreprise (même nom, même ville) ; jamais d'événement passé ;
rien de ce qui est déjà dans le dossier ; aucune ligne si tu n'as rien trouvé de sûr.

Dossier :
{context}"""


def apply_research(bundle: OsintBundle, text: str) -> list[str]:
    """Merge the research lines into the bundle; return the facts (with their source) for the content plan."""
    facts: list[str] = []
    known_urls = {(s.url or "").rstrip("/") for s in bundle.social_links}
    for raw in text.splitlines():
        m = _LINE.match(raw)
        if not m:
            continue
        kind = m[1].upper()
        parts = [p.strip() for p in m[2].split("|")]
        url = parts[-1] if parts and parts[-1].startswith("https://") else ""
        if not url:
            continue  # no source, no data
        if kind == "EVENT" and len(parts) >= 3 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[0]):
            bundle.osint_events.append(f"{parts[1]} ({parts[0]})")
        elif kind == "SOCIAL" and len(parts) >= 2 and url.rstrip("/") not in known_urls:
            bundle.social_links.append(OsintSocial(network=parts[0].lower(), url=url))
            known_urls.add(url.rstrip("/"))
        elif kind == "FACT" and len(parts) >= 2:
            facts.append(f"{parts[0]} (source : {url})")
    return facts


async def research_gaps(settings: Settings, bundle: OsintBundle, context: str) -> tuple[list[str], str]:
    """Run the grounded search; return (facts, one-line summary). Never raises: research is optional."""
    if settings.gemini_mode != "live" or not settings.enable_gemini_grounding:
        return [], "Recherche web désactivée"
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=45000, retry_options=types.HttpRetryOptions(attempts=1)),
    )
    config = types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
    prompt = PROMPT.format(context=context)
    for model in dict.fromkeys([settings.gemini_architect_model, "gemini-3.6-flash", "gemini-3.5-flash"]):
        try:
            resp: Any = await client.aio.models.generate_content(model=model, contents=prompt, config=config)
        except Exception:  # noqa: BLE001 - try the next model, research never blocks the build
            continue
        before_ev, before_soc = len(bundle.osint_events), len(bundle.social_links)
        facts = apply_research(bundle, getattr(resp, "text", None) or "")
        found = [
            f"{len(bundle.osint_events) - before_ev} événement(s)",
            f"{len(bundle.social_links) - before_soc} réseau(x)",
            f"{len(facts)} information(s)",
        ]
        return facts, "Trouvé sur le web : " + ", ".join(found)
    return [], "Recherche web indisponible"

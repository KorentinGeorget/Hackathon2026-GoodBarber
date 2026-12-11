"""Official open data for a town hall, used when the app is for a local authority.

- geo.api.gouv.fr (INSEE): the commune, its code and population.
- Annuaire de l'administration (service-public.fr, open data): the town hall's address, phone, email,
  opening hours and website. Official data wins over what a web search scraped.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.schemas.osint import FactItem, OsintBundle

logger = logging.getLogger("atelier.open_data")

GEO_URL = "https://geo.api.gouv.fr/communes"
ANNUAIRE_URL = "https://api-lannuaire.service-public.fr/api/explore/v2.1/catalog/datasets/api-lannuaire-administration/records"
ANNUAIRE_SOURCE = "Annuaire de l'administration (service-public.fr)"
_TOWN_RE = re.compile(r"^(?:commune|mairie|ville|municipalit[ée])\s+(?:de\s+la\s+|de\s+l'|de\s+|d'|du\s+|des\s+)?", re.IGNORECASE)


def commune_name(bundle: OsintBundle) -> str:
    """"Mairie d'Ajaccio" / "COMMUNE D AJACCIO" → "Ajaccio"; else the city of the file."""
    name = _TOWN_RE.sub("", bundle.business_name.strip()).strip()
    name = re.sub(r"^d\s+", "", name, flags=re.IGNORECASE)  # registry spelling "COMMUNE D AJACCIO"
    return (name if name and name.lower() != bundle.business_name.strip().lower() else "") or bundle.city or ""


def _json_list(raw: Any) -> list[dict[str, Any]]:
    try:
        val = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return []
    return [v for v in val if isinstance(v, dict)] if isinstance(val, list) else []


def town_hall_facts(record: dict[str, Any], commune: dict[str, Any]) -> list[FactItem]:
    """Facts from one Annuaire record (its fields are JSON strings) and the geo.api commune."""
    out: list[tuple[str, str, str, str, str]] = []  # field, category, label, value, source
    if adr := next(iter(_json_list(record.get("adresse"))), None):
        street = " ".join(str(adr.get(k) or "").strip() for k in ("numero_voie", "complement1")).strip()
        town = re.sub(r"\s+Cedex.*$", "", str(adr.get("nom_commune") or ""), flags=re.IGNORECASE).strip()
        if street:
            out.append(("address", "contact", "Adresse", f"{street}, {adr.get('code_postal') or ''} {town}".replace("  ", " ").strip(), ANNUAIRE_SOURCE))
    if tel := next((t.get("valeur") for t in _json_list(record.get("telephone")) if t.get("valeur")), None):
        out.append(("phone", "contact", "Téléphone", str(tel), ANNUAIRE_SOURCE))
    if email := str(record.get("adresse_courriel") or "").split(";")[0].strip():
        out.append(("email", "contact", "Email", email, ANNUAIRE_SOURCE))
    hours = []
    for h in _json_list(record.get("plage_ouverture")):
        days = h.get("nom_jour_debut") or ""
        if h.get("nom_jour_fin") and h["nom_jour_fin"] != days:
            days = f"{days}–{h['nom_jour_fin']}"
        spans = [
            f"{str(h.get(f'valeur_heure_debut_{i}'))[:5]}–{str(h.get(f'valeur_heure_fin_{i}'))[:5]}"
            for i in (1, 2)
            if h.get(f"valeur_heure_debut_{i}") and h.get(f"valeur_heure_fin_{i}")
        ]
        if days and spans:
            hours.append(f"{days} {', '.join(spans)}")
    if hours:
        out.append(("opening_hours", "contact", "Horaires", " ; ".join(hours), ANNUAIRE_SOURCE))
    if site := next((s.get("valeur") for s in _json_list(record.get("site_internet")) if str(s.get("valeur") or "").startswith("https://")), None):
        out.append(("website", "communication", "Site officiel", str(site), ANNUAIRE_SOURCE))
    if commune.get("population"):
        pop = f"{int(commune['population']):,}".replace(",", " ")
        dep = (commune.get("departement") or {}).get("nom")
        out.append(("population", "identity", "Population", f"{pop} habitants" + (f" ({dep})" if dep else ""), "INSEE (geo.api.gouv.fr)"))
    return [
        FactItem(id=f"fact_od_{field}", category=cat, field=field, label=label, value=value, source=src,  # type: ignore[arg-type]
                 confidence=0.99, origin="collected", status="verified")
        for field, cat, label, value, src in out
    ]


def apply_facts(bundle: OsintBundle, facts: list[FactItem]) -> int:
    """Official values replace scraped ones for the same field."""
    for fact in facts:
        bundle.facts = [f for f in bundle.facts if f.field != fact.field]
        bundle.facts.append(fact)
        if fact.field == "website" and not bundle.website_url:
            bundle.website_url = fact.value
    return len(facts)


async def enrich_collectivity(bundle: OsintBundle) -> int:
    """Add the town hall's official facts; 0 when the commune or its town hall is not found. Never raises."""
    name = commune_name(bundle)
    if not name:
        return 0
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            communes = (await client.get(GEO_URL, params={"nom": name, "fields": "nom,code,population,departement", "boost": "population", "limit": 1})).json()
            if not communes:
                return 0
            commune = communes[0]
            res = await client.get(ANNUAIRE_URL, params={
                "where": f'pivot like "mairie" and code_insee_commune="{commune["code"]}"',
                "limit": 1,
                "select": "nom,adresse,telephone,adresse_courriel,plage_ouverture,site_internet",
            })
            records = res.json().get("results") or []
    except Exception as exc:  # noqa: BLE001 - open data down: the app is built from the search alone
        logger.warning("Open data unavailable for %s: %s", name, exc)
        return 0
    bundle.city = bundle.city or str(commune.get("nom") or "")
    return apply_facts(bundle, town_hall_facts(records[0] if records else {}, commune))

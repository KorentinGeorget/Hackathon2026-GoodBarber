"""Variantes du nom d'une entreprise : « Buro+ Ajaccio - EBM Group » est cité « Buro+ Ajaccio », « EBM Group », « Buro Plus »...
Chercher le nom complet entre guillemets ne trouve presque jamais rien : on cherche chaque variante."""
import re
import unicodedata
from urllib.parse import urlparse

_GENERIC = {"bureau", "magasin", "boulangerie", "restaurant", "cabinet", "garage", "salon", "hotel", "societe", "entreprise", "groupe", "group",
            "services", "service", "centre", "maison", "atelier", "sarl", "sas", "eurl", "the", "les", "des", "france", "corse"}


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def name_variants(kit, limit: int = 6) -> list[str]:
    raw = [kit.identity.name, kit.identity.company, *getattr(kit.identity, "aliases", [])]
    out: list[str] = []

    def add(x):
        x = (x or "").strip(" -–—|/,.;:()")
        if len(norm(x)) >= 4 and norm(x) not in {norm(o) for o in out}:
            out.append(x)
    for r in raw:
        if not r:
            continue
        parts = [p for p in re.split(r"\s+[-–—|/]\s+|[()]", r) if p and p.strip()]
        for p in parts:   # les parties d'abord : c'est ainsi qu'on cite l'entreprise
            add(p)
        if len(parts) != 1:
            add(re.sub(r"[()]", " ", r))
    for v in list(out):  # « Buro+ » s'écrit aussi « Buro Plus » ou « Buro »
        if "+" in v:
            add(re.sub(r"\s+", " ", v.replace("+", " plus ")))
            add(re.sub(r"\s+", " ", v.replace("+", "")))
    # nom de domaine du site officiel (ebmgroup.fr -> « ebmgroup »)
    try:
        host = urlparse(kit.contact.website or "").netloc.lower().removeprefix("www.")
        label = host.split(".")[0]
        if label and len(label) >= 5:
            add(label)
    except Exception:  # noqa: BLE001
        pass
    # les variantes trop génériques (un seul mot courant) ne servent à rien
    out = [v for v in out if not (len(norm(v).split()) == 1 and norm(v) in _GENERIC)]
    return out[:limit]


def slug_variants(kit, limit: int = 5) -> list[str]:
    """Identifiants probables sur les réseaux : buroplusajaccio, buroajaccio, ebmgroup..."""
    slugs: list[str] = []
    for s in getattr(kit, "social", []) or []:
        h = (s.handle or "").lstrip("@").lower()
        if h and h not in slugs:
            slugs.append(h)
    for v in name_variants(kit):
        base = norm(v.replace("+", " plus "))
        for cand in (base.replace(" ", ""), norm(v).replace(" ", "")):
            if 4 <= len(cand) <= 22 and cand not in slugs:
                slugs.append(cand)
    return slugs[:limit]


def mentions(text: str, variants: list[str]) -> bool:
    """Le texte parle-t-il de l'entreprise ? Une variante complète, ou tous ses mots significatifs, suffit."""
    t = " " + norm(text) + " "
    for v in variants:
        n = norm(v)
        if not n:
            continue
        if f" {n} " in t or (len(n) >= 8 and n in t):
            return True
        toks = [x for x in n.split() if len(x) > 2 and x not in _GENERIC]
        if len(toks) >= 2 and all(f" {x}" in t for x in toks):
            return True
    return False

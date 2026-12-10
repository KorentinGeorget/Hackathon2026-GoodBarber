"""Diagnostic : verifie que tout est installe et configure. Lancer avec verifier.bat (ou : python backend/check.py [--ia])."""
import asyncio
import importlib
import importlib.metadata as md
import os
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
PROBLEMS: list[str] = []


def ok(msg):
    print(f"  [OK]  {msg}")


def ko(msg, fix):
    print(f"  [X]   {msg}")
    print(f"        -> {fix}")
    PROBLEMS.append(msg)


def section(t):
    print(f"\n== {t}")


# --------------------------------------------------------------------------- Python
section("Python")
print(f"  Python {sys.version.split()[0]} - {sys.executable}")
if ".venv" not in sys.prefix.replace("\\", "/"):
    ko("Ce Python n'est pas le .venv du projet",
       "Utilise install.bat / start.bat / verifier.bat : ils choisissent le bon Python automatiquement")
else:
    ok("environnement .venv du projet")

# --------------------------------------------------------------------------- modules
section("Modules Python")
MODULES = [("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("multipart", "python-multipart"), ("openai", "openai"),
           ("httpx", "httpx"), ("pydantic", "pydantic"), ("dotenv", "python-dotenv"), ("PIL", "pillow"),
           ("numpy", "numpy"), ("scipy", "scipy"), ("potrace", "potracer"), ("vtracer", "vtracer"), ("playwright", "playwright"), ("crawl4ai", "crawl4ai"),
           ("yt_dlp", "yt-dlp")]
for mod, pipname in MODULES:
    try:
        importlib.import_module(mod)
        try:
            ver = md.version(pipname)
        except Exception:  # noqa: BLE001
            ver = "?"
        ok(f"{pipname} {ver}")
    except Exception as e:  # noqa: BLE001
        ko(f"{pipname} : {type(e).__name__}: {e}", f"python -m pip install {pipname}   (ou relance install.bat)")

# --------------------------------------------------------------------------- vectorisation
section("Vectorisation du logo (SVG)")
try:
    import numpy as np
    from tools.logo_vector import trace_geometric
    labels = -np.ones((60, 60), dtype=np.int32)
    labels[10:50, 10:50] = 0
    labels[22:38, 22:38] = 1
    svg = trace_geometric(labels, [{"hex": "#C81E1E"}, {"hex": "#111111"}])
    ok("tracé géométrique (potracer + scipy) fonctionne") if svg.startswith("<svg") and "<path" in svg else ko("tracé géométrique : SVG inattendu", "pip install -U potracer scipy")
except Exception as e:  # noqa: BLE001
    ko(f"tracé géométrique impossible : {type(e).__name__}: {e}", "python -m pip install -U potracer scipy   (ou relance install.bat)")

# --------------------------------------------------------------------------- navigateur
section("Navigateur Playwright (couleurs du site, Crawl4AI)")


async def _browser():
    from playwright.async_api import async_playwright
    args = ["--no-sandbox"] if os.environ.get("BRANDKIT_NO_SANDBOX") == "1" else []
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=args, executable_path=os.environ.get("BRANDKIT_CHROME_PATH") or None)
        page = await b.new_page()
        await page.set_content("<p style='color:#123456'>ok</p>")
        color = await page.evaluate("getComputedStyle(document.querySelector('p')).color")
        await b.close()
        return color


try:
    c = asyncio.run(_browser())
    ok(f"Chromium se lance et lit une page ({c})")
except Exception as e:  # noqa: BLE001
    ko(f"Chromium inutilisable : {type(e).__name__}: {str(e)[:160]}", "python -m playwright install chromium   (puis relance verifier.bat)")

# --------------------------------------------------------------------------- .env
section("Configuration (.env)")
env_path = ROOT / ".env"
if not env_path.is_file():
    ko(f".env introuvable ({env_path})", "copie .env.example en .env a la racine du projet et remplis-le")
else:
    from dotenv import dotenv_values
    cfg = dotenv_values(env_path)
    for key in ("AGENT_BASE_URL", "AGENT_API_KEY", "AGENT_MODEL", "VISION_BASE_URL", "VISION_API_KEY", "VISION_MODEL"):
        v = (cfg.get(key) or "").strip()
        if not v:
            ko(f"{key} est vide", f"renseigne {key} dans .env")
        elif "colle_ta_cle" in v or v.lower().startswith("cl") and "gemini" in v.lower():
            ko(f"{key} contient encore le texte d'exemple", f"remplace-le par ta vraie valeur dans .env")
        else:
            ok(f"{key} renseigne")
    for key in ("AGENT_API_KEY", "VISION_API_KEY", "GOOGLE_PLACES_API_KEY"):
        v = cfg.get(key) or ""
        if v and (v != v.strip() or v.startswith(("'", '"'))):
            ko(f"{key} : espace ou guillemet autour de la cle", "ecris KEY=valeur sans guillemets ni espaces")

# --------------------------------------------------------------------------- SearXNG
section("SearXNG (recherche web)")
try:
    import httpx
    from dotenv import dotenv_values
    url = (dotenv_values(env_path).get("SEARXNG_URL") if env_path.is_file() else None) or "http://localhost:8080"
    r = httpx.get(url.rstrip("/") + "/search", params={"q": "test", "format": "json"}, timeout=8)
    if r.status_code == 200:
        ok(f"SearXNG repond en JSON ({url})")
    elif r.status_code == 403:
        ko("SearXNG refuse le format JSON", "ajoute 'json' dans search.formats de infra/searxng/settings.yml puis docker compose restart")
    else:
        ko(f"SearXNG repond {r.status_code}", "docker compose up -d (dossier infra)")
except Exception as e:  # noqa: BLE001
    ko(f"SearXNG injoignable : {type(e).__name__}", "lance Docker Desktop puis : docker compose up -d (dossier infra)")

# --------------------------------------------------------------------------- IA (optionnel)
if "--ia" in sys.argv:
    section("Test des modeles IA (consomme un tout petit peu de quota)")
    async def _ia():
        import llm
        for name, client, model in (("agent", llm.agent_client, llm.AGENT_MODEL), ("vision", llm.vision_client, llm.VISION_MODEL)):
            try:
                r = await client.chat.completions.create(model=model, max_tokens=20, messages=[{"role": "user", "content": "Reponds OK"}])
                ok(f"modele {name} ({model}) repond : {(r.choices[0].message.content or '').strip()[:30]!r}")
            except Exception as e:  # noqa: BLE001
                ko(f"modele {name} ({model}) : {type(e).__name__}: {str(e)[:150]}", "verifie le nom du modele et la cle dans .env")
    asyncio.run(_ia())

# --------------------------------------------------------------------------- dossiers en double
dups = [p for p in (ROOT / "infra" / "backend", ROOT / "infra" / "frontend", ROOT / "infra" / "infra") if p.exists()]
if dups:
    section("Dossiers en double")
    print("  [!]   Copies inutiles detectees (risque de lancer la mauvaise version) :")
    for d in dups:
        print(f"        - {d}")
    print("        -> tu peux les supprimer : seuls 'backend', 'frontend' et 'infra\\docker-compose.yml' + 'infra\\searxng' servent.")

print("\n" + ("=" * 60))
if PROBLEMS:
    print(f"{len(PROBLEMS)} probleme(s) a corriger (voir les lignes [X] ci-dessus).")
    sys.exit(1)
print("Tout est pret. Lance start.bat puis ouvre http://localhost:8000")

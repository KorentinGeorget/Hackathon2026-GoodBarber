import os
"""Serveur web : sert l'interface et expose POST /api/run (flux d'événements en direct)."""
import asyncio, base64, binascii, json, os, secrets
from pathlib import Path
import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

import llm
from agent import run_agent
from tools.vision import analyze_image

app = FastAPI(title="BrandKit Agent")

# ---------- accès depuis une autre application (CORS + clé facultative) ----------
# CORS_ORIGINS : origines autorisées, séparées par des virgules (ex. http://localhost:5173,http://localhost:3000),
# ou "*" pour tout autoriser. Par défaut : toute page servie depuis localhost / 127.0.0.1, sur n'importe quel port.
_origins = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
_local_regex = r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$"
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if "*" in _origins else _origins,
    allow_origin_regex=None if "*" in _origins else (_local_regex if not _origins else None),
    allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["*"], max_age=600,
)
API_KEY = os.getenv("API_KEY", "").strip()


async def require_key(request: Request, x_api_key: str | None = Header(None), authorization: str | None = Header(None)):
    """Si API_KEY est définie dans .env, les appels à l'API doivent envoyer X-API-Key (ou Authorization: Bearer).
    L'interface intégrée (même origine que le serveur) n'a pas besoin de la clé."""
    if not API_KEY:
        return
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") == str(request.base_url).rstrip("/"):
        return
    given = x_api_key or (authorization or "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(given.encode(), API_KEY.encode()):
        raise HTTPException(401, "Clé d'API manquante ou incorrecte (en-tête X-API-Key).")


def _absolutize(obj, base: str):
    """Les fichiers générés (/uploads/...) deviennent des URL complètes, utilisables depuis un autre site."""
    if isinstance(obj, str):
        return base + obj if obj.startswith("/uploads/") else obj
    if isinstance(obj, list):
        return [_absolutize(x, base) for x in obj]
    if isinstance(obj, dict):
        return {k: _absolutize(v, base) for k, v in obj.items()}
    return obj

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
MAX_IMAGE_BYTES = 12 * 1024 * 1024


@app.get("/api/health")
async def health():
    searx = False
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{llm.SEARXNG_URL}/search", params={"q": "test", "format": "json"})
            searx = r.status_code == 200
    except Exception:  # noqa: BLE001
        pass
    vector, vector_error = True, None
    try:
        import potrace, scipy  # noqa: F401,E401
    except Exception as e:  # noqa: BLE001
        vector, vector_error = False, f"{type(e).__name__}: {e} -> lance : pip install potracer scipy (dans le .venv du projet)"
    return {"searxng": searx, "vectorizer": vector, "vectorizer_error": vector_error,
            "agent_model": bool(llm.AGENT_MODEL and llm.agent_client.api_key not in ("", "none")),
            "vision_model": bool(llm.VISION_MODEL and llm.vision_client.api_key not in ("", "none")),
            "google_places": bool(llm.GOOGLE_PLACES_API_KEY),
            "search_providers": [n for n, k in (("serper", "SERPER_API_KEY"), ("brave", "BRAVE_API_KEY")) if os.environ.get(k)] + ["searxng" if searx else "searxng(hors ligne)", "ddgs"],
            "searxng_engines_failed": dict(list(__import__("tools.search_web", fromlist=["x"]).LAST_ENGINE_FAILURES.items())[:10])}


async def _pipeline(text: str, image_bytes: bytes | None, mime: str, filename: str, emit) -> None:
    """Image (facultative) -> analyse, puis boucle d'agent. Tout passe par `emit` ; ne lève jamais d'exception."""
    try:
        facts = None
        if image_bytes:
            await emit({"type": "tool_call", "tool": "analyze_image", "args": {"fichier": filename}})
            try:
                facts = await analyze_image(image_bytes, mime)
                await emit({"type": "image_facts", "data": facts})
                await emit({"type": "tool_result", "tool": "analyze_image", "summary": "Image analysée"})
            except Exception as e:  # noqa: BLE001
                await emit({"type": "tool_result", "tool": "analyze_image", "summary": f"Erreur : {str(e)[:200]}"})
                if not text.strip():
                    await emit({"type": "error", "msg": "Impossible de lire l'image avec le modèle de vision configuré."})
                    return
        await run_agent(text, facts, emit)
    except Exception as e:  # noqa: BLE001
        await emit({"type": "error", "msg": f"{type(e).__name__}: {str(e)[:300]}"})


@app.post("/api/run", dependencies=[Depends(require_key)])
async def run(text: str = Form(""), image: UploadFile | None = File(None)):
    image_bytes, mime = None, "image/jpeg"
    if image is not None and image.filename:
        image_bytes = await image.read()
        mime = image.content_type or mime
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Image trop volumineuse (12 Mo max).")
    if not text.strip() and not image_bytes:
        raise HTTPException(400, "Écris quelque chose ou envoie une image.")

    queue: asyncio.Queue = asyncio.Queue()

    async def emit(event: dict):
        await queue.put(event)

    async def worker():
        try:
            await _pipeline(text, image_bytes, mime, image.filename if image is not None else "image", emit)
        finally:
            await queue.put(None)

    task = asyncio.create_task(worker())

    async def stream():
        try:
            while True:
                event = await queue.get()
                if event is None:
                    break
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            task.cancel()

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/v1/brandkit", dependencies=[Depends(require_key)])
async def brandkit_v1(request: Request):
    """Appel « une requête → un JSON » pour une autre application (réponse unique, sans flux).

    JSON : {"text": "...", "image_base64": "<base64 ou data:image/...>", "image_mime": "image/jpeg"}
    ou multipart : champs `text` et `image` (fichier). Renvoie {"status": "ok", "data": <fiche>, "events": [...]}."""
    ctype = request.headers.get("content-type", "")
    text, image_bytes, mime = "", None, "image/jpeg"
    if ctype.startswith("multipart/form-data"):
        form = await request.form()
        text = str(form.get("text") or "")
        up = form.get("image")
        if up is not None and hasattr(up, "read") and getattr(up, "filename", ""):
            image_bytes, mime = await up.read(), (up.content_type or mime)
    else:
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            raise HTTPException(400, "Corps JSON invalide.")
        if not isinstance(body, dict):
            raise HTTPException(400, "Le corps doit être un objet JSON.")
        text = str(body.get("text") or "")
        b64 = body.get("image_base64")
        if b64:
            b64 = str(b64)
            if b64.startswith("data:"):
                head, _, b64 = b64.partition(",")
                mime = head[5:].split(";")[0] or mime
            mime = str(body.get("image_mime") or mime)
            try:
                image_bytes = base64.b64decode(b64, validate=False)
            except (binascii.Error, ValueError):
                raise HTTPException(400, "image_base64 invalide.")
    if image_bytes is not None and len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image trop volumineuse (12 Mo max).")
    if not text.strip() and not image_bytes:
        raise HTTPException(400, "Envoie au moins `text` ou une image.")

    events: list[dict] = []

    async def emit(ev: dict):
        events.append(ev)

    await _pipeline(text, image_bytes, mime, "image", emit)
    base = str(request.base_url).rstrip("/")
    final = next((e["data"] for e in reversed(events) if e.get("type") == "final"), None)
    log = [e for e in events if e.get("type") in ("tool_call", "tool_result", "info", "error")]
    if final is None:
        err = next((e["msg"] for e in reversed(events) if e.get("type") == "error"), "Aucun résultat.")
        raise HTTPException(502, err)
    logo = _logo_block(final, base)
    return _absolutize({"status": "ok", "data": final, "logo": logo, "events": log}, base)


def _logo_block(kit: dict, base: str) -> dict:
    """Bloc `logo` de la réponse : si le logo est en ligne -> son URL ; sinon le logo tiré de la photo (SVG + PNG)."""
    br = (kit or {}).get("branding") or {}
    src = br.get("logo_source")
    out = {"found_online": src == "web", "source": src, "url": None, "svg": None, "svg_url": None,
           "png_url": None, "png_base64": None, "background_hex": br.get("logo_background_hex")}
    if src == "web":
        out["url"] = br.get("logo_url")
        return out
    if src in ("photo_vectorized", "photo_cleaned", "photo_crop"):
        out["svg"], out["svg_url"], out["png_url"] = br.get("logo_svg"), br.get("logo_svg_url"), br.get("logo_png_url")
        name = Path(str(out["png_url"] or "")).name
        f = llm.UPLOAD_DIR / name if name else None
        if f and f.is_file():
            out["png_base64"] = "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()
        out["url"] = out["svg_url"] or out["png_url"]
    return out


@app.post("/api/vectorize_logo", dependencies=[Depends(require_key)])
async def vectorize_logo(image: UploadFile = File(...), x0: float | None = Form(None), y0: float | None = Form(None),
                         x1: float | None = Form(None), y1: float | None = Form(None)):
    """Vectorise le logo d'une photo : zone choisie à la souris (proportions 0..1) ou détection automatique."""
    import io, uuid
    from PIL import Image, ImageOps
    from tools.logo_locate import auto_locate_logo, crop_box
    from tools.logo_vector import vectorize_file, LogoError

    raw = await image.read()
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image trop volumineuse (12 Mo max).")
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except Exception:  # noqa: BLE001
        raise HTTPException(422, "Fichier image illisible.")
    if None not in (x0, y0, x1, y1):
        a, b = sorted((max(0.0, min(1.0, x0)), max(0.0, min(1.0, x1))))
        c, d = sorted((max(0.0, min(1.0, y0)), max(0.0, min(1.0, y1))))
        if b - a < 0.01 or d - c < 0.01:
            raise HTTPException(422, "Zone trop petite : trace un rectangle autour du logo.")
        crop = crop_box(img, (a, c, b, d), 0.03)
    else:
        box = await asyncio.to_thread(auto_locate_logo, img)
        if not box:
            raise HTTPException(422, "Aucun logo repéré automatiquement : trace un rectangle autour du logo.")
        crop = crop_box(img, box, 0.06)
    stem = f"logo_{uuid.uuid4().hex[:8]}"
    src = llm.UPLOAD_DIR / f"{stem}.png"
    crop.save(src)
    try:
        vec = await asyncio.to_thread(vectorize_file, src, llm.UPLOAD_DIR, f"{stem}_v")
    except LogoError as e:
        raise HTTPException(422, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Vectorisation impossible : {type(e).__name__}: {str(e)[:200]}")
    svg_name, png_name = vec.get("svg_name"), vec.get("png_name")
    svg_text = (llm.UPLOAD_DIR / svg_name).read_text(encoding="utf-8") if svg_name else None
    return {"svg": svg_text, "svg_url": f"/uploads/{svg_name}" if svg_name else None,
            "png_url": f"/uploads/{png_name}" if png_name else None,
            "bg_hex": vec.get("bg_hex") or vec.get("background_hex"), "palette": vec.get("palette") or [],
            "warnings": vec.get("warnings") or []}


app.mount("/uploads", StaticFiles(directory=llm.UPLOAD_DIR), name="uploads")
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")

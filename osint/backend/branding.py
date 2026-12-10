"""Après l'agent : logo propre (SVG) et charte graphique, calculés par l'application (pas par l'IA).

Logo     : trouvé en ligne -> on le garde ; sinon, présent sur la photo -> nettoyé et vectorisé en SVG.
Charte   : site officiel trouvé -> couleurs (et polices) du site ; sinon couleurs du logo ; sinon null."""
import asyncio
from pathlib import Path

from PIL import Image

from llm import UPLOAD_DIR
from schema import BrandGuidelines, BrandKit, GuidelineColor
from tools.logo_vector import palette_from_image, vectorize_file
from tools.site_palette import extract_site_palette, is_own_website, palette_from_logo_url


def _is_http(u) -> bool:
    return isinstance(u, str) and u.strip().lower().startswith(("http://", "https://"))


def _photo_logo(image_facts: dict | None) -> Path | None:
    """Fichier du logo recadré sur la photo (écrit par l'application elle-même dans UPLOAD_DIR)."""
    rel = (image_facts or {}).get("logo_local_path")
    if not rel:
        return None
    path = UPLOAD_DIR / Path(str(rel)).name
    return path if path.is_file() else None


def _guidelines(source: str, source_url, method: str, colors: list[dict], fonts: list[str]) -> BrandGuidelines:
    return BrandGuidelines(source=source, source_url=source_url, method=method,
                           colors=[GuidelineColor(**c) for c in colors], fonts=fonts)


async def enrich_branding(kit: BrandKit, image_facts: dict | None, emit) -> None:
    b = kit.branding
    notes: list[str] = []
    if not _is_http(b.logo_url):
        b.logo_url = None
    photo_logo = _photo_logo(image_facts)

    # ------------------------------------------------------------ 1) logo
    vec = None
    if b.logo_url:
        b.logo_source = "web"
    elif photo_logo:
        await emit({"type": "tool_call", "tool": "vectorize_logo", "args": {"fichier": photo_logo.name}})
        try:
            vec = await asyncio.to_thread(vectorize_file, photo_logo, UPLOAD_DIR, photo_logo.stem)
            b.logo_png_url = f"/uploads/{vec['png_name']}"
            b.logo_background_hex = vec["bg_hex"]
            notes += vec["warnings"]
            if vec["svg_name"]:
                b.logo_source = "photo_vectorized"
                b.logo_svg_url = f"/uploads/{vec['svg_name']}"
                b.logo_svg = (UPLOAD_DIR / vec["svg_name"]).read_text(encoding="utf-8")
                summary = f"SVG créé ({len(b.logo_svg) // 1024 or 1} Ko, {len(vec['palette'])} couleurs)"
            else:
                b.logo_source = "photo_cleaned"
                summary = "PNG propre créé, mais SVG indisponible : lance « pip install vtracer » (voir verifier.bat)"
            await emit({"type": "tool_result", "tool": "vectorize_logo", "summary": summary})
        except Exception as e:  # noqa: BLE001 - le logo est un bonus : on n'échoue jamais pour lui
            b.logo_source = "photo_crop"
            await emit({"type": "tool_result", "tool": "vectorize_logo",
                        "summary": f"Vectorisation impossible : {type(e).__name__}: {str(e)[:140]}"})

    # ------------------------------------------------------------ 2) charte graphique
    guidelines = None
    site = kit.contact.website
    if is_own_website(site):
        await emit({"type": "tool_call", "tool": "extract_brand_colors", "args": {"url": site}})
        res = await extract_site_palette(site)
        if res:
            guidelines = _guidelines("website", site, res["method"], res["colors"], res["fonts"])
            label = "page rendue" if res["method"] == "rendered_page" else "CSS brut, approximatif"
            if res["method"] == "css_static":
                notes.append("Couleurs du site estimées depuis son CSS (approximatif).")
            await emit({"type": "tool_result", "tool": "extract_brand_colors",
                        "summary": f"{len(res['colors'])} couleurs ({label})"})
        else:
            await emit({"type": "tool_result", "tool": "extract_brand_colors",
                        "summary": "Site illisible : je me rabats sur les couleurs du logo"})

    if guidelines is None:
        palette, src_url = None, None
        if b.logo_url:
            palette, src_url = await palette_from_logo_url(b.logo_url), b.logo_url
        if not palette and vec:
            palette, src_url = vec["palette"], None
        if not palette and photo_logo:
            try:
                with Image.open(photo_logo) as im:
                    im.load()
                    palette = await asyncio.to_thread(palette_from_image, im)
            except Exception:  # noqa: BLE001
                palette = None
        if palette:
            guidelines = _guidelines("logo", src_url, "logo_image", palette, [])
            await emit({"type": "info", "msg": f"Charte graphique : {len(palette)} couleurs tirées du logo"})
        else:
            if (image_facts or {}).get("logo_description") and not photo_logo:
                await emit({"type": "info", "msg": "Logo repéré sur la photo mais sa zone n'a pas pu être découpée : "
                            "sélectionne-le à la souris dans le résultat (« Logo sur la photo ») pour obtenir le SVG et la charte."})
            await emit({"type": "info", "msg": "Charte graphique : ni site ni logo exploitable → null"})
    kit.brand_guidelines = guidelines

    if notes:
        kit.meta.notes = " ".join(x for x in [kit.meta.notes, *notes] if x)

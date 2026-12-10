"""Hybrid media sourcing & AI photography for the GoodBarber MCP agent.

Priority:
1. Verified real photos & logo collected by OSINT (`bundle.media_photos`, `bundle.logo_url`).
2. Tailored editorial photography generated in parallel via `gemini-3.1-flash-image`
   (returned as data URIs for `content_add` / `content_change`, referenced via short `img://...`
   keys so base64 data NEVER enters the LLM conversation context).
3. Verified public HTTPS banner from Wikimedia Commons when OSINT has no public HTTPS hero image
   (for `myapp_change`, which requires a public `https://` URL).
"""

from __future__ import annotations

import asyncio
import base64
import logging
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from app.config import Settings
from app.schemas.app_blueprint import AppBlueprint
from app.schemas.osint import OsintBundle

logger = logging.getLogger("atelier.media")

WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"
HTTP_HEADERS = {
    "User-Agent": "AtelierGoodBarber/1.0 (Hackathon Universite de Corse 2026)"
}
MAX_AI_IMAGES = 5


@dataclass
class MediaAsset:
    key: str
    subject: str
    source_value: str  # https://... URL or data:image/...;base64,...
    is_public_https: bool
    origin: Literal["collected", "generated", "stock"]


@dataclass
class MediaPack:
    assets: dict[str, MediaAsset] = field(default_factory=dict)
    logo_https_url: str | None = None
    banner_https_url: str | None = None

    def resolver_map(self) -> dict[str, str]:
        return {k: a.source_value for k, a in self.assets.items()}

    def to_prompt_manifest(self) -> dict[str, Any]:
        """Compact manifest for the LLM (never includes raw base64)."""
        content_images = [
            {
                "key": a.key,
                "sujet": a.subject,
                "origine": a.origin,
            }
            for a in self.assets.values()
        ]
        public_https = [
            {"url": a.source_value, "sujet": a.subject}
            for a in self.assets.values()
            if a.is_public_https
        ]
        return {
            "content_images": content_images,
            "public_https_images": {
                "logo_url": self.logo_https_url,
                "banner_url": self.banner_https_url,
                "photos": public_https[:6],
            },
        }


async def _is_valid_image_url(client: httpx.AsyncClient, url: str) -> bool:
    if not url.startswith("https://"):
        return False
    try:
        resp = await client.head(url, follow_redirects=True, timeout=4.0)
        ctype = (resp.headers.get("content-type") or "").lower()
        if resp.status_code == 200 and ctype.startswith("image/"):
            return True
        if resp.status_code in (403, 405):
            async with client.stream("GET", url, follow_redirects=True, timeout=4.0) as r:
                ctype2 = (r.headers.get("content-type") or "").lower()
                return r.status_code == 200 and ctype2.startswith("image/")
    except Exception:  # noqa: BLE001
        return False
    return False


async def search_wikimedia_https_images(query: str, limit: int = 4) -> list[str]:
    """Find verified public HTTPS landscape JPEG/PNG images on Wikimedia Commons."""
    if not query.strip():
        return []
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": "6",
        "gsrlimit": str(max(limit * 2, 8)),
        "prop": "imageinfo",
        "iiprop": "url|mime|size",
        "iiurlwidth": "1200",
        "format": "json",
    }
    found: list[str] = []
    try:
        async with httpx.AsyncClient(headers=HTTP_HEADERS, timeout=6.0) as client:
            resp = await client.get(WIKIMEDIA_API, params=params)
            if resp.status_code != 200:
                return []
            pages = (resp.json().get("query") or {}).get("pages") or {}
            candidates: list[str] = []
            for page in pages.values():
                infos = page.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                mime = str(info.get("mime") or "").lower()
                width = int(info.get("width") or 0)
                height = int(info.get("height") or 0)
                url = info.get("thumburl") or info.get("url")
                if (
                    isinstance(url, str)
                    and url.startswith("https://")
                    and mime in ("image/jpeg", "image/png", "image/webp")
                    and width >= 700
                    and width >= height
                ):
                    candidates.append(url)
            for cand in candidates:
                if len(found) >= limit:
                    break
                if await _is_valid_image_url(client, cand):
                    found.append(cand)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Wikimedia search failed for %r: %s", query, exc)
    return found


async def search_wikimedia_https_image(query: str) -> str | None:
    """Find a single verified public HTTPS landscape JPEG/PNG image on Wikimedia Commons."""
    urls = await search_wikimedia_https_images(query, limit=1)
    return urls[0] if urls else None


async def generate_ai_image_data_uri(
    settings: Settings,
    prompt: str,
    aspect_ratio: str = "4:3",
) -> str | None:
    """Generate a tailored editorial photo with Gemini Image and return a data URI."""
    if not settings.enable_image_generation or not settings.gemini_api_key.strip():
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)),
        )
        resp = await client.aio.models.generate_content(
            model=settings.gemini_image_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio=aspect_ratio),
            ),
        )
        for part in getattr(resp, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            if inline and getattr(inline, "data", None):
                mime = getattr(inline, "mime_type", None) or "image/jpeg"
                raw = inline.data
                if isinstance(raw, str):
                    return f"data:{mime};base64,{raw}"
                return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gemini image generation failed (%s): %s", settings.gemini_image_model, exc)
    return None


def _sector_wikimedia_query(sector: str, city: str) -> str:
    queries = {
        "restaurant": "mediterranean seafood restaurant table corsica",
        "artisan_commerce": "artisan bakery sourdough bread pastries",
        "hotel_tourism": f"corsica sea coast landscape {city}",
        "culture_event": "corsica concert festival mediterranean",
        "association_collectivite": f"corsica village square {city}",
        "local_service": f"corsica town street {city}",
    }
    return queries.get(sector, f"corsica {city}")


async def prepare_media_pack(
    bundle: OsintBundle,
    blueprint: AppBlueprint,
    settings: Settings,
) -> MediaPack:
    """Build a verified MediaPack combining OSINT photos, Gemini AI images, and Wikimedia banner."""
    pack = MediaPack()

    # 1. Validate OSINT logo & photos in parallel
    async with httpx.AsyncClient(headers=HTTP_HEADERS, timeout=4.0) as client:
        if bundle.logo_url and bundle.logo_url.startswith("https://"):
            if await _is_valid_image_url(client, bundle.logo_url):
                pack.logo_https_url = bundle.logo_url

        osint_candidates = [p for p in bundle.media_photos if p.url.startswith("https://")][:6]
        if osint_candidates:
            checks = await asyncio.gather(
                *(_is_valid_image_url(client, p.url) for p in osint_candidates),
                return_exceptions=True,
            )
            idx = 1
            for photo, ok in zip(osint_candidates, checks):
                if ok is True:
                    key = f"img://osint_{idx}"
                    pack.assets[key] = MediaAsset(
                        key=key,
                        subject=photo.description or photo.kind or f"Photo {bundle.business_name} #{idx}",
                        source_value=photo.url,
                        is_public_https=True,
                        origin="collected",
                    )
                    if pack.banner_https_url is None:
                        pack.banner_https_url = photo.url
                    idx += 1

    # 2. Generate missing editorial photos with Gemini Image (up to MAX_AI_IMAGES, in parallel)
    palette = next((p for p in blueprint.palettes if p.id == blueprint.selected_palette_id), blueprint.palettes[0])
    targets: list[tuple[str, str]] = []
    for sec in blueprint.sections:
        for item in sec.items:
            if len(targets) >= MAX_AI_IMAGES:
                break
            targets.append((f"img://item_{len(targets) + 1}", f"{item.title} — {item.subtitle}".strip(" —")))
        if len(targets) >= MAX_AI_IMAGES:
            break

    # If OSINT already provided >= 4 verified photos, generate at most 2 complementary photos
    ai_quota = max(0, MAX_AI_IMAGES - len(pack.assets))
    if ai_quota > 0 and settings.enable_image_generation and settings.gemini_api_key.strip():
        sem = asyncio.Semaphore(3)

        async def _gen_one(key: str, subject: str) -> tuple[str, str, str | None]:
            async with sem:
                prompt = (
                    f"Photographie éditoriale professionnelle, lumière naturelle chaude, style magazine culinaire/artisanal "
                    f"en Corse ({bundle.city}), ambiance {palette.mood_tagline.lower()}. "
                    f"Sujet principal : {subject} pour {bundle.business_name}. "
                    f"Cadrage soigné, profondeur de champ naturelle, couleurs harmonieuses, "
                    f"sans aucun texte, sans logo, sans filigrane, sans bordure."
                )
                data_uri = await generate_ai_image_data_uri(settings, prompt, aspect_ratio="4:3")
                return key, subject, data_uri

        results = await asyncio.gather(
            *(_gen_one(k, s) for k, s in targets[:ai_quota]),
            return_exceptions=True,
        )
        for res in results:
            if isinstance(res, tuple):
                key, subject, data_uri = res
                if data_uri:
                    pack.assets[key] = MediaAsset(
                        key=key,
                        subject=subject,
                        source_value=data_uri,
                        is_public_https=False,
                        origin="generated",
                    )

    # 3. Fallback to verified Wikimedia Commons HTTPS photos if OSINT + AI yielded fewer than 3 images
    #    (e.g. Free Tier Gemini key with 0 image-generation quota), and always ensure a public HTTPS banner.
    needed_stock = max(0, min(MAX_AI_IMAGES, len(targets) + 1) - len(pack.assets))
    if needed_stock > 0 or pack.banner_https_url is None:
        stock_urls = await search_wikimedia_https_images(
            _sector_wikimedia_query(blueprint.sector, bundle.city),
            limit=max(needed_stock, 1),
        )
        for idx, url in enumerate(stock_urls, start=1):
            if pack.banner_https_url is None:
                pack.banner_https_url = url
            if idx <= max(needed_stock, 1):
                subj = (
                    targets[idx - 1][1]
                    if idx - 1 < len(targets)
                    else f"Ambiance {bundle.business_name}"
                )
                key = f"img://stock_{idx}"
                pack.assets[key] = MediaAsset(
                    key=key,
                    subject=subj,
                    source_value=url,
                    is_public_https=True,
                    origin="stock",
                )

    return pack

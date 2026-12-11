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
import re
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urljoin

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


def photo_is_usable(data: bytes) -> bool:
    """A website image worth showing: big enough, not near-black, not a flat banner or blank shape."""
    from io import BytesIO

    from PIL import Image, ImageStat

    try:
        with Image.open(BytesIO(data)) as img:
            if min(img.size) < 300:
                return False
            img.thumbnail((96, 96))
            if "A" in img.getbands() and ImageStat.Stat(img.getchannel("A")).mean[0] < 250:
                return False  # transparent graphic (logo, banner): shows as a black box in a card
            stat = ImageStat.Stat(img.convert("L"))
    except Exception:  # noqa: BLE001 - unreadable: not shown
        return False
    return stat.mean[0] >= 40 and stat.stddev[0] >= 18


async def _is_usable_photo_url(client: httpx.AsyncClient, url: str) -> bool:
    if not url.startswith("https://"):
        return False
    try:
        resp = await client.get(url, follow_redirects=True, timeout=6.0)
        ctype = (resp.headers.get("content-type") or "").lower()
        return resp.status_code == 200 and ctype.startswith("image/") and len(resp.content) < 8_000_000 and photo_is_usable(resp.content)
    except Exception:  # noqa: BLE001
        return False


def _strip_accents(text: str) -> str:
    import unicodedata

    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _competitor_block_tokens(bundle: OsintBundle) -> set[str]:
    """Build normalized competitor tokens to prevent competitor-branded stock/Wikimedia photos."""
    own_low = _strip_accents((bundle.business_name or "").lower())
    own_words = set(re.findall(r"[a-z0-9]{4,}", own_low))
    blocked: set[str] = set()
    rival_names: list[str] = [c.name for c in (bundle.competitors or []) if c.name]
    if bundle.inspiration:
        rival_names.extend(r.name for r in (bundle.inspiration.best_in_sector or []) if r.name)
    for raw_name in rival_names:
        cname = _strip_accents(raw_name.strip().lower())
        if not cname:
            continue
        collapsed = re.sub(r"[^a-z0-9]+", "", cname)
        if len(collapsed) >= 5:
            blocked.add(collapsed)
        slug_dash = re.sub(r"[^a-z0-9]+", "-", cname).strip("-")
        if len(slug_dash) >= 5:
            blocked.add(slug_dash)
        slug_under = re.sub(r"[^a-z0-9]+", "_", cname).strip("_")
        if len(slug_under) >= 5:
            blocked.add(slug_under)
        for word in re.findall(r"[a-z0-9]{5,}", cname):
            if word not in own_words and word not in ("corse", "corsica", "france", "maritime", "ferry", "ferries", "hotel", "restaurant"):
                blocked.add(word)
    if "ferries" in own_words and "linea" not in own_words:
        blocked.update({"linea", "corsicalinea", "corsica_linea", "corsica-linea"})
    return blocked


def _mentions_competitor(text: str, blocked: set[str] | None) -> bool:
    if not blocked or not text:
        return False
    low = _strip_accents(text.lower())
    collapsed = re.sub(r"[^a-z0-9]+", "", low)
    return any(tok in low or tok in collapsed for tok in blocked)


async def search_wikimedia_https_images(
    query: str,
    limit: int = 4,
    blocked_tokens: set[str] | None = None,
) -> list[str]:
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
                page_title = str(page.get("title") or "")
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
                    and not _mentions_competitor(f"{page_title} {url}", blocked_tokens)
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


WATERMARK_DOMAINS = (
    "shutterstock",
    "istockphoto",
    "gettyimages",
    "alamy",
    "depositphotos",
    "123rf",
    "dreamstime",
    "vecteezy",
    "stock.adobe",
    "watermark",
)
PREFERRED_STOCK_DOMAINS = (
    "images.unsplash.com",
    "images.pexels.com",
    "cdn.pixabay.com",
    "images.stockcake.com",
)


WEBSITE_IMG_SKIP = (
    "logo",
    "favicon",
    "icon",
    "avatar",
    "sprite",
    "badge",
    "emoji",
    "pixel",
    "1x1",
    "gravatar",
    "wp-includes",
    "cookie",
    "flag",
    "arrow",
)


async def _scrape_website_images(website_url: str, limit: int = 6) -> list[tuple[str, str]]:
    """Lightweight HTML scrape of the client's official website to harvest real business photos first."""
    if not website_url or not website_url.startswith(("http://", "https://")):
        return []
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    try:
        async with httpx.AsyncClient(headers=HTTP_HEADERS, timeout=4.5, follow_redirects=True) as client:
            resp = await client.get(website_url)
            if resp.status_code != 200 or "html" not in (resp.headers.get("content-type") or "").lower():
                return []
            html = resp.text[:250_000]
            base_url = str(resp.url)
            candidates: list[tuple[str, str]] = []

            for m in re.finditer(
                r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
                html,
                flags=re.IGNORECASE,
            ):
                u = urljoin(base_url, m.group(1).strip())
                if u.startswith("https://") and u not in seen:
                    seen.add(u)
                    candidates.append((u, "Photo officielle du site"))

            for m in re.finditer(r"<img\b[^>]+>", html, flags=re.IGNORECASE):
                tag = m.group(0)
                src_m = re.search(r'(?:data-lazy-src|data-src|src)=["\']([^"\']+)["\']', tag, flags=re.IGNORECASE)
                raw_src = src_m.group(1).strip() if src_m else ""
                if not raw_src or raw_src.startswith("data:"):
                    srcset_m = re.search(r'srcset=["\']([^"\']+)["\']', tag, flags=re.IGNORECASE)
                    if srcset_m:
                        raw_src = srcset_m.group(1).split(",")[0].strip().split(" ")[0].strip()
                if not raw_src or raw_src.startswith("data:"):
                    continue
                u = urljoin(base_url, raw_src)
                low = u.lower()
                if not low.startswith("https://") or u in seen:
                    continue
                if any(bad in low for bad in WEBSITE_IMG_SKIP) or any(
                    low.endswith(ext) for ext in (".svg", ".gif", ".ico")
                ):
                    continue
                alt_m = re.search(r'alt=["\']([^"\']*)["\']', tag, flags=re.IGNORECASE)
                alt = (alt_m.group(1).strip() if alt_m else "") or "Photo du site officiel"
                seen.add(u)
                candidates.append((u, alt[:100]))
                if len(candidates) >= limit * 3:
                    break

            if candidates:
                checks = await asyncio.gather(
                    *(_is_usable_photo_url(client, u) for u, _ in candidates),
                    return_exceptions=True,
                )
                for (u, alt), ok in zip(candidates, checks):
                    if ok is True:
                        found.append((u, alt))
                        if len(found) >= limit:
                            break
    except Exception as exc:  # noqa: BLE001
        logger.debug("Website image scrape skipped for %s: %s", website_url, exc)
    return found


def _is_clean_stock_url(url: str) -> bool:
    low = url.lower()
    if not low.startswith("https://"):
        return False
    if any(bad in low for bad in WATERMARK_DOMAINS):
        return False
    if any(low.endswith(ext) for ext in (".svg", ".gif", ".ico")):
        return False
    return True


async def search_stock_images(
    query: str,
    limit: int = 4,
    searxng_url: str = "http://localhost:8080",
    blocked_tokens: set[str] | None = None,
) -> list[str]:
    """Fast, free stock photo search via local SearXNG (Unsplash/Pexels/Wikimedia) with Wikimedia API fallback."""
    if not query.strip():
        return []
    found: list[str] = []
    seen: set[str] = set()
    base = (searxng_url or "").strip().rstrip("/")

    if base:
        try:
            async with httpx.AsyncClient(headers=HTTP_HEADERS, timeout=5.0) as client:
                r = await client.get(
                    f"{base}/search",
                    params={"q": query, "categories": "images", "format": "json"},
                )
                if r.status_code == 200:
                    results = r.json().get("results") or []
                    preferred: list[str] = []
                    others: list[str] = []
                    for item in results[:24]:
                        img_url = str(item.get("img_src") or "").strip()
                        item_title = str(item.get("title") or "")
                        if not _is_clean_stock_url(img_url) or img_url in seen:
                            continue
                        if _mentions_competitor(f"{item_title} {img_url}", blocked_tokens):
                            continue
                        seen.add(img_url)
                        if any(dom in img_url.lower() for dom in PREFERRED_STOCK_DOMAINS):
                            preferred.append(img_url)
                        else:
                            others.append(img_url)
                    candidates = (preferred + others)[: max(limit * 3, 10)]
                    if candidates:
                        checks = await asyncio.gather(
                            *(_is_valid_image_url(client, u) for u in candidates),
                            return_exceptions=True,
                        )
                        for u, ok in zip(candidates, checks):
                            if ok is True:
                                found.append(u)
                                if len(found) >= limit:
                                    break
        except Exception as exc:  # noqa: BLE001
            logger.debug("SearXNG image search unavailable for %r: %s", query, exc)

    if len(found) < limit:
        wiki_urls = await search_wikimedia_https_images(
            query, limit=limit - len(found), blocked_tokens=blocked_tokens
        )
        for u in wiki_urls:
            if u not in found:
                found.append(u)
                if len(found) >= limit:
                    break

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
        if bundle.logo_url:
            if bundle.logo_url.startswith("https://"):
                if await _is_valid_image_url(client, bundle.logo_url):
                    pack.logo_https_url = bundle.logo_url
            elif bundle.logo_url.startswith("data:image/"):
                pack.logo_https_url = bundle.logo_url

        osint_candidates = [p for p in bundle.media_photos if p.url.startswith("https://")][:6]
        seen_osint_urls = {p.url for p in osint_candidates}
        for pit in bundle.portfolio_items[:4]:
            if pit.image_url and pit.image_url.startswith("https://") and pit.image_url not in seen_osint_urls:
                seen_osint_urls.add(pit.image_url)
                osint_candidates.append(
                    type(bundle.media_photos[0])(url=pit.image_url, description=pit.title, kind="portfolio")
                    if bundle.media_photos
                    else None
                )
        osint_candidates = [p for p in osint_candidates if p is not None][:6]
        if osint_candidates:
            checks = await asyncio.gather(
                *(_is_usable_photo_url(client, p.url) for p in osint_candidates),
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

    # 1B. Harvest additional real photos directly from the official website before touching stock banks
    if len(pack.assets) < MAX_AI_IMAGES and bundle.website_url:
        site_imgs = await _scrape_website_images(bundle.website_url, limit=MAX_AI_IMAGES - len(pack.assets))
        existing_urls = {a.source_value for a in pack.assets.values()}
        site_idx = 1
        for img_url, alt in site_imgs:
            if len(pack.assets) >= MAX_AI_IMAGES:
                break
            if img_url not in existing_urls:
                existing_urls.add(img_url)
                key = f"img://site_{site_idx}"
                pack.assets[key] = MediaAsset(
                    key=key,
                    subject=alt or f"Photo {bundle.business_name}",
                    source_value=img_url,
                    is_public_https=True,
                    origin="collected",
                )
                if pack.banner_https_url is None:
                    pack.banner_https_url = img_url
                site_idx += 1

    palette = next((p for p in blueprint.palettes if p.id == blueprint.selected_palette_id), blueprint.palettes[0])
    targets: list[tuple[str, str]] = []
    for sec in blueprint.sections:
        for item in sec.items:
            if len(targets) >= MAX_AI_IMAGES:
                break
            targets.append((f"img://item_{len(targets) + 1}", f"{item.title} — {item.subtitle}".strip(" —")))
        if len(targets) >= MAX_AI_IMAGES:
            break

    # 2. Fast & free stock photo bank (SearXNG Unsplash/Pexels/Wikimedia) ONLY for remaining slots
    blocked_tokens = _competitor_block_tokens(bundle)
    stock_needed = max(0, MAX_AI_IMAGES - len(pack.assets))
    if stock_needed > 0:
        stock_queries: list[tuple[str, str]] = []
        style_hint = (bundle.photo_style or "").split(",")[0].strip()[:30]
        # Priority: concrete subject keywords WITHOUT ambiguous brand name
        for pit in bundle.portfolio_items[:stock_needed]:
            stock_queries.append((pit.title, f"{pit.title} {style_hint}".strip()))
        for svc in bundle.services_detail:
            if len(stock_queries) >= stock_needed:
                break
            stock_queries.append((svc.title, f"{svc.title} {style_hint}".strip()))
        if not stock_queries:
            for _, subj in targets[:stock_needed]:
                clean_subj = subj.split("—")[0].strip()
                stock_queries.append((subj, f"{clean_subj} {style_hint}".strip()))
        if not stock_queries:
            stock_queries.append((bundle.business_name, _sector_wikimedia_query(blueprint.sector, bundle.city)))

        # Fetch stock pool in parallel (fast: ~0.5s via local SearXNG)
        stock_batches = await asyncio.gather(
            *(
                search_stock_images(q, limit=2, searxng_url=settings.searxng_url, blocked_tokens=blocked_tokens)
                for _, q in stock_queries
            ),
            return_exceptions=True,
        )
        used_urls = {a.source_value for a in pack.assets.values()}
        stock_idx = 1
        for (subj, _), batch in zip(stock_queries, stock_batches):
            if len(pack.assets) >= MAX_AI_IMAGES:
                break
            if isinstance(batch, list):
                for url in batch:
                    if url not in used_urls:
                        used_urls.add(url)
                        key = f"img://stock_{stock_idx}"
                        pack.assets[key] = MediaAsset(
                            key=key,
                            subject=subj,
                            source_value=url,
                            is_public_https=True,
                            origin="stock",
                        )
                        if pack.banner_https_url is None:
                            pack.banner_https_url = url
                        stock_idx += 1
                        break

    # 3. Optional AI generation ONLY when explicitly enabled (enable_image_generation=True)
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
            blocked_tokens=blocked_tokens,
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

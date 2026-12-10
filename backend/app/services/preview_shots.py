"""Real screenshots of the GoodBarber draft preview, one per menu page.

GoodBarber forbids framing its preview (X-Frame-Options: DENY), so the studio phone shows these
captures instead; a click opens the interactive preview in its own tab.
"""

from __future__ import annotations

import asyncio
import logging
import re

logger = logging.getLogger("atelier.preview_shots")

RENDER_WAIT_MS = 2500  # the preview engine draws the app after network idle


async def capture_pages(preview_url: str, pages: list[tuple[str, str]]) -> list[tuple[str, str, bytes]]:
    """(page_id, title, png) for each page that rendered; page_id "" is the home. Never raises."""
    from playwright.async_api import async_playwright

    base = re.sub(r"&page=[^&]*", "", preview_url)
    shots: list[tuple[str, str, bytes]] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            ctx = await browser.new_context(viewport={"width": 1024, "height": 900}, device_scale_factor=1.5)
            gate = asyncio.Semaphore(3)

            async def one(page_id: str, title: str) -> tuple[str, str, bytes] | None:
                async with gate:
                    tab = await ctx.new_page()
                    try:
                        # A hash change alone does not reload the preview: each page gets a fresh tab.
                        await tab.goto(base + (f"&page={page_id}" if page_id else ""), wait_until="networkidle", timeout=30000)
                        await tab.wait_for_timeout(RENDER_WAIT_MS)
                        return page_id, title, await tab.locator("#device").screenshot(type="jpeg", quality=82)
                    except Exception as exc:  # noqa: BLE001 - one page failing keeps the others
                        logger.warning("Preview capture failed for %s: %s", title, exc)
                        return None
                    finally:
                        await tab.close()

            shots = [s for s in await asyncio.gather(*(one(i, t) for i, t in pages)) if s]
            await browser.close()
    except Exception as exc:  # noqa: BLE001 - no browser available: the phone keeps its mock
        logger.warning("Preview capture unavailable: %s", exc)
    return shots

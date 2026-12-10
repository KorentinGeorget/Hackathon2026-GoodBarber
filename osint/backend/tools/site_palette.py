"""Charte graphique d'un site : couleurs réellement affichées (page rendue), polices, repli sur le CSS brut.

Principe : on charge la page dans un navigateur sans fenêtre (Playwright, déjà installé avec Crawl4AI), puis on mesure
- les couleurs de FOND par surface visible (quadrillage de la page ; photos et images ignorées),
- les couleurs de TEXTE par quantité de texte,
- les couleurs des boutons et liens (là où se cache souvent la couleur d'accent).
Aucune IA : ce sont des mesures, donc reproductibles."""
import asyncio
import io
import os
import re
from collections import defaultdict
from urllib.parse import urljoin, urlparse

import httpx
from PIL import Image

from .color_utils import finalize_palette, rgb_to_hex
from .logo_vector import palette_from_image, palette_from_svg_text

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"

# Pages qui ne sont pas « le site de l'entreprise » : leurs couleurs ne disent rien sur sa marque.
NOT_OWN_SITE = ("facebook.", "instagram.", "linkedin.", "twitter.", "x.com", "tiktok.", "youtube.", "youtu.be",
                "pinterest.", "threads.net", "wa.me", "google.", "goo.gl", "pagesjaunes.", "tripadvisor.", "yelp.",
                "linktr.ee", "linkedin.", "wikipedia.", "societe.com", "pappers.", "ubereats.", "deliveroo.",
                "thefork.", "booking.com", "doctolib.", "planity.", "fresha.", "maps.", "openstreetmap.")

GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif",
                 "ui-monospace", "-apple-system", "blinkmacsystemfont", "inherit", "initial", "emoji", "math"}


def is_own_website(url: str | None) -> bool:
    if not url or not isinstance(url, str):
        return False
    try:
        u = urlparse(url.strip())
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    return u.scheme in ("http", "https") and "." in host and not any(b in host for b in NOT_OWN_SITE)


# ---------------------------------------------------------------- page rendue
JS_MEASURE = r"""
() => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const ctx = cv.getContext('2d', {willReadFrequently: true});
  const cache = new Map();
  const toRGBA = (str) => {            // accepte toutes les syntaxes CSS (rgb, hsl, oklch, color()...) via le canvas
    if (!str) return null;
    if (cache.has(str)) return cache.get(str);
    let res = null;
    try {
      ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = str; ctx.fillRect(0, 0, 1, 1);
      const d = ctx.getImageData(0, 0, 1, 1).data; res = {r: d[0], g: d[1], b: d[2], a: d[3] / 255};
    } catch (e) {}
    cache.set(str, res); return res;
  };
  const hex = (c) => '#' + [c.r, c.g, c.b].map(v => v.toString(16).padStart(2, '0')).join('');
  const MEDIA = /^(IMG|VIDEO|CANVAS|IFRAME|PICTURE|SVG|OBJECT|EMBED)$/i;
  const effBg = (el) => {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      const c = toRGBA(cs.backgroundColor);
      if (c && c.a > 0.85) return {hex: hex(c)};
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return {img: true};
    }
    return {hex: '#ffffff'};
  };
  const isFixed = (el) => {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const p = getComputedStyle(n).position; if (p === 'fixed' || p === 'sticky') return true;
    }
    return false;
  };
  const vw = innerWidth, vh = innerHeight;
  const total = Math.max(document.documentElement.scrollHeight, vh);
  const bg = {}; let cells = 0, imgCells = 0; const seen = new Set();
  for (let y = 0; y < Math.min(total, vh * 8); y += vh) {
    window.scrollTo(0, y);
    const sy = Math.round(window.scrollY); if (seen.has(sy)) continue; seen.add(sy);
    for (let r = 0; r < 8; r++) for (let c = 0; c < 12; c++) {
      const el = document.elementFromPoint((c + 0.5) * vw / 12, (r + 0.5) * vh / 8);
      if (!el) continue;
      if (sy > 0 && isFixed(el)) continue;
      cells++;
      if (MEDIA.test(el.tagName)) { imgCells++; continue; }
      const b = effBg(el);
      if (b.img) { imgCells++; continue; }
      bg[b.hex] = (bg[b.hex] || 0) + 1;
    }
  }
  window.scrollTo(0, 0);
  const text = {}, fonts = {}; let nodes = 0, chars = 0;
  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode()) && nodes < 4000) {
    const t = (n.nodeValue || '').trim(); if (t.length < 2) continue;
    const el = n.parentElement; if (!el || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/i.test(el.tagName)) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) < 0.1) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    nodes++; chars += t.length;
    const c = toRGBA(cs.color); if (c && c.a > 0.3) { const h = hex(c); text[h] = (text[h] || 0) + t.length; }
    const f = (cs.fontFamily || '').split(',')[0].trim().replace(/^["']|["']$/g, '');
    if (f) fonts[f] = (fonts[f] || 0) + t.length;
  }
  const cta = {};
  document.querySelectorAll('a, button, [role=button], input[type=submit], input[type=button]').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width < 20 || r.height < 14 || r.width * r.height > vw * vh * 0.4) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const b = toRGBA(cs.backgroundColor);
    if (b && b.a > 0.85) { const h = hex(b); cta[h] = (cta[h] || 0) + r.width * r.height; }
    else if (el.tagName === 'A') {
      const c = toRGBA(cs.color); const len = (el.textContent || '').trim().length;
      if (c && c.a > 0.3 && len) { const h = hex(c); cta[h] = (cta[h] || 0) + len * 120; }
    }
  });
  const tm = document.querySelector('meta[name="theme-color"]');
  const tc = tm ? toRGBA(tm.getAttribute('content')) : null;
  return {bg, text, cta, fonts, theme: tc && tc.a > 0.85 ? hex(tc) : null, cells, imgCells, chars};
}
"""


async def _render(url: str, timeout: int = 35) -> dict:
    from playwright.async_api import async_playwright
    launch_args = ["--no-sandbox"] if os.environ.get("BRANDKIT_NO_SANDBOX") == "1" else []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=launch_args,
                                          executable_path=os.environ.get("BRANDKIT_CHROME_PATH") or None)
        try:
            ctx = await browser.new_context(viewport={"width": 1366, "height": 850}, user_agent=USER_AGENT)
            page = await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
            try:
                await page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:  # noqa: BLE001 - certains sites ne se calment jamais
                pass
            await page.wait_for_timeout(400)
            return await page.evaluate(JS_MEASURE)
        finally:
            await browser.close()


def _fonts(raw_fonts: dict) -> list[str]:
    ranked = sorted(raw_fonts.items(), key=lambda kv: -kv[1])
    out = [f for f, _ in ranked if f.lower() not in GENERIC_FONTS]
    return out[:3]


def _combine(raw: dict) -> list[dict]:
    score: dict[str, float] = defaultdict(float)
    for key, weight in (("bg", 0.45), ("text", 0.35), ("cta", 0.20)):
        d = raw.get(key) or {}
        total = sum(d.values())
        for color, value in d.items():
            score[color] += weight * value / total
    if raw.get("theme"):
        score[raw["theme"]] += 0.03  # couleur déclarée par le site lui-même
    return finalize_palette(dict(score), max_colors=8, min_share=0.015, merge_threshold=8.0)


# ---------------------------------------------------------------- repli : CSS brut
_HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_RGB = re.compile(r"rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*(?:[,/]\s*([\d.]+))?\s*\)")


def _count_css_colors(css: str, counts: dict[str, float]) -> None:
    for m in _HEX.finditer(css):
        v = m.group(1)
        if len(v) == 3:
            v = "".join(ch * 2 for ch in v)
        counts["#" + v.upper()] += 1
    for m in _RGB.finditer(css):
        if m.group(4) is not None and float(m.group(4)) < 0.5:
            continue
        r, g, b = (min(255, int(m.group(i))) for i in (1, 2, 3))
        counts[rgb_to_hex((r, g, b))] += 1


async def _static_css(url: str) -> dict:
    counts: dict[str, float] = defaultdict(float)
    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        r = await client.get(url)
        r.raise_for_status()
        html = r.text[:1_500_000]
        _count_css_colors(" ".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S | re.I)), counts)
        _count_css_colors(" ".join(re.findall(r'style="([^"]*)"', html)), counts)
        links = re.findall(r'<link[^>]+rel=["\']?stylesheet["\']?[^>]*>', html, re.I)
        for tag in links[:6]:
            m = re.search(r'href=["\']([^"\']+)', tag)
            if not m:
                continue
            try:
                css = await client.get(urljoin(str(r.url), m.group(1)))
                if css.status_code == 200:
                    _count_css_colors(css.text[:700_000], counts)
            except httpx.HTTPError:
                continue
        theme = None
        tm = re.search(r'<meta[^>]+name=["\']theme-color["\'][^>]*content=["\']([^"\']+)', html, re.I)
        if tm and _HEX.fullmatch(tm.group(1).lstrip("#")) is not None:
            theme = "#" + tm.group(1).lstrip("#").upper()
    if theme:
        counts[theme] += max(3.0, 0.05 * sum(counts.values()))
    return {"counts": dict(counts)}


# ---------------------------------------------------------------- API du module
async def extract_site_palette(url: str) -> dict | None:
    """-> {"method", "colors", "fonts"} ou None si rien d'exploitable."""
    if not is_own_website(url):
        return None
    try:
        raw = await asyncio.wait_for(_render(url), timeout=70)
        # une page vide / bloquée (anti-robots, erreur) ne dit rien sur la marque
        if raw.get("chars", 0) >= 40 and raw.get("cells", 0) >= 20:
            colors = _combine(raw)
            if colors:
                return {"method": "rendered_page", "colors": colors, "fonts": _fonts(raw.get("fonts") or {})}
    except Exception:  # noqa: BLE001 - on tente le repli
        pass
    try:
        raw = await _static_css(url)
        colors = finalize_palette(raw["counts"], max_colors=8, min_share=0.02, merge_threshold=8.0)
        if colors:
            return {"method": "css_static", "colors": colors, "fonts": []}
    except Exception:  # noqa: BLE001
        pass
    return None


async def palette_from_logo_url(url: str) -> list[dict] | None:
    """Couleurs d'un logo trouvé en ligne (PNG/JPG/WebP ou SVG)."""
    if not url or not url.lower().startswith(("http://", "https://")):
        return None
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            async with client.stream("GET", url) as r:
                r.raise_for_status()
                data = b""
                async for chunk in r.aiter_bytes():
                    data += chunk
                    if len(data) > 6_000_000:
                        return None
                ctype = r.headers.get("content-type", "").lower()
        if "svg" in ctype or data.lstrip()[:200].lower().find(b"<svg") != -1:
            return palette_from_svg_text(data.decode("utf-8", "ignore")) or None
        if not ctype.startswith("image/") and not data[:4] in (b"\x89PNG", b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1"):
            return None
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            return await asyncio.to_thread(palette_from_image, im) or None
    except Exception:  # noqa: BLE001
        return None

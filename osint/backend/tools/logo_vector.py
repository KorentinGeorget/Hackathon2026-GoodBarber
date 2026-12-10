"""Logo : nettoyage d'une image (photo de carte, logo web...), palette de couleurs et vectorisation en SVG.

Aucune IA générative ici : on isole le logo du fond, on aplatit ses couleurs puis on trace les contours (vtracer).
Le résultat est fidèle à ce qui est visible sur l'image, mais ne peut pas retrouver un détail que la photo ne montre pas.
"""
import io
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .color_utils import finalize_palette, hex_to_rgb, rgb_to_hex, rgb_to_lab

Image.MAX_IMAGE_PIXELS = 60_000_000

WORK_SIZE = 900        # taille de travail (plus grand côté) : les petites images sont agrandies
MIN_SIDE_WARNING = 160  # en dessous, on prévient que le SVG sera approximatif


class LogoError(Exception):
    pass


def _otsu(values: np.ndarray, bins: int = 64) -> float:
    hist, edges = np.histogram(values, bins=bins, range=(0, float(values.max()) + 1e-6))
    hist = hist.astype(np.float64)
    total, centers = hist.sum(), (edges[:-1] + edges[1:]) / 2
    sum_all, w0, sum0, best, thr = (hist * centers).sum(), 0.0, 0.0, -1.0, centers[0]
    for i in range(bins):
        w0 += hist[i]
        if w0 == 0 or w0 == total:
            continue
        sum0 += hist[i] * centers[i]
        m0, m1 = sum0 / w0, (sum_all - sum0) / (total - w0)
        between = w0 * (total - w0) * (m0 - m1) ** 2
        if between > best:
            best, thr = between, centers[i]
    return float(thr)


def _mask_smooth(mask: np.ndarray, size: int = 5) -> np.ndarray:
    img = Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.MedianFilter(size))
    return np.asarray(img) > 127


def _erode(mask: np.ndarray, size: int = 5) -> np.ndarray:
    img = Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.MinFilter(size))
    return np.asarray(img) > 127


def prepare(img: Image.Image) -> dict:
    """Image -> logo isolé : masque, couleur de fond, version recadrée et lissée."""
    img = ImageOps.exif_transpose(img).convert("RGBA")
    orig_w, orig_h = img.size
    if min(orig_w, orig_h) < 8:
        raise LogoError("Image trop petite")
    scale = WORK_SIZE / max(orig_w, orig_h)
    if scale != 1:
        img = img.resize((max(1, round(orig_w * scale)), max(1, round(orig_h * scale))), Image.LANCZOS)
    rgba = np.asarray(img)
    alpha = rgba[..., 3]
    has_alpha = (alpha < 250).mean() > 0.02

    white = Image.new("RGBA", img.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(white, img).convert("RGB")
    flat = flat.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
    rgb = np.asarray(flat).astype(np.float64)
    h, w = rgb.shape[:2]

    # --- masque du logo (fond = couleur dominante sur le bord de l'image)
    ring = max(2, int(min(h, w) * 0.02))
    border = np.concatenate([rgb[:ring].reshape(-1, 3), rgb[-ring:].reshape(-1, 3),
                             rgb[:, :ring].reshape(-1, 3), rgb[:, -ring:].reshape(-1, 3)])
    if has_alpha:
        bg = np.array([255.0, 255.0, 255.0])
        mask = alpha > 128
        bg_hex = None
    else:
        bg = np.median(border, axis=0)
        dist = np.linalg.norm(rgb - bg, axis=2)
        thr = float(np.clip(_otsu(dist.ravel()) * 0.85, 22, 70))
        mask = _mask_smooth(dist > thr)
        bg_hex = rgb_to_hex(bg)
    area = mask.mean()
    if area < 0.004:
        raise LogoError("Aucun logo distinct du fond n'a été détecté")
    if area > 0.985:
        raise LogoError("Le fond n'a pas pu être séparé du logo")

    ys, xs = np.where(mask)
    pad = int(max(h, w) * 0.04)
    y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad + 1)
    return {"rgb": rgb[y0:y1, x0:x1], "mask": mask[y0:y1, x0:x1], "bg_hex": bg_hex,
            "bg_rgb": bg.copy(), "orig_size": (orig_w, orig_h)}


def _gradient(rgb: np.ndarray) -> np.ndarray:
    gy, gx = np.gradient(rgb, axis=(0, 1))
    return np.sqrt((gx ** 2 + gy ** 2).sum(axis=2))


def confident_pixels(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Pixels « sûrs » du logo : à l'intérieur des aplats, loin des contours flous (où les couleurs se mélangent)."""
    g = _gradient(rgb)
    thr = np.percentile(g[mask], 65)
    conf = mask & (g <= thr) & _erode(mask, 3)
    return conf if conf.sum() > 400 else mask


def _lab_luminance(rgb) -> float:
    return float(rgb_to_lab(np.asarray(rgb, dtype=np.float64))[0])


def build_palette(rgb: np.ndarray, mask: np.ndarray, bg_rgb: np.ndarray, max_colors: int = 6,
                  min_share: float = 0.008) -> list[dict]:
    """Couleurs du logo, de la plus utilisée à la moins utilisée (hors fond).

    1) on cherche les couleurs dans les pixels « sûrs » (aplats, loin des contours flous) ;
    2) on récupère ensuite une couleur plus sombre (ou plus claire sur fond sombre) que toutes les autres si des
       pixels en témoignent : typiquement un texte fin dont tous les pixels sont un peu flous."""
    conf = confident_pixels(rgb, mask)
    px = rgb[conf]
    if len(px) > 60000:
        px = px[np.random.default_rng(0).choice(len(px), 60000, replace=False)]
    q = Image.fromarray(px.reshape(1, -1, 3).astype(np.uint8), "RGB").quantize(
        colors=10, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = q.getpalette()
    weights = {}
    for count, idx in q.getcolors(maxcolors=256) or []:
        hx = rgb_to_hex(pal[idx * 3: idx * 3 + 3])
        weights[hx] = weights.get(hx, 0) + count
    palette = finalize_palette(weights, max_colors=max_colors, min_share=min_share, merge_threshold=15.0)
    if not palette:
        return palette

    # --- récupération d'une couleur « extrême » (à l'opposé du fond) absente de la palette
    all_px = rgb[mask]
    lab_all = rgb_to_lab(all_px)
    pal_lab = rgb_to_lab(np.array([hex_to_rgb(c["hex"]) for c in palette], dtype=np.float64))
    bg_light = _lab_luminance(bg_rgb) > 50
    pal_l = pal_lab[:, 0]
    if bg_light:
        extreme = lab_all[:, 0] < pal_l.min() - 9
    else:
        extreme = lab_all[:, 0] > pal_l.max() + 9
    if extreme.sum() >= 0.012 * len(all_px):
        sub = all_px[extreme]
        sub_l = lab_all[extreme, 0]
        order = np.argsort(sub_l if bg_light else -sub_l)
        core = sub[order[: max(10, len(order) // 4)]]
        weights = {c["hex"]: c["share"] * len(px) for c in palette}
        weights[rgb_to_hex(np.median(core, axis=0))] = float(extreme.sum()) * len(px) / len(all_px)
        palette = finalize_palette(weights, max_colors=max_colors, min_share=min_share, merge_threshold=15.0)
    return palette


def _nearest(pixels: np.ndarray, pal_lab: np.ndarray):
    lab = rgb_to_lab(pixels)
    d = ((lab[:, None, :] - pal_lab[None, :, :]) ** 2).sum(axis=2)
    idx = np.argmin(d, axis=1)
    return idx, np.sqrt(d[np.arange(len(idx)), idx])


def flat_rgba(rgb: np.ndarray, mask: np.ndarray, palette: list[dict]) -> np.ndarray:
    """Aplats : chaque pixel proche d'une couleur de la palette la prend ; les pixels de contour (mélanges flous)
    prennent celle de leur voisin le plus proche (évite les liserés de couleurs mélangées). Fond transparent."""
    pal_rgb = np.array([hex_to_rgb(c["hex"]) for c in palette], dtype=np.float64)
    pal_lab = rgb_to_lab(pal_rgb)
    h, w = mask.shape
    labels = -np.ones((h, w), dtype=np.int32)
    conf = confident_pixels(rgb, mask)
    idx, dist = _nearest(rgb[conf], pal_lab)
    labels[conf] = np.where(dist <= 22, idx, -1)  # un « aplat » gris-brun entre deux couleurs n'est pas une couleur du logo
    rest = mask & (labels < 0)
    if rest.any():
        idx, dist = _nearest(rgb[rest], pal_lab)
        idx = np.where(dist <= 12, idx, -1)  # seuls les pixels réellement proches d'une couleur sont étiquetés ici
        labels[rest] = idx
    unknown = mask & (labels < 0)
    for _ in range(14):
        if not unknown.any():
            break
        new = labels.copy()
        for shift in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = np.roll(labels, shift, axis=(0, 1))
            take = unknown & (new < 0) & (neighbor >= 0)
            new[take] = neighbor[take]
        labels = new
        unknown = mask & (labels < 0)
    if unknown.any():
        labels[unknown] = _nearest(rgb[unknown], pal_lab)[0]
    # lissage des étiquettes : supprime les pixels isolés et les dentelures
    lab_img = Image.fromarray(np.where(mask, labels, 0).astype(np.uint8), "L").filter(ImageFilter.ModeFilter(5))
    smoothed = np.asarray(lab_img).astype(np.int32)
    labels = np.where(mask, np.clip(smoothed, 0, len(palette) - 1), labels)
    out = np.zeros((h, w, 4), dtype=np.uint8)
    ys, xs = np.where(mask)
    out[ys, xs, :3] = pal_rgb[labels[ys, xs]].astype(np.uint8)
    out[ys, xs, 3] = 255
    return out


def trace_svg(rgba: np.ndarray) -> str:
    import vtracer
    h, w = rgba.shape[:2]
    cfg = vtracer.Config(clustering="color-cluster", hierarchical="stacked", mode="spline",
                         filter_speckle=6, color_precision=7, layer_difference=8,
                         corner_threshold=60, length_threshold=4.0, max_iterations=10,
                         splice_threshold=45, path_precision=2)
    svg = cfg.convert_pixels(rgba.tobytes(), w, h)
    return _normalize_svg(svg, w, h)


def _normalize_svg(svg: str, w: int, h: int) -> str:
    """Vérifie que le SVG est bien formé, ajoute un viewBox (mise à l'échelle) et retire tout contenu actif."""
    root = ET.fromstring(svg)
    for el in list(root.iter()):
        tag = el.tag.split("}")[-1]
        if tag in ("script", "foreignObject", "image"):
            raise LogoError("SVG inattendu")
    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!--.*?-->\s*", "", svg, flags=re.S)
    if "viewBox" not in svg:
        svg = svg.replace("<svg", f'<svg viewBox="0 0 {w} {h}"', 1)
    ET.fromstring(svg)  # re-validation
    return svg.strip()


def vectorize_image(img: Image.Image) -> dict:
    """Pipeline complet : image -> {svg, png_bytes, palette, bg_hex, warnings}."""
    info = prepare(img)
    palette = build_palette(info["rgb"], info["mask"], info["bg_rgb"])
    if not palette:
        raise LogoError("Aucune couleur exploitable")
    rgba = flat_rgba(info["rgb"], info["mask"], palette)
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, "PNG")
    warnings = []
    try:
        svg = trace_svg(rgba)
    except ImportError:  # vtracer absent : on garde au moins le PNG propre (fond transparent) et la palette
        svg = None
        warnings.append("SVG indisponible : le module vtracer n'est pas installé (pip install vtracer). PNG propre fourni.")
    if min(info["orig_size"]) < MIN_SIDE_WARNING:
        warnings.append("Logo de faible résolution sur la photo : le SVG est approximatif.")
    return {"svg": svg, "png_bytes": buf.getvalue(), "palette": palette, "bg_hex": info["bg_hex"],
            "warnings": warnings}


def palette_from_image(img: Image.Image) -> list[dict]:
    """Couleurs d'un logo (sans vectorisation) : pour un logo trouvé en ligne, par exemple."""
    info = prepare(img)
    return build_palette(info["rgb"], info["mask"], info["bg_rgb"])


def palette_from_svg_text(svg: str) -> list[dict]:
    """Couleurs d'un logo déjà au format SVG : on compte les fill / stroke / stop-color hexadécimaux."""
    counts: dict[str, float] = {}
    for m in re.finditer(r"(?:fill|stroke|stop-color)\s*[:=]\s*[\"']?\s*(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})\b", svg):
        v = m.group(1)
        if len(v) == 4:
            v = "#" + "".join(ch * 2 for ch in v[1:])
        counts[v.upper()] = counts.get(v.upper(), 0) + 1
    return finalize_palette(counts, max_colors=6, min_share=0.02)


def vectorize_file(src: Path, out_dir: Path, stem: str) -> dict:
    """Lit le fichier du logo, écrit <stem>.svg et <stem>_clean.png dans out_dir."""
    with Image.open(src) as im:
        im.load()
        res = vectorize_image(im)
    svg_path, png_path = out_dir / f"{stem}.svg", out_dir / f"{stem}_clean.png"
    if res["svg"]:
        svg_path.write_text(res["svg"], encoding="utf-8")
    png_path.write_bytes(res.pop("png_bytes"))
    res["svg_name"] = svg_path.name if res["svg"] else None
    res["png_name"] = png_path.name
    return res

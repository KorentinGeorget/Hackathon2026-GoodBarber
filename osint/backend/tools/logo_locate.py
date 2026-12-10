"""Où est le logo sur la photo ? Lecture souple des zones données par l'IA + détection sans IA en dernier recours."""
from collections import deque

import numpy as np
from PIL import Image, ImageFilter, ImageOps

Box = tuple[float, float, float, float]  # (x0, y0, x1, y1) en proportions de l'image, 0..1


def parse_box(value, order: str = "yxyx") -> Box | None:
    """Accepte une liste [a, b, c, d] (ou un dict) en proportions 0..1 ou en 0..1000, et renvoie (x0, y0, x1, y1).

    order = ordre des valeurs reçues : "yxyx" ([ymin, xmin, ymax, xmax], convention Gemini) ou "xyxy"."""
    try:
        if isinstance(value, dict):
            keys = [("x0", "xmin", "left"), ("y0", "ymin", "top"), ("x1", "xmax", "right"), ("y1", "ymax", "bottom")]
            vals = [next(float(value[k]) for k in ks if k in value) for ks in keys]
            order = "xyxy"
        else:
            vals = [float(v) for v in value]
            if len(vals) != 4:
                return None
    except (TypeError, ValueError, StopIteration):
        return None
    top = max(vals)
    if top <= 0:
        return None
    scale = 1.0 if top <= 1.0 else 1000.0  # 0..1 ou 0..1000
    if top > 1000:
        return None  # pixels : on ne peut pas les interpréter sans connaître la taille vue par l'IA
    v = [min(1.0, max(0.0, x / scale)) for x in vals]
    x0, y0, x1, y1 = (v[1], v[0], v[3], v[2]) if order == "yxyx" else (v[0], v[1], v[2], v[3])
    if x1 - x0 < 0.02 or y1 - y0 < 0.02:
        return None
    return (x0, y0, x1, y1)


def iou(a: Box, b: Box) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _otsu(values: np.ndarray, bins: int = 64) -> float:
    hist, edges = np.histogram(values, bins=bins, range=(0, float(values.max()) + 1e-6))
    hist = hist.astype(float)
    total, centers = hist.sum(), (edges[:-1] + edges[1:]) / 2
    s_all, w0, s0, best, thr = (hist * centers).sum(), 0.0, 0.0, -1.0, centers[0]
    for i in range(bins):
        w0 += hist[i]
        if w0 == 0 or w0 == total:
            continue
        s0 += hist[i] * centers[i]
        m0, m1 = s0 / w0, (s_all - s0) / (total - w0)
        between = w0 * (total - w0) * (m0 - m1) ** 2
        if between > best:
            best, thr = between, centers[i]
    return float(thr)


def _components(mask: np.ndarray) -> list[np.ndarray]:
    """Composantes connexes (8 voisins) d'un masque petit (~250 px) : liste de tableaux d'indices plats."""
    h, w = mask.shape
    flat = mask.ravel()
    seen = np.zeros(flat.size, dtype=bool)
    comps = []
    for start in np.flatnonzero(flat):
        if seen[start]:
            continue
        seen[start] = True
        q, comp = deque([start]), []
        while q:
            i = q.popleft()
            comp.append(i)
            y, x = divmod(i, w)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w:
                        j = ny * w + nx
                        if flat[j] and not seen[j]:
                            seen[j] = True
                            q.append(j)
        comps.append(np.array(comp))
    return comps


def auto_locate_logo(img: Image.Image) -> Box | None:
    """Sans IA : repère la forme la plus « logo » (compacte, colorée, nette sur le fond) de l'image.
    Moins fiable que l'IA pour un logo noir et blanc : c'est un filet de sécurité."""
    small = ImageOps.exif_transpose(img).convert("RGB")
    small.thumbnail((240, 240))
    rgb = np.asarray(small).astype(np.float64)
    h, w = rgb.shape[:2]
    if min(h, w) < 20:
        return None
    ring = max(2, int(min(h, w) * 0.03))
    border = np.concatenate([rgb[:ring].reshape(-1, 3), rgb[-ring:].reshape(-1, 3),
                             rgb[:, :ring].reshape(-1, 3), rgb[:, -ring:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    dist = np.linalg.norm(rgb - bg, axis=2)
    thr = float(np.clip(_otsu(dist.ravel()) * 0.9, 25, 80))
    mask_img = Image.fromarray(((dist > thr) * 255).astype(np.uint8), "L").filter(ImageFilter.MedianFilter(3))
    raw = np.asarray(mask_img) > 127
    merged = np.asarray(mask_img.filter(ImageFilter.MaxFilter(5))) > 127  # relie les lettres d'un même logo
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)

    # 1) priorité aux aplats franchement colorés (logo sur carte blanche/moquette/bureau gris)
    chroma_raw = np.asarray(Image.fromarray((((sat > 0.35) & (mx > 40)) * 255).astype(np.uint8), "L")
                            .filter(ImageFilter.MedianFilter(3))) > 127
    chroma = np.asarray(Image.fromarray((chroma_raw * 255).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(3))) > 127
    cbest, cscore = None, 0.0
    for comp in _components(chroma):
        ys, xs = np.divmod(comp, w)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        bw, bh = x1 - x0, y1 - y0
        solid = float(chroma_raw[y0:y1, x0:x1].sum())
        frac = solid / (h * w)
        if frac < 0.004 or frac > 0.5 or max(bw / bh, bh / bw) > 4.5 or solid / (bw * bh) < 0.4:
            continue  # un aplat plein (logo), pas un dessin au trait
        touches = x0 <= 0 or y0 <= 0 or x1 >= w or y1 >= h
        score = frac * (0.5 if touches else 1.0)
        if score > cscore:
            cbest, cscore = (float(x0 / w), float(y0 / h), float(x1 / w), float(y1 / h)), score
    if cbest:
        return cbest

    best, best_score = None, 0.0
    for comp in _components(merged):
        ys, xs = np.divmod(comp, w)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        bw, bh = x1 - x0, y1 - y0
        area = float(raw[y0:y1, x0:x1].sum())
        frac = area / (h * w)
        if frac < 0.004 or frac > 0.55:
            continue
        fill = area / (bw * bh)                     # une forme compacte remplit sa boîte
        aspect = max(bw / bh, bh / bw)
        if aspect > 4.5:                            # ligne de texte
            continue
        colour = float(sat[y0:y1, x0:x1][raw[y0:y1, x0:x1]].mean()) if area else 0.0
        score = np.sqrt(frac) * (0.25 + colour) * (0.4 + fill) / (1 + 0.15 * (aspect - 1))
        if score > best_score:
            best, best_score = (float(x0 / w), float(y0 / h), float(x1 / w), float(y1 / h)), score
    return best


def crop_box(img: Image.Image, box: Box, margin: float = 0.06) -> Image.Image:
    """Découpe la zone (proportions 0..1) avec une petite marge : la zone donnée est toujours approximative."""
    w, h = img.size
    x0, y0, x1, y1 = box
    mx, my = (x1 - x0) * margin, (y1 - y0) * margin
    return img.crop((int(max(0.0, x0 - mx) * w), int(max(0.0, y0 - my) * h),
                     int(min(1.0, x1 + mx) * w), int(min(1.0, y1 + my) * h)))

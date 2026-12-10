"""Logo : nettoyage d'une image (photo de carte, logo web...), palette de couleurs et vectorisation en SVG.

Aucune IA générative ici : on isole le logo du fond, on aplatit ses couleurs puis on trace les contours (vtracer).
Le résultat est fidèle à ce qui est visible sur l'image, mais ne peut pas retrouver un détail que la photo ne montre pas.
"""
import io
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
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


def _border_color(rgb: np.ndarray, ring: int) -> np.ndarray:
    """Couleur dominante du pourtour (le « fond »), robuste à un bout de logo ou de bord de carte dans l'image."""
    border = np.concatenate([rgb[:ring].reshape(-1, 3), rgb[-ring:].reshape(-1, 3),
                             rgb[:, :ring].reshape(-1, 3), rgb[:, -ring:].reshape(-1, 3)])
    q = (border // 24).astype(np.int32)
    key = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    vals, counts = np.unique(key, return_counts=True)
    return np.median(border[key == vals[counts.argmax()]], axis=0)


def _background_model(rgb: np.ndarray, bg0: np.ndarray) -> np.ndarray:
    """Fond local (ombres, dégradé de lumière d'une photo) : moyenne lissée des pixels « de fond », par itérations.
    Calculé sur une version réduite (c'est un fond lisse), puis ré-agrandi."""
    h, w = rgb.shape[:2]
    f = max(1, int(max(h, w) / 150))
    small = rgb[::f, ::f].astype(np.float32)
    sigma = 0.08 * max(small.shape[:2])
    w_ = (np.linalg.norm(small - bg0, axis=2) < 70).astype(np.float32)
    est = np.broadcast_to(bg0, small.shape).astype(np.float32)
    for thr in (70, 45, 36):
        ws = ndi.gaussian_filter(w_, sigma, mode="nearest")
        num = np.stack([ndi.gaussian_filter(small[..., c] * w_, sigma, mode="nearest") for c in range(3)], -1)
        est = np.where((ws > 0.02)[..., None], num / np.maximum(ws, 1e-6)[..., None], bg0).astype(np.float32)
        w_ = (np.linalg.norm(small - est, axis=2) < thr).astype(np.float32)
    zy, zx = h / est.shape[0], w / est.shape[1]
    big = np.stack([ndi.zoom(est[..., c], (zy, zx), order=1, mode="nearest") for c in range(3)], -1)
    return big[:h, :w] if big.shape[0] >= h and big.shape[1] >= w else np.pad(
        big, ((0, h - big.shape[0]), (0, w - big.shape[1]), (0, 0)), mode="edge")


def _select_logo(mask: np.ndarray) -> tuple[np.ndarray, bool]:
    """Garde le logo : la plus grosse forme + ses voisines proches. Écarte le texte voisin, les bords de carte ou de table
    qui touchent le cadre. Retourne (masque, le logo touche-t-il le bord du cadre ?)."""
    h, w = mask.shape
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    if n == 0:
        return mask, False
    idx = np.arange(1, n + 1)
    areas = np.asarray(ndi.sum(mask, lab, idx))
    edge = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    touch = np.bincount(edge, minlength=n + 1)[1:] / float(2 * (h + w))
    band = max(2, int(0.012 * min(h, w)))        # un morceau « coupé par le cadre » frôle le bord sans forcément le toucher
    in_band = np.zeros((h, w), dtype=bool)
    in_band[:band], in_band[-band:], in_band[:, :band], in_band[:, -band:] = True, True, True, True
    near_edge = np.bincount(lab[in_band], minlength=n + 1)[1:] > 0
    min_area = 0.0003 * h * w
    clutter = touch > 0.22                       # un long bord de carte / de table, pas un logo
    ok = (areas >= min_area) & ~clutter
    if not ok.any():
        ok = areas >= min_area
    if not ok.any():
        return mask, False
    main = idx[np.argmax(np.where(ok, areas, -1))]
    keep = {int(main)}
    ys, xs = np.where(lab == main)
    diag = float(np.hypot(ys.max() - ys.min(), xs.max() - xs.min()))
    gap = max(4.0, 0.07 * diag, 0.03 * max(h, w))
    near = ndi.distance_transform_edt(lab != main) <= gap
    min_keep = max(0.00004 * h * w, 0.0002 * areas[main - 1])    # poussières exclues, points de « i » conservés
    small = []
    for i in idx:
        if int(i) == int(main) or areas[i - 1] < min_keep or clutter[i - 1]:
            continue
        if near_edge[i - 1]:
            # une forme coupée par le cadre est le plus souvent le texte voisin : on ne la garde que collée au logo
            if (near & (lab == i)).any() and areas[i - 1] >= 0.15 * areas[main - 1]:
                keep.add(int(i))
        elif areas[i - 1] < 0.02 * areas[main - 1]:
            small.append(int(i))     # petit élément : gardé seulement s'il est proche du logo (point, apostrophe, accent...)
        else:
            keep.add(int(i))         # nom de marque, slogan, éléments du logo : tout ce qui est entier dans le cadre
    for _ in range(8):
        if not small:
            break
        close = ndi.distance_transform_edt(~np.isin(lab, list(keep))) <= gap
        added = [i for i in small if close[lab == i].any()]
        if not added:
            break
        keep.update(added)
        small = [i for i in small if i not in added]
    if small:   # un mot (lettres isolées mais groupées) est un élément du logo si, ensemble, elles pèsent assez
        sm = np.isin(lab, small)
        grp, ng = ndi.label(ndi.binary_dilation(sm, iterations=max(2, int(gap / 2))), structure=np.ones((3, 3)))
        for g in range(1, ng + 1):
            members = [i for i in small if (grp[lab == i] == g).any()]
            if members and sum(areas[i - 1] for i in members) >= 0.02 * areas[main - 1]:
                keep.update(members)
    out = np.isin(lab, list(keep))
    return out, bool(touch[main - 1] > 0)


def _axis_alignment(gray: np.ndarray) -> tuple[float, float]:
    """Angle (degrés, -45..45) des contours par rapport aux axes, et confiance 0..1 (1 = tout est droit)."""
    g = ndi.gaussian_filter(gray, 1.2)
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    sel = mag > 0.25 * mag.max()
    if sel.sum() < 50:
        return 0.0, 0.0
    z = (mag[sel] * np.exp(4j * np.arctan2(gy[sel], gx[sel]))).sum()
    return float(np.degrees(np.angle(z) / 4)), float(abs(z) / mag[sel].sum())


def _deskew(rgb: np.ndarray, mask: np.ndarray, bg: np.ndarray):
    """Redresse un logo photographié de travers (carte penchée) si ses contours sont franchement droits."""
    gray = rgb @ np.array([0.299, 0.587, 0.114])
    ang, conf = _axis_alignment(gray)
    if conf < 0.3 or not (0.4 <= abs(ang) <= 15):
        return rgb, mask, 0.0
    best = None
    for a in (ang, -ang):
        r = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).rotate(a, resample=Image.BICUBIC, expand=True,
                                                                     fillcolor=tuple(int(v) for v in bg))
        m = Image.fromarray((mask * 255).astype(np.uint8)).rotate(a, resample=Image.BILINEAR, expand=True, fillcolor=0)
        rr, mm = np.asarray(r).astype(np.float64), np.asarray(m) > 127
        resid = abs(_axis_alignment(rr @ np.array([0.299, 0.587, 0.114]))[0])
        if best is None or resid < best[0]:
            best = (resid, rr, mm, a)
    if best[0] > 0.5 * abs(ang):   # la rotation n'a pas rapproché les contours des axes : on laisse tel quel
        return rgb, mask, 0.0
    return best[1], best[2], float(best[3])


def _disk(r: int) -> np.ndarray:
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return (x * x + y * y) <= r * r



def _trim_halo(mask: np.ndarray, dist: np.ndarray, r: int) -> np.ndarray:
    """Le flou d'une photo laisse un liseré de pixels « mi-fond, mi-logo » autour des formes. On place le bord du logo à
    mi-chemin du contraste LOCAL (une face sombre et une face vive n'ont pas le même contraste avec le fond)."""
    interior = ndi.binary_erosion(mask, iterations=r)
    if not interior.any():
        return mask
    sig = 1.5 * r
    den = ndi.gaussian_filter(interior.astype(np.float32), sig)
    num = ndi.gaussian_filter((dist * interior).astype(np.float32), sig)
    plateau = np.where(den > 0.02, num / np.maximum(den, 1e-6), 0.0)
    edge = mask & ~interior
    smooth = ndi.gaussian_filter(dist, 2.2)      # le bord des grandes formes est décidé sur un contraste lissé : pas d'ondulations
    return interior | (edge & (smooth >= 0.5 * plateau))


def _extra_backgrounds(rgb: np.ndarray, ring: int, main: np.ndarray) -> list[np.ndarray]:
    """Autres « fonds » visibles sur le pourtour (bandeau sombre d'une carte, table, tapis...) : une couleur qui occupe
    une part notable d'au moins deux côtés de l'image n'est pas le logo."""
    sides = [rgb[:ring].reshape(-1, 3), rgb[-ring:].reshape(-1, 3), rgb[:, :ring].reshape(-1, 3), rgb[:, -ring:].reshape(-1, 3)]
    remaining = np.concatenate(sides)
    total = len(remaining)
    remaining = remaining[np.linalg.norm(remaining - main, axis=1) > 45]
    found = []
    for _ in range(2):
        if len(remaining) < 0.07 * total:
            break
        q = (remaining // 24).astype(np.int32)
        key = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
        vals, counts = np.unique(key, return_counts=True)
        color = np.median(remaining[key == vals[counts.argmax()]], axis=0)
        near = np.linalg.norm(remaining - color, axis=1) < 45
        remaining = remaining[~near]
        if sum(1 for sd in sides if (np.linalg.norm(sd - color, axis=1) < 45).mean() >= 0.12) >= 2:
            found.append(color)
    return found


def _fill_light_holes(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Lettres blanches « en réserve » dans un aplat coloré (GH blanc sur rouge) : on les garde blanches au lieu de
    les laisser transparentes. Les contre-formes de lettres noires et l'intérieur d'un contour restent transparents."""
    holes = ndi.binary_fill_holes(mask) & ~mask
    if not holes.any():
        return mask
    ys, xs = np.where(mask)
    bbox_area = (ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1)
    lab_h, n = ndi.label(holes)
    out = mask.copy()
    for i in range(1, n + 1):
        comp = lab_h == i
        if comp.sum() > 0.06 * bbox_area or comp.sum() < 12:
            continue
        hy, hx = np.where(comp)
        if comp.sum() < 0.25 * (hy.max() - hy.min() + 1) * (hx.max() - hx.min() + 1):
            continue                          # un anneau fin (liseré blanc) n'est pas une lettre : il reste transparent
        lab = rgb_to_lab(rgb[comp].mean(axis=0))
        if lab[0] < 82 or np.hypot(lab[1], lab[2]) > 18:
            continue
        ring = ndi.binary_dilation(comp, iterations=4) & mask
        if ring.sum() < 20:
            continue
        rl = rgb_to_lab(rgb[ring])
        if np.median(np.hypot(rl[:, 1], rl[:, 2])) > 28:
            out |= comp
    return out


def prepare(img: Image.Image) -> dict:
    """Image -> logo isolé : masque, couleur de fond, version recadrée, redressée et à l'éclairage uniformisé."""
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
    touches, deskew = False, 0.0

    if has_alpha:
        bg, mask, bg_hex = np.array([255.0, 255.0, 255.0]), alpha > 128, None
    else:
        ring = max(2, int(min(h, w) * 0.02))
        bg0 = _border_color(rgb, ring)
        est = _background_model(rgb, bg0)
        ref = np.median(est.reshape(-1, 3), axis=0)
        gain = np.clip(ref / np.maximum(est, 8.0), 0.6, 1.8)   # uniformise l'éclairage : ombre ou reflet sur la carte
        rgb = np.clip(rgb * gain, 0, 255)
        bg = ref
        lab_img = rgb_to_lab(rgb.reshape(-1, 3)).reshape(h, w, 3)
        pix_chroma = np.hypot(lab_img[..., 1], lab_img[..., 2])

        def _d(color):
            c = rgb_to_lab(np.asarray(color, dtype=np.float64))
            if np.hypot(c[1], c[2]) < 10:
                # fond neutre (blanc, gris, noir) : tout pixel un peu coloré s'en distingue nettement, même très sombre
                # (un bordeaux foncé n'est pas un gris foncé) ; le grain de l'image reste sous le seuil
                return np.hypot(0.6 * (lab_img[..., 0] - c[0]), 4.0 * np.maximum(pix_chroma - 6.0, 0.0))
            return np.linalg.norm(lab_img - c, axis=2)

        dist = _d(bg)
        for extra in _extra_backgrounds(rgb, ring, ref):       # plusieurs fonds : bandeau sombre, table, tapis...
            dist = np.minimum(dist, _d(extra))
        dist = ndi.gaussian_filter(dist, 1.6)                   # grain de la photo : on décide sur une version lissée
        thr = float(np.clip(_otsu(dist.ravel()) * 0.45, 20, 36))
        # seuil à deux niveaux : un pixel « un peu différent du fond » est gardé s'il touche une zone nettement différente
        strong, weak = dist > thr, dist > max(14.0, thr * 0.6)
        mask = ndi.binary_propagation(strong, mask=weak)
        mask = _trim_halo(mask, dist, max(4, int(0.014 * max(h, w))))
        k = max(2, int(0.004 * max(h, w)))
        mask = ndi.binary_closing(np.pad(mask, k + 1), structure=np.ones((3, 3)), iterations=k)[k + 1:-(k + 1), k + 1:-(k + 1)]
        mask = ndi.gaussian_filter(mask.astype(np.float32), 0.9) > 0.5
        if mask.mean() < 0.004:
            raise LogoError("Aucun logo distinct du fond n'a été détecté")
        mask, touches = _select_logo(mask)
        mask = _fill_light_holes(rgb, mask)
        bg_hex = rgb_to_hex(bg)
    area = mask.mean()
    if area < 0.004:
        raise LogoError("Aucun logo distinct du fond n'a été détecté")
    if area > 0.985:
        raise LogoError("Le fond n'a pas pu être séparé du logo")
    if not has_alpha:
        rgb, mask, deskew = _deskew(rgb, mask, bg)
        h, w = mask.shape

    ys, xs = np.where(mask)
    pad = int(max(ys.max() - ys.min(), xs.max() - xs.min()) * 0.04) + 2
    y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad + 1)
    return {"rgb": rgb[y0:y1, x0:x1], "mask": mask[y0:y1, x0:x1], "bg_hex": bg_hex,
            "bg_rgb": bg.copy(), "orig_size": (orig_w, orig_h), "touches_border": touches, "deskew": deskew}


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


def _dominant_colors(px: np.ndarray, max_colors: int = 10, radius: float = 26.0) -> dict[str, float]:
    """Couleurs dominantes = pics de densité de l'histogramme des pixels « sûrs ». Un aplat forme un pic net ;
    un mélange flou entre deux couleurs est étalé et ne forme pas de pic : il n'est donc pas pris pour une couleur."""
    px = px.astype(np.float64)
    weights: dict[str, float] = {}
    total = len(px)
    remaining = px
    for _ in range(max_colors):
        if len(remaining) < 0.008 * total or len(remaining) < 20:
            break
        q = (remaining // 16).astype(np.int64)
        key = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
        grid = np.bincount(key, minlength=4096).reshape(16, 16, 16).astype(np.float64)
        grid = ndi.uniform_filter(grid, size=3, mode="constant") * 27
        cell = np.unravel_index(np.argmax(grid), grid.shape)
        around = (np.abs(q - np.array(cell)) <= 1).all(axis=1)
        if not around.any():
            break
        center = remaining[around].mean(axis=0)
        for _ in range(5):                       # recentrage (mean-shift)
            near = np.linalg.norm(remaining - center, axis=1) < radius
            if not near.any():
                break
            center = remaining[near].mean(axis=0)
        near = np.linalg.norm(remaining - center, axis=1) < radius
        if near.sum() < 1:
            break
        hx = rgb_to_hex(np.median(remaining[near], axis=0))
        shell = np.linalg.norm(remaining - center, axis=1) < radius * 1.8   # la « queue » floue d'un aplat lui appartient
        weights[hx] = weights.get(hx, 0.0) + float(near.sum())
        remaining = remaining[~shell]
    return weights


def _raw_palette(rgb: np.ndarray, mask: np.ndarray, bg_rgb: np.ndarray, max_colors: int = 6,
                 min_share: float = 0.008) -> list[dict]:
    """Couleurs du logo, de la plus utilisée à la moins utilisée (hors fond).

    1) on cherche les couleurs dans les pixels « sûrs » (aplats, loin des contours flous) ;
    2) on récupère ensuite une couleur plus sombre (ou plus claire sur fond sombre) que toutes les autres si des
       pixels en témoignent : typiquement un texte fin dont tous les pixels sont un peu flous."""
    conf = confident_pixels(rgb, mask)
    px = rgb[conf]
    if len(px) > 60000:
        px = px[np.random.default_rng(0).choice(len(px), 60000, replace=False)]
    weights = _dominant_colors(px)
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


def drop_blends(palette: list[dict], bg_rgb: np.ndarray) -> list[dict]:
    """Retire les « fausses couleurs » : un gris-brun entre un bleu et un orange n'est que le flou de leur frontière.
    Une couleur située sur le segment entre deux autres (ou entre une autre et le fond) est supprimée."""
    if len(palette) < 2:
        return palette
    labs = {c["hex"]: rgb_to_lab(np.array(hex_to_rgb(c["hex"]), dtype=np.float64)) for c in palette}
    bg_lab = rgb_to_lab(np.asarray(bg_rgb, dtype=np.float64))
    drop = set()
    for c in sorted(palette, key=lambda c: c["share"]):
        if c["share"] > 0.22:
            continue
        p = labs[c["hex"]]
        others = [labs[o["hex"]] for o in palette if o["hex"] != c["hex"] and o["hex"] not in drop and o["share"] >= c["share"]]
        ends = others + [bg_lab]
        for i in range(len(ends)):
            for j in range(i + 1, len(ends)):
                a, b = ends[i], ends[j]
                ab = b - a
                n2 = float(ab @ ab)
                if n2 < 1:
                    continue
                t = float((p - a) @ ab) / n2
                if 0.08 < t < 0.92 and np.linalg.norm(p - (a + t * ab)) < 9.0:
                    drop.add(c["hex"])
                    break
            if c["hex"] in drop:
                break
    if not drop:
        return palette
    weights = {c["hex"]: c["share"] for c in palette if c["hex"] not in drop}
    for c in palette:
        if c["hex"] in drop and weights:   # sa part va à la couleur restante la plus proche
            near = min(weights, key=lambda h: float(np.linalg.norm(labs[h] - labs[c["hex"]])))
            weights[near] += c["share"]
    return finalize_palette(weights, max_colors=6, min_share=0.0, merge_threshold=1.0)


def build_palette(rgb: np.ndarray, mask: np.ndarray, bg_rgb: np.ndarray, max_colors: int = 6,
                  min_share: float = 0.008) -> list[dict]:
    return drop_blends(_raw_palette(rgb, mask, bg_rgb, max_colors, min_share), bg_rgb)


def _nearest(pixels: np.ndarray, pal_lab: np.ndarray):
    lab = rgb_to_lab(pixels)
    d = ((lab[:, None, :] - pal_lab[None, :, :]) ** 2).sum(axis=2)
    idx = np.argmin(d, axis=1)
    return idx, np.sqrt(d[np.arange(len(idx)), idx])


def flat_labels(rgb: np.ndarray, mask: np.ndarray, palette: list[dict]) -> np.ndarray:
    """Aplats : chaque pixel du logo prend la couleur de la palette la plus proche, d'après une image légèrement lissée.
    Une frontière entre deux couleurs suit ainsi la ligne « à mi-chemin » du dégradé flou de la photo : elle est
    régulière (contrairement à une frontière décidée pixel par pixel, qui tremble). Fond transparent (-1)."""
    pal_rgb = np.array([hex_to_rgb(c["hex"]) for c in palette], dtype=np.float64)
    pal_lab = rgb_to_lab(pal_rgb)
    h, w = mask.shape
    sm = np.stack([ndi.gaussian_filter(rgb[..., c], 1.6, mode="nearest") for c in range(3)], -1)
    ys, xs = np.where(mask)
    idx, dist = _nearest(sm[ys, xs], pal_lab)
    nearest = -np.ones((h, w), dtype=np.int32)
    nearest[ys, xs] = idx
    seed = np.zeros((h, w), dtype=bool)
    seed[ys, xs] = dist <= 16.0                 # pixels qui ont vraiment la couleur d'un aplat
    if seed.sum() < 50:
        seed[ys, xs] = True
    # Les pixels « entre deux couleurs » (flou des frontières) prennent la couleur de l'aplat le plus proche :
    # la frontière tombe au milieu du flou, sans liseré de couleur intermédiaire.
    _, (iy, ix) = ndi.distance_transform_edt(~seed, return_indices=True)
    labels = np.where(mask, nearest[iy, ix], -1).astype(np.int32)
    return labels


def labels_to_rgba(labels: np.ndarray, palette: list[dict]) -> np.ndarray:
    pal_rgb = np.array([hex_to_rgb(c["hex"]) for c in palette], dtype=np.float64)
    mask = labels >= 0
    h, w = labels.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    ys, xs = np.where(mask)
    out[ys, xs, :3] = pal_rgb[labels[ys, xs]].astype(np.uint8)
    out[ys, xs, 3] = 255
    return out


def trace_geometric(labels: np.ndarray, palette: list[dict]) -> str:
    from .logo_trace import trace_labels
    return _normalize_svg(trace_labels(labels, [c["hex"] for c in palette]), 1, 1)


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
    labels = flat_labels(info["rgb"], info["mask"], palette)
    try:
        from .logo_trace import render_rgba
        rgba_png = render_rgba(labels, [c["hex"] for c in palette])
    except Exception:  # noqa: BLE001
        rgba_png = None
    rgba = labels_to_rgba(labels, palette)
    if rgba_png is None:
        rgba_png = rgba
    buf = io.BytesIO()
    Image.fromarray(rgba_png, "RGBA").save(buf, "PNG")
    warnings = []
    svg = None
    try:  # tracé géométrique (potrace) : droites nettes et courbes lisses
        svg = trace_geometric(labels, palette)
    except ImportError:
        try:  # repli : vtracer (moins net)
            svg = trace_svg(rgba)
            warnings.append("Tracé de secours utilisé (module potracer absent : pip install potracer).")
        except ImportError:
            warnings.append("SVG indisponible : modules potracer / vtracer absents (pip install potracer). PNG propre fourni.")
    except Exception as e:  # noqa: BLE001
        warnings.append(f"Tracé géométrique impossible ({type(e).__name__}) : PNG propre fourni.")
    if info.get("deskew"):
        warnings.append(f"Logo redressé de {abs(info['deskew']):.1f}°.")
    if info.get("touches_border"):
        warnings.append("Le logo touche le bord de la zone : il est peut-être coupé, élargis un peu la sélection.")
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

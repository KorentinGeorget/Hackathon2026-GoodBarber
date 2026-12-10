"""Petits outils de couleur : conversions, fusion de teintes proches, rôles (primaire, secondaire...)."""
import colorsys
import re

import numpy as np

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


def rgb_to_hex(rgb) -> str:
    r, g, b = (int(max(0, min(255, round(float(v))))) for v in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    m = _HEX_RE.match(h.strip())
    if not m:
        raise ValueError(f"couleur invalide : {h}")
    v = m.group(1)
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def rgb_to_lab(rgb) -> np.ndarray:
    """sRGB (0-255) -> CIELAB (D65). Accepte un tableau (..., 3)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def delta_e(rgb1, rgb2) -> float:
    return float(np.linalg.norm(rgb_to_lab(rgb1) - rgb_to_lab(rgb2)))


def is_neutral(rgb) -> bool:
    """Blanc, noir, gris : pas une « couleur de marque » à proprement parler."""
    h, s, v = colorsys.rgb_to_hsv(*(float(x) / 255 for x in rgb))
    return s < 0.18 or v < 0.14 or (v > 0.93 and s < 0.12)


def merge_close(weights: dict[str, float], threshold: float = 10.0) -> dict[str, float]:
    """Fusionne les couleurs proches (ΔE < seuil). La couleur la plus lourde garde sa valeur exacte."""
    items = sorted(weights.items(), key=lambda kv: -kv[1])
    kept: list[list] = []  # [hex, weight]
    for hx, w in items:
        for k in kept:
            if delta_e(hex_to_rgb(hx), hex_to_rgb(k[0])) < threshold:
                k[1] += w
                break
        else:
            kept.append([hx, w])
    return {hx: w for hx, w in kept}


def finalize_palette(weights: dict[str, float], max_colors: int, min_share: float, merge_threshold: float = 10.0) -> list[dict]:
    """Poids bruts -> liste triée [{hex, share, role}] avec parts normalisées (somme = 1)."""
    clean: dict[str, float] = {}
    for k, v in weights.items():
        if v > 0:
            clean[k.upper()] = clean.get(k.upper(), 0) + v
    weights = clean
    if not weights:
        return []
    merged = merge_close(weights, merge_threshold)
    total = sum(merged.values())
    ranked = [(hx, w / total) for hx, w in sorted(merged.items(), key=lambda kv: -kv[1])]
    ranked = [(hx, s) for hx, s in ranked if s >= min_share][:max_colors] or ranked[:1]
    total = sum(s for _, s in ranked)
    out, chroma_rank = [], 0
    for hx, s in ranked:
        if is_neutral(hex_to_rgb(hx)):
            role = "neutral"
        else:
            role = ["primary", "secondary"][chroma_rank] if chroma_rank < 2 else "accent"
            chroma_rank += 1
        out.append({"hex": hx, "share": round(s / total, 3), "role": role})
    return out

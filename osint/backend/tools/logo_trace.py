"""Tracé géométrique d'un logo : des aplats de couleur -> un SVG propre (droites nettes, courbes lisses).

Principe (comme un graphiste qui redessine) :
  1. chaque couleur devient un masque, adouci puis agrandi pour retrouver des contours « sub-pixel » (plus de marches d'escalier) ;
  2. les couleurs sont empilées (la plus grande dessous, les autres par-dessus) : aucun interstice entre deux couleurs ;
  3. chaque masque est tracé avec potrace (polygone optimal -> coins nets + courbes de Bézier lisses) ;
  4. les segments presque droits deviennent de vraies droites, et celles presque horizontales/verticales sont redressées.
"""
import numpy as np
from scipy import ndimage as ndi

TARGET = 800
SIGMA_REL = 0.0022  # plus grand côté du canevas de tracé (px)


def _soft_label_map(labels: np.ndarray, k: int, sigma: float, factor: float) -> np.ndarray:
    """labels (h,w) avec -1 = transparent -> carte d'étiquettes adoucie et agrandie (0..k-1, k = transparent)."""
    best, arg = None, None
    for c in list(range(k)) + [-1]:
        g = ndi.gaussian_filter((labels == c).astype(np.float32), sigma, mode="nearest")
        if factor != 1:
            g = ndi.zoom(g, factor, order=1, mode="nearest")
        if best is None:
            best, arg = g, np.full(g.shape, c if c >= 0 else k, dtype=np.int16)
        else:
            better = g > best
            best = np.where(better, g, best)
            arg = np.where(better, c if c >= 0 else k, arg)
    return arg


def _fmt(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def _dp(points: list, tol: float) -> list:
    """Douglas-Peucker : ne garde que les sommets qui s'écartent de plus de `tol` de la droite qui les relie."""
    if len(points) < 3:
        return points
    a, b = np.asarray(points[0], dtype=float), np.asarray(points[-1], dtype=float)
    ab = b - a
    n = float(np.hypot(*ab))
    pts = np.asarray(points[1:-1], dtype=float)
    d = np.hypot(*(pts - a).T) if n < 1e-9 else np.abs(ab[0] * (pts[:, 1] - a[1]) - ab[1] * (pts[:, 0] - a[0])) / n
    i = int(np.argmax(d))
    if d[i] <= tol:
        return [points[0], points[-1]]
    left = _dp(points[: i + 2], tol)
    right = _dp(points[i + 1:], tol)
    return left[:-1] + right


def _greedy_merge(pts: list, base_tol: float) -> list:
    """Fusionne de proche en proche les sommets quasi alignés : on prolonge une droite tant que tous les sommets
    qu'elle enjambe restent à moins de ~2 % de sa longueur (plafonné) : un bord ondulé devient droit, un coin reste un coin."""
    n = len(pts)
    out, i = [pts[0]], 0
    while i < n - 1:
        best = i + 1
        for j in range(i + 2, n):
            ax, ay = pts[i]
            bx, by = pts[j]
            L = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
            if L < 1e-6:
                break
            tol = min(base_tol, 0.03 * L)
            d = [((bx - ax) * (pts[k][1] - ay) - (by - ay) * (pts[k][0] - ax)) / L for k in range(i + 1, j)]
            ok = all(abs(v) <= tol for v in d)
            # un arc régulier (tous les écarts du même côté) est une courbe, pas un bord ondulé : on ne l'aplatit pas
            if ok and len(d) >= 1 and (all(v > 0 for v in d) or all(v < 0 for v in d)) and max(abs(v) for v in d) > 1.5:
                ok = False
            if not ok:
                break
            best = j
        out.append(pts[best])
        i = best
    return out


def _straighten_runs(segs: list, start: tuple, base_tol: float) -> list:
    """Une suite de droites presque alignées (bord ondulé par le grain de la photo) devient UNE droite."""
    out, run, cur, run_start = [], [], start, start

    def flush():
        nonlocal run
        if run:
            pts = [run_start] + [r[1] for r in run]
            for q in _greedy_merge(pts, base_tol * 1.4)[1:]:
                out.append(["L", q])
            run = []
    for sg in segs:
        if sg[0] == "L":
            if not run:
                run_start = cur
            run.append(sg)
        else:
            flush()
            out.append(sg)
        cur = sg[-1]
    flush()
    return out


def _curve_to_path(curve, straight_tol: float, snap: float) -> str:
    pts = []  # liste de segments : ("L", (x, y)) ou ("C", (c1, c2, end))
    p0 = (curve.start_point.x, curve.start_point.y)
    cur = p0
    segs = []
    for s in curve.segments:
        end = (s.end_point.x, s.end_point.y)
        if s.is_corner:
            c = (s.c.x, s.c.y)
            segs.append(["L", c])
            segs.append(["L", end])
        else:
            c1, c2 = (s.c1.x, s.c1.y), (s.c2.x, s.c2.y)
            segs.append(["C", c1, c2, end])
    # courbes presque droites -> droites
    out, cur = [], p0
    for s in segs:
        if s[0] == "C":
            c1, c2, end = s[1], s[2], s[3]
            dx, dy = end[0] - cur[0], end[1] - cur[1]
            L = (dx * dx + dy * dy) ** 0.5
            if L > 1e-6:
                d1 = abs((c1[0] - cur[0]) * dy - (c1[1] - cur[1]) * dx) / L
                d2 = abs((c2[0] - cur[0]) * dy - (c2[1] - cur[1]) * dx) / L
                if max(d1, d2) <= min(straight_tol, 0.02 * L):
                    s = ["L", end]
        out.append(s)
        cur = s[-1]
    out = _straighten_runs(out, p0, straight_tol)
    # redressement des droites presque horizontales / verticales (sauf la dernière : elle referme la forme)
    cur = p0
    for i, s in enumerate(out):
        end = s[-1]
        if s[0] == "L" and i < len(out) - 1:
            dx, dy = end[0] - cur[0], end[1] - cur[1]
            L = (dx * dx + dy * dy) ** 0.5
            if L > 4:
                if abs(dx) <= snap * L and abs(dy) > abs(dx):
                    end = (cur[0], end[1])
                elif abs(dy) <= snap * L and abs(dx) > abs(dy):
                    end = (end[0], cur[1])
                s[-1] = end
        cur = s[-1]
    d = [f"M{_fmt(p0[0])} {_fmt(p0[1])}"]
    cur = p0
    for s in out:
        if s[0] == "L":
            if abs(s[1][0] - cur[0]) < 0.05 and abs(s[1][1] - cur[1]) < 0.05:
                continue
            d.append(f"L{_fmt(s[1][0])} {_fmt(s[1][1])}")
        else:
            d.append(f"C{_fmt(s[1][0])} {_fmt(s[1][1])} {_fmt(s[2][0])} {_fmt(s[2][1])} {_fmt(s[3][0])} {_fmt(s[3][1])}")
        cur = s[-1]
    d.append("Z")
    return "".join(d)


def _mask_to_path(mask: np.ndarray, turdsize: int, alphamax: float, opttol: float, straight_tol: float, snap: float) -> str:
    import potrace
    bm = potrace.Bitmap(~mask)  # potracer inverse la polarité : on lui donne le négatif pour tracer le « plein »
    plist = bm.trace(turdsize=turdsize, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY, alphamax=alphamax,
                     opticurve=True, opttolerance=opttol)
    return "".join(_curve_to_path(c, straight_tol, snap) for c in plist)


def render_rgba(labels: np.ndarray, colors_hex: list[str], target: int = TARGET) -> np.ndarray:
    """PNG propre : même carte lissée que le SVG (aplats nets, sans moucheture)."""
    h, w = labels.shape
    k = len(colors_hex)
    factor = max(1.0, min(4.0, target / max(h, w)))
    big = _soft_label_map(labels, k, max(1.4, SIGMA_REL * max(h, w)), factor)
    pal = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in colors_hex] + [[0, 0, 0]], dtype=np.uint8)
    out = np.zeros(big.shape + (4,), dtype=np.uint8)
    out[..., :3] = pal[big]
    out[..., 3] = np.where(big < k, 255, 0)
    return out


def trace_labels(labels: np.ndarray, colors_hex: list[str], target: int = TARGET) -> str:
    """labels : (h,w) entiers (-1 = transparent), colors_hex[i] = couleur de l'étiquette i. Retourne le SVG."""
    h, w = labels.shape
    k = len(colors_hex)
    factor = max(1.0, min(4.0, target / max(h, w)))
    sigma = max(1.4, SIGMA_REL * max(h, w))
    big = _soft_label_map(labels, k, sigma, factor)
    H, W = big.shape
    areas = [(int((big == c).sum()), c) for c in range(k)]
    order = [c for a, c in sorted(areas, reverse=True) if a > 0]
    turd = max(3, int(0.00002 * H * W))
    parts = []
    for i, c in enumerate(order):
        layer = np.isin(big, order[i:])  # cette couleur + toutes celles posées par-dessus : pas d'interstice
        d = _mask_to_path(layer, turd, alphamax=1.0, opttol=1.0, straight_tol=0.0055 * max(H, W) + 0.5, snap=0.015)
        if d:
            parts.append(f'<path fill="{colors_hex[c]}" fill-rule="evenodd" d="{d}"/>')
    if not parts:
        raise ValueError("aucun contour")
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">' + "".join(parts) + "</svg>"

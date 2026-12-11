from __future__ import annotations

from app.schemas.app_blueprint import (
    CategoryCompleteness,
    ColorPalette6,
    CompletenessScore,
)
from app.schemas.osint import (
    ContradictionItem,
    ContradictionOption,
    FactCategory,
    InterviewQuestion,
    OsintBundle,
)

CATEGORY_LABELS: dict[FactCategory, str] = {
    "identity": "Identité",
    "contact": "Coordonnées",
    "services": "Services & Offre",
    "communication": "Communication",
    "media": "Médias & Identité visuelle",
}

EXPECTED_FIELDS_PER_CATEGORY: dict[FactCategory, int] = {
    "identity": 2,
    "contact": 3,
    "services": 2,
    "communication": 1,
    "media": 1,
}


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        return (28, 42, 57)
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def relative_luminance(hex_color: str) -> float:
    """Exact WCAG 2.1 relative luminance."""
    r, g, b = _hex_to_rgb(hex_color)

    def _channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def compute_wcag_contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Exact WCAG 2.1 contrast ratio between 1.0 and 21.0."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def ensure_wcag_aa(fg_hex: str, bg_hex: str, target_ratio: float = 4.6) -> tuple[str, float]:
    """Darken fg_hex iteratively until contrast against bg_hex meets target_ratio (>= 4.5:1)."""
    ratio = compute_wcag_contrast_ratio(fg_hex, bg_hex)
    if ratio >= target_ratio:
        return fg_hex.upper(), ratio

    r, g, b = _hex_to_rgb(fg_hex)
    for _ in range(40):
        r = int(r * 0.90)
        g = int(g * 0.90)
        b = int(b * 0.90)
        candidate = _rgb_to_hex(r, g, b)
        ratio = compute_wcag_contrast_ratio(candidate, bg_hex)
        if ratio >= target_ratio:
            return candidate, ratio
    return "#1C2A39", compute_wcag_contrast_ratio("#1C2A39", bg_hex)


def compute_completeness(bundle: OsintBundle) -> CompletenessScore:
    """Compute completeness score per category (coverage) distinct from reliability score (source trust)."""
    categories: list[CategoryCompleteness] = []
    total_expected = 0
    total_collected = 0

    for cat, label in CATEGORY_LABELS.items():
        cat_facts = [f for f in bundle.facts if f.category == cat]
        valid_facts = [f for f in cat_facts if f.status in ("verified", "conflicting") and f.value.strip()]
        expected = EXPECTED_FIELDS_PER_CATEGORY[cat]
        collected_count = min(len(valid_facts), expected)
        missing_count = max(0, expected - collected_count)
        score = int(round((collected_count / expected) * 100)) if expected > 0 else 100
        categories.append(
            CategoryCompleteness(
                category=cat,
                label=label,
                score=score,
                collected_count=collected_count,
                missing_count=missing_count,
            )
        )
        total_expected += expected
        total_collected += collected_count

    overall_score = int(round((total_collected / max(1, total_expected)) * 100))

    # Reliability score depends on fact confidence and absence of unresolved conflicts
    if bundle.facts:
        avg_conf = sum(f.confidence for f in bundle.facts) / len(bundle.facts)
        conflict_penalty = sum(1 for f in bundle.facts if f.status == "conflicting") * 7
        missing_penalty = sum(1 for f in bundle.facts if f.status == "missing") * 4
        reliability_score = max(25, min(100, int(round(avg_conf * 100)) - conflict_penalty - missing_penalty))
    else:
        reliability_score = 40

    return CompletenessScore(
        overall_score=overall_score,
        reliability_score=reliability_score,
        categories=categories,
    )


def detect_contradictions(bundle: OsintBundle) -> list[ContradictionItem]:
    """Detect conflicting facts across sources (e.g. website vs Google Business opening hours)."""
    contradictions: list[ContradictionItem] = []

    hours_site = next((f for f in bundle.facts if f.field == "opening_hours" and f.status == "conflicting"), None)
    hours_alt = next((f for f in bundle.facts if f.field == "opening_hours_alt" and f.status == "conflicting"), None)

    if hours_site and hours_alt:
        contradictions.append(
            ContradictionItem(
                id="contradiction_hours_01",
                field="opening_hours",
                label="Horaires d'ouverture contradictoires",
                description=(
                    f"Le site officiel et Google Business affichent des horaires différents pour {bundle.business_name}. "
                    "Quelle version doit apparaître dans l'application mobile ?"
                ),
                options=[
                    ContradictionOption(
                        id="opt_site",
                        value=hours_site.value,
                        source=hours_site.source,
                        confidence=hours_site.confidence,
                    ),
                    ContradictionOption(
                        id="opt_gbp",
                        value=hours_alt.value,
                        source=hours_alt.source,
                        confidence=hours_alt.confidence,
                    ),
                ],
                resolved=False,
                chosen_option_id=None,
                resolved_value=None,
            )
        )

    return contradictions


def generate_interview_questions(
    bundle: OsintBundle, contradictions: list[ContradictionItem]
) -> list[InterviewQuestion]:
    """Generate at most 3 high-leverage Express Interview questions when critical info is missing."""
    questions: list[InterviewQuestion] = []
    present_fields = {f.field for f in bundle.facts if f.status == "verified" and f.value.strip()}
    conflict_fields = {c.field for c in contradictions}

    if "opening_hours" not in present_fields and "opening_hours" not in conflict_fields:
        questions.append(
            InterviewQuestion(
                id="iq_hours",
                field="opening_hours",
                question="Quels sont vos horaires exacts d'ouverture (semaine et week-end) ?",
                placeholder="Ex: Mar–Dim 06h30–19h30 (fermé lundi)",
                quick_options=[
                    "Mar–Dim : 06h30–19h30 (Fermé lundi)",
                    "7j/7 : 07h00–20h00",
                    "Lun–Sam : 08h00–19h00",
                ],
            )
        )

    if "phone" not in present_fields:
        questions.append(
            InterviewQuestion(
                id="iq_phone",
                field="phone",
                question="Quel numéro ou canal souhaitez-vous pour les commandes / réservations ?",
                placeholder="Ex: +33 4 95 46 12 34 ou précommande dans l'app",
                quick_options=[
                    "Précommande directe dans l'application",
                    "+33 4 95 46 12 34 (appel direct)",
                    "WhatsApp & Click-and-Collect",
                ],
            )
        )

    if not bundle.has_online_presence or "brand_color_primary" not in present_fields:
        questions.append(
            InterviewQuestion(
                id="iq_goal",
                field="primary_app_goal",
                question="Quel est l'objectif n°1 de votre application mobile ?",
                placeholder="Ex: Annoncer les fournées et fidéliser les clients locaux",
                quick_options=[
                    "Annoncer les fournées & Click-and-Collect",
                    "Carte fidélité & notifications push locales",
                    "Réservation directe sans commission",
                ],
            )
        )

    return questions[:3]


def _darken_hex(hex_color: str, factor: float = 0.72) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    return _rgb_to_hex(int(r * factor), int(g * factor), int(b * factor))


def _chroma(hex_color: str) -> int:
    r, g, b = _hex_to_rgb(hex_color)
    return max(r, g, b) - min(r, g, b)


def _pick_light_bg(colors: list[str], fallback: str = "#FAF7F2") -> str:
    for c in colors:
        if relative_luminance(c) >= 0.85:
            return c.upper()
    return fallback


def _pick_dark_ink(colors: list[str], fallback: str = "#1C2A39") -> str:
    darks = [c.upper() for c in colors if relative_luminance(c) <= 0.08]
    return min(darks, key=relative_luminance) if darks else fallback


def generate_brand_palettes(bundle: OsintBundle) -> list[ColorPalette6]:
    """Generate 3 WCAG 2.1 AA/AAA compliant 6-color GoodBarber palettes anchored on real OSINT colors."""
    brand_fact = next((f for f in bundle.facts if f.field == "brand_color_primary"), None)
    detected_colors = [
        c.upper()
        for c in bundle.brand_colors
        if isinstance(c, str) and c.startswith("#") and len(c) == 7
    ]
    # Keep chromatic brand colors (deep navies like #252B6A AND bright yellows like #FFED00),
    # while excluding pure white, pure black and neutral grays.
    brand_only = [
        c for c in detected_colors
        if _chroma(c) >= 24 and 0.006 < relative_luminance(c) < 0.92
    ]
    dark_brand = [c for c in brand_only if relative_luminance(c) <= 0.35]
    bright_brand = [c for c in brand_only if relative_luminance(c) > 0.35]

    if detected_colors:
        bg_1 = _pick_light_bg(detected_colors, "#FAF7F2")
        ink_1 = _pick_dark_ink(detected_colors, "#1C2A39")
        palette_1_name = "Charte officielle"
        palette_1_mood = "Fidèle aux vraies couleurs mesurées de votre marque"

        if dark_brand:
            # Brand has a dark chromatic anchor (e.g. Corsica Ferries #252B6A + #FFED00):
            # keep the dark anchor as primary and preserve the vivid bright color as accent.
            raw_primary = dark_brand[0]
            raw_dark = dark_brand[1] if len(dark_brand) >= 2 else _darken_hex(raw_primary, 0.70)
            # Pure black/grey text and pure white pages read as a template: write in the brand's own dark
            # colour (Corsica Ferries navy, like its site) on a whisper of it.
            if _chroma(ink_1) <= 6 and compute_wcag_contrast_ratio(raw_primary, bg_1) >= 7.0:
                ink_1 = raw_primary
            if bg_1 == "#FFFFFF":
                bg_1 = _rgb_to_hex(*(round(255 - (255 - v) * 0.05) for v in _hex_to_rgb(raw_primary)))
            before_1 = compute_wcag_contrast_ratio(raw_primary, "#FFFFFF")
            uplifted_1, after_1 = ensure_wcag_aa(raw_primary, "#FFFFFF", target_ratio=4.8)
            dark_1, _ = ensure_wcag_aa(raw_dark, "#FFFFFF", target_ratio=6.0)
            if bright_brand:
                accent_1 = bright_brand[0]
            else:
                raw_accent = dark_brand[2] if len(dark_brand) >= 3 else raw_dark
                accent_1, _ = ensure_wcag_aa(raw_accent, "#FFFFFF", target_ratio=4.6)
            uplift_notes_1 = (
                f"Couleur source {raw_primary} ({before_1}:1) calibrée à {uplifted_1} ({after_1}:1) "
                f"sur fond {bg_1} avec encre {ink_1}."
            )
        elif bright_brand:
            # Bright-only brand (e.g. pure yellow without dark partner): keep hue vivid with dark ink on top.
            raw_primary = bright_brand[0]
            uplifted_1 = raw_primary
            before_1 = compute_wcag_contrast_ratio(raw_primary, ink_1)
            after_1 = before_1
            dark_1 = ink_1
            accent_1 = bright_brand[1] if len(bright_brand) >= 2 else raw_primary
            uplift_notes_1 = (
                f"Couleur claire {raw_primary} conservée avec texte foncé {ink_1} ({after_1}:1) "
                "pour préserver la marque et la lisibilité WCAG."
            )
        else:
            raw_primary = detected_colors[0]
            raw_dark = _darken_hex(raw_primary, 0.70)
            before_1 = compute_wcag_contrast_ratio(raw_primary, "#FFFFFF")
            uplifted_1, after_1 = ensure_wcag_aa(raw_primary, "#FFFFFF", target_ratio=4.8)
            dark_1, _ = ensure_wcag_aa(raw_dark, "#FFFFFF", target_ratio=6.0)
            accent_1 = uplifted_1
            uplift_notes_1 = (
                f"Couleur source {raw_primary} ({before_1}:1) calibrée à {uplifted_1} ({after_1}:1) "
                f"sur fond {bg_1} avec encre {ink_1}."
            )
    else:
        raw_primary = brand_fact.value if (brand_fact and brand_fact.value.startswith("#")) else "#1B5E8A"
        raw_dark = _darken_hex(raw_primary, 0.72)
        raw_accent = "#C86D44"
        bg_1 = "#F5F7F8"
        ink_1 = "#1C2A39"
        palette_1_name = "Azur Méditerranée"
        palette_1_mood = "Lumineux, maritime et lisible en plein soleil"
        before_1 = compute_wcag_contrast_ratio(raw_primary, "#FFFFFF")
        uplifted_1, after_1 = ensure_wcag_aa(raw_primary, "#FFFFFF", target_ratio=4.8)
        dark_1, _ = ensure_wcag_aa(raw_dark, "#FFFFFF", target_ratio=6.0)
        accent_1, _ = ensure_wcag_aa(raw_accent, "#FFFFFF", target_ratio=4.6)
        uplift_notes_1 = (
            f"Couleur source {raw_primary} ({before_1}:1) calibrée à {uplifted_1} ({after_1}:1) "
            f"sur fond {bg_1} avec encre {ink_1}."
        )

    # Palette 2: Warm craft / Terroir (no neon green!)
    raw_2 = "#974812"
    before_2 = compute_wcag_contrast_ratio(raw_2, "#FFFFFF")
    uplifted_2, after_2 = ensure_wcag_aa(raw_2, "#FFFFFF", target_ratio=5.0)

    # Palette 3: Editorial Slate / Forest
    raw_3 = "#234E52"
    before_3 = compute_wcag_contrast_ratio(raw_3, "#FFFFFF")
    uplifted_3, after_3 = ensure_wcag_aa(raw_3, "#FFFFFF", target_ratio=5.2)

    return [
        ColorPalette6(
            id="palette_mediterranee",
            name=palette_1_name,
            mood_tagline=palette_1_mood,
            primary=uplifted_1,
            primary_dark=dark_1,
            accent=accent_1,
            background=bg_1,
            surface="#FFFFFF",
            text_primary=ink_1,
            wcag_before_ratio=before_1,
            wcag_after_ratio=after_1,
            wcag_level="AAA" if after_1 >= 7.0 else "AA",
            uplift_notes=uplift_notes_1,
        ),
        ColorPalette6(
            id="palette_terroir",
            name="Terroir & Artisanal",
            mood_tagline="Chaleureux, authentique et haute lisibilité",
            primary=uplifted_2,
            primary_dark="#5C2808",
            accent="#7A5B3A",
            background="#FAF7F2",
            surface="#FFFFFF",
            text_primary="#201B12",
            wcag_before_ratio=before_2,
            wcag_after_ratio=after_2,
            wcag_level="AAA" if after_2 >= 7.0 else "AA",
            uplift_notes=(
                f"Teinte terre cuite {raw_2} ({before_2}:1) renforcée à {uplifted_2} ({after_2}:1) "
                "pour une lisibilité optimale."
            ),
        ),
        ColorPalette6(
            id="palette_studio",
            name="Éditorial & Nature",
            mood_tagline="Élégant, contemporain et contrasté",
            primary=uplifted_3,
            primary_dark="#153235",
            accent="#8C6239",
            background="#F4F7F6",
            surface="#FFFFFF",
            text_primary="#1C2A39",
            wcag_before_ratio=before_3,
            wcag_after_ratio=after_3,
            wcag_level="AAA" if after_3 >= 7.0 else "AA",
            uplift_notes=(
                f"Teinte profonde {raw_3} ({before_3}:1) calibrée à {uplifted_3} ({after_3}:1) "
                "avec contraste texte principal > 14:1."
            ),
        ),
    ]

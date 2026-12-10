"""First draft of the approach: the plain-text brief that guides the GoodBarber agent.

The user rewrites it freely in the studio; the agent follows whatever text is saved.
"""

from __future__ import annotations

from app.schemas.app_blueprint import AppBlueprint


def draft_approach(blueprint: AppBlueprint) -> str:
    lines = [
        f"Pour qui : {', '.join(blueprint.target_audiences) or 'clients du quartier et visiteurs'}.",
        f"Accroche : « {blueprint.tagline} »",
    ]
    if blueprint.competitor_radar:
        lines.append(f"Ce qui nous distingue : {blueprint.competitor_radar[0].gap_opportunity}")
    lines.append("Ton : chaleureux et direct, phrases courtes, vouvoiement.")
    lines.append("")
    lines.append("Rubriques :")
    for sec in blueprint.sections:
        lines.append(f"- {sec.title} : {sec.rationale}")
    lines.append("")
    lines.append(
        "Accueil : un bandeau avec l'accroche et un bouton vers la rubrique principale, "
        "puis un bloc par rubrique."
    )
    lines.append("À éviter : le jargon, les promesses qu'on ne peut pas vérifier.")
    return "\n".join(lines)

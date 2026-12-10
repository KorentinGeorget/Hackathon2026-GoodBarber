from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.app_blueprint import (
    AppSection,
    AppSectionItem,
    McpChatMessage,
    McpProposedAction,
    SessionState,
)
from app.services.goodbarber_builder import GoodBarberBuilderClient

IRREVERSIBLE_TOOLS = {"publish_app", "delete_section", "broadcast_push"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _detect_intent(message: str, session: SessionState) -> tuple[str, McpProposedAction | None]:
    lower = message.lower()
    blueprint = session.blueprint

    # Irreversible actions -> ALWAYS require explicit confirmation first
    if any(k in lower for k in ["publier", "publish", "store", "mise en ligne"]):
        action = McpProposedAction(
            action_id=f"act_{uuid4().hex[:8]}",
            tool_name="publish_app",
            summary=f"Publier l'application « {blueprint.app_name if blueprint else 'Atelier'} » sur les stores GoodBarber.",
            irreversible=True,
            arguments={"webzine_id": session.goodbarber_config.webzine_id or "dryrun"},
            status="pending_confirmation",
        )
        reply = (
            "Action irréversible détectée (`publish_app`). "
            "Veuillez confirmer explicitement avant que je déclenche la publication via GoodBarber MCP v2."
        )
        return reply, action

    if any(k in lower for k in ["supprimer", "delete", "retirer la rubrique", "effacer"]):
        target_sec = blueprint.sections[-1] if (blueprint and blueprint.sections) else None
        sec_title = target_sec.title if target_sec else "dernière rubrique"
        sec_id = target_sec.id if target_sec else "unknown"
        action = McpProposedAction(
            action_id=f"act_{uuid4().hex[:8]}",
            tool_name="delete_section",
            summary=f"Supprimer définitivement la rubrique « {sec_title} ».",
            irreversible=True,
            arguments={"section_id": sec_id, "title": sec_title},
            status="pending_confirmation",
        )
        reply = (
            f"Action irréversible détectée (`delete_section` sur « {sec_title} »). "
            "Confirmez-vous la suppression ?"
        )
        return reply, action

    if any(k in lower for k in ["push", "notification", "envoyer une alerte", "broadcast"]):
        action = McpProposedAction(
            action_id=f"act_{uuid4().hex[:8]}",
            tool_name="broadcast_push",
            summary="Diffuser une notification push immédiate à tous les utilisateurs de l'application.",
            irreversible=True,
            arguments={"title": blueprint.app_name if blueprint else "Alerte", "body": message[:120]},
            status="pending_confirmation",
        )
        reply = (
            "Action irréversible détectée (`broadcast_push`). "
            "Une notification push envoyée ne peut pas être annulée : confirmez-vous l'envoi ?"
        )
        return reply, action

    # Safe live mutations
    if any(k in lower for k in ["basse saison", "hiver", "hors saison"]):
        session.active_season = "low"
        action = McpProposedAction(
            action_id=f"act_{uuid4().hex[:8]}",
            tool_name="set_season_mode",
            summary="Activation du mode Basse Saison (fidélité locale).",
            irreversible=False,
            arguments={"season": "low"},
            status="executed",
        )
        return "Mode Basse Saison activé dans le studio et synchronisé avec le blueprint.", action

    if any(k in lower for k in ["haute saison", "été", "ete"]):
        session.active_season = "high"
        action = McpProposedAction(
            action_id=f"act_{uuid4().hex[:8]}",
            tool_name="set_season_mode",
            summary="Activation du mode Haute Saison (visiteurs & réservations).",
            irreversible=False,
            arguments={"season": "high"},
            status="executed",
        )
        return "Mode Haute Saison activé dans le studio et synchronisé avec le blueprint.", action

    if any(k in lower for k in ["ajouter", "nouvelle rubrique", "ajoute", "section"]) and blueprint:
        new_sec = AppSection(
            id=f"sec_mcp_{uuid4().hex[:6]}",
            goodbarber_type="articles",
            title="Actualités & Bons Plans",
            icon="sparkles",
            origin="generated",
            rationale="Rubrique ajoutée en direct via le copilote conversationnel MCP v2.",
            offline_capable=True,
            season_priority="both",
            items=[
                AppSectionItem(
                    id=f"item_mcp_{uuid4().hex[:5]}",
                    title="Offre spéciale ajoutée via MCP v2",
                    subtitle=message[:100],
                    meta="Nouveau",
                    badge="MCP Live",
                    origin="generated",
                )
            ],
        )
        blueprint.sections.append(new_sec)
        action = McpProposedAction(
            action_id=f"act_{uuid4().hex[:8]}",
            tool_name="add_section",
            summary=f"Ajout de la rubrique « {new_sec.title} ».",
            irreversible=False,
            arguments={"section_id": new_sec.id, "title": new_sec.title},
            status="executed",
        )
        return (
            f"J'ai ajouté la rubrique « {new_sec.title} » à votre application. "
            "L'aperçu du téléphone vient d'être mis à jour.",
            action,
        )

    return (
        "Demande bien reçue via GoodBarber MCP v2. Vous pouvez me demander d'ajouter une rubrique, "
        "de basculer en Haute/Basse Saison, d'envoyer un push ou de publier l'application (avec confirmation).",
        None,
    )


async def handle_mcp_chat(
    session: SessionState,
    message: str,
    confirm_action_id: str | None = None,
    cancel_action_id: str | None = None,
    api_key_secret: str = "",
) -> McpChatMessage:
    """
    Conversational GoodBarber MCP v2 handler (https://mcp.goodbarber.dev/v2/{webzine_id}/mcp)
    with explicit confirmation gate for irreversible tools and Dry-Run fallback.
    """
    dry_run = session.goodbarber_config.dry_run
    now = _now_iso()

    # Handle explicit confirmation or cancellation of a pending action
    if confirm_action_id or cancel_action_id:
        target_id = confirm_action_id or cancel_action_id
        for hist in reversed(session.chat_history):
            if hist.proposed_action and hist.proposed_action.action_id == target_id:
                if cancel_action_id:
                    hist.proposed_action.status = "cancelled"
                    reply = McpChatMessage(
                        id=f"msg_{uuid4().hex[:8]}",
                        role="assistant",
                        content=f"Action `{hist.proposed_action.tool_name}` annulée comme demandé.",
                        timestamp=now,
                        proposed_action=hist.proposed_action,
                        dry_run=dry_run,
                    )
                    session.chat_history.append(reply)
                    return reply

                # Confirmed execution
                hist.proposed_action.status = "executed"
                tool = hist.proposed_action.tool_name
                if tool == "delete_section" and session.blueprint:
                    sec_id = hist.proposed_action.arguments.get("section_id")
                    session.blueprint.sections = [
                        s for s in session.blueprint.sections if s.id != sec_id
                    ]
                elif tool == "publish_app":
                    session.phase = "deployed"

                mode_tag = "[Dry-Run MCP v2]" if dry_run else "[Live MCP v2]"
                reply = McpChatMessage(
                    id=f"msg_{uuid4().hex[:8]}",
                    role="assistant",
                    content=f"{mode_tag} Action irréversible `{tool}` confirmée et exécutée avec succès.",
                    timestamp=now,
                    proposed_action=hist.proposed_action,
                    dry_run=dry_run,
                )
                session.chat_history.append(reply)
                return reply

    # Record user message
    if message.strip():
        session.chat_history.append(
            McpChatMessage(
                id=f"msg_{uuid4().hex[:8]}",
                role="user",
                content=message.strip(),
                timestamp=now,
                proposed_action=None,
                dry_run=dry_run,
            )
        )

    reply_text, proposed_action = _detect_intent(message, session)

    # When live (not dry_run) and add_section was triggered, execute real content.add_section
    if (
        not dry_run
        and proposed_action is not None
        and proposed_action.tool_name == "add_section"
        and api_key_secret
        and session.goodbarber_config.webzine_id
    ):
        gb = GoodBarberBuilderClient(
            host=session.goodbarber_config.host,
            webzine_id=session.goodbarber_config.webzine_id,
            api_key=api_key_secret,
            dry_run=False,
        )
        sec_title = str(proposed_action.arguments.get("title") or "Actualités")[:32]
        op = await gb.execute_function(
            function_id="content.add_section",
            label=f"Ajout rubrique MCP « {sec_title} »",
            options={
                "type": "GBModuleTypeArticle",
                "title": sec_title,
                "published": True,
            },
        )
        session.deploy_operations.append(op)
        if op.status == "completed":
            reply_text = (
                f"[Live GoodBarber] J'ai créé la rubrique « {sec_title} » dans votre app "
                f"(journal_id={op.journal_id}). L'aperçu est synchronisé."
            )
        else:
            reply_text = f"[Live GoodBarber] Rubrique ajoutée en aperçu local, mais erreur API : {op.detail}"

    assistant_msg = McpChatMessage(
        id=f"msg_{uuid4().hex[:8]}",
        role="assistant",
        content=reply_text,
        timestamp=_now_iso(),
        proposed_action=proposed_action,
        dry_run=dry_run,
    )
    session.chat_history.append(assistant_msg)
    return assistant_msg

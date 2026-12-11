from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.config import get_settings
from app.schemas.app_blueprint import (
    AgentStep,
    PreviewShot,
    GoodBarberConfigState,
    McpChatMessage,
    GoodBarberOperation,
    SessionState,
    TelemetrySummary,
    TimelineStep,
)
from app.schemas.osint import (
    FactItem,
    GoodBarberHost,
    OsintBundle,
    SeasonMode,
)
from app.services.architect_service import (
    RegenerateTarget,
    generate_app_blueprint,
    regenerate_blueprint_target,
)
from app.services.goodbarber_builder import GoodBarberBuilderClient, fetch_app_identity
from app.services.goodbarber_design_playbook import detect_site_archetype
from app.services.public_open_data import enrich_collectivity
from app.services.approach import with_current_style, write_approach
from app.services.goodbarber_agent import (
    BASE_RULES,
    CHAT_TASK,
    RESUME_TASK,
    build_context,
    build_goodbarber_app,
    fetch_menu_pages,
    fetch_preview,
    run_agent,
)
from app.services.preview_shots import capture_pages
from app.services.goodbarber_mcp import McpNotConnectedError, is_connected
from app.services.intake_service import run_multimodal_intake
from app.services.osint_provider import (
    build_bundle_from_query,
    DOSSIERS_DIR,
    candidate_query,
    fetch_osint_brandkit,
    find_homonyms,
    list_dossiers,
    normalize_arbitrary_osint_json,
)
from app.services.telemetry import TelemetryTracker, log_gemini_usage
from app.services.trust_and_brand_service import (
    compute_completeness,
    detect_contradictions,
    generate_brand_palettes,
    generate_interview_questions,
)

settings = get_settings()
log_gemini_usage()

app = FastAPI(
    title="Atelier GoodBarber API",
    version="1.0.0",
    description="Backend FastAPI + Gemini 3.5/3.8 + GoodBarber Builder API v1 & MCP v2",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class SessionRuntime:
    state: SessionState
    api_key_secret: str = ""
    events_log: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    event_signal: asyncio.Event = field(default_factory=asyncio.Event)
    pipeline_done: bool = False
    regen_counter: int = 0
    tracker: TelemetryTracker | None = None
    agent_contents: list[Any] = field(default_factory=list)  # Gemini conversation with the MCP agent
    agent_job: asyncio.Task[None] | None = None
    shots_job: asyncio.Task[None] | None = None
    media_resolver: dict[str, str] = field(default_factory=dict)  # img://... -> base64 / https URL
    pending_request: Any = None  # CreateSessionRequest paused on the company choice

    def emit(self, event_name: str, payload: dict[str, Any]) -> None:
        self.events_log.append((event_name, payload))
        self.event_signal.set()
        self.event_signal = asyncio.Event()


logger = logging.getLogger("atelier.agent")
SESSIONS: dict[str, SessionRuntime] = {}
MEDIA_FILES: dict[str, tuple[bytes, str]] = {}


def _store_logo_base64(b64_raw: str, mime_type: str | None) -> tuple[str, str]:
    """Decode base64/data-URI logo, store in MEDIA_FILES, return (media_id, data_uri)."""
    mime = (mime_type or "image/png").strip()
    raw_str = b64_raw.strip()
    if raw_str.startswith("data:"):
        head, _, raw_str = raw_str.partition(",")
        mime = head[5:].split(";")[0] or mime
    data = base64.b64decode(raw_str, validate=False)
    media_id = f"logo_{uuid4().hex[:10]}"
    MEDIA_FILES[media_id] = (data, mime)
    return media_id, f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


# --- Request Models ---


class AttachmentItem(BaseModel):
    filename: str
    mime_type: str
    base64_data: str


class CreateSessionRequest(BaseModel):
    query: str | None = None
    url: str | None = None
    osint_bundle: OsintBundle | None = None
    media_base64: str | None = None
    media_mime_type: str | None = None
    media_filename: str | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    logo_url: str | None = None
    logo_base64: str | None = None
    logo_mime_type: str | None = None
    attachments: list[AttachmentItem] | None = None
    # Set once the user answered "which company is yours": the homonym check is not run again.
    skip_homonyms: bool = False


class ChooseCompanyRequest(BaseModel):
    index: int | None = None  # None: none of these, search with the text as typed


_URL_IN_TEXT_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


def _extract_url_from_query(query: str | None) -> str | None:
    if not query:
        return None
    m = _URL_IN_TEXT_RE.search(query)
    return m.group(0).rstrip(".,);") if m else None


def _pick_first_image_media(req: CreateSessionRequest) -> tuple[str | None, str | None]:
    """Return (base64, mime_type) of the first image attachment for OSINT Vision (never a PDF/audio)."""
    if req.attachments:
        for att in req.attachments:
            if att.mime_type.lower().startswith("image/") and att.base64_data:
                return att.base64_data, att.mime_type
    if req.media_base64 and (req.media_mime_type or "").lower().startswith("image/"):
        return req.media_base64, req.media_mime_type
    return None, None


class ResolveSessionRequest(BaseModel):
    contradiction_resolutions: dict[str, str] | None = None
    interview_answers: dict[str, str] | None = None
    selected_palette_id: str | None = None
    active_season: SeasonMode | None = None
    edited_facts: list[FactItem] | list[dict[str, Any]] | None = None
    section_order: list[str] | None = None
    section_titles: dict[str, str] | None = None
    approach: str | None = None
    logo_url: str | None = None
    logo_base64: str | None = None
    logo_mime_type: str | None = None


class RegenerateRequest(BaseModel):
    target: RegenerateTarget = "all"
    instruction: str | None = None


class GoodBarberConfigRequest(BaseModel):
    webzine_id: str | None = None
    api_key: str | None = None
    host: GoodBarberHost | None = None
    force_dry_run: bool | None = None


class DeployRequest(BaseModel):
    palette_id: str | None = None
    season: SeasonMode | None = None


class ChatRequest(BaseModel):
    message: str = ""
    confirm_action_id: str | None = None
    cancel_action_id: str | None = None


# --- Helpers ---


def _get_runtime(session_id: str) -> SessionRuntime:
    rt = SESSIONS.get(session_id)
    if not rt:
        raise HTTPException(status_code=404, detail=f"Session {session_id} introuvable")
    return rt


def _add_timeline(
    rt: SessionRuntime,
    step: str,
    label: str,
    status: str,
    detail: str,
) -> TimelineStep:
    # Same step again (e.g. running -> done): update it in place instead of adding a line.
    existing = next((t for t in rt.state.timeline if t.step == step), None)
    item = TimelineStep(
        id=existing.id if existing else f"tl_{uuid4().hex[:8]}",
        step=step,
        label=label,
        status=status,  # type: ignore[arg-type]
        detail=detail,
        timestamp=_now_iso(),
    )
    if existing:
        rt.state.timeline[rt.state.timeline.index(existing)] = item
    else:
        rt.state.timeline.append(item)
    rt.emit("timeline_step", item.model_dump())
    return item


async def _run_session_pipeline(
    rt: SessionRuntime,
    req: CreateSessionRequest,
) -> None:
    tracker = TelemetryTracker(
        session_id=rt.state.session_id,
        gemini_mode=settings.gemini_mode,
    )
    rt.tracker = tracker
    try:
        rt.state.phase = "analyzing"
        rt.emit("phase_change", {"phase": "analyzing"})

        # 1. OSINT / Fixture / Query acquisition
        _add_timeline(
            rt,
            "osint",
            "Recherche de vos informations",
            "running",
            "Site web, fiches publiques et annuaires…",
        )
        if req.osint_bundle is None and req.query and not req.skip_homonyms and not req.url and not _extract_url_from_query(req.query):
            candidates = await find_homonyms(req.query)
            if candidates:  # several companies have this name: ask before spending an OSINT run on the wrong one
                rt.state.company_candidates = candidates
                rt.pending_request = req
                _add_timeline(rt, "osint", "Plusieurs entreprises portent ce nom", "warning", "Choisissez la vôtre pour continuer.")
                rt.state.phase = "awaiting_choice"
                rt.emit("phase_change", {"phase": "awaiting_choice"})
                return
        if req.osint_bundle is not None:
            bundle = req.osint_bundle.model_copy(deep=True)
        else:
            extracted_url = req.url or _extract_url_from_query(req.query)
            osint_img_b64, osint_img_mime = _pick_first_image_media(req)
            brandkit_bundle = await fetch_osint_brandkit(
                settings=settings,
                query=req.query,
                url=extracted_url,
                media_base64=osint_img_b64,
                media_mime_type=osint_img_mime,
            )
            bundle = brandkit_bundle or await build_bundle_from_query(
                query=req.query,
                url=extracted_url,
            )

        # Apply explicit user-provided logo (takes priority over OSINT logo)
        if req.logo_url and req.logo_url.strip().startswith(("https://", "http://", "data:image/")):
            bundle.logo_url = req.logo_url.strip()
        elif req.logo_base64 and req.logo_base64.strip():
            try:
                _, data_uri = _store_logo_base64(req.logo_base64, req.logo_mime_type)
                bundle.logo_url = data_uri
            except Exception:
                pass

        # 2. Multimodal intake + Anti prompt-injection sanitation
        intake_attachments = [a.model_dump() for a in req.attachments] if req.attachments else []
        if req.audio_base64:
            intake_attachments.append(
                {
                    "filename": "note_vocale.webm",
                    "mime_type": req.audio_mime_type or "audio/webm",
                    "base64_data": req.audio_base64,
                }
            )
        bundle = await run_multimodal_intake(
            bundle=bundle,
            settings=settings,
            telemetry=tracker,
            media_base64=req.media_base64,
            media_mime_type=req.media_mime_type,
            media_filename=req.media_filename,
            attachments=intake_attachments or None,
        )
        if detect_site_archetype(bundle) == "public_collectivity" and (added := await enrich_collectivity(bundle)):
            _add_timeline(rt, "open_data", "Données officielles de la mairie", "done",
                          f"{added} information(s) de l'annuaire de l'administration et de l'INSEE.")
        rt.state.osint_bundle = bundle
        inj_note = (
            f" ({len(bundle.prompt_injection_flags)} contenu(s) suspect(s) ignoré(s))"
            if bundle.prompt_injection_flags
            else ""
        )
        _add_timeline(
            rt,
            "osint",
            "Informations rassemblées",
            "warning" if bundle.prompt_injection_flags else "done",
            f"{len(bundle.facts)} informations trouvées pour {bundle.business_name}{inj_note}.",
        )

        # 3. Completeness, Contradictions & Express Interview
        completeness = compute_completeness(bundle)
        rt.state.completeness = completeness
        rt.emit("completeness_update", completeness.model_dump())

        contradictions = detect_contradictions(bundle)
        rt.state.contradictions = contradictions
        rt.emit(
            "contradictions_ready",
            {"contradictions": [c.model_dump() for c in contradictions]},
        )

        questions = generate_interview_questions(bundle, contradictions)
        rt.state.interview_questions = questions
        rt.emit(
            "interview_ready",
            {"interview_questions": [q.model_dump() for q in questions]},
        )

        _add_timeline(
            rt,
            "trust",
            "Vérification des sources",
            "warning" if (contradictions or questions) else "done",
            (
                f"{len(contradictions) + len(questions)} point(s) à confirmer avec vous."
                if (contradictions or questions)
                else "Toutes les sources concordent."
            ),
        )

        # 4. Brand Uplift WCAG 2.1
        palettes = generate_brand_palettes(bundle)
        rt.emit("brand_uplift_ready", {"palettes": [p.model_dump() for p in palettes]})
        _add_timeline(
            rt,
            "brand",
            "Couleurs de votre app",
            "done",
            f"{len(palettes)} ambiances proposées, toutes lisibles.",
        )

        # 5. Architect Blueprint + 3 Personas Auto-QA
        blueprint = await generate_app_blueprint(
            bundle=bundle,
            palettes=palettes,
            settings=settings,
            telemetry=tracker,
        )
        rt.state.blueprint = blueprint
        rt.state.approach = await write_approach(rt.state, settings, tracker)
        rt.state.telemetry = tracker.finish()

        rt.emit(
            "personas_qa_ready",
            {"personas_qa": [p.model_dump() for p in blueprint.personas_qa]},
        )
        rt.emit("blueprint_ready", blueprint.model_dump())

        _add_timeline(
            rt,
            "architect",
            "Rubriques de votre app",
            "done",
            f"{len(blueprint.sections)} rubriques préparées pour GoodBarber.",
        )

        next_phase = (
            "awaiting_validation"
            if (contradictions or questions)
            else "studio"
        )
        rt.state.phase = next_phase
        rt.emit("phase_change", {"phase": next_phase})
    except Exception as exc:
        rt.emit("error", {"message": str(exc)})
        _add_timeline(rt, "error", "Erreur pipeline", "warning", str(exc))
    finally:
        rt.pipeline_done = True
        rt.event_signal.set()


_APP_IDENTITY: tuple[str | None, str | None] | None = None


async def _attach_app_identity(rt: SessionRuntime) -> None:
    """Show which GoodBarber app (and type) the server key manages; fetched once, then cached."""
    global _APP_IDENTITY
    cfg = rt.state.goodbarber_config
    if cfg.dry_run:
        return
    if _APP_IDENTITY is None or _APP_IDENTITY == (None, None):
        _APP_IDENTITY = await fetch_app_identity(cfg.host, cfg.webzine_id, rt.api_key_secret)
    cfg.app_title, cfg.app_family = _APP_IDENTITY


def _create_session_runtime() -> SessionRuntime:
    session_id = f"sess_{uuid4().hex[:12]}"
    state = SessionState(
        session_id=session_id,
        phase="analyzing",
        created_at=_now_iso(),
        goodbarber_config=GoodBarberConfigState(
            connected=not settings.default_dry_run,
            dry_run=settings.default_dry_run,
            host=settings.goodbarber_host,
            webzine_id=settings.goodbarber_webzine_id or None,
        ),
        telemetry=TelemetrySummary(
            session_id=session_id,
            gemini_mode=settings.gemini_mode,
        ),
    )
    state.mcp_connected = is_connected()
    rt = SessionRuntime(state=state, api_key_secret=settings.goodbarber_api_key)
    SESSIONS[session_id] = rt
    return rt


# --- Routes ---


@app.get("/api/v1/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "gemini_mode": settings.gemini_mode,
        "default_dry_run": settings.default_dry_run,
    }


@app.get("/api/v1/preview")
async def app_preview() -> dict[str, str | None]:
    """Fresh preview link of the configured app (a link lives one hour): the keynote QR code reads it live."""
    webzine_id = settings.goodbarber_webzine_id
    if not webzine_id or not is_connected():
        raise HTTPException(status_code=400, detail="GoodBarber MCP non connecté.")
    try:
        url, expires_at = await fetch_preview(webzine_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Impossible d'obtenir l'aperçu : {exc}") from exc
    return {"preview_url": url, "preview_expires_at": expires_at}


@app.get("/api/v1/media/{media_id}")
async def get_media_file(media_id: str) -> Response:
    item = MEDIA_FILES.get(media_id)
    if not item:
        raise HTTPException(status_code=404, detail="Média introuvable")
    data, mime = item
    return Response(content=data, media_type=mime, headers={"Cache-Control": "public, max-age=3600"})


@app.post("/api/v1/sessions")
async def create_session(req: CreateSessionRequest) -> dict[str, Any]:
    rt = _create_session_runtime()
    await _attach_app_identity(rt)
    asyncio.create_task(_run_session_pipeline(rt, req))
    return {"session_id": rt.state.session_id, "phase": rt.state.phase}


@app.get("/api/v1/dossiers")
async def get_dossiers() -> list[dict[str, str]]:
    """Saved research files, newest first: replaying one costs no research run."""
    return list_dossiers()


@app.get("/api/v1/dossiers/{dossier_id}")
async def get_dossier(dossier_id: str) -> dict[str, Any]:
    if dossier_id not in {d["id"] for d in list_dossiers()}:  # only listed files: no path from the URL
        raise HTTPException(status_code=404, detail="Dossier inconnu.")
    return json.loads((DOSSIERS_DIR / f"{dossier_id}.json").read_text(encoding="utf-8"))


@app.post("/api/v1/ingest/osint")
async def ingest_osint(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        bundle = OsintBundle.model_validate(payload)
    except Exception:
        bundle = normalize_arbitrary_osint_json(payload)
    rt = _create_session_runtime()
    await _attach_app_identity(rt)
    req = CreateSessionRequest(osint_bundle=bundle)
    asyncio.create_task(_run_session_pipeline(rt, req))
    return {
        "session_id": rt.state.session_id,
        "phase": rt.state.phase,
        "status": "accepted",
    }


@app.get("/api/v1/sessions/{session_id}", response_model=SessionState)
async def get_session(session_id: str) -> SessionState:
    return _get_runtime(session_id).state


@app.get("/api/v1/sessions/{session_id}/events")
async def stream_session_events(session_id: str, request: Request) -> EventSourceResponse:
    rt = _get_runtime(session_id)

    async def event_generator():
        cursor = 0
        while True:
            while cursor < len(rt.events_log):
                event_name, payload = rt.events_log[cursor]
                cursor += 1
                yield {
                    "event": event_name,
                    "data": json.dumps(payload, ensure_ascii=False),
                }
            if rt.pipeline_done and cursor >= len(rt.events_log):
                break
            if await request.is_disconnected():
                break
            try:
                await asyncio.wait_for(rt.event_signal.wait(), timeout=15.0)
            except asyncio.TimeoutError:
                yield {"event": "ping", "data": "{}"}

    return EventSourceResponse(event_generator())


@app.post("/api/v1/sessions/{session_id}/resolve", response_model=SessionState)
async def resolve_session(
    session_id: str, req: ResolveSessionRequest
) -> SessionState:
    rt = _get_runtime(session_id)
    state = rt.state

    if req.contradiction_resolutions:
        for c in state.contradictions:
            chosen_id = req.contradiction_resolutions.get(c.id)
            if chosen_id:
                opt = next((o for o in c.options if o.id == chosen_id), None)
                if opt:
                    c.resolved = True
                    c.chosen_option_id = opt.id
                    c.resolved_value = opt.value
                    # Update matching fact in bundle & blueprint
                    if state.osint_bundle:
                        for f in state.osint_bundle.facts:
                            if f.field == c.field:
                                f.value = opt.value
                                f.origin = "validated"
                                f.status = "verified"
                                f.confidence = 1.0
                            elif f.field == f"{c.field}_alt":
                                f.status = "verified"

    if req.interview_answers:
        for q in state.interview_questions:
            ans = req.interview_answers.get(q.id)
            if ans is not None and ans.strip():
                q.answered = True
                q.answer = ans.strip()
                if state.osint_bundle:
                    existing = next(
                        (f for f in state.osint_bundle.facts if f.field == q.field),
                        None,
                    )
                    if existing:
                        existing.value = ans.strip()
                        existing.origin = "validated"
                        existing.status = "verified"
                        existing.confidence = 1.0
                    else:
                        state.osint_bundle.facts.append(
                            FactItem(
                                id=f"fact_iq_{q.id}",
                                category="contact" if q.field in ("phone", "opening_hours") else "services",
                                field=q.field,
                                label=q.question[:48],
                                value=ans.strip(),
                                source="Interview express client",
                                confidence=1.0,
                                origin="validated",
                                status="verified",
                            )
                        )

    if req.edited_facts is not None and state.osint_bundle:
        is_full_fact_list = all(isinstance(item, FactItem) for item in req.edited_facts)
        if is_full_fact_list and len(req.edited_facts) > 0:
            full_facts = [item for item in req.edited_facts if isinstance(item, FactItem)]
            state.osint_bundle.facts = full_facts
            if state.blueprint:
                state.blueprint.facts = list(full_facts)
        else:
            for item in req.edited_facts:
                if isinstance(item, FactItem):
                    fid, fval = item.id, item.value
                elif isinstance(item, dict) and "id" in item and "value" in item:
                    fid, fval = str(item["id"]), str(item["value"])
                else:
                    continue
                for f in state.osint_bundle.facts:
                    if f.id == fid:
                        if state.approach and len(f.value) >= 3 and f.value != fval:
                            state.approach = state.approach.replace(f.value, fval)  # the brief follows the correction
                        f.value = fval
                        f.origin = "validated"
                        f.status = "verified"
                        f.confidence = 1.0
                if state.blueprint:
                    for f in state.blueprint.facts:
                        if f.id == fid:
                            f.value = fval
                            f.origin = "validated"
                            f.status = "verified"
                            f.confidence = 1.0

    if req.selected_palette_id and state.blueprint:
        if any(p.id == req.selected_palette_id for p in state.blueprint.palettes):
            state.blueprint.selected_palette_id = req.selected_palette_id
            if state.approach:
                state.approach = with_current_style(state.approach, state)

    if req.active_season:
        state.active_season = req.active_season

    if req.section_titles and state.blueprint:
        for sec in state.blueprint.sections:
            title = (req.section_titles.get(sec.id) or "").strip()
            if title:
                sec.title = title[:32]  # GoodBarber content.add_section caps titles at 32 chars
                sec.origin = "validated"

    if req.approach is not None and req.approach.strip():
        state.approach = req.approach.strip()

    if state.osint_bundle:
        if req.logo_url and req.logo_url.strip().startswith(("https://", "http://", "data:image/")):
            state.osint_bundle.logo_url = req.logo_url.strip()
        elif req.logo_base64 and req.logo_base64.strip():
            try:
                _, data_uri = _store_logo_base64(req.logo_base64, req.logo_mime_type)
                state.osint_bundle.logo_url = data_uri
            except Exception:
                pass

    if req.section_order and state.blueprint:
        rank = {sid: i for i, sid in enumerate(req.section_order)}
        # Unknown ids keep their relative order after the ones the client sent.
        state.blueprint.sections.sort(key=lambda sec: rank.get(sec.id, len(rank)))

    if state.osint_bundle:
        state.completeness = compute_completeness(state.osint_bundle)
        if state.blueprint:
            state.blueprint.facts = list(state.osint_bundle.facts)

    if state.phase == "awaiting_validation":
        state.phase = "studio"

    return state


@app.post("/api/v1/sessions/{session_id}/regenerate", response_model=SessionState)
async def regenerate_session(
    session_id: str, req: RegenerateRequest
) -> SessionState:
    rt = _get_runtime(session_id)
    if not rt.state.blueprint or not rt.state.osint_bundle:
        raise HTTPException(status_code=400, detail="Blueprint non encore généré")

    rt.regen_counter += 1
    tracker = rt.tracker or TelemetryTracker(
        session_id=rt.state.session_id,
        gemini_mode=settings.gemini_mode,
    )
    rt.tracker = tracker

    updated_bp = await regenerate_blueprint_target(
        blueprint=rt.state.blueprint,
        bundle=rt.state.osint_bundle,
        target=req.target,
        instruction=req.instruction,
        variant_index=rt.regen_counter,
        settings=settings,
        telemetry=tracker,
    )
    rt.state.blueprint = updated_bp
    rt.state.telemetry = tracker.finish()
    return rt.state


@app.post("/api/v1/sessions/{session_id}/goodbarber/config")
async def configure_goodbarber(
    session_id: str, req: GoodBarberConfigRequest
) -> dict[str, Any]:
    rt = _get_runtime(session_id)
    cfg = rt.state.goodbarber_config

    if req.host is not None:
        cfg.host = req.host
    if req.webzine_id is not None:
        cfg.webzine_id = req.webzine_id.strip() or None
    if req.api_key is not None:
        rt.api_key_secret = req.api_key.strip()

    has_creds = bool(cfg.webzine_id and rt.api_key_secret)
    if req.force_dry_run is True:
        cfg.dry_run = True
        cfg.connected = False
    elif req.force_dry_run is False and has_creds:
        cfg.dry_run = False
        cfg.connected = True
    else:
        cfg.dry_run = not has_creds
        cfg.connected = has_creds

    return cfg.model_dump()


@app.post("/api/v1/sessions/{session_id}/deploy")
async def deploy_session(session_id: str, req: DeployRequest) -> dict[str, Any]:
    rt = _get_runtime(session_id)
    if not rt.state.blueprint:
        raise HTTPException(status_code=400, detail="Blueprint non encore généré")

    cfg = rt.state.goodbarber_config
    client = GoodBarberBuilderClient(
        host=cfg.host,
        webzine_id=cfg.webzine_id,
        api_key=rt.api_key_secret,
        dry_run=cfg.dry_run,
    )
    ops = await client.deploy_blueprint(
        blueprint=rt.state.blueprint,
        palette_id=req.palette_id or rt.state.blueprint.selected_palette_id,
        season=req.season or rt.state.active_season,
    )
    rt.state.deploy_operations.extend(ops)
    if all(o.status == "completed" for o in ops):
        rt.state.phase = "deployed"
    return {
        "operations": [o.model_dump() for o in ops],
        "session": rt.state.model_dump(),
    }


@app.post("/api/v1/sessions/{session_id}/deploy/{journal_id}/undo")
async def undo_deploy_operation(session_id: str, journal_id: str) -> dict[str, Any]:
    rt = _get_runtime(session_id)
    cfg = rt.state.goodbarber_config
    client = GoodBarberBuilderClient(
        host=cfg.host,
        webzine_id=cfg.webzine_id,
        api_key=rt.api_key_secret,
        dry_run=cfg.dry_run,
    )
    undo_op = await client.undo_journal(journal_id)
    for op in rt.state.deploy_operations:
        if op.journal_id == journal_id and undo_op.status == "undone":
            op.status = "undone"
    rt.state.deploy_operations.append(undo_op)
    return {
        "operation": undo_op.model_dump(),
        "session": rt.state.model_dump(),
    }


async def _run_agent_job(rt: SessionRuntime, task: Literal["build", "chat"], message: str, resume: bool = False) -> None:
    """Background job: Gemini drives the GoodBarber MCP; milestones & reply commit BEFORE status=done."""
    state = rt.state

    def on_step(step_id: str, label_or_status: str, detail: str) -> str:
        if not step_id:
            step = AgentStep(id=f"st_{uuid4().hex[:8]}", label=label_or_status, status="running", timestamp=_now_iso())
            state.agent_steps.append(step)
            return step.id
        for st in state.agent_steps:
            if st.id == step_id:
                st.status = label_or_status  # type: ignore[assignment]
                st.detail = detail
        return step_id

    def on_milestone(key: str, label: str, status: str, detail: str) -> None:
        existing = next((m for m in state.agent_milestones if m.id == key), None)
        item = AgentStep(
            id=key,
            label=label,
            status=status,  # type: ignore[arg-type]
            detail=detail,
            timestamp=_now_iso(),
        )
        if existing is not None:
            state.agent_milestones[state.agent_milestones.index(existing)] = item
        else:
            state.agent_milestones.append(item)

    from time import perf_counter
    from google.genai import types

    t0 = perf_counter()
    webzine_id = state.goodbarber_config.webzine_id or ""
    final_status: Literal["done", "failed"] = "done"
    built_ok = False
    try:
        if task == "build" and not resume:
            rt.agent_contents = []
            reply, rt.agent_contents = await build_goodbarber_app(
                settings=settings,
                webzine_id=webzine_id,
                state=state,
                on_milestone=on_milestone,
                on_step=on_step,
                media_resolver=rt.media_resolver,
            )
            built_ok = True
        elif task == "build" and resume:
            prompt = RESUME_TASK
            rt.agent_contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))
            reply = await run_agent(
                settings,
                webzine_id,
                BASE_RULES,
                rt.agent_contents,
                on_step,
                media_resolver=rt.media_resolver,
                allow_image_tool=True,
            )
            built_ok = True
        else:
            prompt = f"Demande : {message}"
            if not rt.agent_contents:
                prompt = f"{CHAT_TASK}\n\nApproche :\n{state.approach or ''}\n\nDonnées :\n{build_context(state)}\n\n{prompt}"
            rt.agent_contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))
            reply = await run_agent(
                settings,
                webzine_id,
                BASE_RULES,
                rt.agent_contents,
                on_step,
                media_resolver=rt.media_resolver,
                allow_image_tool=True,
            )
    except McpNotConnectedError as exc:
        reply, final_status = str(exc), "failed"
    except Exception as exc:  # surfaced in the chat, the job must not die silently
        while isinstance(exc, BaseExceptionGroup) and exc.exceptions:  # MCP/anyio wrap the real cause
            exc = exc.exceptions[0]
        logger.exception("GoodBarber agent failed", exc_info=exc)
        reply, final_status = f"L'agent s'est arrêté sur une erreur : {type(exc).__name__}: {exc}", "failed"

    for st in state.agent_steps:  # a step cut by an error must not spin forever
        if st.status == "running":
            st.status = "failed"
    for ms in state.agent_milestones:
        if ms.status == "running":
            ms.status = "failed" if final_status == "failed" else "done"

    elapsed_ms = int((perf_counter() - t0) * 1000)
    state.telemetry.generation_duration_ms += elapsed_ms
    if settings.gemini_architect_model and settings.gemini_architect_model not in state.telemetry.models_used:
        state.telemetry.models_used.append(settings.gemini_architect_model)

    for attempt in range(3):  # the preview call fails now and then right after a build: no link meant no demo
        try:
            state.preview_url, state.preview_expires_at = await fetch_preview(webzine_id)
        except Exception:  # noqa: BLE001
            logger.warning("preview link attempt %d failed", attempt + 1, exc_info=True)
        if state.preview_url:
            break
        await asyncio.sleep(3)
    if state.preview_url:
        if rt.shots_job and not rt.shots_job.done():
            rt.shots_job.cancel()  # a newer version of the app replaces the capture in progress
        rt.shots_job = asyncio.create_task(_refresh_preview_shots(rt, webzine_id, state.preview_url))

    # CRITICAL: append assistant reply & preview_url BEFORE marking agent_status done/failed,
    # so frontend polling never stops before receiving the assistant's response.
    clean_reply = (reply or "").strip() or "Modifications appliquées dans GoodBarber."
    state.chat_history.append(
        McpChatMessage(
            id=f"msg_{uuid4().hex[:8]}",
            role="assistant",
            content=clean_reply,
            timestamp=_now_iso(),
            dry_run=False,
        )
    )
    if built_ok:
        state.app_built = True
    state.agent_status = final_status


async def _refresh_preview_shots(rt: SessionRuntime, webzine_id: str, preview_url: str) -> None:
    """Capture every menu page of the real preview for the studio phone (background, best effort)."""
    state = rt.state
    state.preview_shots_status = "running"
    try:
        shots = await capture_pages(preview_url, await fetch_menu_pages(webzine_id))
        if shots:
            for old in state.preview_shots:
                MEDIA_FILES.pop(old.image_url.rsplit("/", 1)[-1], None)
            fresh = []
            for page_id, title, data in shots:
                media_id = f"shot_{uuid4().hex[:10]}"
                MEDIA_FILES[media_id] = (data, "image/jpeg")
                fresh.append(PreviewShot(page_id=page_id, title=title, image_url=f"/api/v1/media/{media_id}"))
            state.preview_shots = fresh
    except Exception:  # noqa: BLE001 - the phone keeps its previous captures
        logger.exception("Preview capture failed")
    # Not in `finally`: a cancelled capture must not flag the newer one as done.
    state.preview_shots_status = "done"


def _start_agent(rt: SessionRuntime, task: Literal["build", "chat"], message: str = "", resume: bool = False) -> None:
    if rt.state.agent_status == "running":
        raise HTTPException(status_code=409, detail="L'agent travaille déjà sur l'app.")
    if not is_connected():
        raise HTTPException(
            status_code=400,
            detail="GoodBarber MCP non connecté : lancez `cd backend && uv run python scripts/gb_mcp_login.py`.",
        )
    if not settings.gemini_api_key.strip():
        raise HTTPException(status_code=400, detail="GEMINI_API_KEY manquant : l'agent ne peut pas travailler.")
    rt.state.mcp_connected = True
    rt.state.agent_status = "running"
    rt.state.agent_task = task
    if not resume:
        rt.state.agent_steps = []
        if task == "build":
            rt.state.agent_milestones = []
    rt.agent_job = asyncio.create_task(_run_agent_job(rt, task, message, resume))


@app.post("/api/v1/sessions/{session_id}/choose", response_model=SessionState)
async def choose_company(session_id: str, body: ChooseCompanyRequest) -> SessionState:
    """Resume the analysis paused on homonyms, with the company the user picked."""
    rt = _get_runtime(session_id)
    req = rt.pending_request
    if rt.state.phase != "awaiting_choice" or req is None:
        raise HTTPException(status_code=409, detail="Aucun choix d'entreprise en attente.")
    cands = rt.state.company_candidates
    if body.index is not None and not 0 <= body.index < len(cands):
        raise HTTPException(status_code=400, detail="Choix inconnu.")
    query = candidate_query(cands[body.index]) if body.index is not None else req.query
    rt.pending_request = None
    rt.pipeline_done = False
    rt.state.company_candidates = []
    asyncio.create_task(_run_session_pipeline(rt, req.model_copy(update={"query": query, "skip_homonyms": True})))
    rt.state.phase = "analyzing"
    return rt.state


@app.post("/api/v1/sessions/{session_id}/build", response_model=SessionState)
async def build_app(session_id: str, resume: bool = False) -> SessionState:
    """resume=true continues an interrupted build without the reset."""
    rt = _get_runtime(session_id)
    if not rt.state.blueprint:
        raise HTTPException(status_code=400, detail="L'analyse n'est pas terminée.")
    _start_agent(rt, "build", resume=resume)
    return rt.state


@app.post("/api/v1/sessions/{session_id}/preview/refresh", response_model=SessionState)
async def refresh_session_preview(session_id: str) -> SessionState:
    rt = SESSIONS.get(session_id)
    if not rt:
        raise HTTPException(status_code=404, detail="Session introuvable.")
    webzine_id = rt.state.goodbarber_config.webzine_id or ""
    if not webzine_id or not is_connected():
        raise HTTPException(status_code=400, detail="GoodBarber MCP non connecté.")
    try:
        url, expires_at = await fetch_preview(webzine_id)
        if url:
            rt.state.preview_url = url
            rt.state.preview_expires_at = expires_at
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Impossible d'actualiser l'aperçu : {exc}") from exc
    return rt.state


@app.post("/api/v1/sessions/{session_id}/chat", response_model=SessionState)
async def chat_agent(session_id: str, req: ChatRequest) -> SessionState:
    rt = _get_runtime(session_id)
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message vide.")
    rt.state.chat_history.append(
        McpChatMessage(id=f"msg_{uuid4().hex[:8]}", role="user", content=message, timestamp=_now_iso(), dry_run=False)
    )
    _start_agent(rt, "chat", message)
    return rt.state


@app.get("/api/v1/admin/metrics")
async def admin_metrics() -> dict[str, Any]:
    sessions = [rt.state for rt in SESSIONS.values()]
    total_sessions = len(sessions)
    deployed_sessions = sum(1 for s in sessions if s.phase == "deployed")
    durations = [s.telemetry.generation_duration_ms for s in sessions if s.telemetry.generation_duration_ms > 0]
    avg_ms = int(sum(durations) / len(durations)) if durations else 0
    total_in = sum(s.telemetry.total_input_tokens for s in sessions)
    total_out = sum(s.telemetry.total_output_tokens for s in sessions)
    total_usd = round(sum(s.telemetry.estimated_cost_usd for s in sessions), 6)
    total_eur = round(sum(s.telemetry.estimated_cost_eur for s in sessions), 6)

    recent_ops: list[dict[str, Any]] = []
    for s in sessions:
        for op in s.deploy_operations[-5:]:
            recent_ops.append(op.model_dump())

    breakdown = [
        {
            "session_id": s.session_id,
            "business_name": s.osint_bundle.business_name if s.osint_bundle else "N/A",
            "phase": s.phase,
            "generation_duration_ms": s.telemetry.generation_duration_ms,
            "estimated_cost_eur": s.telemetry.estimated_cost_eur,
        }
        for s in sessions
    ]

    return {
        "total_sessions": total_sessions,
        "deployed_sessions": deployed_sessions,
        "avg_generation_ms": avg_ms,
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "total_cost_usd": total_usd,
        "total_cost_eur": total_eur,
        "gemini_mode": settings.gemini_mode,
        "recent_operations": recent_ops[-20:],
        "sessions_breakdown": breakdown,
    }

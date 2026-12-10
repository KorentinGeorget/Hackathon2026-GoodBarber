from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.osint import (
    CompetitorItem,
    ContradictionItem,
    FactCategory,
    FactItem,
    FactOrigin,
    GoodBarberHost,
    InterviewQuestion,
    OsintBundle,
    SeasonMode,
    SectorType,
    CompanyCandidate,
    SessionPhase,
)


class CategoryCompleteness(BaseModel):
    category: FactCategory
    label: str
    score: int = Field(ge=0, le=100)
    collected_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)


class CompletenessScore(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    reliability_score: int = Field(ge=0, le=100)
    categories: list[CategoryCompleteness]


class ColorPalette6(BaseModel):
    id: str
    name: str
    mood_tagline: str
    primary: str
    primary_dark: str
    accent: str
    background: str
    surface: str
    text_primary: str
    wcag_before_ratio: float
    wcag_after_ratio: float
    wcag_level: Literal["AA", "AAA"]
    uplift_notes: str


class AppSectionItem(BaseModel):
    id: str
    title: str
    subtitle: str
    meta: str | None = None
    badge: str | None = None
    origin: FactOrigin


class AppSection(BaseModel):
    id: str
    goodbarber_type: str
    title: str
    icon: str
    origin: FactOrigin
    rationale: str
    offline_capable: bool
    season_priority: Literal["both", "high", "low"]
    items: list[AppSectionItem] = Field(default_factory=list)


class PersonaFeedback(BaseModel):
    persona_name: str
    role: str
    score: int = Field(ge=0, le=100)
    verdict: Literal["approved", "improved"]
    critique: str
    fix_applied: str


class PushCampaign(BaseModel):
    title: str
    body: str
    timing: str
    target_audience: str


class LaunchKit(BaseModel):
    app_store_title: str
    app_store_subtitle: str
    app_store_description: str
    aso_keywords: list[str]
    push_campaigns: list[PushCampaign]
    vitrine_qr_headline: str
    vitrine_qr_subline: str
    vitrine_qr_url: str
    agency_pitch: str


class TelemetrySummary(BaseModel):
    session_id: str
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    estimated_cost_eur: float = 0.0
    generation_duration_ms: int = 0
    models_used: list[str] = Field(default_factory=list)
    gemini_mode: Literal["live", "mock_fallback"] = "mock_fallback"


class SeasonalCopyVariant(BaseModel):
    banner_title: str
    banner_cta: str
    highlighted_section_ids: list[str] = Field(default_factory=list)


class SeasonalCopy(BaseModel):
    high: SeasonalCopyVariant
    low: SeasonalCopyVariant


class OpenDataHighlight(BaseModel):
    dataset: str
    badge: str
    detail: str


class AppBlueprint(BaseModel):
    app_name: str
    tagline: str
    sector: SectorType
    summary: str
    target_audiences: list[str]
    selected_palette_id: str
    palettes: list[ColorPalette6]
    sections: list[AppSection]
    custom_code_title: str
    custom_code_html: str
    personas_qa: list[PersonaFeedback]
    seasonal_copy: SeasonalCopy
    open_data_highlights: list[OpenDataHighlight]
    competitor_radar: list[CompetitorItem]
    launch_kit: LaunchKit
    facts: list[FactItem]
    offline_strategy: str


class GoodBarberOperation(BaseModel):
    operation_id: str
    function_id: str
    label: str
    status: Literal["completed", "undone", "failed"]
    dry_run: bool
    journal_id: str
    idempotency_key: str
    timestamp: str
    http_status: int
    detail: str


class McpProposedAction(BaseModel):
    action_id: str
    tool_name: str
    summary: str
    irreversible: bool
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: Literal["pending_confirmation", "executed", "cancelled"]


class McpChatMessage(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    timestamp: str
    proposed_action: McpProposedAction | None = None
    dry_run: bool = True


class TimelineStep(BaseModel):
    id: str
    step: str
    label: str
    status: Literal["running", "done", "warning"]
    detail: str
    timestamp: str


class PreviewShot(BaseModel):
    """Screenshot of one page of the real GoodBarber preview (served by /api/v1/media)."""

    page_id: str
    title: str
    image_url: str


class AgentStep(BaseModel):
    """One MCP tool call or build milestone, shown live in the studio."""

    id: str
    label: str
    status: Literal["pending", "running", "done", "failed"]
    detail: str = ""
    timestamp: str


class GoodBarberConfigState(BaseModel):
    connected: bool = False
    dry_run: bool = True
    host: GoodBarberHost = "classic.goodbarber.dev"
    webzine_id: str | None = None
    app_title: str | None = None
    app_family: str | None = None  # "classic" (Contenu) or "commerce" (eCommerce), read from the key


class SessionState(BaseModel):
    session_id: str
    phase: SessionPhase = "idle"
    created_at: str
    osint_bundle: OsintBundle | None = None
    completeness: CompletenessScore | None = None
    contradictions: list[ContradictionItem] = Field(default_factory=list)
    interview_questions: list[InterviewQuestion] = Field(default_factory=list)
    blueprint: AppBlueprint | None = None
    active_season: SeasonMode = "high"
    goodbarber_config: GoodBarberConfigState = Field(
        default_factory=GoodBarberConfigState
    )
    deploy_operations: list[GoodBarberOperation] = Field(default_factory=list)
    chat_history: list[McpChatMessage] = Field(default_factory=list)
    telemetry: TelemetrySummary
    timeline: list[TimelineStep] = Field(default_factory=list)
    # Free-text brief that guides the agent (drafted by us, rewritten by the user)
    approach: str | None = None
    # GoodBarber MCP agent: build (reset + creation) and chat adjustments
    agent_status: Literal["idle", "running", "done", "failed"] = "idle"
    agent_task: Literal["build", "chat"] | None = None
    agent_steps: list[AgentStep] = Field(default_factory=list)
    agent_milestones: list[AgentStep] = Field(default_factory=list)
    app_built: bool = False
    preview_url: str | None = None
    preview_expires_at: str | None = None
    preview_shots: list[PreviewShot] = Field(default_factory=list)
    # Several registered companies share the typed name: the user picks one (phase "awaiting_choice")
    company_candidates: list[CompanyCandidate] = Field(default_factory=list)
    preview_shots_status: Literal["idle", "running", "done"] = "idle"
    mcp_connected: bool = False

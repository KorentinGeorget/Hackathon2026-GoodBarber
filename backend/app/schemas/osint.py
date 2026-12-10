from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FactOrigin = Literal["collected", "generated", "validated"]
FactStatus = Literal["verified", "conflicting", "missing", "draft"]
FactCategory = Literal["identity", "contact", "services", "communication", "media"]
SessionPhase = Literal["idle", "analyzing", "awaiting_validation", "studio", "deployed"]
SectorType = Literal[
    "restaurant",
    "artisan_commerce",
    "hotel_tourism",
    "culture_event",
    "association_collectivite",
    "local_service",
]
GoodBarberHost = Literal["classic.goodbarber.dev", "commerce.goodbarber.dev"]
SeasonMode = Literal["high", "low"]


class FactItem(BaseModel):
    id: str
    category: FactCategory
    field: str
    label: str
    value: str
    source: str
    confidence: float = Field(ge=0.0, le=1.0)
    origin: FactOrigin
    status: FactStatus


class SourceSnippet(BaseModel):
    source_name: str
    url: str | None = None
    snippet: str
    fetched_at: str
    rating: float | None = None


class ContradictionOption(BaseModel):
    id: str
    value: str
    source: str
    confidence: float = Field(ge=0.0, le=1.0)


class ContradictionItem(BaseModel):
    id: str
    field: str
    label: str
    description: str
    options: list[ContradictionOption]
    resolved: bool = False
    chosen_option_id: str | None = None
    resolved_value: str | None = None


class InterviewQuestion(BaseModel):
    id: str
    field: str
    question: str
    placeholder: str
    quick_options: list[str] = Field(default_factory=list)
    answered: bool = False
    answer: str | None = None


class OpenDataItem(BaseModel):
    dataset: str
    title: str
    insight: str
    source_url: str


class CompetitorItem(BaseModel):
    name: str
    distance_km: float
    rating: float
    has_app: bool
    strengths: list[str]
    gap_opportunity: str


class OsintPhoto(BaseModel):
    url: str
    description: str | None = None
    kind: str | None = None
    source_url: str | None = None


class OsintSocial(BaseModel):
    network: str
    url: str | None = None
    handle: str | None = None


class OsintBundle(BaseModel):
    bundle_id: str
    business_name: str
    sector_hint: SectorType | None = None
    city: str
    department: str
    website_url: str | None = None
    siret: str | None = None
    has_online_presence: bool = True
    facts: list[FactItem] = Field(default_factory=list)
    reviews: list[SourceSnippet] = Field(default_factory=list)
    open_data_corsica: list[OpenDataItem] = Field(default_factory=list)
    competitors: list[CompetitorItem] = Field(default_factory=list)
    raw_notes: str | None = None
    prompt_injection_flags: list[str] = Field(default_factory=list)
    logo_url: str | None = None
    logo_background_hex: str | None = None
    brand_colors: list[str] = Field(default_factory=list)
    brand_fonts: list[str] = Field(default_factory=list)
    media_photos: list[OsintPhoto] = Field(default_factory=list)
    social_links: list[OsintSocial] = Field(default_factory=list)

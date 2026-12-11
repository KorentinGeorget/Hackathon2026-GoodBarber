from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FactOrigin = Literal["collected", "generated", "validated"]
FactStatus = Literal["verified", "conflicting", "missing", "draft"]
FactCategory = Literal["identity", "contact", "services", "communication", "media"]
SessionPhase = Literal["idle", "analyzing", "awaiting_choice", "awaiting_validation", "studio", "deployed"]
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
    author: str | None = None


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
    website: str | None = None
    match: str | None = None
    positioning: str | None = None
    weaknesses: list[str] = Field(default_factory=list)
    price_level: str | None = None
    tone: str | None = None
    site_features: list[str] = Field(default_factory=list)
    standout: list[str] = Field(default_factory=list)
    rating_count: int | None = None


class OsintReferenceCompany(BaseModel):
    name: str
    website: str | None = None
    positioning: str | None = None
    tone: str | None = None
    rating: float | None = None
    standout: list[str] = Field(default_factory=list)
    site_features: list[str] = Field(default_factory=list)


class OsintExpectedFeature(BaseModel):
    feature: str
    why: str | None = None
    priority: str | None = None


class CompanyCandidate(BaseModel):
    """One registered company matching the typed name (homonyms are offered before the OSINT runs)."""

    name: str
    city: str
    postal_code: str = ""
    siren: str = ""


class OsintRating(BaseModel):
    """Public rating on a listing (Google Maps, Tripadvisor…), as measured by the OSINT."""

    platform: str
    rating: float | None = None
    count: int | None = None
    url: str | None = None


class OsintPortfolioItem(BaseModel):
    title: str
    description: str | None = None
    category: str | None = None
    url: str | None = None
    image_url: str | None = None


class OsintInspiration(BaseModel):
    area: str | None = None
    summary: str | None = None
    tone_of_voice: str | None = None
    price_positioning: str | None = None
    client_color_position: str | None = None
    common_services: list[str] = Field(default_factory=list)
    services_missing_for_client: list[str] = Field(default_factory=list)
    typical_site_sections: list[str] = Field(default_factory=list)
    design_trends: list[str] = Field(default_factory=list)
    differentiators: list[str] = Field(default_factory=list)
    gaps_opportunities: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    font_trends: list[str] = Field(default_factory=list)
    best_in_sector: list[OsintReferenceCompany] = Field(default_factory=list)
    unique_services: list[str] = Field(default_factory=list)
    advantages_to_highlight: list[str] = Field(default_factory=list)
    expected_features: list[OsintExpectedFeature] = Field(default_factory=list)
    notes: str | None = None


class OsintPhoto(BaseModel):
    url: str
    description: str | None = None
    kind: str | None = None
    source_url: str | None = None


class OsintVideo(BaseModel):
    url: str
    title: str | None = None
    thumbnail: str | None = None
    description: str | None = None


class OsintSocial(BaseModel):
    network: str
    url: str | None = None
    handle: str | None = None


class OsintService(BaseModel):
    title: str
    description: str | None = None
    price: str | None = None


class OsintArticle(BaseModel):
    title: str
    summary: str | None = None
    content: str | None = None
    url: str | None = None
    date: str | None = None
    image_url: str | None = None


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
    media_videos: list[OsintVideo] = Field(default_factory=list)
    social_links: list[OsintSocial] = Field(default_factory=list)
    services_detail: list[OsintService] = Field(default_factory=list)
    scraped_articles: list[OsintArticle] = Field(default_factory=list)
    portfolio_items: list[OsintPortfolioItem] = Field(default_factory=list)
    osint_events: list[str] = Field(default_factory=list)
    seasonality: list[str] = Field(default_factory=list)
    audience_targets: list[str] = Field(default_factory=list)
    service_area: list[str] = Field(default_factory=list)
    visual_mood: str | None = None
    photo_style: str | None = None
    review_merits: list[str] = Field(default_factory=list)
    best_quotes: list[str] = Field(default_factory=list)
    seo_keywords: list[str] = Field(default_factory=list)
    faq_questions: list[str] = Field(default_factory=list)
    inspiration: OsintInspiration | None = None
    # OSINT v6: proof, voice and conversion data
    ratings: list[OsintRating] = Field(default_factory=list)
    trust_signals: list[str] = Field(default_factory=list)
    brand_voice: str | None = None
    signature_phrases: list[str] = Field(default_factory=list)
    booking_links: list[str] = Field(default_factory=list)
    cta_texts: list[str] = Field(default_factory=list)
    languages_offered: list[str] = Field(default_factory=list)
    mission: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    site_nav: list[str] = Field(default_factory=list)

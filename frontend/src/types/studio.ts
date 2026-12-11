export type FactOrigin = "collected" | "generated" | "validated";
export type FactStatus = "verified" | "conflicting" | "missing" | "draft";
export type FactCategory =
  | "identity"
  | "contact"
  | "services"
  | "communication"
  | "media";
export type SessionPhase =
  | "idle"
  | "analyzing"
  | "awaiting_choice"
  | "awaiting_validation"
  | "studio"
  | "deployed";
export type SectorType =
  | "restaurant"
  | "artisan_commerce"
  | "hotel_tourism"
  | "culture_event"
  | "association_collectivite"
  | "local_service";
export type GoodBarberHost =
  | "classic.goodbarber.dev"
  | "commerce.goodbarber.dev";
export type SeasonMode = "high" | "low";
export type RegenerateTarget =
  | "identity"
  | "palettes"
  | "sections"
  | "custom_code"
  | "launch_kit"
  | "all";

export interface AttachmentItem {
  filename: string;
  mime_type: string;
  base64_data: string;
}

export interface FactItem {
  id: string;
  category: FactCategory;
  field: string;
  label: string;
  value: string;
  source: string;
  confidence: number;
  origin: FactOrigin;
  status: FactStatus;
}

export interface SourceSnippet {
  source_name: string;
  url: string | null;
  snippet: string;
  fetched_at: string;
  rating: number | null;
  author?: string | null;
}

export interface ContradictionOption {
  id: string;
  value: string;
  source: string;
  confidence: number;
}

export interface ContradictionItem {
  id: string;
  field: string;
  label: string;
  description: string;
  options: ContradictionOption[];
  resolved: boolean;
  chosen_option_id: string | null;
  resolved_value: string | null;
}

export interface InterviewQuestion {
  id: string;
  field: string;
  question: string;
  placeholder: string;
  quick_options: string[];
  answered: boolean;
  answer: string | null;
}

export interface OpenDataItem {
  dataset: string;
  title: string;
  insight: string;
  source_url: string;
}

export interface CompetitorItem {
  name: string;
  distance_km: number;
  rating: number;
  has_app: boolean;
  strengths: string[];
  gap_opportunity: string;
  website?: string | null;
  match?: string | null;
  positioning?: string | null;
  weaknesses?: string[];
  price_level?: string | null;
  tone?: string | null;
  site_features?: string[];
  standout?: string[];
  rating_count?: number | null;
}

export interface OsintReferenceCompany {
  name: string;
  website?: string | null;
  positioning?: string | null;
  tone?: string | null;
  rating?: number | null;
  standout?: string[];
  site_features?: string[];
}

export interface OsintExpectedFeature {
  feature: string;
  why?: string | null;
  priority?: string | null;
}

export interface OsintPortfolioItem {
  title: string;
  description?: string | null;
  category?: string | null;
  url?: string | null;
  image_url?: string | null;
}

export interface OsintInspiration {
  area?: string | null;
  summary?: string | null;
  tone_of_voice?: string | null;
  price_positioning?: string | null;
  client_color_position?: string | null;
  common_services?: string[];
  services_missing_for_client?: string[];
  typical_site_sections?: string[];
  design_trends?: string[];
  differentiators?: string[];
  gaps_opportunities?: string[];
  recommendations?: string[];
  font_trends?: string[];
  best_in_sector?: OsintReferenceCompany[];
  unique_services?: string[];
  advantages_to_highlight?: string[];
  expected_features?: OsintExpectedFeature[];
  notes?: string | null;
}

export interface OsintPhoto {
  url: string;
  description?: string | null;
  kind?: string | null;
  source_url?: string | null;
}

export interface OsintVideo {
  url: string;
  title?: string | null;
  thumbnail?: string | null;
  description?: string | null;
}

export interface OsintSocial {
  network: string;
  url?: string | null;
  handle?: string | null;
}

export interface OsintService {
  title: string;
  description?: string | null;
  price?: string | null;
}

export interface OsintArticle {
  title: string;
  summary?: string | null;
  content?: string | null;
  url?: string | null;
  date?: string | null;
  image_url?: string | null;
}

export interface OsintBundle {
  bundle_id: string;
  business_name: string;
  sector_hint: SectorType | null;
  city: string;
  department: string;
  website_url: string | null;
  siret: string | null;
  has_online_presence: boolean;
  facts: FactItem[];
  reviews: SourceSnippet[];
  open_data_corsica: OpenDataItem[];
  competitors: CompetitorItem[];
  raw_notes: string | null;
  prompt_injection_flags: string[];
  logo_url?: string | null;
  logo_background_hex?: string | null;
  brand_colors?: string[];
  brand_fonts?: string[];
  media_photos?: OsintPhoto[];
  media_videos?: OsintVideo[];
  social_links?: OsintSocial[];
  services_detail?: OsintService[];
  scraped_articles?: OsintArticle[];
  portfolio_items?: OsintPortfolioItem[];
  osint_events?: string[];
  seasonality?: string[];
  audience_targets?: string[];
  service_area?: string[];
  visual_mood?: string | null;
  photo_style?: string | null;
  review_merits?: string[];
  best_quotes?: string[];
  seo_keywords?: string[];
  faq_questions?: string[];
  inspiration?: OsintInspiration | null;
  ratings?: OsintRating[];
  trust_signals?: string[];
  brand_voice?: string | null;
  signature_phrases?: string[];
  booking_links?: string[];
  cta_texts?: string[];
  languages_offered?: string[];
  mission?: string | null;
  hashtags?: string[];
  site_nav?: string[];
}

export interface CompanyCandidate {
  name: string;
  city: string;
  postal_code: string;
  siren: string;
}

export interface OsintRating {
  platform: string;
  rating: number | null;
  count: number | null;
  url: string | null;
}

export interface CategoryCompleteness {
  category: FactCategory;
  label: string;
  score: number;
  collected_count: number;
  missing_count: number;
}

export interface CompletenessScore {
  overall_score: number;
  reliability_score: number;
  categories: CategoryCompleteness[];
}

export interface ColorPalette6 {
  id: string;
  name: string;
  mood_tagline: string;
  primary: string;
  primary_dark: string;
  accent: string;
  background: string;
  surface: string;
  text_primary: string;
  wcag_before_ratio: number;
  wcag_after_ratio: number;
  wcag_level: "AA" | "AAA";
  uplift_notes: string;
}

export interface AppSectionItem {
  id: string;
  title: string;
  subtitle: string;
  meta: string | null;
  badge: string | null;
  origin: FactOrigin;
}

export interface AppSection {
  id: string;
  goodbarber_type: string;
  title: string;
  icon: string;
  origin: FactOrigin;
  rationale: string;
  offline_capable: boolean;
  season_priority: "both" | "high" | "low";
  items: AppSectionItem[];
}

export interface PersonaFeedback {
  persona_name: string;
  role: string;
  score: number;
  verdict: "approved" | "improved";
  critique: string;
  fix_applied: string;
}

export interface PushCampaign {
  title: string;
  body: string;
  timing: string;
  target_audience: string;
}

export interface LaunchKit {
  app_store_title: string;
  app_store_subtitle: string;
  app_store_description: string;
  aso_keywords: string[];
  push_campaigns: PushCampaign[];
  vitrine_qr_headline: string;
  vitrine_qr_subline: string;
  vitrine_qr_url: string;
  agency_pitch: string;
}

export interface TelemetrySummary {
  session_id: string;
  total_input_tokens: number;
  total_output_tokens: number;
  estimated_cost_usd: number;
  estimated_cost_eur: number;
  generation_duration_ms: number;
  models_used: string[];
  gemini_mode: "live" | "mock_fallback";
}

export interface SeasonalCopyVariant {
  banner_title: string;
  banner_cta: string;
  highlighted_section_ids: string[];
}

export interface OpenDataHighlight {
  dataset: string;
  badge: string;
  detail: string;
}

export interface AppBlueprint {
  app_name: string;
  tagline: string;
  sector: SectorType;
  summary: string;
  target_audiences: string[];
  selected_palette_id: string;
  palettes: ColorPalette6[];
  sections: AppSection[];
  custom_code_title: string;
  custom_code_html: string;
  personas_qa: PersonaFeedback[];
  seasonal_copy: {
    high: SeasonalCopyVariant;
    low: SeasonalCopyVariant;
  };
  open_data_highlights: OpenDataHighlight[];
  competitor_radar: CompetitorItem[];
  launch_kit: LaunchKit;
  facts: FactItem[];
  offline_strategy: string;
}

export interface GoodBarberOperation {
  operation_id: string;
  function_id: string;
  label: string;
  status: "completed" | "undone" | "failed";
  dry_run: boolean;
  journal_id: string;
  idempotency_key: string;
  timestamp: string;
  http_status: number;
  detail: string;
}

export interface ProposedAction {
  action_id: string;
  tool_name: string;
  summary: string;
  irreversible: boolean;
  arguments: Record<string, unknown>;
  status: "pending_confirmation" | "executed" | "cancelled";
}

export interface McpChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  proposed_action: ProposedAction | null;
  dry_run: boolean;
}

export interface TimelineStep {
  id: string;
  step: string;
  label: string;
  status: "running" | "done" | "warning";
  detail: string;
  timestamp: string;
}

export interface GoodBarberConfig {
  connected: boolean;
  dry_run: boolean;
  host: GoodBarberHost;
  webzine_id: string | null;
  app_title: string | null;
  app_family: string | null;
}

export interface SessionState {
  session_id: string;
  phase: SessionPhase;
  created_at: string;
  osint_bundle: OsintBundle | null;
  completeness: CompletenessScore | null;
  contradictions: ContradictionItem[];
  interview_questions: InterviewQuestion[];
  blueprint: AppBlueprint | null;
  active_season: SeasonMode;
  goodbarber_config: GoodBarberConfig;
  deploy_operations: GoodBarberOperation[];
  chat_history: McpChatMessage[];
  telemetry: TelemetrySummary;
  timeline: TimelineStep[];
  approach: string | null;
  agent_status: "idle" | "running" | "done" | "failed";
  agent_task: "build" | "chat" | null;
  agent_steps: AgentStep[];
  agent_milestones?: AgentStep[];
  app_built: boolean;
  preview_url: string | null;
  preview_expires_at: string | null;
  preview_shots: PreviewShot[];
  /** Several registered companies share the typed name (phase "awaiting_choice"). */
  company_candidates?: CompanyCandidate[];
  preview_shots_status: "idle" | "running" | "done";
  mcp_connected: boolean;
}

/** Screenshot of one page of the real GoodBarber preview; image_url is served by the backend. */
export interface PreviewShot {
  page_id: string;
  title: string;
  image_url: string;
}

export interface AgentStep {
  id: string;
  label: string;
  status: "pending" | "running" | "done" | "failed";
  detail: string;
  timestamp: string;
}

export interface AdminMetrics {
  total_sessions: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  total_cost_eur: number;
  avg_duration_ms: number;
  recent_operations: GoodBarberOperation[];
  sessions: Array<{
    session_id: string;
    business_name: string;
    phase: SessionPhase;
    created_at: string;
    cost_eur: number;
    duration_ms: number;
    gemini_mode: "live" | "mock_fallback";
  }>;
}

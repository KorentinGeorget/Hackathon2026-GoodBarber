import type {
  AdminMetrics,
  AttachmentItem,
  GoodBarberOperation,
  RegenerateTarget,
  SeasonMode,
  SessionState,
} from "@/types/studio";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });

  if (!res.ok) {
    let detail = `Erreur HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        detail =
          typeof errBody.detail === "string"
            ? errBody.detail
            : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }

  return res.json() as Promise<T>;
}

export async function getHealth(): Promise<{ status: string }> {
  return apiFetch("/api/v1/health");
}

export interface CreateSessionPayload {
  query?: string;
  osint_bundle?: Record<string, unknown>;
  attachments?: AttachmentItem[];
  attachment_base64?: string;
  attachment_mime?: string;
  attachment_name?: string;
  audio_base64?: string;
  audio_mime?: string;
  logo_url?: string;
  logo_base64?: string;
  logo_mime_type?: string;
}

export async function createSession(
  payload: CreateSessionPayload
): Promise<SessionState> {
  const firstAttachment = payload.attachments?.[0];
  const body = {
    query: payload.query,
    osint_bundle: payload.osint_bundle,
    attachments: payload.attachments,
    media_base64: payload.attachment_base64 ?? firstAttachment?.base64_data,
    media_mime_type: payload.attachment_mime ?? firstAttachment?.mime_type,
    media_filename: payload.attachment_name ?? firstAttachment?.filename,
    audio_base64: payload.audio_base64,
    audio_mime_type: payload.audio_mime,
    logo_url: payload.logo_url,
    logo_base64: payload.logo_base64,
    logo_mime_type: payload.logo_mime_type,
  };
  const res = await apiFetch<SessionState | { session_id: string }>(
    "/api/v1/sessions",
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );
  if ("created_at" in res) return res;
  return getSession(res.session_id);
}

export interface SavedDossier {
  id: string;
  name: string;
  city: string;
}

/** Research files kept by the backend: replaying one costs no research run. */
export async function listDossiers(): Promise<SavedDossier[]> {
  return apiFetch("/api/v1/dossiers");
}

export async function getDossier(id: string): Promise<Record<string, unknown>> {
  return apiFetch(`/api/v1/dossiers/${encodeURIComponent(id)}`);
}

export async function ingestOsint(
  rawJson: Record<string, unknown>
): Promise<SessionState> {
  const res = await apiFetch<SessionState | { session_id: string }>(
    "/api/v1/ingest/osint",
    {
      method: "POST",
      body: JSON.stringify(rawJson),
    }
  );
  if ("created_at" in res) return res;
  return getSession(res.session_id);
}

export async function getSession(sessionId: string): Promise<SessionState> {
  return apiFetch(`/api/v1/sessions/${encodeURIComponent(sessionId)}`);
}

export interface ResolvePayload {
  contradiction_resolutions?: Record<string, string>;
  interview_answers?: Record<string, string>;
  selected_palette_id?: string;
  active_season?: SeasonMode;
  fact_updates?: Record<string, string>;
  edited_facts?: Array<{ id: string; value: string }>;
  section_order?: string[];
  section_titles?: Record<string, string>;
  approach?: string;
  logo_url?: string;
  logo_base64?: string;
  logo_mime_type?: string;
  proceed_to_studio?: boolean;
}

export async function resolveSession(
  sessionId: string,
  payload: ResolvePayload
): Promise<SessionState> {
  const editedFacts =
    payload.edited_facts ??
    (payload.fact_updates
      ? Object.entries(payload.fact_updates).map(([id, value]) => ({
          id,
          value,
        }))
      : undefined);

  return apiFetch(`/api/v1/sessions/${encodeURIComponent(sessionId)}/resolve`, {
    method: "POST",
    body: JSON.stringify({
      ...payload,
      edited_facts: editedFacts,
    }),
  });
}

export async function regenerateSession(
  sessionId: string,
  target: RegenerateTarget,
  instruction?: string
): Promise<SessionState> {
  return apiFetch(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/regenerate`,
    {
      method: "POST",
      body: JSON.stringify({
        target,
        instruction: instruction?.trim() || null,
      }),
    }
  );
}

export async function deployToGoodBarber(
  sessionId: string
): Promise<SessionState> {
  const res = await apiFetch<SessionState | { session: SessionState }>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/deploy`,
    {
      method: "POST",
      body: JSON.stringify({}),
    }
  );
  return "session" in res ? res.session : res;
}

export async function undoGoodBarberOperation(
  sessionId: string,
  journalId: string
): Promise<SessionState> {
  const res = await apiFetch<SessionState | { session: SessionState }>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/deploy/${encodeURIComponent(journalId)}/undo`,
    {
      method: "POST",
    }
  );
  return "session" in res ? res.session : res;
}

// Still imported by the obsolete V1 components (StudioWorkspace), kept so they compile.
export interface ChatPayload {
  message: string;
  confirm_action_id?: string;
  cancel_action_id?: string;
}

// The GoodBarber MCP agent runs in the background: both calls return at once,
// then the session is polled while agent_status is "running".
export async function startBuild(sessionId: string, resume = false): Promise<SessionState> {
  const query = resume ? "?resume=true" : "";
  return apiFetch(`/api/v1/sessions/${encodeURIComponent(sessionId)}/build${query}`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

/** index null: none of the candidates, search with the text as typed. */
export async function chooseCompany(sessionId: string, index: number | null): Promise<SessionState> {
  return apiFetch(`/api/v1/sessions/${encodeURIComponent(sessionId)}/choose`, {
    method: "POST",
    body: JSON.stringify({ index }),
  });
}

export async function refreshPreview(sessionId: string): Promise<SessionState> {
  return apiFetch(`/api/v1/sessions/${encodeURIComponent(sessionId)}/preview/refresh`, {
    method: "POST",
  });
}

export async function sendAgentMessage(
  sessionId: string,
  message: string
): Promise<SessionState> {
  return apiFetch(`/api/v1/sessions/${encodeURIComponent(sessionId)}/chat`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export async function getAdminMetrics(): Promise<AdminMetrics> {
  const raw = await apiFetch<
    AdminMetrics & {
      avg_generation_ms?: number;
      sessions_breakdown?: Array<{
        session_id: string;
        business_name?: string;
        phase?: SessionState["phase"];
        created_at?: string;
        estimated_cost_eur?: number;
        cost_eur?: number;
        generation_duration_ms?: number;
        duration_ms?: number;
        gemini_mode?: "live" | "mock_fallback";
      }>;
    }
  >("/api/v1/admin/metrics");

  const normalizedSessions =
    raw.sessions ??
    (raw.sessions_breakdown ?? []).map((s) => ({
      session_id: s.session_id,
      business_name: s.business_name ?? "Session",
      phase: s.phase ?? "studio",
      created_at: s.created_at ?? "",
      cost_eur: s.cost_eur ?? s.estimated_cost_eur ?? 0,
      duration_ms: s.duration_ms ?? s.generation_duration_ms ?? 0,
      gemini_mode: s.gemini_mode ?? "mock_fallback",
    }));

  return {
    total_sessions: raw.total_sessions ?? 0,
    total_input_tokens: raw.total_input_tokens ?? 0,
    total_output_tokens: raw.total_output_tokens ?? 0,
    total_cost_usd: raw.total_cost_usd ?? 0,
    total_cost_eur: raw.total_cost_eur ?? 0,
    avg_duration_ms: raw.avg_duration_ms ?? raw.avg_generation_ms ?? 0,
    recent_operations: raw.recent_operations ?? [],
    sessions: normalizedSessions,
  };
}

export type SseEventType =
  | "timeline_step"
  | "completeness_update"
  | "contradictions_ready"
  | "interview_ready"
  | "brand_uplift_ready"
  | "personas_qa_ready"
  | "blueprint_ready"
  | "phase_change"
  | "error";

export function subscribeSessionEvents(
  sessionId: string,
  handlers: Partial<Record<SseEventType, (data: unknown) => void>>,
  onError?: (err: Event) => void
): EventSource {
  const es = new EventSource(
    `${API_BASE_URL}/api/v1/sessions/${encodeURIComponent(sessionId)}/events`
  );

  const eventNames: SseEventType[] = [
    "timeline_step",
    "completeness_update",
    "contradictions_ready",
    "interview_ready",
    "brand_uplift_ready",
    "personas_qa_ready",
    "blueprint_ready",
    "phase_change",
    "error",
  ];

  for (const name of eventNames) {
    const handler = handlers[name];
    if (handler) {
      es.addEventListener(name, (event) => {
        const msgEvent = event as MessageEvent;
        if (name === "error" && msgEvent.data === undefined) {
          return;
        }
        try {
          const parsed = JSON.parse(msgEvent.data);
          handler(parsed);
        } catch {
          handler(msgEvent.data);
        }
      });
    }
  }

  if (onError) {
    es.onerror = onError;
  }

  return es;
}

export type { GoodBarberOperation };

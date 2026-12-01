export interface ChatRequest {
  query: string;
}

export interface ChatResponse {
  answered: boolean;
  message: string;
  next_action: "answer" | "clarify" | "offer_incident";
  workflow_id?: string | null;
  response?: string | null;
  matched_query?: string | null;
  confidence?: number | null;
  incident_suggestion?: string | null;
  requires_incident?: boolean;
}

export interface IncidentSubmissionValues {
  First_Name: string;
  Last_Name: string;
  Login_ID: string;
  PNB_AffectedEndUserContactName?: string;
  PNB_AffectedEndUserContactNumber?: string;
  PNB_IssueRelatedDetail?: string;
  ABC_AffectedEndUserContactName?: string;
  ABC_AffectedEndUserContactNumber?: string;
  ABC_RelatedDetailRefNo?: string;
  ABC_IssueRelatedDetail?: string;
  Description: string;
  Detailed_Decription: string;
  Impact: string;
  Urgency: string;
  Status: string;
  "Reported Source": string;
  Service_Type: string;
  z1D_Action: string;
  Flag_Create_Request: string;
}

export interface IncidentSubmissionRequest {
  user_query?: string | null;
  workflow_id?: string | null;
  values: IncidentSubmissionValues;
}

export interface IncidentSubmissionResponse {
  success: boolean;
  message: string;
  incident_id?: string | null;
}

export interface ConfigResponse {
  app_name: string;
  agent_observability_enabled: boolean;
}

export type AgentWorkflowEventType =
  | "incident_bmc_auth_succeeded"
  | "incident_bmc_auth_failed"
  | "incident_offer_accepted"
  | "incident_offer_declined"
  | "incident_details_reviewed"
  | "incident_submission_confirmed";
export type AgentWorkflowOutcome =
  | "authenticated"
  | "authentication_failed"
  | "reviewed"
  | "confirmed";

export interface AgentWorkflowEvent {
  id: number;
  workflow_id: string;
  session_id: number;
  event_type: string;
  next_action?: string | null;
  outcome?: string | null;
  duration_ms?: number | null;
  incident_id?: string | null;
  created_at: string;
}

export interface AgentObservabilityResponse {
  period_days: number;
  total_queries: number;
  answers: number;
  clarifications: number;
  incident_offers: number;
  incidents_accepted: number;
  details_reviewed: number;
  submissions_confirmed: number;
  submissions_succeeded: number;
  submissions_failed: number;
  recent_events: AgentWorkflowEvent[];
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = localStorage.getItem("spsd_token");
  const headers = {
    "Content-Type": "application/json",
    ...(options?.headers ?? {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  const response = await fetch(`${API_BASE}${path}`, {
    headers,
    ...options,
  });

  if (!response.ok) {
    if (response.status === 401) {
      localStorage.removeItem("spsd_token");
      localStorage.removeItem("spsd_username");
      window.location.reload();
    }

    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const body = await response.json();
      const detail = body.detail ?? body.message ?? body.error;
      if (typeof detail === "string" && detail.trim()) {
        throw new Error(detail);
      }
      if (Array.isArray(detail)) {
        const messages = detail
          .map((item) => (item?.msg ? item.msg : JSON.stringify(item)))
          .join(" ");
        if (messages) {
          throw new Error(messages);
        }
      }
    }
    const text = await response.text();
    throw new Error(text || `Request failed with status ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function sendChatMessage(query: string): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}

export function recordWorkflowEvent(payload: {
  workflow_id: string;
  event_type: AgentWorkflowEventType;
  outcome?: AgentWorkflowOutcome;
}): Promise<AgentWorkflowEvent> {
  return request<AgentWorkflowEvent>("/api/workflow-events", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function submitIncident(payload: IncidentSubmissionRequest): Promise<IncidentSubmissionResponse> {
  const token = localStorage.getItem("bmc_incident_token");

  const response = await fetch(`${API_BASE}/api/bmc/incident`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: token } : {}),
      ...(payload.workflow_id
        ? {
            "X-SPSD-Token": localStorage.getItem("spsd_token") ?? "",
            "X-Workflow-ID": payload.workflow_id,
          }
        : {}),
    },
    body: JSON.stringify({ values: payload.values }),
  });

  const text = await response.text();
  let parsed: any = {};
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = {};
    }
  }

  if (!response.ok) {
    const detail = parsed?.detail || parsed?.message || text || "Unable to submit incident.";
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }

  const incidentNumber =
    parsed?.incident_id ||
    parsed?.values?.["Incident Number"] ||
    parsed?.values?.["incident_number"] ||
    parsed?.["Incident Number"] ||
    parsed?.["incident_number"] ||
    null;

  return {
    success: true,
    message: incidentNumber ? `Incident submitted successfully. Your incident ID is ${incidentNumber}.` : "Incident submitted successfully.",
    incident_id: incidentNumber,
  };
}

export function fetchAppConfig(): Promise<ConfigResponse> {
  return request<ConfigResponse>("/api/config");
}

export function fetchDashboardInsights(): Promise<{ rows: Array<{
  month: string;
  total_users: number;
  active_users: number;
  query_hits: number;
  correct_output: number;
  feedback_captured: number;
  incidents_raised: number;
}> }> {
  return request<{ rows: Array<{
    month: string;
    total_users: number;
    active_users: number;
    query_hits: number;
    correct_output: number;
    feedback_captured: number;
    incidents_raised: number;
  }> }>("/api/dashboard");
}

  export function fetchAgentObservability(): Promise<AgentObservabilityResponse> {
    return request<AgentObservabilityResponse>("/api/admin/agent-observability");
  }

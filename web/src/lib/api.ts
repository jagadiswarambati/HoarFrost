export type RiskLevel = "HIGH" | "WATCH" | "LOW" | "INSUFFICIENT_DATA";
export type DataSource = "live" | "cache" | "replay";

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
  };
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;

  constructor(status: number, code: string, message: string, requestId: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

export interface HouseholdCreatePayload {
  first_name: string;
  language: "hi-IN";
  lat: number;
  lon: number;
  crops: string[];
  animals: string[];
  heater_type: string;
  field_position: "flat" | "low_lying";
}

export interface HouseholdProfile {
  household_id: string;
  first_name: string;
  language: string;
  lat_rounded: number;
  lon_rounded: number;
  crops: string[];
  animals: string[];
  heater_type: string;
  field_position: string;
  group?: string | null;
  created_at: string;
}

export interface ActionItem {
  id: string;
  module: string;
  level: RiskLevel;
  rank: number;
  text_hi: string;
  text_en: string;
  basis: string;
  source: string;
}

export interface Assessment {
  level: RiskLevel;
  worst_hour: string | null;
  t_ground_c: number | null;
  t_2m_c: number | null;
  cloud_pct: number | null;
  wind_ms: number | null;
  dew_point_c: number | null;
  threshold_c: number | null;
  margin_c: number | null;
  uncertain: boolean;
  visible_frost_likely: boolean;
  cold_risk: boolean;
  frost_module_active: boolean;
  usable_hours: number;
  window_start: string;
  window_end: string;
  rules_version: string;
  params_version: string;
}

export interface AdviceSummary {
  text_hi: string;
  text_en: string;
  actions: ActionItem[];
  numbers_used: number[];
  cold_risk: boolean;
  hindi_reviewed: boolean;
  simulated: boolean;
}

export interface ScenarioInfo {
  id: string;
  label: string;
  place: string;
  night_date: string;
  source_url: string;
}

export function formatReplayBanner(scenario: ScenarioInfo): string {
  return `Replay of a recorded night: ${scenario.place}, ${scenario.night_date}. Not live data.`;
}

export interface ModuleResult {
  name: string;
  level: RiskLevel;
  trigger_c: number | null;
  reason: string;
  actions: ActionItem[];
}

export interface HourlyPoint {
  time: string;
  temp_2m_c: number | null;
  dew_point_c: number | null;
  cloud_cover_pct: number | null;
  wind_ms: number | null;
  soil_temp_c?: number | null;
}

export interface TonightResponse {
  household_id: string;
  anchor_date: string;
  data_source: DataSource;
  generated_at: string;
  model_version: string;
  params_version: string;
  window_start: string;
  window_end: string;
  assessment: Assessment;
  advice: AdviceSummary;
  warnings: string[];
  inputs?: HourlyPoint[];
  scenario?: ScenarioInfo | null;
  modules?: ModuleResult[];
  offline_stale?: boolean;
  cached_at?: string | null;
}

export interface ActionSummary {
  total: number;
  done: number;
  skipped: number;
  pending: number;
}

export interface CallAction {
  action_id: string;
  rank: number;
  text_hi: string;
  text_en: string;
  status: "pending" | "done" | "skipped";
}

export interface ActionConfirmResponse {
  action_id: string;
  status: "done" | "skipped";
  changed: boolean;
  updated_at: string;
  summary: ActionSummary;
}

export interface CallRunResponse {
  call_id: string;
  kind: "4pm" | "8pm";
  text_hi: string;
  text_en: string;
  actions: CallAction[];
  action_summary?: ActionSummary;
  audio_url: string | null;
  audio_status: "ready" | "unavailable";
  data_source: DataSource;
  scenario?: ScenarioInfo | null;
  simulated: boolean;
  generated_at: string;
}

export interface HistoryNight {
  date: string;
  level: RiskLevel;
  min_temp_c: number | null;
  ground_temp_c: number | null;
  threshold_c: number | null;
  data_source: "stored" | "recomputed";
  actions_done: number;
  actions_total: number;
}

export interface HistorySummary {
  nights_at_risk: number;
  coldest_night: string | null;
  coldest_temp_c: number | null;
  adherence_pct: number | null;
}

export interface HistoryResponse {
  nights: HistoryNight[];
  summary: HistorySummary;
  note: string;
}

export interface AdvisorFacts {
  level: RiskLevel;
  data_source: string;
  min_temp_c: number | null;
  ground_temp_c: number | null;
  cloud_pct: number | null;
  wind_ms: number | null;
  dew_point_c: number | null;
  threshold_c: number | null;
  margin_c: number | null;
  summary_line: string;
}

export interface AdvisorContextResponse {
  context_id: string;
  system_prompt: string;
  user_message: string;
  facts: AdvisorFacts;
  allowed_action_ids: string[];
  allowed_numbers: number[];
  prompt_version: string;
  max_tokens: number;
  rules_answer: string;
}

export type AdvisorVerifyResponse =
  | {
      verified: true;
      text: string;
      used_action_ids: string[];
    }
  | {
      verified: false;
      fallback_text: string;
      reason: string;
    };

export interface CropSuggestionItem {
  id: string;
  name_en: string;
  name_hi: string;
  frost_class: "sensitive" | "moderate" | "hardy" | "unknown";
  nights_at_or_below_threshold?: number;
  threshold_c: number | null;
  notes_en: string;
  notes_hi: string;
  source: string;
  reviewed: boolean;
}

export interface CropSuggestionsResponse {
  exposed: CropSuggestionItem[];
  consider: CropSuggestionItem[];
  basis: string;
  disclaimer: string;
}

export interface MonthlyFrostStat {
  month: string;
  nights_high: number;
  nights_watch: number;
  nights_total: number;
  coldest_c: number | null;
  coldest_date: string | null;
  mean_min_ground_c: number | null;
}

export interface AnalyticsSummary {
  high_nights_12m: number;
  worst_month: string | null;
  coldest_c: number | null;
  coldest_date: string | null;
  this_winter_vs_last_pct: number | null;
  first_frost_date?: string | null;
  last_frost_date?: string | null;
  longest_high_run?: number;
}

export interface AnalyticsResponse {
  nights: HistoryNight[];
  months: MonthlyFrostStat[];
  summary: AnalyticsSummary;
  threshold_c: number;
  crop: string;
  data_source: "recomputed";
  note: string;
}

export const DEMO_HOUSEHOLD_PAYLOAD: HouseholdCreatePayload = {
  first_name: "Ramesh",
  language: "hi-IN",
  lat: 28.3,
  lon: 74.96,
  crops: ["sensitive"],
  animals: ["calf"],
  heater_type: "charcoal",
  field_position: "low_lying",
};

export function getApiBase(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE?.trim();
  const base = raw && raw.length > 0 ? raw : "http://localhost:8000";
  return base.replace(/\/+$/, "");
}

async function requestJsonWithHeaders<T>(
  path: string,
  init?: RequestInit
): Promise<{ data: T; headers: Headers }> {
  const url = `${getApiBase()}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(
      0,
      "network_error",
      "Could not reach the Hoarfrost service. Check your connection and try again.",
      "none"
    );
  }

  let parsed: unknown = null;
  try {
    parsed = await response.json();
  } catch {
    parsed = null;
  }

  if (!response.ok) {
    const errBody = (parsed ?? {}) as ApiErrorBody;
    const code = errBody.error?.code ?? "internal";
    const msg =
      errBody.error?.message ??
      "The service could not complete this request. Please try again shortly.";
    const reqId = errBody.error?.request_id ?? "unknown";
    throw new ApiError(response.status, code, msg, reqId);
  }

  return { data: parsed as T, headers: response.headers };
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const { data } = await requestJsonWithHeaders<T>(path, init);
  return data;
}

export async function createHousehold(
  payload: HouseholdCreatePayload = DEMO_HOUSEHOLD_PAYLOAD
): Promise<{ household_id: string }> {
  return requestJson<{ household_id: string }>("/households", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getHousehold(householdId: string): Promise<HouseholdProfile> {
  return requestJson<HouseholdProfile>(`/households/${encodeURIComponent(householdId)}`);
}

export async function listScenarios(): Promise<{ scenarios: ScenarioInfo[] }> {
  return requestJson<{ scenarios: ScenarioInfo[] }>("/scenarios");
}

export async function getTonight(
  householdId: string,
  scenario?: string | null,
  kind: "4pm" | "8pm" = "4pm"
): Promise<TonightResponse> {
  const params = new URLSearchParams();
  if (scenario) params.set("scenario", scenario);
  if (kind !== "4pm") params.set("kind", kind);
  const qs = params.toString();
  const query = qs ? `?${qs}` : "";
  const { data, headers } = await requestJsonWithHeaders<TonightResponse>(
    `/tonight/${encodeURIComponent(householdId)}${query}`
  );
  const isOfflineStale = headers?.get?.("x-hoarfrost-offline-stale") === "true";
  const cachedAt = headers?.get?.("x-hoarfrost-cached-at") ?? null;
  if (isOfflineStale) {
    return { ...data, offline_stale: true, cached_at: cachedAt };
  }
  return data;
}

export async function runEveningCall(
  householdId: string,
  kind: "4pm" | "8pm" = "4pm",
  scenario?: string | null
): Promise<CallRunResponse> {
  const payload = scenario ? { kind, scenario } : { kind };
  return requestJson<CallRunResponse>(`/calls/${encodeURIComponent(householdId)}/run`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function confirmAction(
  householdId: string,
  actionId: string,
  status: "done" | "skipped"
): Promise<ActionConfirmResponse> {
  return requestJson<ActionConfirmResponse>(
    `/actions/${encodeURIComponent(householdId)}/${encodeURIComponent(actionId)}/confirm`,
    {
      method: "POST",
      body: JSON.stringify({ status }),
    }
  );
}

export async function getHistory(householdId: string, days = 14): Promise<HistoryResponse> {
  return requestJson<HistoryResponse>(
    `/households/${encodeURIComponent(householdId)}/history?days=${encodeURIComponent(String(days))}`
  );
}

export async function getAdvisorContext(payload: {
  household_id: string;
  question: string;
  lang: "en" | "hi";
  scenario?: string | null;
}): Promise<AdvisorContextResponse> {
  const body = payload.scenario
    ? payload
    : {
        household_id: payload.household_id,
        question: payload.question,
        lang: payload.lang,
      };
  return requestJson<AdvisorContextResponse>("/advisor/context", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function verifyAdvisorOutput(payload: {
  household_id: string;
  context_id: string;
  model_output: string;
}): Promise<AdvisorVerifyResponse> {
  return requestJson<AdvisorVerifyResponse>("/advisor/verify", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getCropSuggestions(householdId: string): Promise<CropSuggestionsResponse> {
  return requestJson<CropSuggestionsResponse>(
    `/households/${encodeURIComponent(householdId)}/suggestions`
  );
}

export async function getAnalytics(householdId: string, months = 12): Promise<AnalyticsResponse> {
  return requestJson<AnalyticsResponse>(
    `/households/${encodeURIComponent(householdId)}/analytics?months=${encodeURIComponent(String(months))}`
  );
}

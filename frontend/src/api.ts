/** Typed brand for the FastAPI backend (see ../src/enterprise_data/api.py). */

export interface DomainSummary {
  domain_id: string;
  name: string;
  asset_count: number;
  stages: Record<string, number>;
  total_cost_per_day_usd: number;
  open_exceptions: number;
}

export interface AssetView {
  asset_id: string;
  name: string;
  kind: string;
  domain: string;
  domain_label: string;
  owner: string;
  freshness_days: number | null;
  visible_to: string;
  daily_queries: number;
  accuracy_pct: number | null;
  accuracy_threshold: number;
  drift: boolean;
  latency_ms_p95: number | null;
  cost_per_query_usd: number;
  cost_per_day_usd: number;
  eval_score_pct: number | null;
  stage: string;
  simulated: boolean;
  exceptions?: ExceptionItem[];
  description?: string;
}

export interface MonitoringRow {
  asset_id: string;
  name: string;
  kind: string;
  domain: string;
  domain_label: string;
  daily_queries: number;
  accuracy_pct: number | null;
  accuracy_threshold: number;
  drift: boolean;
  latency_ms_p95: number | null;
  cost_per_query_usd: number;
  cost_per_day_usd: number;
  eval_score_pct: number | null;
  stage: string;
  simulated: boolean;
}

export interface ExceptionItem {
  asset_id: string;
  name: string;
  reason: string;
  accuracy_pct: number | null;
  accuracy_threshold: number;
  stage: string;
  owner: string;
}

export interface CaseSummary {
  case_id: string;
  category: string;
  domain: string;
  request_text: string;
  requester_id: string;
  requester_name: string;
  freshness_target_days: number;
  decision: string;
  published: boolean;
  applied: boolean;
  sent: boolean;
  paused: boolean;
  spend_usd: number;
  gates_checked: string[];
  refusal: string;
  flags: Record<string, unknown>;
  provenance: string[];
  guidance: {
    answer_id: string;
    domain: string;
    requester_id: string;
    summary: string;
    plan: {
      plan_id: string;
      plan_name: string;
      kind: string;
      sources: string[];
      columns: number;
      filters: number;
      risk: string;
      max_rows: number;
      read_only: boolean;
    } | null;
    sql: string | null;
    approval_id: string;
    steps: string[];
    steward_message: {
      to_steward: string;
      to_requester_id: string;
      purpose: string;
      subject: string;
      body: string;
      sent: boolean;
    };
    status: string;
    shared: boolean;
    sent: boolean;
  } | null;
  records?: Record<string, unknown>[];
}

export interface AuditEntry {
  seq: number;
  tool: string;
  case_id: string;
  detail: string;
}

export interface IntakePayload {
  request_text: string;
  requester_id: string;
  domain: string;
  freshness_target_days: number;
}

async function check(response: Response): Promise<unknown> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = (body as { detail?: string }).detail ?? response.statusText;
    throw new Error(`${response.status}: ${detail}`);
  }
  return response.json();
}

export async function listDomains(): Promise<DomainSummary[]> {
  return (await check(await fetch("/api/domains"))) as DomainSummary[];
}

export async function listAssets(): Promise<AssetView[]> {
  return (await check(await fetch("/api/assets"))) as AssetView[];
}

export async function getAsset(assetId: string): Promise<AssetView> {
  return (await check(await fetch(`/api/assets/${encodeURIComponent(assetId)}`))) as AssetView;
}

export async function listMonitoring(): Promise<MonitoringRow[]> {
  return (await check(await fetch("/api/monitoring"))) as MonitoringRow[];
}

export async function listExceptions(): Promise<ExceptionItem[]> {
  return (await check(await fetch("/api/exceptions"))) as ExceptionItem[];
}

export async function listCases(): Promise<CaseSummary[]> {
  return (await check(await fetch("/api/cases"))) as CaseSummary[];
}

export async function getCase(caseId: string): Promise<CaseSummary> {
  return (await check(await fetch(`/api/cases/${encodeURIComponent(caseId)}`))) as CaseSummary;
}

export async function submitIntake(payload: IntakePayload): Promise<CaseSummary> {
  return (await check(
    await fetch("/api/intake", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  )) as CaseSummary;
}

export async function publishCase(caseId: string): Promise<CaseSummary> {
  return (await check(
    await fetch(`/api/cases/${encodeURIComponent(caseId)}/publish`, { method: "POST" }),
  )) as CaseSummary;
}

export async function pauseCase(caseId: string): Promise<CaseSummary> {
  return (await check(
    await fetch(`/api/cases/${encodeURIComponent(caseId)}/pause`, { method: "POST" }),
  )) as CaseSummary;
}

export async function listAudit(): Promise<AuditEntry[]> {
  return (await check(await fetch("/api/audit"))) as AuditEntry[];
}

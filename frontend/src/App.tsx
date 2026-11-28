import { useCallback, useEffect, useState } from "react";
import {
  publishCase,
  getAsset,
  getCase,
  listAssets,
  listAudit,
  listCases,
  listDomains,
  listExceptions,
  listMonitoring,
  pauseCase,
  submitIntake,
  type AssetView,
  type AuditEntry,
  type CaseSummary,
  type DomainSummary,
  type ExceptionItem,
  type MonitoringRow,
} from "./api";

type Tab = "questions" | "approval" | "monitoring" | "audit";

const DECISION_CLASS: Record<string, string> = {
  PROPOSE: "badge propose",
  HOLD: "badge hold",
  PAUSE: "badge pause",
  BLOCK: "badge block",
  REFUSED: "badge refused",
};

function decisionBadge(decision: string): string {
  return DECISION_CLASS[decision] ?? "badge";
}

function flagList(flags: Record<string, unknown>): string[] {
  const out: string[] = [];
  for (const [key, value] of Object.entries(flags)) {
    if (Array.isArray(value) && value.length > 0) {
      out.push(`${key}: ${value.map((v) => String(v)).join("; ")}`);
    } else if (typeof value === "string" && value) {
      out.push(`${key}: ${value}`);
    }
  }
  return out;
}

export default function App() {
  const [tab, setTab] = useState<Tab>("questions");
  const [domains, setDomains] = useState<DomainSummary[]>([]);
  const [assets, setAssets] = useState<AssetView[]>([]);
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [monitoring, setMonitoring] = useState<MonitoringRow[]>([]);
  const [exceptions, setExceptions] = useState<ExceptionItem[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [domainFilter, setDomainFilter] = useState<string>("all");
  const [selectedAsset, setSelectedAsset] = useState<AssetView | null>(null);
  const [selectedCase, setSelectedCase] = useState<CaseSummary | null>(null);
  const [error, setError] = useState<string>("");
  const [notice, setNotice] = useState<string>("");

  const [intakeText, setIntakeText] = useState("");
  const [intakeRequester, setIntakeRequester] = useState("REQ-01");
  const [intakeDomain, setIntakeDomain] = useState("hr");
  const [intakeFreshness, setIntakeFreshness] = useState(7);

  const refresh = useCallback(async () => {
    try {
      const [d, a, cs, m, e, au] = await Promise.all([
        listDomains(),
        listAssets(),
        listCases(),
        listMonitoring(),
        listExceptions(),
        listAudit(),
      ]);
      setDomains(d);
      setAssets(a);
      setCases(cs);
      setMonitoring(m);
      setExceptions(e);
      setAudit(au);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function openAsset(assetId: string) {
    try {
      setSelectedAsset(await getAsset(assetId));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function openCase(caseId: string) {
    try {
      setSelectedCase(await getCase(caseId));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function onIntake(event: React.FormEvent) {
    event.preventDefault();
    setNotice("");
    try {
      const created = await submitIntake({
        request_text: intakeText,
        requester_id: intakeRequester,
        domain: intakeDomain,
        freshness_target_days: intakeFreshness,
      });
      setNotice(`Intake ${created.case_id} queued as ${created.decision}. Nothing was published.`);
      setIntakeText("");
      await refresh();
      await openCase(created.case_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function onPublish(caseId: string) {
    if (!window.confirm("Gate 2: confirm publishing this answer and the steward message?")) {
      return;
    }
    try {
      const updated = await publishCase(caseId);
      setNotice(`${caseId} published and the steward message was sent.`);
      await refresh();
      setSelectedCase(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function onPause(caseId: string) {
    if (!window.confirm("Gate 2: confirm pausing this published answer?")) {
      return;
    }
    try {
      const updated = await pauseCase(caseId);
      setNotice(`${caseId} paused.`);
      await refresh();
      setSelectedCase(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const counts = {
    propose: cases.filter((c) => c.decision === "PROPOSE").length,
    hold: cases.filter((c) => c.decision === "HOLD").length,
    pause: cases.filter((c) => c.decision === "PAUSE").length,
    block: cases.filter((c) => c.decision === "BLOCK").length,
  };
  const approvalQueue = cases.filter((c) => c.decision === "PROPOSE" && !c.applied);

  return (
    <div className="app">
      <header>
        <div>
          <h1>Enterprise Data Agent</h1>
          <p className="subtitle">
            Governed answers over a synthetic ERP corpus — retrieval, governed text-to-SQL, eval,
            publish, monitor, pause. Meridian Holdings data is synthetic; query metrics are
            simulated.
          </p>
        </div>
        <div className="header-stats">
          <span>{assets.length} governed assets</span>
          <span>{domains.length} domains</span>
          <span>{exceptions.length} open exceptions</span>
          <span>
            queue: {counts.propose} propose · {counts.hold} hold · {counts.pause} pause ·{" "}
            {counts.block} block
          </span>
        </div>
      </header>

      {error && (
        <div className="alert error" role="alert">
          {error} <button onClick={() => setError("")}>Dismiss</button>
        </div>
      )}
      {notice && (
        <div className="alert ok" role="status">
          {notice} <button onClick={() => setNotice("")}>Dismiss</button>
        </div>
      )}

      <nav className="tabs">
        {(
          [
            ["questions", "Questions"],
            ["approval", "Approval queue"],
            ["monitoring", "Monitoring"],
            ["audit", "Audit"],
          ] as [Tab, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            className={tab === key ? "tab active" : "tab"}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
        <button className="tab refresh" onClick={refresh}>
          Refresh
        </button>
      </nav>

      {tab === "questions" && (
        <section>
          <form className="intake" onSubmit={onIntake}>
            <h2>Intake — gate 1</h2>
            <p className="muted">
              Submit a one-sentence business question. Gate 1 confirms the answer may be prepared
              and queued for the data steward. Nothing is published from this form.
            </p>
            <label>
              Question
              <input
                value={intakeText}
                onChange={(e) => setIntakeText(e.target.value)}
                placeholder="How many active employees do we have?"
                required
              />
            </label>
            <label>
              Requester
              <select value={intakeRequester} onChange={(e) => setIntakeRequester(e.target.value)}>
                <option value="REQ-01">Priya Nair (HR Analyst)</option>
                <option value="REQ-02">Tom Alvarez (Finance Analyst)</option>
                <option value="REQ-03">Sarah Kim (Procurement Analyst)</option>
                <option value="REQ-04">James Osei (BI Lead)</option>
              </select>
            </label>
            <label>
              Domain
              <select value={intakeDomain} onChange={(e) => setIntakeDomain(e.target.value)}>
                <option value="hr">Human Resources</option>
                <option value="finance">Finance</option>
                <option value="procurement">Procurement</option>
              </select>
            </label>
            <label>
              Freshness target (days)
              <input
                type="number"
                min={1}
                value={intakeFreshness}
                onChange={(e) => setIntakeFreshness(Number(e.target.value))}
              />
            </label>
            <button type="submit">Submit question (gate 1)</button>
          </form>

          <table>
            <thead>
              <tr>
                <th>Case</th>
                <th>Category</th>
                <th>Domain</th>
                <th>Decision</th>
                <th>State</th>
                <th>Question</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.case_id} onClick={() => openCase(c.case_id)}>
                  <td>{c.case_id}</td>
                  <td>{c.category}</td>
                  <td>{c.domain}</td>
                  <td>
                    <span className={decisionBadge(c.decision)}>{c.decision}</span>
                  </td>
                  <td>
                    {c.paused
                      ? "paused"
                      : c.applied
                        ? "published"
                        : c.published
                          ? "drafted"
                          : "—"}
                  </td>
                  <td className="request">{c.request_text}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {selectedCase && (
            <div className="detail">
              <h2>
                {selectedCase.case_id} — {selectedCase.decision}
              </h2>
              <p>{selectedCase.request_text}</p>
              <p>
                Requester: {selectedCase.requester_name} ({selectedCase.requester_id}) · Domain:{" "}
                {selectedCase.domain} · Freshness target: {selectedCase.freshness_target_days}d ·
                Spend: ${selectedCase.spend_usd.toFixed(2)}
              </p>
              <p>
                Gates checked: {selectedCase.gates_checked.join(", ") || "—"}
                {selectedCase.refusal && ` · Refusal: ${selectedCase.refusal}`}
              </p>
              {flagList(selectedCase.flags).length > 0 && (
                <>
                  <h3>Flags</h3>
                  <ul>
                    {flagList(selectedCase.flags).map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </>
              )}
              {selectedCase.guidance && (
                <>
                  <h3>Answer draft — {selectedCase.guidance.answer_id} (draft only)</h3>
                  <p>{selectedCase.guidance.summary}</p>
                  {selectedCase.guidance.plan && (
                    <p>
                      Query plan {selectedCase.guidance.plan.plan_id}:{" "}
                      {selectedCase.guidance.plan.plan_name} — kind{" "}
                      {selectedCase.guidance.plan.kind},{" "}
                      {selectedCase.guidance.plan.columns} columns,{" "}
                      {selectedCase.guidance.plan.filters} filters,{" "}
                      {selectedCase.guidance.plan.risk} risk, max{" "}
                      {selectedCase.guidance.plan.max_rows} rows, read-only. Approval:{" "}
                      {selectedCase.guidance.approval_id}.
                    </p>
                  )}
                  {selectedCase.guidance.sql && (
                    <p>
                      <code>{selectedCase.guidance.sql}</code>
                    </p>
                  )}
                  <ol>
                    {selectedCase.guidance.steps.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ol>
                  <h3>Steward message (draft, not sent)</h3>
                  <p>
                    <strong>To:</strong> {selectedCase.guidance.steward_message.to_steward}
                  </p>
                  <p>
                    <strong>Subject:</strong> {selectedCase.guidance.steward_message.subject}
                  </p>
                  <p>{selectedCase.guidance.steward_message.body}</p>
                </>
              )}
              <div className="actions">
                {selectedCase.decision === "PROPOSE" && !selectedCase.applied && (
                  <button onClick={() => onPublish(selectedCase.case_id)}>
                    Approve publish — gate 2 confirmation
                  </button>
                )}
                {selectedCase.applied && !selectedCase.paused && (
                  <button onClick={() => onPause(selectedCase.case_id)}>
                    Pause — gate 2 confirmation
                  </button>
                )}
                <button onClick={() => setSelectedCase(null)}>Close</button>
              </div>
            </div>
          )}
        </section>
      )}

      {tab === "approval" && (
        <section>
          <h2>Approval queue ({approvalQueue.length} awaiting gate 2)</h2>
          <p className="muted">
            PROPOSE cases whose answer draft is ready for a data steward. Publishing requires a
            second explicit confirmation; nothing here is published yet.
          </p>
          {approvalQueue.length === 0 ? (
            <p>No cases awaiting approval.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Domain</th>
                  <th>Question</th>
                  <th>Draft</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {approvalQueue.map((c) => (
                  <tr key={c.case_id} onClick={() => openCase(c.case_id)}>
                    <td>{c.case_id}</td>
                    <td>{c.domain}</td>
                    <td className="request">{c.request_text}</td>
                    <td>{c.guidance ? c.guidance.answer_id : "—"}</td>
                    <td>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onPublish(c.case_id);
                        }}
                      >
                        Publish — gate 2
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {selectedCase && (
            <div className="detail">
              <h2>
                {selectedCase.case_id} — {selectedCase.decision}
              </h2>
              <p>{selectedCase.request_text}</p>
              <div className="actions">
                {selectedCase.decision === "PROPOSE" && !selectedCase.applied && (
                  <button onClick={() => onPublish(selectedCase.case_id)}>
                    Approve publish — gate 2 confirmation
                  </button>
                )}
                <button onClick={() => setSelectedCase(null)}>Close</button>
              </div>
            </div>
          )}
        </section>
      )}

      {tab === "monitoring" && (
        <section>
          <div className="cards">
            {domains.map((d) => (
              <div
                key={d.domain_id}
                className="card"
                onClick={() => setDomainFilter(d.domain_id)}
                role="button"
              >
                <h3>{d.name}</h3>
                <p>
                  {d.asset_count} assets · ${d.total_cost_per_day_usd.toFixed(2)}/day simulated
                </p>
                <p>
                  {d.open_exceptions} open exceptions · stages:{" "}
                  {Object.entries(d.stages)
                    .map(([stage, n]) => `${stage} ${n}`)
                    .join(", ")}
                </p>
              </div>
            ))}
          </div>

          <div className="toolbar">
            <label>
              Domain{" "}
              <select value={domainFilter} onChange={(e) => setDomainFilter(e.target.value)}>
                <option value="all">All domains</option>
                {domains.map((d) => (
                  <option key={d.domain_id} value={d.domain_id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <h2>Exception queue ({exceptions.length} open)</h2>
          {exceptions.length === 0 ? (
            <p>No open exceptions.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Asset</th>
                  <th>Reason</th>
                  <th>Accuracy</th>
                  <th>Stage</th>
                  <th>Owner</th>
                </tr>
              </thead>
              <tbody>
                {exceptions.map((e, i) => (
                  <tr key={i}>
                    <td>
                      {e.name} <span className="muted">({e.asset_id})</span>
                    </td>
                    <td>{e.reason}</td>
                    <td>
                      {e.accuracy_pct ?? "—"}% / {e.accuracy_threshold}%
                    </td>
                    <td>{e.stage}</td>
                    <td>{e.owner}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <h2>Query metrics (simulated)</h2>
          <p className="muted">
            Deterministic derivations of corpus facts — queries, latency, cost, accuracy. Not real
            production evidence.
          </p>
          <table>
            <thead>
              <tr>
                <th>Asset</th>
                <th>Domain</th>
                <th>Stage</th>
                <th>Queries/day</th>
                <th>Accuracy</th>
                <th>p95 latency</th>
                <th>Cost/day</th>
                <th>Eval</th>
              </tr>
            </thead>
            <tbody>
              {monitoring
                .filter((m) => domainFilter === "all" || m.domain === domainFilter)
                .map((m) => (
                  <tr
                    key={m.asset_id}
                    className={m.drift ? "drift" : ""}
                    onClick={() => openAsset(m.asset_id)}
                  >
                    <td>
                      {m.name} <span className="muted">({m.asset_id})</span>
                    </td>
                    <td>{m.domain_label}</td>
                    <td>{m.stage}</td>
                    <td>{m.daily_queries}</td>
                    <td>
                      {m.accuracy_pct ?? "—"}% / {m.accuracy_threshold}%
                      {m.drift && <span className="badge pause"> drift</span>}
                    </td>
                    <td>{m.latency_ms_p95 ?? "—"} ms</td>
                    <td>${m.cost_per_day_usd.toFixed(2)}</td>
                    <td>{m.eval_score_pct ?? "—"}%</td>
                  </tr>
                ))}
            </tbody>
          </table>
          <p className="muted">* Simulated cost, derived from corpus facts. Not real production data.</p>

          {selectedAsset && (
            <div className="detail">
              <h2>
                {selectedAsset.name} ({selectedAsset.asset_id})
              </h2>
              <p>{selectedAsset.description}</p>
              <p>
                Kind: {selectedAsset.kind} · Domain: {selectedAsset.domain_label} · Stage:{" "}
                {selectedAsset.stage} · Owner: {selectedAsset.owner} · Freshness:{" "}
                {selectedAsset.freshness_days ?? "unknown"}d · Visible to:{" "}
                {selectedAsset.visible_to}
              </p>
              <p>
                Eval {selectedAsset.eval_score_pct ?? "—"}% · Accuracy{" "}
                {selectedAsset.accuracy_pct ?? "—"}% (threshold {selectedAsset.accuracy_threshold}
                %) · p95 {selectedAsset.latency_ms_p95 ?? "—"} ms · {selectedAsset.daily_queries}{" "}
                queries/day · ${selectedAsset.cost_per_query_usd.toFixed(2)}/query
              </p>
              <h3>Open exceptions</h3>
              {selectedAsset.exceptions && selectedAsset.exceptions.length > 0 ? (
                <ul>
                  {selectedAsset.exceptions.map((e, i) => (
                    <li key={i}>
                      {e.reason} (stage {e.stage})
                    </li>
                  ))}
                </ul>
              ) : (
                <p>None.</p>
              )}
              <button onClick={() => setSelectedAsset(null)}>Close</button>
            </div>
          )}
        </section>
      )}

      {tab === "audit" && (
        <section>
          <h2>Audit trail</h2>
          <p className="muted">Every tool call, in order. Nothing is published without a gate.</p>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Tool</th>
                <th>Case</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {audit.map((e) => (
                <tr key={e.seq}>
                  <td>{e.seq}</td>
                  <td>{e.tool}</td>
                  <td>{e.case_id}</td>
                  <td>{e.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}

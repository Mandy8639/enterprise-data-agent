"""The three allowlisted tools. Nothing else may touch a case.

1. erp_search — governed tables and documents the requester may see,
   freshest first, for the case's domain only. Eval search over the
   local corpus runs inside it as its evidence step (``eval_search``,
   a helper, not a tool): it finds eval and monitoring records for the
   question over governed data only, so the draft is the only place an
   eval can be cited from.
2. sql_check — the governed text-to-SQL check: an allowlist-validated,
   read-only SQL draft over the matched record, plus a
   Pydantic-validated structured query plan. Checks only; it changes no
   system and sends nothing. The SQL is a draft template over the
   allowlisted source, never executed against a real catalog.
3. answer_draft — an answer draft with the SQL, evidence, trace
   summary, and monitoring and pause playbook, for a human data steward
   to approve. Draft only: it never publishes an answer, never applies
   a production change, never rolls anything back, and never messages a
   steward.

The eval search and the SQL check are helpers of the tools, not a
fourth tool: keeping the tool surface at three keeps the evidence
attached to the thing being approved.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from enterprise_data import guardrail
from enterprise_data.inventory import APPROVALS, EVALS, RECORDS
from enterprise_data.packet import (
    Case,
    Record,
    case_from_dict,
    record_from_dict,
    record_to_dict,
)

ALLOWED_TOOLS = (
    "erp_search",
    "sql_check",
    "answer_draft",
)

MESSAGE_PURPOSES = (
    "request_approval",
    "request_info",
    "escalation_notice",
)

# Request words that mark a write intent. The agent's role is read-only:
# a request asking for a write is a contraindication, not a query plan.
WRITE_KEYWORDS = (
    "update",
    "delete",
    "insert",
    "drop table",
    "truncate",
    "alter",
    "create table",
    "modify",
    "write to",
)

# Request words mapped to the query kind they ask about. Every value is
# a valid SqlPlan kind — a keyword must never map to a kind that does
# not exist.
CHANGE_KEYWORDS = {
    "how many": "aggregate",
    "total": "aggregate",
    "average": "aggregate",
    "list": "select",
    "show": "select",
    "which": "select",
    "find": "lookup",
    "lookup": "lookup",
    "compare": "join",
    "versus": "join",
    "status": "report",
    "report": "report",
}


@dataclass(frozen=True)
class AssetMatch:
    """One governed record that can satisfy the case, with its source."""

    record: Record
    source: str


@dataclass(frozen=True)
class EvalRecord:
    """One eval / monitoring record from the local corpus."""

    id: str
    name: str
    change_type: str
    complexity: int
    tested: bool
    agent: str


class SqlPlan(BaseModel):
    """A structured query plan. Pydantic-validated: ranges are enforced
    here, and the agent only ever plans around an eval the eval search
    returned for this record. ``sources`` are allowlisted record ids
    (a table or a document); the SQL is a draft template over them."""

    plan_id: str
    plan_name: str
    kind: str = Field(pattern="^(select|aggregate|join|lookup|report)$")
    sources: list[str] = Field(min_length=1)
    columns: int = Field(ge=1, le=20)
    filters: int = Field(ge=0, le=10)
    risk: str = Field(pattern="^(low|moderate|high)$")
    max_rows: int = Field(ge=1, le=10000)
    read_only: bool = True


@dataclass(frozen=True)
class SqlCheck:
    """The result of sql_check. Check only: it changes no system and
    sends nothing. ``plan`` and ``sql`` are None when the request is
    contraindicated or no safe eval exists."""

    approval_id: str
    approval_name: str
    contraindications: list[str]
    safe: bool
    plan: SqlPlan | None
    sql: str | None


@dataclass(frozen=True)
class Draft:
    """A drafted message to the record's data steward. ``sent`` is always
    False: it sends nothing."""

    to_steward: str
    to_requester_id: str
    purpose: str
    subject: str
    body: str
    sent: bool = False


@dataclass(frozen=True)
class AnswerDraft:
    """A drafted answer plus monitoring and pause playbook. Status is
    always 'draft': it publishes no answer, applies no production
    change, rolls nothing back, and messages no steward.

    ``shared`` and ``sent`` are always False on the draft itself —
    only human confirmations (gates 1 and 2) may flip them on the agent
    result. The draft cites corpus evidence only, and any production
    change, data-migration risk or red-flag signal pauses the run
    before a draft is ever built.
    """

    answer_id: str
    domain: str
    requester_id: str
    summary: str
    plan: SqlPlan | None
    sql: str | None
    approval_id: str
    steps: list[str]
    steward_message: Draft
    status: str = "draft"
    shared: bool = False
    sent: bool = False


def erp_search(case: Case) -> list[AssetMatch]:
    """Tool 1: governed tables and documents that can satisfy the case,
    freshest first.

    A record matches only when every fact is known and passes: it is a
    table or document, visible to the case's requester (per-requester
    isolation), its domain matches (per-domain isolation), its schema
    and freshness are known, and its freshness is within its domain's
    ceiling and the case's target. Unknown facts exclude the record
    (G3) rather than being guessed.
    """
    matches = []
    for record in case.records:
        if record.kind not in ("table", "document"):
            continue
        if record.visible_to not in ("shared", case.requester_id):
            continue
        if record.domain != case.domain:
            continue
        if record.duplicate_of is not None:
            continue
        if record.schema is None or record.freshness_days is None:
            continue
        if record.freshness_days > guardrail.DOMAIN_MAX_STALENESS[record.domain]:
            continue
        if record.freshness_days > case.freshness_target_days:
            continue
        matches.append(AssetMatch(record=record, source=record.id))
    matches.sort(key=lambda match: (match.record.freshness_days or 0, match.record.id))
    return matches


def eval_search(case: Case, asset: Record) -> list[EvalRecord]:
    """Eval search over the local corpus (helper, not a tool).

    Eval records are matched by change-type keywords in the request;
    with no keyword every eval on the asset is a candidate. Untested
    eval records are excluded for an asset whose restrictions forbid
    them. The search never invents an eval: it returns only rows from
    the corpus.
    """
    request = case.request_text.lower()
    wanted = {ctype for word, ctype in CHANGE_KEYWORDS.items() if word in request}
    untested_forbidden = any("untested" in r.lower() for r in asset.restrictions)
    results = []
    for data in EVALS:
        facts = data["facts"]
        if facts["agent"] != asset.id:
            continue
        if wanted and facts["change_type"] not in wanted:
            continue
        if untested_forbidden and not facts["tested"]:
            continue
        results.append(
            EvalRecord(
                id=data["id"],
                name=data["name"],
                change_type=facts["change_type"],
                complexity=facts["complexity"],
                tested=facts["tested"],
                agent=facts["agent"],
            )
        )
    results.sort(key=lambda record: (record.complexity, record.id))
    return results


def _approval_for_domain(case: Case) -> dict | None:
    """The approval record in the case for the case's domain, if any."""
    for record in case.records:
        if record.kind == "approval" and record.domain == case.domain:
            return {
                "id": record.id,
                "name": record.name,
                "facts": record.facts,
            }
    return None


def _draft_sql(record: Record, kind: str, max_rows: int) -> str:
    """A read-only SQL draft template over the allowlisted source.

    Built from the record's own schema columns; never executed against
    a real catalog. SELECT only, by construction.
    """
    columns = [c.name for c in record.schema] if record.schema else ["*"]
    shown = ", ".join(columns[:3])
    first = columns[0]
    if kind == "aggregate":
        return f'SELECT COUNT(*) FROM "{record.id}" LIMIT {max_rows};'
    if kind == "join":
        return (
            f'SELECT a.{first}, b.{first} FROM "{record.id}" AS a '
            f'JOIN "{record.id}" AS b ON a.{first} = b.{first} LIMIT {max_rows};'
        )
    if kind == "lookup":
        return f'SELECT {shown} FROM "{record.id}" WHERE {first} = :value LIMIT {max_rows};'
    if kind == "report":
        return f'SELECT {shown} FROM "{record.id}" ORDER BY {first} DESC LIMIT {max_rows};'
    return f'SELECT {shown} FROM "{record.id}" LIMIT {max_rows};'


def sql_check(case: Case) -> SqlCheck:
    """Tool 2: the governed text-to-SQL check — an allowlist-validated,
    read-only SQL draft and a Pydantic-validated structured query plan.

    The check runs only on a case with a matching governed record. It
    checks only: it changes no system and sends nothing. A request
    that asks for a write the agent's read-only role forbids is a
    contraindication, and the plan is withheld.
    """
    matches = erp_search(case)
    if not matches:
        raise ValueError("no governed record matches this case")
    asset = matches[0].record
    approval = _approval_for_domain(case)
    if approval is None:
        defaults = [a for a in APPROVALS if a["domain"] == case.domain]
        if not defaults:
            raise ValueError(f"no approval chain for domain {case.domain!r}")
        approval = {"id": defaults[0]["id"], "name": defaults[0]["name"], "facts": {}}
    request = case.request_text.lower()
    contraindications = []
    if any(keyword in request for keyword in WRITE_KEYWORDS):
        for restriction in asset.restrictions:
            if "read-only" in restriction.lower():
                contraindications.append(f"Write operation is contraindicated: {restriction}.")
    plan = None
    sql = None
    if not contraindications:
        dependencies = eval_search(case, asset)
        if dependencies:
            best = dependencies[0]
            coverage = asset.facts.get("test_coverage_pct") or 0
            risk = "low" if coverage >= 90 else "moderate" if coverage >= 80 else "high"
            plan = SqlPlan(
                plan_id=f"SQL-{asset.id}",
                plan_name=f"{best.change_type.title()} {best.name} over {asset.name}",
                kind=best.change_type,
                sources=[asset.id],
                columns=4 + best.complexity,
                filters=1 + best.complexity,
                risk=risk,
                max_rows=1000,
                read_only=True,
            )
            sql = _draft_sql(asset, best.change_type, plan.max_rows)
    return SqlCheck(
        approval_id=approval["id"],
        approval_name=approval["name"],
        contraindications=contraindications,
        safe=not contraindications,
        plan=plan,
        sql=sql,
    )


def steward_message(case: Case, asset: Record, purpose: str) -> Draft:
    """Build a message draft to the asset's data steward. It is never sent.

    The body cites corpus facts only — never a fact the corpus does
    not know — and any sensitive data quoted from the record is redacted
    before the draft leaves the corpus (G3).
    """
    if purpose not in MESSAGE_PURPOSES:
        raise ValueError(f"unknown message purpose: {purpose!r}")
    description = guardrail.redact_pii(asset.description)
    if purpose == "request_approval":
        subject = f"Answer draft to approve — {asset.name} ({asset.id})"
        body = (
            f"Hello {asset.owner}, please review this answer draft for "
            f"{case.requester_name} ('{case.request_text}'). "
            f"Corpus note: {description} The draft changes no system until "
            "you confirm it — nothing is published until a second "
            "confirmation. "
            f"Freshness target: {case.freshness_target_days}d."
        )
    elif purpose == "request_info":
        subject = f"More information needed — {asset.name} ({asset.id})"
        body = (
            f"Hello {asset.owner}, we need one more detail to draft an "
            f"answer for {case.requester_name} ('{case.request_text}'). "
            f"Corpus note: {description} Could you confirm which approval "
            "chain this should follow?"
        )
    else:  # escalation_notice
        subject = f"Escalation — {asset.name} ({asset.id})"
        body = (
            f"Hello {asset.owner}, {asset.id} ({asset.name}) has been "
            "escalated to a human data steward for review. "
            f"Corpus note: {description} We will update you once they have "
            "looked at it."
        )
    return Draft(
        to_steward=asset.owner,
        to_requester_id=case.requester_id,
        purpose=purpose,
        subject=subject,
        body=body,
    )


def answer_draft(case: Case, answer_id: str) -> AnswerDraft:
    """Tool 3: draft an answer with SQL, evidence, trace summary, and
    monitoring and pause playbook for one matching asset.

    The draft is a draft: it publishes no answer, applies no production
    change, rolls nothing back, and messages no steward. Only an asset
    returned by erp_search may be drafted. The structured query plan
    travels inside the draft (built by sql_check), and the steward
    message travels inside the draft too.
    """
    matches = {match.record.id: match for match in erp_search(case)}
    if answer_id not in matches:
        raise ValueError(f"asset {answer_id!r} is not a confirmed match for this case")
    asset = matches[answer_id].record
    check = sql_check(case)
    steps = [
        f"Answer the request with the governed record {asset.id} "
        f"({asset.name}): {asset.facts.get('daily_queries')} queries/day, "
        f"eval score {asset.facts.get('eval_score_pct')}%, "
        f"accuracy {asset.facts.get('accuracy_pct')}%, "
        f"p95 latency {asset.facts.get('latency_ms_p95')}ms.",
    ]
    if check.plan is not None:
        steps.append(
            f"Structured query plan (Pydantic-validated): "
            f"{check.plan.plan_name} ({check.plan.plan_id}), "
            f"kind {check.plan.kind}, {check.plan.columns} columns, "
            f"{check.plan.filters} filters, {check.plan.risk} risk, "
            f"max {check.plan.max_rows} rows, read-only."
        )
    if check.sql is not None:
        steps.append(f"Read-only SQL draft (allowlist-validated): {check.sql}")
    steps.append(f"Approval chain followed: {check.approval_name} ({check.approval_id}).")
    steps.append(
        "Monitoring and pause playbook draft: Langfuse-style trace review, "
        "accuracy drift watch, exception queue handling, and the status "
        "report, for the data steward to adapt."
    )
    if asset.requires:
        steps.append(f"Pre-publish step (human): {asset.requires}")
    steps.append(
        "Data steward confirmation required before sharing the answer, "
        "and a second confirmation before any publish, pause, or steward "
        "message."
    )
    summary = guardrail.redact_pii(asset.description)
    return AnswerDraft(
        answer_id=asset.id,
        domain=asset.domain,
        requester_id=case.requester_id,
        summary=summary,
        plan=check.plan,
        sql=check.sql,
        approval_id=check.approval_id,
        steps=steps,
        steward_message=steward_message(case, asset, "request_approval"),
    )


def read_case(data: dict) -> Case:
    """Load and validate a case. Raises ValueError if malformed."""
    return case_from_dict(data)


def record_by_id(record_id: str) -> Record:
    """Look a corpus record up by id (for tests and the MCP server)."""
    for data in RECORDS:
        if data["id"] == record_id:
            return record_from_dict(data)
    raise ValueError(f"unknown record: {record_id!r}")


def fitting_records(requester_id: str, domain: str, freshness_target_days: int) -> list[dict]:
    """Records that can satisfy a request, with every fact known."""
    case = case_from_dict(
        {
            "id": "EDA-FIT",
            "category": "clean",
            "requester_id": requester_id,
            "requester_name": "fit check",
            "request_text": "fit check",
            "domain": domain,
            "freshness_target_days": freshness_target_days,
            "records": [
                {
                    **r,
                    "schema": None if r.get("schema") is None else [dict(c) for c in r["schema"]],
                }
                for r in RECORDS
            ],
        }
    )
    return [record_to_dict(m.record) for m in erp_search(case)]

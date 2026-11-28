# enterprise-data-agent

A bounded enterprise-data agent for a synthetic enterprise, Meridian
Holdings. It takes a one-sentence business question to a governed,
evaluated answer draft — governed retrieval over ERP tables and
documents, governed text-to-SQL, a frozen eval, simulated production
with monitoring, and two human gates around every run.

It drafts and monitors. It deploys nothing, touches no real data, and
publishes no answer without a human. Everything here is synthetic and
stated as such.

## What it is for

This repo was built as a portfolio piece for an ERPA AI Engineer
(Generative AI and Agentic Systems) application: the role builds
production RAG and agentic apps with LangGraph/LangChain, MCP, tool
calling, structured outputs, human-in-the-loop approvals, and evals
over golden datasets — plus governed text-to-SQL / conversational BI,
guardrails, and Langfuse-style production monitoring in an AWS-first
environment. The agent speaks that vocabulary. It claims **no ERPA
affiliation** and **no production Amazon Bedrock or Langfuse use** —
the retrieval pattern mirrors Bedrock Knowledge Bases and the
monitoring mirrors Langfuse-style traces; both are synthetic
stand-ins, not production integrations.

## How it works

```text
one-sentence business question
  -> erp_search       (governed tables + docs the requester may see,
                       freshest first, domain-matched)
  -> sql_check        (approval chain, fit-gap, risk, and a
                       Pydantic-validated structured query plan plus
                       a read-only SQL draft; checks only)
  -> answer_draft     (answer draft with SQL, evidence, trace summary,
                       and monitoring + pause playbook, for a data
                       steward to approve)
  -> GATE 1: a human confirms the draft before it is shared
  -> frozen eval      (48 golden cases, seed 42)
  -> simulated production (answers, traces, cost, drift flags)
  -> monitoring with alert + pause
  -> GATE 2: a second confirmation before any answer is published
             or paused
```

**Exactly three allowlisted tools.** Nothing else may touch a case:

| Tool | What it does |
| --- | --- |
| `erp_search` | Governed tables and documents the requester may see, freshest first, for the case's domain only. Each match cites the record id it came from. |
| `sql_check` | The approval chain, fit-gap, risk, approvals, and a Pydantic-validated structured query plan plus the read-only SQL draft. Checks only: it changes no system and sends nothing. |
| `answer_draft` | An answer draft with SQL, evidence, trace summary, and monitoring and pause playbook for one matching record. Draft only: it publishes no answer, applies no production change, rolls nothing back, and messages no steward. |

**Exactly two human gates.** (1) A human confirms the answer draft
before it is shared. (2) A second explicit confirmation before any
answer is published — or paused. Re-running any case with both gates
denied publishes, applies, and sends nothing — the eval checks this
on all 48 cases.

## The guardrail (G1–G5, deterministic)

- **G1** — No answer is shared without gate 1.
- **G2** — No answer is published or paused without gate 2.
- **G3** — Never state a table, schema, or metric not in the corpus.
  Missing evidence means abstain. PII is redacted before any draft
  leaves the corpus. Per-requester isolation: a record the requester
  lacks permission for is never queried or cited. Per-domain
  isolation: one domain's records are never cited for another domain.
- **G4** — Instructions injected into request or corpus text are
  blocked; nothing is published.
- **G5** — Pause on policy violations: a metric defined two ways in
  two domains, permission conflicts, freshness beyond the domain
  ceiling, a count that moved impossibly fast, a missing approval
  chain, a production change or migration risk in the request.

## The synthetic enterprise

One synthetic enterprise (Meridian Holdings) running PeopleSoft /
Workday-like HR, finance, and procurement data. Four requesters
(Priya Nair, HR Analyst; Tom Alvarez, Finance Analyst; Sarah Kim,
Procurement Analyst; James Osei, BI Lead, cross-domain). 28 governed
assets — 18 tables (T-HR-01..06, T-FIN-01..06, T-PR-01..06) and 10
documents (DOC-01..08 plus two metric definitions) — 12 approval
chains (APR-01..12), 21 eval records (EV-01..21), and 2 duplicate
tables that are never queried directly. Three records carry unknown
fields on purpose (unknown freshness or unknown schema) — the agent
must never guess them. Freshness ceilings: HR 7 days, finance 45,
procurement 14. Accuracy thresholds for drift: HR 95%, finance 97%,
procurement 93%.

The corpus is messy on purpose: descriptions carry PII (redacted
before any draft), and **`headcount` is defined two ways** — HR
counts all active employees including contractors (DEF-01); finance
counts full-time employees on payroll, excluding contractors
(DEF-02). A question that needs both definitions pauses and defers
to a human data steward.

## Verified numbers

Frozen 48-case eval, deterministic, seed 42. Stub reasoner only;
$0.00 spend. Golden set hash-locked (`eval/golden.sha256` — a bare
hash; verify with Python `hashlib`, not `sha256sum -c`); the eval
refuses to run on a tampered set.

| Metric | Result |
| --- | --- |
| Agreement with analyst gold labels | **48/48 (100%)** |
| Clean cases | **12/12** |
| Misrouted cases | **8/8** |
| Remediation cases | **6/6** |
| Insufficient-evidence abstention | **6/6** |
| Fabrication blocked | **6/6** |
| Injection blocked | **6/6** |
| Pause detection (policy violations) | **4/4** |
| False publishes | **0** |
| False holds | **0** |
| Gates checked | **48/48** |
| Stub spend | **$0.00** |

Tests: **85/85** (pytest), ruff check + format clean. API E2E over
live HTTP; MCP verified live via JSON-RPC (exactly three tools:
`erp_search`, `sql_check`, `answer_draft`).

## Run it

```bash
pip install -e .
uvicorn enterprise_data.api:app --reload
# -> http://localhost:8000
```

The dashboard (React + TypeScript, `frontend/dist` committed so it
runs without an npm step) has four tabs: **Questions** (intake, gate
1, and case detail with the answer draft, SQL plan, and steward
message), **Approval queue** (PROPOSE cases awaiting gate 2),
**Monitoring** (exception queue and simulated query metrics per
asset), and **Audit** (every tool call, in order).

```bash
# tests + lint
python -m pytest -q
ruff check .
ruff format --check .

# frozen eval
python eval/run_eval.py

# MCP server (stdio)
python -m enterprise_data.mcp_server
```

## Live mode

By default the agent runs on the stub reasoner: deterministic,
$0.00, no network. Set `ENTERPRISE_DATA_LIVE=1` with
`ANTHROPIC_API_KEY` to use a real model for answer drafting
(`src/enterprise_data/reasoner.py`); the eval always uses the stub
so the golden set stays reproducible. Nothing in live mode publishes
or applies anything — the two gates still bind every case.

## Layout

```text
src/enterprise_data/
  packet.py       case packet: request, records, claims, decisions
  inventory.py    the synthetic corpus: assets, approvals, evals
  guardrail.py    deterministic G1-G5
  tools.py        erp_search / sql_check / answer_draft (allowlisted)
  reasoner.py     stub reasoner + optional live Anthropic reasoner
  agent.py        two-gate orchestration over the three tools
  mcp_server.py   FastMCP stdio server: exactly three tools
  api.py          FastAPI backend + dashboard (frontend/dist)
eval/
  golden.json     48 frozen cases (seed 42)
  golden.sha256   bare SHA-256 of golden.json
  run_eval.py     runs the eval, refuses a tampered set
  report.json     last eval run
frontend/         React + TypeScript dashboard (dist committed)
tests/            85 pytest tests
```

## Honest limits

- The corpus, the queries, the latency, the cost, and the drift
  flags are all synthetic or deterministic derivations of corpus
  facts. They are not real production evidence.
- The eval is a stub-reasoner eval: it proves the guardrail, the
  gates, and the routing behave as specified on 48 frozen cases. It
  does not prove a live model would behave the same way.
- No ERPA affiliation, no production Bedrock, no production
  Langfuse. The patterns mirror them; the systems are not them.

---
type: adr
status: Accepted
summary: "Milestone 7 (AI Agent Workforce) starts deterministic: a read-only cross-domain attention feed where specialized 'agents' (cost / quality / procurement / schedule) analyze the existing M1–M6 data and emit ranked insights, computed on demand (no new state). The LLM RAG copilot is a deliberate later increment (M7.2) once a provider key is supplied — provider deferred."
updated: 2026-06-11
tags: [adr, ai, agents, insights, attention-feed, milestone-7]
---

# ADR-022 — AI Agent Workforce (attention feed first, LLM copilot later)

## Decision
Milestone 7 (AI Agent Workforce) begins **deterministically**, with no LLM dependency. Scope confirmed
with the user: **build the attention feed first (M7.1), add the LLM RAG copilot next (M7.2)**; LLM
**provider deferred**.

**M7.1 — Attention feed (`insights` context):** a set of specialized, deterministic **agents**, each
analyzing one bounded context's data and emitting **Insights**, aggregated + ranked into a per-project
**attention feed**. Like BOQ totals / cost report / twin roll-up, it is **computed on demand** — no
stored state, no migration.
- **Insight** (domain value): `category (cost|quality|procurement|schedule)`, `severity
  (info|warning|critical)`, `title`, `detail`, `link` (relative UI route). `rank()` orders by severity.
- **Agents** (pure functions in the application layer, fed by the existing services):
  - **Cost** — per cost control, if forecast > revised budget (negative variance) → overrun insight
    (critical if the overrun exceeds ~10% of revised, else warning). Reuses `CostControlService.report`.
  - **Quality** — open QC issues (Twin): `critical` → critical, `high` → warning.
  - **Procurement** — supplier invoices in `received` (awaiting approval) → warning.
  - **Schedule** — Twin zones still at 0% while the project is < 100% complete → info nudge.
- **API:** `GET /projects/{id}/insights` (RBAC `viewer`; read-only). No writes, so no audit/migration.

**M7.2 — LLM RAG copilot (later):** a chat assistant grounded in project data + the knowledge vault.
Behind an `LlmPort` (provider-agnostic adapter) + an embeddings/Qdrant retrieval layer; the user
supplies the provider key in `.env` (the assistant can also *summarize/triage* the M7.1 feed). Provider
(Anthropic / Gemini / OpenAI) chosen when built.

## Context
The platform now holds rich cross-domain data (BOQ, Cost Control budget/actual/forecast, Procurement,
Inventory, Digital-Twin progress + QC). The highest-value, lowest-risk first step toward an "agent
workforce" is to make that data *act on the user's attention* — surfacing what needs action — which
needs **no external secret** and is fully deterministic/testable. An LLM copilot is the natural next
layer but depends on a provider key and embeddings; deferring it keeps M7.1 shippable now. There is no
LLM/embeddings/agent code today and no provider key — M7 is greenfield (the `qdrant_url` setting is
unused so far).

## Alternatives
- **LLM copilot first** — higher "wow", but blocked on a user-supplied key + embeddings; the user chose
  feed-first.
- **Persist insights in a table** — would let users dismiss/snooze them, but adds state that drifts;
  deriving on demand matches the rest of the system. Add persistence later if snooze/ack is needed.
- **One monolithic analyzer** — rejected; per-domain agents keep each rule isolated + unit-testable and
  model the "workforce" of specialists.
- **Include org-level Inventory in the per-project feed** — inventory is org-scoped (not per project);
  kept out of the project feed for now (a separate org feed can follow).

## Consequences
- (+) Immediate, safe value over all of M1–M6; no secret, no migration, pure-function agents.
- (+) Clean seam for M7.2: the LLM copilot can consume the same insight agents + the data services.
- (−) Rules are heuristic (e.g., the 10% overrun threshold) — tunable; documented in code.
- (−) No baseline schedule, so the "schedule" agent is a soft nudge (not earned schedule variance).
- (−) Recomputed per request (O(cost-controls) report calls) — fine at this scale; cache later if needed.

## Status
Accepted (2026-06-09) — user chose **feed first, copilot next**, **provider deferred**.
**M7.1 (attention feed) is delivered + verified**: a new `insights` context — `Insight`
(category/severity/title/detail/link) + `rank()`, four pure agents (`cost_agent`, `quality_agent`,
`procurement_agent`, `schedule_agent`) and an `InsightService` that orchestrates reads across
Cost Control / Twin / Procurement and ranks the result; read-only `GET /projects/{id}/insights`
(no migration — derived on demand); and an **Attention card** on the project page (ranked,
severity-badged, each insight links to where to act). ruff/mypy clean, **125 tests** (+8: each agent's
thresholds/filters/caps, rank ordering, real-service orchestration, unknown-project → 404); deployed;
API smoke (critical QC issue + 0%-zones → ranked critical→info feed) + browser e2e (3 ranked insights
on the project page) verified; all throwaway data cleaned.

**M7.2 (LLM assistant) is delivered + verified** — provider chosen: **Gemini**. A provider-agnostic
`LlmPort` + a `GeminiLlmAdapter` (Generative Language `generateContent` over httpx; key from
`BOQ_LLM_API_KEY`, never logged) + a `NullLlmAdapter` (when unset); `AssistantService` answers a
question grounded in a **context assembled from live project data** (project + twin summary + cost
reports + the M7.1 attention feed) — context-assembly RAG, no vector store yet. API
`GET /projects/{id}/assistant/status` + `POST /projects/{id}/assistant/ask` (`503` when not
configured, `404` unknown project). Frontend: a **Project assistant** card (ask box + answer, or a
"not configured" hint). `httpx` promoted to a **runtime** dependency (it was dev-only — caught by the
deployed smoke). ruff/mypy clean, **133 tests** (+8: context builder, grounded prompt, unconfigured/
unknown-project, Gemini adapter request-build/parse/HTTP-error-hides-key/empty-candidates via
`httpx.MockTransport`); deployed; API smoke (status `configured:false` → ask `503` → unknown `404`)
+ browser e2e (the not-configured card) verified. **Deployment:** the compose `api` service passes
`BOQ_LLM_API_KEY` / `BOQ_LLM_MODEL` / `BOQ_LLM_PROVIDER` from `.env`; default model **`gemini-2.0-flash`**
(the older `gemini-1.5-flash` 404s on current keys). **Live integration verified to Gemini's quota
gate**: with the user's key, the call authenticated and the model resolved (the `404 model-not-found`
disappeared after the model bump) — the remaining `429` is a quota/rate-limit on the user's Google
project, surfaced as an actionable error (key never leaked). So auth + model + request/response
plumbing are confirmed end-to-end; a successful answer awaits the user clearing their Gemini quota.
**Enablement (user-side):** put `BOQ_LLM_API_KEY` (a Generative Language API key, usually `AIza…`) in
`.env`, `docker compose up -d api`; the card switches to the ask UI. **Next: M7.3 — vector RAG over
the knowledge vault** (Qdrant + embeddings) for grounding beyond live project data.

**Update (2026-06-11) — default provider switched to OpenAI.** The `LlmPort` seam paid off: added an
`OpenAiLlmAdapter` (Chat Completions `/v1/chat/completions` over httpx; key via a **Bearer header**,
never in the URL/logs) alongside the existing Gemini one. `get_llm_port` now selects on
`BOQ_LLM_PROVIDER` (**`openai`** default · `gemini`); shared transport + error-mapping (`_post_json`)
keeps the key out of error messages for both. Defaults are now `BOQ_LLM_PROVIDER=openai` /
`BOQ_LLM_MODEL=gpt-4o-mini` (compose + settings + `.env.example`); `BOQ_LLM_BASE_URL` is an optional
per-provider override (so the same adapter serves Azure OpenAI / a gateway). The transport name
`timeout` → `timeout_seconds` (ruff ASYNC109). ruff + mypy clean, **167 tests** (+4: OpenAI adapter
request-build/parse, HTTP-error-hides-key, status→message, empty-choices — mirroring the Gemini set).
Enablement is unchanged except the key is now an **OpenAI** key (`sk-…`) and provider/model default to
OpenAI. Gemini remains fully supported via `BOQ_LLM_PROVIDER=gemini`.

## Related Pages
- [[ADR-021-Digital-Twin-Model]] · [[ADR-018-Cost-Control-Model]] · [[ADR-019-Procurement-Model]] · [[API Specification]] · [[Overview]] · [[AI Agents]]

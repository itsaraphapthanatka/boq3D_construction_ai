---
type: concept
aliases: [AI Agents, AI Agent Workforce, AI Agent, ตัวแทน AI]
summary: "The AI layer of the platform (Milestone 7): a deterministic attention feed where cost/quality/procurement/schedule agents surface ranked cross-domain insights, plus an LLM RAG copilot grounded in live project data behind a provider-agnostic port."
keywords: [AI agents, attention feed, copilot, assistant, RAG, LLM, insights, milestone-7]
domain: construction-ai
importance: high
source_count: 2
updated: 2026-06-10
tags: [concept, ai, agents, assistant, milestone-7]
---

# AI Agents

## Definition
The platform's **AI agent workforce** (Milestone 7, per [[ADR-022-AI-Agent-Workforce]]) has two parts:
- **A deterministic attention feed** — cost / quality / procurement / schedule "agents" scan live
  project data and surface **ranked insights** (e.g. projected overruns, open QC issues, uninvoiced
  receipts). Deterministic first, so it is explainable and testable.
- **An LLM copilot** — a project assistant grounded in live data via context-assembly [[RAG]], behind a
  provider-agnostic `LlmPort` (OpenAI adapter by default; Gemini also supported; graceful when no key is set).

## Why It Matters
Agents turn the knowledge graph + operational data into *action* — what needs attention, now. Crucially
they respect [[Segregation of Duties]]: an agent *surfaces* or *drafts*, but a segregated human still
approves. They draw on [[Cost Control]], [[Procurement]], the [[Digital Twin]], and [[Inventory]].

## Related Concepts
- [[RAG]] — how the copilot is grounded
- [[Digital Twin]] · [[Cost Control]] · [[Procurement]] — the domains agents watch
- [[Segregation of Duties]] — agents assist; humans authorize

## Related Entities
- The `insights` + `assistant` bounded contexts — see [[ADR-022-AI-Agent-Workforce]] and [[Qdrant]] (provisioned for future vector RAG).

## Sources
- [[ADR-022-AI-Agent-Workforce]] · [[boq3D Platform Overview (TH)]]

---
type: concept
aliases: ["knowledge debt", "research gaps", "unknowns"]
summary: "Knowledge-debt register: unknowns, research gaps, missing data, assumptions, and potential contradictions."
keywords: [open questions, knowledge debt, research gaps, assumptions, unknowns]
domain: methodology
importance: high
source_count: 1
updated: 2026-06-10
tags: [methodology, knowledge-debt, meta]
---

# Open Questions

The vault's **knowledge-debt register** (schema §19). Unknowns are themselves valuable knowledge.
Updated during Ingest and Lint ([[Wiki Operations]]). When an item is resolved, replace it with a
link to the page that answers it.

## Unknowns (domain — to research)
*No subject-matter sources ingested yet. Seed questions for the construction-AI domain:*
- What software dominates [[BOQ]] / [[Quantity Takeoff]] today, and where does AI plug in?
- How is [[BIM]] / [[IFC]] data turned into quantities automatically? Accuracy & failure modes?
- ~~Which classification standard governs BOQs?~~ **Resolved:** [[Uniformat]] + custom mapping ([[ADR-012-Classification-Uniformat]]).
- State of the art in automated takeoff from drawings / point clouds?
- What does a [[Digital Twin]] add over static BIM for cost control?
- Where do [[AI Agents]] and [[AI Vision QC]] fit in the construction workflow?
- Key vendors / startups and their differentiators?
- Thai construction back-office specifics: subcontract progress-claim flow (เบิกงวดงาน), retention
  release terms, and how [[Segregation of Duties]] is enforced in practice vs on paper?

## Research Gaps
- No primary sources yet for any domain area listed in `CLAUDE.md` §3.

## Missing Data
- No cost figures, accuracy benchmarks, or standard references on file.
- **Thai P2P/AP figures used in [[Purchase To Pay]] are unsourced** (stated as typical industry
  practice): withholding tax ~3% for งานรับเหมา/จ้างทำของ, VAT 7%, retention 5–10%. Verify against
  current Revenue Department orders (ภ.ง.ด. / คำสั่ง ท.ป.) and standard Thai construction contract
  forms before treating as fact.
- No internal-control standard ingested for [[Segregation of Duties]] (e.g. COSO, ISA 315) — the
  four-function framing is general audit practice, not a cited source.

## Assumptions (to validate)
- Vault scope = construction AI across BIM/IFC/BOQ/cost/ERP/procurement/AI/digital-twin
  (inferred from vault name + schema §3). **Confirm with the human.**

## Potential Contradictions
- None yet (single source ingested).

## Related Concepts
- [[Wiki Operations]] · [[Compiled Knowledge vs RAG]]

## Sources
- [[LLM Wiki]] (process); domain sources pending

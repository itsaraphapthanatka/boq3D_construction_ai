---
type: concept
aliases: [SoD, Separation of Duties, การแบ่งแยกหน้าที่, การแยกหน้าที่]
summary: "An internal-control principle — no single person controls a whole transaction. Authorization, custody, recording, and reconciliation are split across people/roles to prevent fraud and error. In construction it maps to the procurement / store / accounting-AP / QS-PM departments and, in software, to RBAC roles and the 3-way match."
keywords: [segregation of duties, separation of duties, internal control, RBAC, 3-way match, authorization, four-eyes, approval, fraud prevention, การแบ่งแยกหน้าที่]
domain: construction-ai
importance: high
source_count: 3
updated: 2026-06-10
tags: [concept, internal-control, procurement, cost-control, rbac, security, thai-workflow]
---

# Segregation of Duties

## Definition
Segregation of duties (SoD; การแบ่งแยกหน้าที่) is the internal-control principle that **no single
person should control an entire transaction** end to end. The four conflicting functions are kept in
different hands:
- **Authorization (อนุมัติ)** — approving the purchase / payment.
- **Custody (เก็บรักษา / รับของ)** — holding the asset or receiving the goods.
- **Recording (บันทึกบัญชี)** — booking the transaction.
- **Reconciliation (สอบทาน)** — independently checking the records match reality.

In [[Purchase To Pay]] this means the person who *requests* a purchase is not the one who *approves
the PO*, *receives the goods*, *records the invoice*, or *pays* — and the **3-way match** (PO ↔ goods
receipt ↔ invoice) is the mechanism that forces those independent confirmations to agree before money
moves.

## Why It Matters
SoD is the difference between a system that merely *records* spend and one that *controls* it. Without
it, one actor could create a fake vendor, raise a PO, "receive" nothing, and pay themselves. It also
catches honest errors (wrong quantity, duplicate invoice) because a second role must confirm.

For this platform it has two concrete consequences:
- **Information architecture** — [[ADR-025-Procurement-IA-Segregation-of-Duties]] organizes the UI by
  *who owns the work*: P2P documents (PO/GR/invoice) live in the Procurement module as role worklists,
  while Variations stay with QS/PM in [[Cost Control]] — instead of one page where every role edits
  everything.
- **Maker-checker (implemented, ADR-025 Phase 3b)** — the platform *enforces* the create↔approve
  separation on the highest-risk control: **the user who records a supplier invoice cannot approve it**
  (a different user must authorize payment); `admin` is exempt (break-glass). Identity-based
  (creator ≠ approver), so it works with the existing roles.
- **RBAC** — SoD is the business reason behind access roles. The platform's current
  `admin | commercial_lead | viewer` (per [[ADR-010-JWT-RBAC-Auth]]) is intentionally coarse; naming
  finer departmental roles (procurement / accounts-payable / QS / approver) is **deferred** to the M5
  ERP identity work — maker-checker already delivers the essential separation without them.
- **AI agents** — an [[ADR-022-AI-Agent-Workforce|AI agent]] may *surface* an exception or draft a
  document, but approval still belongs to a segregated human role; agents assist, they do not collapse
  the duties.

## Thai departmental mapping
A Thai contractor naturally embodies SoD in its org chart, which is why the document hand-offs feel
"obvious" on site:

| Function | แผนก / บทบาท | Documents |
|---|---|---|
| Authorization | ผู้มีอำนาจอนุมัติ / PM | approves PO, VO, payment |
| Sourcing & order | ฝ่ายจัดซื้อ | RFQ, PO / สัญญา |
| Custody / receiving | คลัง / หน้างาน | ใบตรวจรับ (GR), stock |
| Recording & pay | ฝ่ายบัญชี-การเงิน (AP) | invoice, ตั้งเบิก, จ่าย |
| Commercial / cost | QS / PM | budget, Variation (VO), cost report |

## Related Concepts
- [[Purchase To Pay]] — the workflow SoD is applied to
- [[Cost Control]] — VO/budget sit with QS/PM, separate from procurement/AP
- [[Procurement]] — the module that hosts the segregated P2P worklists

## Related Entities
- Enforced in software via auth roles in the `identity` bounded context — see [[ADR-010-JWT-RBAC-Auth]]
  and [[boq3D Platform Overview (TH)]].

## Sources
- [[ADR-025-Procurement-IA-Segregation-of-Duties]] · [[ADR-010-JWT-RBAC-Auth]] · [[ADR-019-Procurement-Model]]
- The internal-control framing is standard accounting/audit practice; no external standard (e.g. COSO) is ingested yet — tracked in [[Open Questions]].

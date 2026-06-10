---
type: adr
status: Accepted
summary: "Frontend internationalization: a lightweight, dependency-free i18n layer (React context + a t() function over a flat namespaced message dictionary) supporting English and Thai, with an in-app EN/ไทย switcher in the sidebar and a persisted preference. Shipped as a foundation (shell + entry pages), extended to full page coverage, then polished to native-quality, idiomatic Thai with complete status-enum coverage."
updated: 2026-06-10
tags: [adr, i18n, frontend, localization, thai]
---

# ADR-024 — Internationalization (English + Thai)

## Decision
Add in-app language switching (English + Thai) via a **dependency-free i18n layer** rather than a
library (react-i18next/FormatJS) — the needs are simple and the bundle/stack stay lean (§26).
- **Core** (`lib/i18n.tsx`): an `I18nProvider` (React context) holding the current `Lang` and a `t()`
  function over a **flat, dotted, namespaced** message dictionary (`messages[lang][key]`), with
  English as the source/fallback and `{var}` interpolation. Preference is **persisted**
  (`localStorage["boq.lang"]`), defaulting to the browser language (`th*` → Thai, else English), and
  `<html lang>` is kept in sync.
- **Switcher**: a compact `EN / ไทย` segmented control in the sidebar footer (and the mobile top bar),
  next to the theme toggle — switches **instantly**, no reload.
- **Coverage (incremental)**: the foundation translates the **app shell** (nav, role, appearance,
  language, sign-out, brand subtitle) + the **Login** and **Projects** pages. Remaining pages
  (project detail, cost control, BOQ, twin, inventory, suppliers, RFQ, rate cards, model) keep their
  English source strings until translated in follow-up passes — the `t()` fallback shows English so
  nothing breaks.

## Context
The platform is operated by Thai users; an English/Thai toggle in settings was requested. The string
set is moderate and mostly UI chrome + form labels, so a hand-rolled dictionary + context is simpler
and lighter than a full i18n framework, and integrates cleanly with the existing React/Tailwind stack.
Translating all ~300 strings at once is large and error-prone, so coverage is delivered incrementally
behind a stable `t()` API.

## Alternatives
- **react-i18next / FormatJS / LinguiJS** — feature-rich (pluralization, ICU, lazy namespaces) but
  adds a dependency and ceremony beyond current needs; revisit if pluralization/locale formatting or
  many locales are needed.
- **Browser auto-translate only** — no control over terminology (construction/BOQ terms) or layout.
- **Translate everything in one pass** — rejected as the first increment (volume/risk); the
  fallback-to-English design lets coverage grow page-by-page safely.

## Consequences
- (+) Instant, persisted EN/ไทย switching; tiny footprint; English fallback means partial coverage is
  safe (untranslated strings simply stay English).
- (+) Clear extension path: add keys to the dictionary + swap literals for `t("…")` per page.
- (−) Manual upkeep — new UI strings must be added to the dictionary (no extraction tooling yet).
- (−) No ICU plural/number/date localization yet (numbers use `toLocaleString`); add per need.

## Status
Accepted (2026-06-10) — user requested an in-app EN/Thai language setting, then **"translate
everything."** **Full coverage delivered + verified.** The dictionary is split into per-page modules
(`src/lib/messages/*.ts`) merged over a shared base in `i18n.tsx`; **every page** is translated —
shell, Login, Projects, Project detail, IFC Model, BOQ, Rate Library, Cost Control, Suppliers, RFQ,
Inventory, Digital Twin (incl. the M7 Attention/Assistant cards), with display enums (statuses,
severities, cost categories, stock-move kinds) keyed too (API values unchanged). Delivered via 4
parallel sub-agents (each owning distinct page files + its message module — no edit conflicts; the
merge is import-only). Verified: `typecheck` + 6 tests + `build` green; a static-key audit found
**0 of 377 used `t("…")` keys missing** from the merged dictionary; browser e2e in Thai on Inventory
(สต็อกคงเหลือ / การเคลื่อนไหวสต็อก / โอนย้ายระหว่างคลัง / ทะเบียนวัสดุ) and the project hub
(รายการที่ต้องสนใจ / ผู้ช่วยโปรเจกต์ / โมเดล IFC); deployed. ~430 keys × 2 languages. New UI strings
must be added to the dictionary (English fallback covers any gap).

## Native-quality Thai polish (2026-06-10)
After full coverage, the user asked for the Thai to read **like a native speaker's, not a literal
translation** ("ปรับภาษาไทยให้ดีเท่าเจ้าของภาษาไม่ใช่แค่แปล"). Re-polished **all 10 message sets**
(the shared `base` + the 9 `src/lib/messages/*.ts` modules) from translation-grade to idiomatic Thai
via a **Workflow** (`thai-nativize-i18n`): a refine→edit pipeline per file + a cross-file consistency
audit. Two genuine term inconsistencies were fixed — `boq.unallocated` → **"ยังไม่จัดสรร"** and
`cc.subtitle` → **"งบประมาณวางฐานจาก BOQ"** (canonical Baseline = **"วางฐาน"**).
- **Status-enum coverage gap closed.** The Cost Control *detail* page rendered four status badges
  (cost-control, commitment/PO, supplier-invoice, variation) as the **raw English enum** in an
  otherwise all-Thai page. Added enum-mirrored keys `cc.status.*` / `cc.commitStatus.*` /
  `cc.invStatus.*` / `cc.voStatus.*` (EN+TH — e.g. `รับแล้ว`, `อนุมัติแล้ว`, `ไม่อนุมัติ`, `ออกแล้ว`)
  matching the backend `CommitmentStatus` / `SupplierInvoiceStatus` / `VariationStatus` enums, and
  wired all four renders through `t()`.
- **New i18n verification gates** (added to the static missing-key audit): a **placeholder-parity**
  check (the `{var}` token set must be identical EN↔TH for every shared key) and an **en↔th parity**
  check across all dynamic ``t(`…${x}`)`` enum prefixes (every interpolated enum value must be defined
  in both languages). Both passed with 0 issues; `typecheck` + 6 tests + `build` green; browser e2e
  on Cost Control detail showed zero raw English enum words; deployed and confirmed the polished
  strings ship in the built bundle.

## Related Pages
- [[ADR-023-Frontend-Design-System]] · [[Overview]] · [[React]] · [[CLAUDE.md]]

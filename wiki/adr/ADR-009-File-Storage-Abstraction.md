---
type: adr
status: Accepted
summary: "Store uploaded IFC files behind a storage port; local volume now, S3/MinIO-ready."
updated: 2026-06-07
tags: [adr, storage, s3, minio]
---

# ADR-009 — File Storage Abstraction

## Decision
Access uploaded IFC files (and generated exports) through a **`StoragePort`** interface. Provide a
**local-filesystem** adapter (Docker volume) for M1 and an **S3/MinIO** adapter ready to swap in,
selected by configuration.

## Context
Self-hosted single instance favors a local volume now, but the scale-out path ([[ADR-008-Self-Hosted-Docker-Deployment]])
needs shared object storage across multiple API/worker replicas. A port avoids rework.

## Alternatives
- **Store files in Postgres (bytea/large objects)** — bloats the DB, poor for large IFC files. Rejected.
- **Hard-code local FS** — blocks horizontal scale; would require invasive change later.

## Consequences
- (+) Single-line config switch to MinIO/S3 when scaling; testable via a fake adapter.
- (−) Slight upfront abstraction cost.

## Status
Accepted (owner-confirmed 2026-06-08) — implemented in Phase 1 as `LocalFileStorage` behind the
`StoragePort` interface; S3/MinIO remains a drop-in adapter requiring no domain/application changes.

## Related Pages
- [[System Architecture]] · [[Deployment Architecture]] · [[Security Architecture]]

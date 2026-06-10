---
type: adr
status: Accepted
summary: "Deploy via Docker Compose on a single self-hosted host, designed for later horizontal scale."
updated: 2026-06-07
tags: [adr, deployment, docker, devops]
---

# ADR-008 — Self-Hosted Docker Compose Deployment

## Decision
Ship as **Docker Compose** on a single self-hosted host for Milestone 1, with stateless API and
worker services so the system can scale out (more replicas, or Kubernetes) without re-architecture.
See [[Deployment Architecture]].

## Context
Confirmed by the owner. Construction firms often require on-prem/VPC control; a single-host compose
is the fastest path to a real, operable deployment while keeping the scaling door open.

## Alternatives
- **Kubernetes now** — premature operational complexity for a single instance.
- **Managed PaaS** — conflicts with the self-hosted requirement.

## Consequences
- (+) Simple ops, one-command bring-up, full data control on-prem.
- (+) Stateless services + externalized state (Postgres/Redis/Qdrant/storage) → clean scale-out path.
- (−) Operator owns backups, TLS certs, and host hardening (documented in [[Deployment Architecture]]).

## Status
Accepted (owner-confirmed 2026-06-07).

## Related Pages
- [[Deployment Architecture]] · [[System Architecture]]

---
type: adr
status: Accepted
summary: "Authenticate with JWT access+rotating refresh tokens; authorize with role-based access control."
updated: 2026-06-07
tags: [adr, security, auth, jwt, rbac]
---

# ADR-010 — JWT Authentication + RBAC

## Decision
Use **JWT** access tokens (short-lived) plus **rotating, server-revocable refresh tokens**
(stored hashed). Authorize via **RBAC** (`admin`, `commercial_lead`, `viewer`) enforced by a
FastAPI dependency, with all queries scoped by `organization_id`. See [[Security Architecture]].

## Context
Stateless JWT suits the stateless-API / scale-out goal ([[ADR-008-Self-Hosted-Docker-Deployment]]).
The owner chose a multi-role primary user (commercial lead) within a single self-hosted org, so RBAC
is needed from day one but full multi-tenant isolation is not (kept as a seam — see [[Database Schema]]).

## Alternatives
- **Server-side sessions (cookies)** — requires sticky sessions / shared session store; weaker fit for stateless scale-out.
- **Third-party IdP (OAuth/OIDC, Keycloak)** — heavier than needed for self-hosted M1; can integrate later via the same role claims.

## Consequences
- (+) Stateless auth, revocable refresh, clean RBAC seam, OIDC-upgradeable.
- (−) Token handling on the SPA and refresh rotation need careful implementation (covered in [[Security Architecture]]).

## Status
Accepted (owner-confirmed 2026-06-07; implemented in Phase 0 — Argon2id hashing, JWT access +
rotating/revocable refresh tokens, and RBAC for admin/commercial_lead/viewer).

## Related Pages
- [[Security Architecture]] · [[API Specification]] · [[Database Schema]]

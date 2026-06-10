---
type: architecture
summary: "Security model for the IFC→BOQ core: authentication, authorization, validation, rate limiting, audit, and secrets."
updated: 2026-06-07
tags: [architecture, security, auth, rbac, audit]
---

# Security Architecture

Security model for [[Requirements - IFC to BOQ Takeoff|Milestone 1]]. Auth mechanism in
[[ADR-010-JWT-RBAC-Auth]].

## Authentication
- **JWT** access tokens (short-lived, ~15 min) + **refresh** tokens (long-lived, rotating, stored hashed server-side so they can be revoked).
- Passwords hashed with **Argon2id** (or bcrypt) — never stored or logged in plaintext.
- Login is rate-limited and lockout-protected (see below). Tokens signed with a key from secret storage; `kid` header to allow rotation.

## Authorization (RBAC)
- Roles: `admin`, `commercial_lead`, `viewer` (extensible). Enforced via a FastAPI dependency that checks the token's role/claims per route.
- **Resource scoping:** every domain query is filtered by the caller's `organization_id`; a user can never read another org's projects/models/BOQs. Object-level checks on project membership for non-admins.
- Principle of least privilege: `viewer` is read-only; only `commercial_lead`/`admin` may upload, override, finalize, or export.

## Input validation
- All request bodies/queries validated by **Pydantic** models at the boundary; unknown fields rejected.
- **File upload validation:** enforce extension (`.ifc`/`.ifczip`), max size, and content sniffing (IFC header `ISO-10303-21`); store under a generated key (never the user's filename); compute SHA-256 for integrity & dedup. A pluggable **AV-scan hook** (e.g. ClamAV) gates files before parsing.
- Parameterized queries only (SQLAlchemy) — no string-built SQL. Output encoding on the React side to prevent XSS.

## Rate limiting & abuse protection
- Redis-backed rate limiting (sliding window) per IP + per user; stricter limits on `/auth/login` and upload endpoints.
- Upload concurrency cap per user; request body size limits at the reverse proxy and app.

## Audit logging
- Append-only `audit_log` (see [[Database Schema]]) records actor, action, entity, before/after, timestamp, IP — for every state change, especially **BOQ overrides and finalization** (commercial liability).
- Audit entries are immutable; no API exposes update/delete on them.

## Secrets management
- All secrets (DB URL, JWT signing key, storage creds) via **environment variables / Docker secrets**, never committed. `.env.example` documents required vars with no real values.
- Distinct keys per environment; rotation supported via `kid`. Secrets are scrubbed from logs by a logging filter.

## Transport & headers
- TLS terminated at the reverse proxy ([[Deployment Architecture]]); HSTS.
- Security headers: `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`. CORS locked to the known frontend origin(s).

## Data protection
- Least-exposure responses (no internal IDs/stack traces; RFC 7807 errors without sensitive detail).
- PII minimized (email + name only). Backups of the DB volume are the operator's responsibility (documented in [[Deployment Architecture]]).

## Testing (security)
- Authz tests: each role × each endpoint (allow/deny matrix).
- Negative tests: oversized/malformed/wrong-type uploads, cross-org access attempts, expired/tampered tokens, rate-limit breach.

## Related
- [[System Architecture]] · [[Database Schema]] · [[API Specification]] · [[ADR-010-JWT-RBAC-Auth]] · [[Deployment Architecture]]

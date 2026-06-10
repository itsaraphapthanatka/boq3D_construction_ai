# BOQ Frontend

React SPA for the **AI-Native Construction Platform** (Milestone 1: IFC → Quantity Takeoff → BOQ).
Stack: **React + TypeScript + Vite + TailwindCSS + shadcn-style components + TanStack Query**
(ADR-007). Talks to the backend REST API at `/api/v1`.

## Status — Phase 3 (commercial-lead workflow)
Implemented and verified (`tsc` strict + `vite build` + Vitest):
- **Auth:** login, JWT in `localStorage`, auth context + protected routes, bearer-attaching API client.
- **Projects:** list + create.
- **Models:** IFC upload, version list, status (auto-polls while parsing), elements + quantities table.
- **Classification + BOQ:** generate a BOQ (model × default classification system), items table,
  **override** (quantity/rate + mandatory reason, optimistic-locked via `row_version`), **finalize**,
  and **export** (XLSX/CSV download).
- **Cost estimation (Milestone 2):** a **Rate Library** page (`/rate-cards` — create cards, edit
  `code→rate` lines) and, on the BOQ page, a **Pricing & cost** panel: apply a rate card, set markup
  (overhead/profit/contingency %), and a live totals roll-up. See `wiki/adr/ADR-015-Cost-Estimation-Model.md`.

> The **IFC.js 3D viewer** is live (`web-ifc` WASM + `three.js`, lazy-loaded; orbit/zoom + click-to-inspect).
> Quantities shown remain server-authoritative. See `wiki/adr/ADR-016-Client-Side-IFC-Viewer.md`.

## Layout
```
src/
  lib/        api.ts (typed client), auth.tsx, queryClient.ts, utils.ts
  components/ ui/ (button, input, label, card, table, badge, modal, spinner), Layout, ProtectedRoute, IfcViewer
  pages/      LoginPage, ProjectsPage, ProjectDetailPage, ModelPage, BoqPage, RateCardsPage
  types.ts    API DTOs
  test/       Vitest setup + api/login tests
```

## Run in Docker (the whole product, one command)
From the repo root:
```bash
docker compose up -d --build   # frontend + api + worker + postgres + redis + qdrant
```
Open **http://localhost:8080**. The `frontend` service (Nginx) serves the built SPA and
reverse-proxies `/api` to the `api` service **same-origin** (no CORS); the API + Swagger stay on `:8000`.
See [[ADR-014-Frontend-Container-Nginx-Proxy]] and `wiki/architecture/Deployment Architecture.md`.

## Dev (hot-reload)
```bash
npm install
npm run dev        # http://localhost:5173  (Vite proxies /api → http://localhost:8000)
npm run typecheck  # tsc -b (strict)
npm run test       # vitest
npm run build      # tsc -b && vite build
```
Run the backend (`cd ../backend && make run`, or `docker compose up` from the repo root) so the SPA has
an API. Both run paths use **same-origin `/api`** — leave `VITE_API_BASE_URL` unset; only set it for a
cross-origin deploy, and then add the origin to the backend's `BOQ_CORS_ORIGINS`.

## Dependency security
`npm audit` is clean (**0 vulnerabilities**). The build toolchain was upgraded to **Vite 7 + Vitest 4**
(from Vite 5 / Vitest 2) to clear five advisories in the dev/build dependencies — including the **critical**
[GHSA-5xrq-8626-4rwp](https://github.com/advisories/GHSA-5xrq-8626-4rwp) (Vitest UI server can read/execute
arbitrary files while `vitest --ui` is listening) and the esbuild dev-server SSRF
[GHSA-67mh-4wv8-2f99](https://github.com/advisories/GHSA-67mh-4wv8-2f99). All five are **dev/build-only**:
the runtime image (`Dockerfile` runtime stage) is `nginx:1.27-alpine` serving the static `vite build`
output, so none of these packages ship to production. `@vitejs/plugin-react` stays on v4 (Vite 7 is within
its supported peer range); the jump to Vite 8 was avoided since it requires plugin-react v6 plus the new
rolldown/oxc toolchain. Re-verify after dependency changes with
`npm run typecheck && npm test && npm run build`.

## Notes
- Auth stores the access token in `localStorage` (simple for an internal tool; refresh-token rotation
  and a CSP can be layered on later).
- ESLint is not yet wired; `tsc` strict (with `noUnusedLocals`/`noUnusedParameters`) is the lint gate.

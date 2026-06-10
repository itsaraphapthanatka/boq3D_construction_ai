# boq3D — ภาพรวมระบบ (AI-Native Construction Platform)

> เอกสารนี้สร้างโดย Claude ตามคำขอของเจ้าของวอลต์ (2026-06-08) เพื่ออธิบายระบบที่สร้างจริงในโปรเจกต์นี้
> เป็น "source" สำหรับ ingest เข้า wiki — อธิบายสถาปัตยกรรม โดเมน และสถานะ ณ Milestone 1 + 2

## 1. ระบบนี้คืออะไร / เป้าหมาย
แพลตฟอร์มบริหารงานก่อสร้างที่ขับเคลื่อนด้วย AI มีเส้นทางผลิตภัณฑ์ 7 milestone:

- **M1 — IFC → Quantity Takeoff → BOQ** ✅ เสร็จ
- **M2 — Cost Estimation (คิดราคา)** ✅ เสร็จ
- M3 — Cost Control (คุมต้นทุน: budget vs actual, commitments, variations) — ถัดไป
- M4 — Procurement · M5 — Construction ERP · M6 — Digital Twin · M7 — AI Agent Workforce

แก่นปัจจุบัน: อัปโหลดโมเดล BIM (ไฟล์ IFC) → ดึงปริมาณวัสดุอัตโนมัติ → จัดหมวดตามมาตรฐาน UniFormat
→ ออกเป็น **BOQ (บัญชีปริมาณงาน)** → ใส่ราคา → ได้ราคารวมโครงการ + ดูโมเดล 3 มิติในเบราว์เซอร์

## 2. สถาปัตยกรรม
ใช้ **Clean Architecture + Domain-Driven Design** แบ่ง 4 ชั้น:
- `domain/` — กฎธุรกิจล้วน (dataclass, ไม่พึ่ง framework)
- `application/` — use cases + "ports" (interface เช่น Repository, StoragePort, TaskQueuePort)
- `infrastructure/` — "adapters" จริง: SQLAlchemy, IfcOpenShell, Arq, file storage
- `presentation/` — FastAPI routers + Pydantic schemas

หลัก Ports & Adapters: ชั้น domain/application ไม่รู้จัก DB/framework → เปลี่ยน adapter ได้โดยไม่แตะ
business logic (เช่น local storage → S3). Bounded contexts: identity, projects, models, takeoff,
classification, boq, pricing. เป็น monorepo: `backend/` + `frontend/` + `docker-compose.yml` + `wiki/`.

## 3. Tech Stack
- **Backend:** FastAPI (async), PostgreSQL (asyncpg), SQLAlchemy 2.0 async, Alembic; **Arq + Redis**
  (งาน background parse IFC); **IfcOpenShell** (แกะ IFC ฝั่ง server); JWT (PyJWT) access+refresh +
  Argon2id + RBAC; openpyxl (export Excel); structlog (JSON log); Prometheus (`/metrics`);
  Qdrant (เตรียมไว้สำหรับ AI/RAG อนาคต)
- **Frontend:** React 18 + TypeScript + Vite 7 + TailwindCSS + shadcn-style + TanStack Query +
  React Router; **three.js + web-ifc (WASM)** สำหรับ viewer 3 มิติ
- **Deploy:** Docker Compose instance เดียว (self-hosted)

## 4. โดเมน + Flow หลัก
### 4.1 Identity & Auth
`organization`, `app_user`, `refresh_token`; ทุกข้อมูล scope ตาม org. 3 บทบาท: admin /
commercial_lead (ผู้ใช้หลัก) / viewer. JWT access 15 นาที + refresh หมุนเวียน 14 วัน;
frontend refresh อัตโนมัติเมื่อเจอ 401 แล้ว retry.

### 4.2 Projects
โปรเจกต์: code, name, **currency** (สกุลเงินผูกที่โปรเจกต์), status.

### 4.3 IFC Models — ท่อ ingest
อัปโหลด .ifc → เก็บไฟล์ (StoragePort, local) → enqueue เข้า Arq/Redis → worker แกะด้วย IfcOpenShell:
ดึง element (IfcWall/Slab/…) + GUID + ชั้น + วัสดุ, ดึง base quantities (ยาว/พื้นที่/ปริมาตร/จำนวน/
น้ำหนัก) แปลงเป็นหน่วย SI, **กรอง IfcOpeningElement/feature (รู/ช่องว่าง) ทิ้ง** (ไม่ใช่ของจริง) →
บันทึก element + element_quantity → status = ready. การ parse เป็น async, re-parse ได้.

### 4.4 Classification (UniFormat)
map IFC type → รหัส UniFormat (IfcWall→B2010, IfcSlab→B1010, IfcMember→B10, IfcRailing→C10, …);
type ที่ยังไม่มี mapping → ถัง **UNCLASSIFIED** (ไม่ทิ้งปริมาณ เพิ่ม mapping ทีหลังได้). seed เป็น
idempotent + additive.

### 4.5 BOQ — บัญชีปริมาณงาน
Generate: รวม quantity ตามรหัส classification → BOQ items. **BOQ เป็นเอกสาร snapshot** — copy
รหัส/ชื่อ/หน่วยลงในแต่ละ item (แช่แข็ง). แก้ได้: override (qty/rate + เหตุผล, optimistic lock ด้วย
row_version) · finalize (ล็อก) · delete · export XLSX/CSV. ทุกการแก้ลง audit log (before/after).

### 4.6 Pricing / Cost Estimation (M2)
Rate Library: คลังราคาต่อหน่วย (rate card) ใช้ซ้ำระดับองค์กร แต่ละการ์ดมีสกุลเงิน + rate lines
(รหัส → ราคา/หน่วย). Apply card → snapshot rate ลง BOQ items (`amount = quantity × rate`).
Markup: contingency → overhead → profit (ทบกันตามลำดับ) → direct → grand total. การ์ดต้องสกุลเงิน
ตรงกับ BOQ.

### 4.7 3D Viewer
web-ifc (WASM) อ่าน geometry ในเบราว์เซอร์ → three.js เรนเดอร์: หมุน/ซูม/คลิกชิ้นส่วนดูข้อมูล;
โหลดแบบ lazy. ปริมาณยังยึดจาก server เป็นหลัก (viewer ไว้ดูภาพ + traceability).

## 5. ฐานข้อมูล
Migrations (Alembic): 0001 identity · 0002 projects/models/takeoff · 0003 classification/boq/audit ·
0004 pricing. ตารางหลัก: organization, app_user, project, model_version, element, element_quantity,
classification_system/code/mapping, boq, boq_item, boq_item_element, rate_card, rate_card_item,
audit_log. PK เป็น UUID; เงิน/ปริมาณเป็น numeric เสมอ (ไม่ใช้ float).

## 6. การ Deploy
`docker compose up` → 6 service: frontend (Nginx :8080 เสิร์ฟ SPA + proxy /api → api แบบ same-origin),
api (FastAPI :8000 + Swagger, รัน migration ตอน start), worker (Arq), postgres, redis, qdrant.
Docker multi-stage, non-root user.

## 7. คุณภาพ
ทุก feature ผ่าน gate: backend ruff + mypy + pytest (~50 tests) + ตรวจ migration up/down ทั้ง SQLite
และ PostgreSQL จริง; frontend tsc + Vitest + vite build; e2e ทดสอบในเบราว์เซอร์จริง.

## 8. สถานะ & ถัดไป
เสร็จ: M1, M2, 3D viewer, BOQ delete, auth auto-refresh — ใช้งานจริงที่ :8080.
ถัดไป: M3 Cost Control; เชื่อมชิ้นส่วน 3D ↔ ปริมาณ (GlobalId); built-up rates; multi-currency;
TLS reverse-proxy.

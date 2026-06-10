# คู่มือ Deploy boq3D ขึ้น Server จริง (รันคู่กับแอปอื่น)

เอกสารนี้อธิบายวิธีนำ **boq3D** ไป deploy บน server ที่ **มีแอปอื่นรันอยู่แล้ว** (เช่น `pet_transport`)
โดย **ไม่ชนกัน** และ **ไม่แตะระบบเดิม** ส่งมอบผ่าน **Git + GitHub Actions (CI/CD)**

> ไฟล์ที่เกี่ยวข้อง: [`docker-compose.prod.yml`](docker-compose.prod.yml) ·
> [`.env.prod.example`](.env.prod.example) · [`deploy/deploy.sh`](deploy/deploy.sh) ·
> [`deploy/nginx.boq3d.conf.example`](deploy/nginx.boq3d.conf.example) ·
> [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)

---

## 1. ออกแบบให้อยู่ร่วมกันได้ (ทำไมถึงไม่ชน)

| ประเด็น | วิธีจัดการ |
|---|---|
| **ชื่อ container/volume ชน** | `docker-compose.prod.yml` ตั้ง `name: boq3d` → ทุกอย่างถูก namespace เป็น `boq3d_*` แยกจาก `pet_transport_*` ชัดเจน |
| **พอร์ต `:8000` ชน** (pet_transport ใช้อยู่) | boq3D **ไม่เปิดพอร์ต API ออก host เลย** — frontend (nginx) reverse-proxy `/api → api:8000` ภายในเครือข่าย docker เอง จึงไม่ต้องใช้ :8000 บน host |
| **พอร์ตเว็บ** | เปิดเฉพาะ **frontend** ที่ `127.0.0.1:8080` (ตั้งใน `.env`) แล้วให้ nginx ของ host ชี้โดเมนเข้ามา |
| **ฐานข้อมูล/redis/qdrant** | boq3D ใช้ของตัวเอง (postgres16/redis7/qdrant) แบบ **ภายในเท่านั้น ไม่เปิดออก host** จึงไม่ชนกับ postgres15/redis ของ pet_transport |

> ⚠️ **ห้ามแตะ pet_transport** — ทุกคำสั่งในเอกสารนี้ใช้ `-f docker-compose.prod.yml` และ project `boq3d`
> เท่านั้น จะไม่กระทบ container/volume ของแอปอื่น

---

## 2. เตรียม Server ครั้งแรก (ทำครั้งเดียว)

ต้องมี: Docker + Docker Compose v2, สิทธิ์รัน docker, และ Git

```bash
# 1) เลือกที่อยู่โปรเจกต์ แล้ว clone repo
sudo mkdir -p /srv/boq3d && sudo chown "$USER" /srv/boq3d
git clone https://github.com/itsaraphapthanatka/boq3D_construction_ai.git /srv/boq3d
cd /srv/boq3d

# 2) สร้างไฟล์ .env จากตัวอย่าง แล้วใส่ค่าจริง (ความลับ — ห้าม commit)
cp .env.prod.example .env
openssl rand -hex 32   # ใช้ค่านี้เป็น POSTGRES_PASSWORD
openssl rand -hex 32   # ใช้ค่านี้เป็น JWT_SECRET
nano .env              # กรอก POSTGRES_PASSWORD, JWT_SECRET, BOOTSTRAP_ADMIN_*, BOQ_LLM_API_KEY (ถ้ามี)
```

ค่าสำคัญใน `.env` (รายละเอียดดู [`.env.prod.example`](.env.prod.example)):
`POSTGRES_PASSWORD`, `JWT_SECRET` (จำเป็น) · `BOOTSTRAP_ADMIN_EMAIL/PASSWORD` (แอดมินคนแรก) ·
`WEB_BIND=127.0.0.1`, `WEB_PORT=8080` (อย่าใช้ 8000) · `BOQ_LLM_*` (ผู้ช่วย AI, ไม่บังคับ)

---

## 3. Deploy ด้วยมือ (ครั้งแรก/ตรวจสอบ)

```bash
cd /srv/boq3d
./deploy/deploy.sh
```

สคริปต์จะ `git pull` → `docker compose -f docker-compose.prod.yml up -d --build`
(api จะรัน **migration อัตโนมัติ** ตอนบูต) แล้วโชว์สถานะ container

ทดสอบว่าขึ้นแล้ว (บนเครื่อง server):
```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8080/        # เว็บ → 200
docker compose -f docker-compose.prod.yml ps                            # ทุกตัว healthy
```

---

## 4. โดเมน + HTTPS (host nginx)

ให้เว็บเข้าถึงจากภายนอกด้วยโดเมนของคุณ โดยไม่กระทบ pet_transport:

```bash
sudo cp deploy/nginx.boq3d.conf.example /etc/nginx/sites-available/boq3d.conf
sudo nano /etc/nginx/sites-available/boq3d.conf      # แก้ server_name เป็นโดเมนของคุณ
sudo ln -s /etc/nginx/sites-available/boq3d.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d boq.yourdomain.com           # ติดตั้ง TLS อัตโนมัติ
```

nginx block นี้ตั้ง `client_max_body_size 550m` ให้รองรับการอัปโหลด IFC ขนาดใหญ่แล้ว

---

## 5. ส่งมอบผ่าน CI/CD (GitHub Actions)

Deploy เป็นแบบ **สั่งเอง (manual)** ตั้งใจไม่ให้ deploy อัตโนมัติทุกครั้งที่ push เพราะ server มีแอป
อื่นรันอยู่จริง

**ตั้งค่าครั้งเดียว — เพิ่ม Secrets** ที่ GitHub repo → *Settings → Secrets and variables → Actions*:

| Secret | ค่า |
|---|---|
| `DEPLOY_SSH_HOST` | IP/โฮสต์ของ server |
| `DEPLOY_SSH_USER` | ผู้ใช้ ssh (อยู่ในกลุ่ม docker) |
| `DEPLOY_SSH_KEY` | private key (PEM) ของผู้ใช้นั้น |
| `DEPLOY_SSH_PORT` | พอร์ต ssh (ไม่ใส่ = 22) |
| `DEPLOY_APP_DIR` | พาธ repo บน server เช่น `/srv/boq3d` |

> 🔒 คีย์ SSH ใส่เป็น GitHub Secret เท่านั้น **อย่าวางในแชต/โค้ด** — แนะนำสร้าง deploy key
> เฉพาะงาน (`ssh-keygen -t ed25519`) แล้วใส่ public key ใน `~/.ssh/authorized_keys` ของ server

**สั่ง deploy:**
- GitHub → **Actions → “Deploy (production)” → Run workflow** หรือ
- ติดแท็กเวอร์ชัน: `git tag v1.0.0 && git push origin v1.0.0`

Workflow จะ ssh เข้า server แล้วรันชุดคำสั่งเดียวกับ `deploy.sh`

---

## 6. งานดูแลทั่วไป

```bash
# ดู log
docker compose -f docker-compose.prod.yml logs -f api

# อัปเดตเป็นโค้ดล่าสุด
./deploy/deploy.sh

# rollback ไป commit ก่อนหน้า
git checkout <commit-เก่า> && docker compose -f docker-compose.prod.yml up -d --build

# สำรองฐานข้อมูล (แนะนำตั้ง cron)
docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U boq boq | gzip > boq-$(date +%F).sql.gz

# ปิด/เปิด boq3d (ไม่กระทบ pet_transport)
docker compose -f docker-compose.prod.yml down       # ไม่ใส่ -v จะไม่ลบข้อมูล
docker compose -f docker-compose.prod.yml up -d
```

> ⚠️ อย่ารัน `docker compose down -v` หรือ `docker system prune --volumes` บน server จริง —
> จะลบ volume ข้อมูล (ของ boq3d และอาจรวมของแอปอื่น) คำสั่งในเอกสารนี้เจาะจง `-f docker-compose.prod.yml` เสมอ

---

## 7. แก้ปัญหาเร็ว ๆ

| อาการ | สาเหตุ/วิธีแก้ |
|---|---|
| `up` แล้ว error เรื่องพอร์ต | มีบางอย่างใช้ `WEB_PORT` (8080) อยู่ → เปลี่ยนใน `.env` เป็นพอร์ตว่าง |
| เว็บเปิดไม่ได้จากภายนอก | `WEB_BIND=127.0.0.1` (ตั้งใจ) ต้องเข้าผ่าน nginx + โดเมน (ข้อ 4) หรือชั่วคราวตั้ง `WEB_BIND=0.0.0.0` |
| ผู้ช่วย AI ขึ้น “ไม่ได้ตั้งค่า” | ยังไม่ใส่ `BOQ_LLM_API_KEY` ใน `.env` |
| migration ไม่ขึ้น | api รัน `alembic upgrade head` ตอนบูต ดู `docker compose -f docker-compose.prod.yml logs api` |

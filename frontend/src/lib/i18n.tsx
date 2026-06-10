import { type ReactNode, createContext, useContext, useState } from "react"

import { messages as boq } from "@/lib/messages/boq"
import { messages as costControl } from "@/lib/messages/costControl"
import { messages as dashboard } from "@/lib/messages/dashboard"
import { messages as inventory } from "@/lib/messages/inventory"
import { messages as model } from "@/lib/messages/model"
import { messages as projectDetail } from "@/lib/messages/projectDetail"
import { messages as rateCards } from "@/lib/messages/rateCards"
import { messages as rfq } from "@/lib/messages/rfq"
import { messages as suppliers } from "@/lib/messages/suppliers"
import { messages as twin } from "@/lib/messages/twin"

export type Lang = "en" | "th"

const STORAGE_KEY = "boq.lang"

/** Base/shared messages (shell, auth, common actions/fields). Page-specific keys live in
 * `src/lib/messages/*` and are merged below. English is the source/fallback. */
const base: Record<Lang, Record<string, string>> = {
  en: {
    "brand.subtitle": "Construction AI",
    "nav.dashboard": "Dashboard",
    "nav.projects": "Projects",
    "nav.rates": "Rate Library",
    "nav.suppliers": "Suppliers",
    "nav.inventory": "Inventory",
    "group.commercial": "Commercial",
    "group.inventory": "Inventory",
    "inv.nav.stock": "Stock",
    "inv.nav.items": "Items",
    "inv.nav.warehouses": "Warehouses",
    "proj.nav.overview": "Overview",
    "proj.nav.models": "Models",
    "proj.nav.boq": "BOQ",
    "proj.nav.cost": "Cost Control",
    "proj.nav.procurement": "Procurement",
    "proj.nav.twin": "Digital Twin",
    "proj.nav.ai": "AI",
    "proc.nav.sourcing": "Sourcing",
    "proc.nav.orders": "Purchase orders",
    "proc.nav.receipts": "Goods receipts",
    "proc.nav.invoices": "Invoices",
    "proc.nav.claims": "Progress claims",
    "proc.budgetContext": "Budget (cost control)",
    "proc.noBudgets": "No budget for this project yet.",
    "proc.noBudgetsHint": "Create one in",
    "shell.appearance": "Appearance",
    "shell.language": "Language",
    "shell.signOut": "Sign out",
    "shell.themeLight": "Light theme",
    "shell.themeDark": "Dark theme",
    "role.admin": "Admin",
    "role.commercial_lead": "Commercial lead",
    "role.viewer": "Viewer",
    "login.title": "Sign in",
    "login.email": "Email",
    "login.password": "Password",
    "login.submit": "Sign in",
    "login.submitting": "Signing in…",
    "login.failed": "Login failed",
    "projects.title": "Projects",
    "projects.new": "New project",
    "projects.create": "Create",
    "projects.empty": "No projects yet.",
    "projects.loadFailed": "Failed to load projects.",
    "projects.createFailed": "Failed to create project",
    "field.code": "Code",
    "field.name": "Name",
    "field.currency": "Currency",
    "field.status": "Status",
    "field.vendor": "Vendor",
    "field.severity": "Severity",
    "status.active": "active",
    "status.archived": "archived",
    "action.create": "Create",
    "action.add": "Add",
    "action.save": "Save",
    "action.cancel": "Cancel",
    "action.delete": "Delete",
    "action.archive": "Archive",
    "action.activate": "Activate",
    "action.export": "Export",
    "action.back": "Back",
    "common.loading": "Loading…",
    "common.none": "—",
    "common.optional": "optional",
    "common.notFound": "Not found",
    "common.actions": "Actions",
    "common.note": "Note",
    "common.date": "Date",
    "common.amount": "Amount",
    "common.quantity": "Quantity",
    "common.unit": "Unit",
    "common.description": "Description",
    "common.total": "Total",
  },
  th: {
    "brand.subtitle": "Construction AI",
    "nav.dashboard": "แดชบอร์ด",
    "nav.projects": "โปรเจกต์",
    "nav.rates": "คลังราคา",
    "nav.suppliers": "ซัพพลายเออร์",
    "nav.inventory": "คลังวัสดุ",
    "group.commercial": "งานพาณิชย์",
    "group.inventory": "คลังวัสดุ",
    "inv.nav.stock": "สต็อก",
    "inv.nav.items": "วัสดุ",
    "inv.nav.warehouses": "คลัง",
    "proj.nav.overview": "ภาพรวม",
    "proj.nav.models": "โมเดล",
    "proj.nav.boq": "BOQ",
    "proj.nav.cost": "การควบคุมต้นทุน",
    "proj.nav.procurement": "การจัดซื้อ",
    "proj.nav.twin": "Digital Twin",
    "proj.nav.ai": "AI",
    "proc.nav.sourcing": "สอบราคา",
    "proc.nav.orders": "ใบสั่งซื้อ",
    "proc.nav.receipts": "ใบรับของ",
    "proc.nav.invoices": "ใบแจ้งหนี้",
    "proc.nav.claims": "งวดงาน",
    "proc.budgetContext": "งบประมาณ (การควบคุมต้นทุน)",
    "proc.noBudgets": "โปรเจกต์นี้ยังไม่มีงบประมาณ",
    "proc.noBudgetsHint": "สร้างได้ที่หน้า",
    "shell.appearance": "การแสดงผล",
    "shell.language": "ภาษา",
    "shell.signOut": "ออกจากระบบ",
    "shell.themeLight": "ธีมสว่าง",
    "shell.themeDark": "ธีมมืด",
    "role.admin": "ผู้ดูแลระบบ",
    "role.commercial_lead": "หัวหน้าฝ่ายพาณิชย์",
    "role.viewer": "ผู้ชมข้อมูล",
    "login.title": "เข้าสู่ระบบ",
    "login.email": "อีเมล",
    "login.password": "รหัสผ่าน",
    "login.submit": "เข้าสู่ระบบ",
    "login.submitting": "กำลังเข้าสู่ระบบ…",
    "login.failed": "เข้าสู่ระบบไม่สำเร็จ",
    "projects.title": "โปรเจกต์",
    "projects.new": "สร้างโปรเจกต์",
    "projects.create": "สร้าง",
    "projects.empty": "ยังไม่มีโปรเจกต์",
    "projects.loadFailed": "โหลดรายการโปรเจกต์ไม่สำเร็จ",
    "projects.createFailed": "สร้างโปรเจกต์ไม่สำเร็จ",
    "field.code": "รหัส",
    "field.name": "ชื่อ",
    "field.currency": "สกุลเงิน",
    "field.status": "สถานะ",
    "field.vendor": "ผู้ขาย",
    "field.severity": "ระดับความรุนแรง",
    "status.active": "ใช้งาน",
    "status.archived": "จัดเก็บแล้ว",
    "action.create": "สร้าง",
    "action.add": "เพิ่ม",
    "action.save": "บันทึก",
    "action.cancel": "ยกเลิก",
    "action.delete": "ลบ",
    "action.archive": "จัดเก็บ",
    "action.activate": "เปิดใช้งาน",
    "action.export": "ส่งออก",
    "action.back": "ย้อนกลับ",
    "common.loading": "กำลังโหลด…",
    "common.none": "—",
    "common.optional": "ไม่บังคับ",
    "common.notFound": "ไม่พบข้อมูล",
    "common.actions": "การจัดการ",
    "common.note": "หมายเหตุ",
    "common.date": "วันที่",
    "common.amount": "จำนวนเงิน",
    "common.quantity": "ปริมาณ",
    "common.unit": "หน่วย",
    "common.description": "รายละเอียด",
    "common.total": "รวม",
  },
}

const pageModules = [
  projectDetail,
  model,
  boq,
  rateCards,
  costControl,
  dashboard,
  suppliers,
  rfq,
  inventory,
  twin,
]

const messages: Record<Lang, Record<string, string>> = {
  en: Object.assign({}, base.en, ...pageModules.map((m) => m.en)),
  th: Object.assign({}, base.th, ...pageModules.map((m) => m.th)),
}

function readInitial(): Lang {
  const saved = localStorage.getItem(STORAGE_KEY)
  if (saved === "en" || saved === "th") return saved
  return navigator.language?.toLowerCase().startsWith("th") ? "th" : "en"
}

type TFunc = (key: string, vars?: Record<string, string | number>) => string

const I18nContext = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: TFunc } | null>(null)

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(readInitial)
  if (typeof document !== "undefined") document.documentElement.lang = lang

  const setLang = (l: Lang) => {
    setLangState(l)
    localStorage.setItem(STORAGE_KEY, l)
  }

  const t: TFunc = (key, vars) => {
    let s = messages[lang][key] ?? messages.en[key] ?? key
    if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, String(v))
    return s
  }

  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>
}

export function useI18n() {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error("useI18n must be used within I18nProvider")
  return ctx
}

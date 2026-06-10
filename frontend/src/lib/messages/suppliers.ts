// i18n messages for the suppliers page (filled per-page). English is the source/fallback.
export const messages: { en: Record<string, string>; th: Record<string, string> } = {
  en: {
    "sup.title": "Suppliers",
    "sup.subtitle":
      "Org-level vendor master — referenced by purchase orders (commitments) and procurement.",
    "sup.master.title": "Vendor master",
    "sup.field.email": "Email",
    "sup.field.phone": "Phone",
    "sup.createFailed": "Create failed",
    "sup.creating": "Creating…",
    "sup.empty": "No suppliers yet — add one above.",
    "sup.status.active": "active",
    "sup.status.archived": "archived",
  },
  th: {
    "sup.title": "ซัพพลายเออร์",
    "sup.subtitle":
      "ทะเบียนผู้ขายระดับองค์กร ใช้อ้างอิงในใบสั่งซื้อ (PO) และการจัดซื้อ",
    "sup.master.title": "ทะเบียนผู้ขาย",
    "sup.field.email": "อีเมล",
    "sup.field.phone": "โทรศัพท์",
    "sup.createFailed": "สร้างไม่สำเร็จ",
    "sup.creating": "กำลังสร้าง…",
    "sup.empty": "ยังไม่มีซัพพลายเออร์ เพิ่มรายการแรกได้ที่ด้านบน",
    "sup.status.active": "ใช้งาน",
    "sup.status.archived": "จัดเก็บแล้ว",
  },
}

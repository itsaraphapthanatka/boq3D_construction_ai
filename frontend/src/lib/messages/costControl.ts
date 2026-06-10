// i18n messages for the costControl page (filled per-page). English is the source/fallback.
export const messages: { en: Record<string, string>; th: Record<string, string> } = {
  en: {
    // Header
    "cc.backToProject": "Project",
    "cc.subtitle": "Budget baselined from a BOQ",
    "cc.linesSuffix": "lines",
    "cc.procDocs.title": "Procurement documents",
    "cc.procDocs.note":
      "Purchase orders, goods receipts, and supplier invoices are managed in Procurement. Approving an invoice posts an actual here automatically.",

    // Cost categories (display labels; values sent to the API are unchanged)
    "cc.cat.labor": "Labor",
    "cc.cat.material": "Material",
    "cc.cat.equipment": "Equipment",
    "cc.cat.other": "Other",

    // Shared cost-report terms
    "cc.unallocated": "Unallocated",
    "cc.unallocShort": "Unalloc.",
    "cc.budget": "Budget",
    "cc.budgetTotal": "Budget total",
    "cc.variationsApproved": "Variations (approved)",
    "cc.revisedBudget": "Revised budget",
    "cc.committed": "Committed",
    "cc.actual": "Actual",
    "cc.remaining": "Remaining",
    "cc.forecastEac": "Forecast (EAC)",
    "cc.variance": "Variance",

    // Common form / table chrome
    "cc.category": "Category",
    "cc.budgetLine": "Budget line",
    "cc.selectLine": "Select line…",
    "cc.line": "Line",
    "cc.lines": "Lines",
    "cc.qty": "Qty",
    "cc.qtyPlaceholder": "qty",
    "cc.warehouse": "Warehouse",
    "cc.select": "Select…",
    "cc.commitmentPo": "Commitment (PO)",
    "cc.selectPo": "Select PO…",
    "cc.po": "PO",
    "cc.poCode": "PO code",
    "cc.grn": "GRN",
    "cc.grnCode": "GRN code",
    "cc.invoice": "Invoice",
    "cc.invoiceNo": "Invoice no.",
    "cc.vo": "VO",
    "cc.voCode": "VO code",

    // Status-badge labels (mirror the backend enums)
    "cc.status.open": "open",
    "cc.status.closed": "closed",
    "cc.commitStatus.draft": "draft",
    "cc.commitStatus.issued": "issued",
    "cc.commitStatus.closed": "closed",
    "cc.invStatus.received": "received",
    "cc.invStatus.approved": "approved",
    "cc.invStatus.rejected": "rejected",
    "cc.voStatus.draft": "draft",
    "cc.voStatus.approved": "approved",
    "cc.voStatus.rejected": "rejected",

    // Errors / status
    "cc.notFound": "Cost control not found.",
    "cc.error.record": "Record failed",
    "cc.error.commit": "Commit failed",
    "cc.error.variation": "Variation failed",
    "cc.error.receipt": "Receipt failed",
    "cc.error.invoice": "Invoice failed",

    // Cost report card
    "cc.report.title": "Cost report",
    "cc.report.budgetByType": "Budget (by cost type)",
    "cc.report.position": "Cost position",
    "cc.report.formula":
      "Forecast (EAC) = max(revised budget, committed, actual); variance = revised budget − forecast (negative ⇒ projected overrun).",

    // Actual costs card
    "cc.actual.title": "Actual costs",
    "cc.actual.descPlaceholder": "e.g. Invoice #123",
    "cc.actual.recording": "Recording…",
    "cc.actual.record": "Record cost",
    "cc.actual.empty": "No actual costs recorded yet.",
    "cc.issue.heading": "Issue from stock",
    "cc.issue.item": "Item",
    "cc.issue.selectItem": "Select an item…",
    "cc.issue.record": "Issue → cost",
    "cc.issue.recording": "Issuing…",
    "cc.issue.hint":
      "Issues stock at its moving-average cost and books it as a material actual on this budget line.",
    "cc.error.issue": "Issue failed",

    // Commitments (PO) card
    "cc.commit.title": "Commitments (PO)",
    "cc.commit.saving": "Saving…",
    "cc.commit.add": "Add PO",
    "cc.commit.hint": "Issued POs count as committed cost. One line per PO here; the API accepts multiple.",
    "cc.commit.empty": "No commitments yet.",

    // Goods receipts card
    "cc.grn.title": "Goods Receipts",
    "cc.grn.amountReceived": "Amount received",
    "cc.grn.stockItem": "Stock item (optional)",
    "cc.grn.noStockIn": "No stock-in",
    "cc.grn.recording": "Recording…",
    "cc.grn.record": "Record receipt",
    "cc.grn.hint":
      "Records a delivery's value against a PO — the received side of 3-way matching. Pick a stock item + warehouse + qty to also auto stock-in the delivery (posts a receipt move at unit cost = amount ÷ qty).",
    "cc.grn.receivedOn": "Received on",
    "cc.grn.stockIn": "Stock-in",
    "cc.grn.empty": "No goods receipts yet.",

    // Supplier invoices card
    "cc.si.title": "Supplier Invoices",
    "cc.si.recording": "Recording…",
    "cc.si.record": "Record invoice",
    "cc.si.hint":
      "Approving an invoice posts its amount as an actual cost to this cost control (allocated across the PO's lines) — closing procure-to-pay.",
    "cc.si.empty": "No supplier invoices yet.",
    "cc.si.whtRate": "WHT %",
    "cc.si.retentionRate": "Retention %",
    "cc.si.netPayable": "Net payable",
    "cc.si.deductions": "− {wht} WHT · − {ret} retention",
    "cc.si.cannotSelfApprove": "You recorded this invoice — a different user must approve it (segregation of duties).",
    "cc.pay.action": "Pay",
    "cc.pay.settled": "Fully paid",
    "cc.pay.outstanding": "Outstanding {amount}",
    "cc.pay.kind": "Type",
    "cc.pay.kind.payment": "Payment (net)",
    "cc.pay.kind.retention_release": "Retention release",
    "cc.pay.record": "Record payment",
    "cc.pay.recording": "Recording…",
    "cc.pay.error": "Payment failed",
    "cc.claim.title": "Subcontract progress claims",
    "cc.claim.subcontract": "Subcontract (PO)",
    "cc.claim.period": "Period",
    "cc.claim.periodPlaceholder": "e.g. 1",
    "cc.claim.cumulativePct": "Cumulative %",
    "cc.claim.gross": "This period",
    "cc.claim.net": "Net",
    "cc.claim.retentionLine": "− {ret} retention",
    "cc.claim.record": "Record claim",
    "cc.claim.recording": "Recording…",
    "cc.claim.hint":
      "Bills a % of the subcontract value per period. Approving posts the period's gross as a cost actual; retention is withheld.",
    "cc.claim.empty": "No progress claims yet.",
    "cc.error.claim": "Claim failed",
    "cc.approve": "Approve",
    "cc.reject": "Reject",

    // Variations (change orders) card
    "cc.vo.title": "Variations (change orders)",
    "cc.vo.descPlaceholder": "Change order",
    "cc.vo.newScope": "(new scope)",
    "cc.vo.amountSigned": "Amount (±)",
    "cc.vo.saving": "Saving…",
    "cc.vo.add": "Add VO",
    "cc.vo.hint":
      "Approved variations revise the budget. Amounts may be negative (a credit / omission); leave the line as “(new scope)” for added work.",
    "cc.vo.empty": "No variations yet.",

    // Budget lines card
    "cc.budgetLines": "Budget lines",
    "cc.noBudgetLines": "No budget lines.",
  },
  th: {
    // Header
    "cc.backToProject": "โปรเจกต์",
    "cc.subtitle": "งบประมาณวางฐานจาก BOQ",
    "cc.linesSuffix": "รายการ",
    "cc.procDocs.title": "เอกสารจัดซื้อ",
    "cc.procDocs.note":
      "ใบสั่งซื้อ ใบรับของ และใบแจ้งหนี้ ย้ายไปจัดการที่เมนูจัดซื้อแล้ว — เมื่ออนุมัติใบแจ้งหนี้ ระบบจะบันทึกเป็นต้นทุนจริงที่นี่ให้อัตโนมัติ",

    // Cost categories (display labels; values sent to the API are unchanged)
    "cc.cat.labor": "ค่าแรง",
    "cc.cat.material": "ค่าวัสดุ",
    "cc.cat.equipment": "ค่าเครื่องจักร",
    "cc.cat.other": "อื่น ๆ",

    // Shared cost-report terms
    "cc.unallocated": "ยังไม่จัดสรร",
    "cc.unallocShort": "ยังไม่จัดสรร",
    "cc.budget": "งบประมาณ",
    "cc.budgetTotal": "งบประมาณรวม",
    "cc.variationsApproved": "งานเพิ่ม-ลด (อนุมัติแล้ว)",
    "cc.revisedBudget": "งบประมาณหลังปรับ",
    "cc.committed": "ยอดผูกพัน",
    "cc.actual": "ต้นทุนจริง",
    "cc.remaining": "คงเหลือ",
    "cc.forecastEac": "ประมาณการ (EAC)",
    "cc.variance": "ส่วนต่าง",

    // Common form / table chrome
    "cc.category": "หมวดต้นทุน",
    "cc.budgetLine": "รายการงบประมาณ",
    "cc.selectLine": "เลือกรายการ…",
    "cc.line": "รายการ",
    "cc.lines": "รายการ",
    "cc.qty": "ปริมาณ",
    "cc.qtyPlaceholder": "ปริมาณ",
    "cc.warehouse": "คลัง",
    "cc.select": "เลือก…",
    "cc.commitmentPo": "ใบสั่งซื้อ (PO)",
    "cc.selectPo": "เลือก PO…",
    "cc.po": "PO",
    "cc.poCode": "เลขที่ PO",
    "cc.grn": "GRN",
    "cc.grnCode": "เลขที่ GRN",
    "cc.invoice": "ใบแจ้งหนี้",
    "cc.invoiceNo": "เลขที่ใบแจ้งหนี้",
    "cc.vo": "VO",
    "cc.voCode": "เลขที่ VO",

    // Status-badge labels (mirror the backend enums)
    "cc.status.open": "เปิดอยู่",
    "cc.status.closed": "ปิดแล้ว",
    "cc.commitStatus.draft": "ฉบับร่าง",
    "cc.commitStatus.issued": "ออกแล้ว",
    "cc.commitStatus.closed": "ปิดแล้ว",
    "cc.invStatus.received": "รับแล้ว",
    "cc.invStatus.approved": "อนุมัติแล้ว",
    "cc.invStatus.rejected": "ไม่อนุมัติ",
    "cc.voStatus.draft": "ฉบับร่าง",
    "cc.voStatus.approved": "อนุมัติแล้ว",
    "cc.voStatus.rejected": "ไม่อนุมัติ",

    // Errors / status
    "cc.notFound": "ไม่พบข้อมูลการควบคุมต้นทุน",
    "cc.error.record": "บันทึกไม่สำเร็จ",
    "cc.error.commit": "บันทึกใบสั่งซื้อไม่สำเร็จ",
    "cc.error.variation": "บันทึกงานเพิ่ม-ลดไม่สำเร็จ",
    "cc.error.receipt": "บันทึกใบรับของไม่สำเร็จ",
    "cc.error.invoice": "บันทึกใบแจ้งหนี้ไม่สำเร็จ",

    // Cost report card
    "cc.report.title": "รายงานต้นทุน",
    "cc.report.budgetByType": "งบประมาณ (แยกตามประเภทต้นทุน)",
    "cc.report.position": "สถานะต้นทุน",
    "cc.report.formula":
      "ประมาณการ (EAC) = ค่าสูงสุดของ (งบประมาณหลังปรับ, ยอดผูกพัน, ต้นทุนจริง); ส่วนต่าง = งบประมาณหลังปรับ − ประมาณการ (ค่าติดลบ ⇒ คาดว่าจะเกินงบ)",

    // Actual costs card
    "cc.actual.title": "ต้นทุนจริง",
    "cc.actual.descPlaceholder": "เช่น ใบแจ้งหนี้ #123",
    "cc.actual.recording": "กำลังบันทึก…",
    "cc.actual.record": "บันทึกต้นทุน",
    "cc.actual.empty": "ยังไม่มีการบันทึกต้นทุนจริง",
    "cc.issue.heading": "เบิกวัสดุจากคลัง",
    "cc.issue.item": "วัสดุ",
    "cc.issue.selectItem": "เลือกวัสดุ…",
    "cc.issue.record": "เบิก → ลงต้นทุน",
    "cc.issue.recording": "กำลังเบิก…",
    "cc.issue.hint":
      "ตัดสต็อกตามราคาทุนเฉลี่ย แล้วลงเป็นต้นทุนจริง (ค่าวัสดุ) ของรายการงบประมาณนี้ให้อัตโนมัติ",
    "cc.error.issue": "เบิกวัสดุไม่สำเร็จ",

    // Commitments (PO) card
    "cc.commit.title": "ยอดผูกพัน (PO)",
    "cc.commit.saving": "กำลังบันทึก…",
    "cc.commit.add": "เพิ่ม PO",
    "cc.commit.hint": "PO ที่ออกแล้วจะนับเป็นยอดผูกพัน ที่นี่กรอกได้ 1 รายการต่อ PO แต่ API รองรับหลายรายการ",
    "cc.commit.empty": "ยังไม่มียอดผูกพัน",

    // Goods receipts card
    "cc.grn.title": "ใบรับของ (GRN)",
    "cc.grn.amountReceived": "มูลค่าที่รับ",
    "cc.grn.stockItem": "วัสดุ (ไม่บังคับ)",
    "cc.grn.noStockIn": "ไม่รับเข้าคลัง",
    "cc.grn.recording": "กำลังบันทึก…",
    "cc.grn.record": "บันทึกใบรับของ",
    "cc.grn.hint":
      "บันทึกมูลค่าของที่ส่งมอบเทียบกับ PO ซึ่งเป็นฝั่งรับของในการจับคู่เอกสาร 3 ทาง หากเลือกวัสดุ + คลัง + ปริมาณ ระบบจะรับเข้าคลังให้อัตโนมัติ (ลงรายการรับเข้าที่ราคาต่อหน่วย = มูลค่า ÷ ปริมาณ)",
    "cc.grn.receivedOn": "วันที่รับ",
    "cc.grn.stockIn": "รับเข้าคลัง",
    "cc.grn.empty": "ยังไม่มีใบรับของ",

    // Supplier invoices card
    "cc.si.title": "ใบแจ้งหนี้ผู้ขาย",
    "cc.si.recording": "กำลังบันทึก…",
    "cc.si.record": "บันทึกใบแจ้งหนี้",
    "cc.si.hint":
      "การอนุมัติใบแจ้งหนี้จะลงมูลค่าเป็นต้นทุนจริงของการควบคุมต้นทุนนี้ (จัดสรรตามรายการของ PO) เป็นการปิดวงจรจัดซื้อจนถึงจ่ายเงิน",
    "cc.si.empty": "ยังไม่มีใบแจ้งหนี้ผู้ขาย",
    "cc.si.whtRate": "หัก ณ ที่จ่าย %",
    "cc.si.retentionRate": "ประกันผลงาน %",
    "cc.si.netPayable": "ยอดจ่ายสุทธิ",
    "cc.si.deductions": "− {wht} หัก ณ ที่จ่าย · − {ret} ประกันผลงาน",
    "cc.si.cannotSelfApprove": "คุณเป็นผู้บันทึกใบแจ้งหนี้นี้ — ต้องให้ผู้อื่นอนุมัติ (แยกหน้าที่กันตรวจสอบ)",
    "cc.pay.action": "ชำระเงิน",
    "cc.pay.settled": "จ่ายครบแล้ว",
    "cc.pay.outstanding": "คงค้าง {amount}",
    "cc.pay.kind": "ประเภท",
    "cc.pay.kind.payment": "จ่ายเงิน (สุทธิ)",
    "cc.pay.kind.retention_release": "คืนเงินประกันผลงาน",
    "cc.pay.record": "บันทึกการจ่าย",
    "cc.pay.recording": "กำลังบันทึก…",
    "cc.pay.error": "บันทึกการจ่ายไม่สำเร็จ",
    "cc.claim.title": "เบิกงวดงานผู้รับเหมาช่วง",
    "cc.claim.subcontract": "สัญญาจ้างเหมาช่วง",
    "cc.claim.period": "งวด",
    "cc.claim.periodPlaceholder": "เช่น 1",
    "cc.claim.cumulativePct": "% สะสม",
    "cc.claim.gross": "มูลค่างวดนี้",
    "cc.claim.net": "สุทธิ",
    "cc.claim.retentionLine": "− {ret} ประกันผลงาน",
    "cc.claim.record": "บันทึกงวด",
    "cc.claim.recording": "กำลังบันทึก…",
    "cc.claim.hint":
      "เบิกเป็น % ของมูลค่าสัญญาในแต่ละงวด เมื่ออนุมัติจะลงมูลค่างวดเป็นต้นทุนจริง และหักเงินประกันผลงานไว้",
    "cc.claim.empty": "ยังไม่มีการเบิกงวดงาน",
    "cc.error.claim": "บันทึกงวดงานไม่สำเร็จ",
    "cc.approve": "อนุมัติ",
    "cc.reject": "ปฏิเสธ",

    // Variations (change orders) card
    "cc.vo.title": "งานเพิ่ม-ลด (VO)",
    "cc.vo.descPlaceholder": "งานเพิ่ม-ลด",
    "cc.vo.newScope": "(งานใหม่)",
    "cc.vo.amountSigned": "จำนวนเงิน (±)",
    "cc.vo.saving": "กำลังบันทึก…",
    "cc.vo.add": "เพิ่ม VO",
    "cc.vo.hint":
      "งานเพิ่ม-ลดที่อนุมัติแล้วจะปรับงบประมาณ จำนวนเงินติดลบได้ (กรณีเครดิตหรืองานที่ตัดออก) หากเป็นงานที่เพิ่มเข้ามาให้เว้นรายการไว้เป็น “(งานใหม่)”",
    "cc.vo.empty": "ยังไม่มีงานเพิ่ม-ลด",

    // Budget lines card
    "cc.budgetLines": "รายการงบประมาณ",
    "cc.noBudgetLines": "ไม่มีรายการงบประมาณ",
  },
}

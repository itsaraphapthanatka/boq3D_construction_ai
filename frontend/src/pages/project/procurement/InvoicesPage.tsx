import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Fragment, useState } from "react"
import { useParams } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"
import type { PaymentKind, SupplierInvoice } from "@/types"

const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })

export function ProcurementInvoicesPage() {
  const { projectId = "" } = useParams()
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  // Maker-checker (ADR-025 Phase 3b): you can't approve an invoice you recorded; admin is exempt.
  const cannotSelfApprove = (createdBy: string | null) =>
    me?.role !== "admin" && createdBy != null && createdBy === me?.id
  const [siCommit, setSiCommit] = useState("")
  const [siCode, setSiCode] = useState("")
  const [siAmount, setSiAmount] = useState("")
  const [siWht, setSiWht] = useState("")
  const [siRetention, setSiRetention] = useState("")
  const [siErr, setSiErr] = useState<string | null>(null)
  const [payingId, setPayingId] = useState<string | null>(null)
  const [payKind, setPayKind] = useState<PaymentKind>("payment")
  const [payAmount, setPayAmount] = useState("")
  const [payErr, setPayErr] = useState<string | null>(null)

  const commitments = useQuery({
    queryKey: ["commitments", "project", projectId],
    queryFn: () => api.listProjectCommitments(projectId),
  })
  const supplierInvoices = useQuery({
    queryKey: ["supplier-invoices", "project", projectId],
    queryFn: () => api.listProjectSupplierInvoices(projectId),
  })

  const refreshAfterInvoice = () => {
    void queryClient.invalidateQueries({ queryKey: ["supplier-invoices", "project", projectId] })
    // Approval posts an actual to the invoice's cost control, so refresh any cost-control views.
    void queryClient.invalidateQueries({ queryKey: ["cost-control"] })
    void queryClient.invalidateQueries({ queryKey: ["cost-entries"] })
  }
  const recordInvoice = useMutation({
    mutationFn: () =>
      api.recordSupplierInvoice(siCommit, {
        code: siCode,
        amount: Number(siAmount) || 0,
        withholding_tax_rate: Number(siWht) || 0,
        retention_rate: Number(siRetention) || 0,
      }),
    onSuccess: () => {
      setSiCommit("")
      setSiCode("")
      setSiAmount("")
      setSiWht("")
      setSiRetention("")
      setSiErr(null)
      refreshAfterInvoice()
    },
    onError: (e) => setSiErr(e instanceof Error ? e.message : t("cc.error.invoice")),
  })
  const resolveInvoice = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      approve ? api.approveSupplierInvoice(id) : api.rejectSupplierInvoice(id),
    onSuccess: () => refreshAfterInvoice(),
  })
  const recordPayment = useMutation({
    mutationFn: () =>
      api.recordSupplierPayment(payingId ?? "", {
        kind: payKind,
        amount: Number(payAmount) || 0,
      }),
    onSuccess: () => {
      setPayingId(null)
      setPayAmount("")
      setPayKind("payment")
      setPayErr(null)
      void queryClient.invalidateQueries({
        queryKey: ["supplier-invoices", "project", projectId],
      })
    },
    onError: (e) => setPayErr(e instanceof Error ? e.message : t("cc.pay.error")),
  })
  const openPay = (inv: SupplierInvoice) => {
    setPayingId(inv.id)
    setPayKind(inv.retention_amount > 0 && inv.net_payable <= inv.paid_total ? "retention_release" : "payment")
    setPayAmount(String(inv.outstanding))
    setPayErr(null)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("cc.si.title")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {canEdit ? (
          <div className="space-y-2">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="si-po">{t("cc.commitmentPo")}</Label>
                <select
                  id="si-po"
                  className="h-9 w-56 rounded-md border border-input bg-transparent px-3 text-sm"
                  value={siCommit}
                  onChange={(e) => setSiCommit(e.target.value)}
                >
                  <option value="">{t("cc.selectPo")}</option>
                  {commitments.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.code} — {c.vendor}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="si-code">{t("cc.invoiceNo")}</Label>
                <Input
                  id="si-code"
                  className="w-32"
                  value={siCode}
                  onChange={(e) => setSiCode(e.target.value)}
                  placeholder="INV-001"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="si-amt">{t("common.amount")}</Label>
                <Input
                  id="si-amt"
                  type="number"
                  className="w-32"
                  value={siAmount}
                  onChange={(e) => setSiAmount(e.target.value)}
                  placeholder="0.00"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="si-wht">{t("cc.si.whtRate")}</Label>
                <Input
                  id="si-wht"
                  type="number"
                  className="w-24"
                  value={siWht}
                  onChange={(e) => setSiWht(e.target.value)}
                  placeholder="0"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="si-ret">{t("cc.si.retentionRate")}</Label>
                <Input
                  id="si-ret"
                  type="number"
                  className="w-24"
                  value={siRetention}
                  onChange={(e) => setSiRetention(e.target.value)}
                  placeholder="0"
                />
              </div>
              <Button
                disabled={!siCommit || !siCode || siAmount === "" || recordInvoice.isPending}
                onClick={() => recordInvoice.mutate()}
              >
                {recordInvoice.isPending ? t("cc.si.recording") : t("cc.si.record")}
              </Button>
            </div>
            {siErr ? <p className="text-sm text-destructive">{siErr}</p> : null}
            <p className="text-xs text-muted-foreground">{t("cc.si.hint")}</p>
          </div>
        ) : null}
        {supplierInvoices.isLoading ? (
          <Spinner />
        ) : (
          <Table>
            <THead>
              <TR>
                <TH>{t("cc.po")}</TH>
                <TH>{t("cc.invoice")}</TH>
                <TH>{t("field.status")}</TH>
                <TH className="text-right">{t("common.amount")}</TH>
                <TH className="text-right">{t("cc.si.netPayable")}</TH>
                <TH />
              </TR>
            </THead>
            <TBody>
              {supplierInvoices.data?.map((inv) => (
                <Fragment key={inv.id}>
                  <TR>
                    <TD className="font-medium">{inv.commitment_code}</TD>
                    <TD>{inv.code}</TD>
                    <TD>
                      <Badge
                        variant={
                          inv.status === "approved"
                            ? "default"
                            : inv.status === "rejected"
                              ? "destructive"
                              : "secondary"
                        }
                      >
                        {t(`cc.invStatus.${inv.status}`)}
                      </Badge>
                    </TD>
                    <TD className="text-right">{num(inv.amount)}</TD>
                    <TD className="text-right">
                      {num(inv.net_payable)}
                      {inv.withholding_tax_amount > 0 || inv.retention_amount > 0 ? (
                        <div className="text-xs text-muted-foreground">
                          {t("cc.si.deductions", {
                            wht: num(inv.withholding_tax_amount),
                            ret: num(inv.retention_amount),
                          })}
                        </div>
                      ) : null}
                      {inv.status === "approved" ? (
                        <div className="text-xs text-muted-foreground">
                          {inv.fully_paid
                            ? t("cc.pay.settled")
                            : t("cc.pay.outstanding", { amount: num(inv.outstanding) })}
                        </div>
                      ) : null}
                    </TD>
                    <TD className="text-right">
                      {canEdit && inv.status === "received" ? (
                        <span className="flex justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={resolveInvoice.isPending || cannotSelfApprove(inv.created_by)}
                            title={
                              cannotSelfApprove(inv.created_by)
                                ? t("cc.si.cannotSelfApprove")
                                : undefined
                            }
                            onClick={() => resolveInvoice.mutate({ id: inv.id, approve: true })}
                          >
                            {t("cc.approve")}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={resolveInvoice.isPending}
                            onClick={() => resolveInvoice.mutate({ id: inv.id, approve: false })}
                          >
                            {t("cc.reject")}
                          </Button>
                        </span>
                      ) : null}
                      {canEdit && inv.status === "approved" && !inv.fully_paid ? (
                        <Button variant="outline" size="sm" onClick={() => openPay(inv)}>
                          {t("cc.pay.action")}
                        </Button>
                      ) : null}
                    </TD>
                  </TR>
                  {payingId === inv.id ? (
                    <TR>
                      <TD colSpan={6}>
                        <div className="flex flex-wrap items-end gap-3">
                          <div className="space-y-1.5">
                            <Label htmlFor="pay-kind">{t("cc.pay.kind")}</Label>
                            <select
                              id="pay-kind"
                              className="h-9 w-48 rounded-md border border-input bg-transparent px-3 text-sm"
                              value={payKind}
                              onChange={(e) => setPayKind(e.target.value as PaymentKind)}
                            >
                              <option value="payment">{t("cc.pay.kind.payment")}</option>
                              <option value="retention_release">
                                {t("cc.pay.kind.retention_release")}
                              </option>
                            </select>
                          </div>
                          <div className="space-y-1.5">
                            <Label htmlFor="pay-amt">{t("common.amount")}</Label>
                            <Input
                              id="pay-amt"
                              type="number"
                              className="w-32"
                              value={payAmount}
                              onChange={(e) => setPayAmount(e.target.value)}
                              placeholder="0.00"
                            />
                          </div>
                          <Button
                            disabled={payAmount === "" || recordPayment.isPending}
                            onClick={() => recordPayment.mutate()}
                          >
                            {recordPayment.isPending ? t("cc.pay.recording") : t("cc.pay.record")}
                          </Button>
                          <Button variant="ghost" onClick={() => setPayingId(null)}>
                            {t("action.cancel")}
                          </Button>
                        </div>
                        {payErr ? (
                          <p className="mt-1 text-sm text-destructive">{payErr}</p>
                        ) : null}
                      </TD>
                    </TR>
                  ) : null}
                </Fragment>
              ))}
              {supplierInvoices.data?.length === 0 ? (
                <TR>
                  <TD colSpan={6} className="text-muted-foreground">
                    {t("cc.si.empty")}
                  </TD>
                </TR>
              ) : null}
            </TBody>
          </Table>
        )}
      </CardContent>
    </Card>
  )
}

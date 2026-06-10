import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { useParams } from "react-router-dom"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"

const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })

export function ProcurementReceiptsPage() {
  const { projectId = "" } = useParams()
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [grnCommit, setGrnCommit] = useState("")
  const [grnCode, setGrnCode] = useState("")
  const [grnAmount, setGrnAmount] = useState("")
  const [grnItem, setGrnItem] = useState("")
  const [grnQty, setGrnQty] = useState("")
  const [grnWh, setGrnWh] = useState("")
  const [grnErr, setGrnErr] = useState<string | null>(null)

  const commitments = useQuery({
    queryKey: ["commitments", "project", projectId],
    queryFn: () => api.listProjectCommitments(projectId),
  })
  const goodsReceipts = useQuery({
    queryKey: ["goods-receipts", "project", projectId],
    queryFn: () => api.listProjectGoodsReceipts(projectId),
  })
  const inventoryItems = useQuery({
    queryKey: ["inventory-items"],
    queryFn: api.listInventoryItems,
  })
  const warehouses = useQuery({ queryKey: ["warehouses"], queryFn: api.listWarehouses })

  const grnStockIn = Boolean(grnItem && grnWh && grnQty !== "" && Number(grnQty) > 0)
  const recordGrn = useMutation({
    mutationFn: () =>
      api.recordGoodsReceipt(grnCommit, {
        code: grnCode,
        amount: Number(grnAmount) || 0,
        ...(grnStockIn
          ? { item_id: grnItem, quantity: Number(grnQty), warehouse_id: grnWh }
          : {}),
      }),
    onSuccess: () => {
      setGrnCommit("")
      setGrnCode("")
      setGrnAmount("")
      setGrnItem("")
      setGrnQty("")
      setGrnWh("")
      setGrnErr(null)
      void queryClient.invalidateQueries({ queryKey: ["goods-receipts", "project", projectId] })
      // A stock-in GRN posts a move, so the inventory stock report changes too.
      if (grnStockIn) void queryClient.invalidateQueries({ queryKey: ["stock-report"] })
    },
    onError: (e) => setGrnErr(e instanceof Error ? e.message : t("cc.error.receipt")),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("cc.grn.title")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {canEdit ? (
          <div className="space-y-2">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="grn-po">{t("cc.commitmentPo")}</Label>
                <select
                  id="grn-po"
                  className="h-9 w-56 rounded-md border border-input bg-transparent px-3 text-sm"
                  value={grnCommit}
                  onChange={(e) => setGrnCommit(e.target.value)}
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
                <Label htmlFor="grn-code">{t("cc.grnCode")}</Label>
                <Input
                  id="grn-code"
                  className="w-32"
                  value={grnCode}
                  onChange={(e) => setGrnCode(e.target.value)}
                  placeholder="GRN-001"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="grn-amt">{t("cc.grn.amountReceived")}</Label>
                <Input
                  id="grn-amt"
                  type="number"
                  className="w-32"
                  value={grnAmount}
                  onChange={(e) => setGrnAmount(e.target.value)}
                  placeholder="0.00"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="grn-item">{t("cc.grn.stockItem")}</Label>
                <select
                  id="grn-item"
                  className="h-9 w-44 rounded-md border border-input bg-transparent px-3 text-sm"
                  value={grnItem}
                  onChange={(e) => setGrnItem(e.target.value)}
                >
                  <option value="">{t("cc.grn.noStockIn")}</option>
                  {inventoryItems.data?.map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.code} — {it.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="grn-wh">{t("cc.warehouse")}</Label>
                <select
                  id="grn-wh"
                  className="h-9 w-40 rounded-md border border-input bg-transparent px-3 text-sm"
                  value={grnWh}
                  onChange={(e) => setGrnWh(e.target.value)}
                  disabled={!grnItem}
                >
                  <option value="">{t("cc.select")}</option>
                  {warehouses.data?.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="grn-qty">{t("cc.qty")}</Label>
                <Input
                  id="grn-qty"
                  type="number"
                  className="w-24"
                  value={grnQty}
                  onChange={(e) => setGrnQty(e.target.value)}
                  disabled={!grnItem}
                  placeholder={t("cc.qtyPlaceholder")}
                />
              </div>
              <Button
                disabled={
                  !grnCommit ||
                  !grnCode ||
                  grnAmount === "" ||
                  (Boolean(grnItem) && !grnStockIn) ||
                  recordGrn.isPending
                }
                onClick={() => recordGrn.mutate()}
              >
                {recordGrn.isPending ? t("cc.grn.recording") : t("cc.grn.record")}
              </Button>
            </div>
            {grnErr ? <p className="text-sm text-destructive">{grnErr}</p> : null}
            <p className="text-xs text-muted-foreground">{t("cc.grn.hint")}</p>
          </div>
        ) : null}
        {goodsReceipts.isLoading ? (
          <Spinner />
        ) : (
          <Table>
            <THead>
              <TR>
                <TH>{t("cc.po")}</TH>
                <TH>{t("cc.grn")}</TH>
                <TH>{t("cc.grn.receivedOn")}</TH>
                <TH className="text-right">{t("common.amount")}</TH>
                <TH>{t("cc.grn.stockIn")}</TH>
              </TR>
            </THead>
            <TBody>
              {goodsReceipts.data?.map((g) => {
                const item = inventoryItems.data?.find((i) => i.id === g.item_id)
                return (
                  <TR key={g.id}>
                    <TD className="font-medium">{g.commitment_code}</TD>
                    <TD>{g.code}</TD>
                    <TD>{g.received_on ?? t("common.none")}</TD>
                    <TD className="text-right">{num(g.amount)}</TD>
                    <TD className="text-muted-foreground">
                      {g.item_id && g.quantity != null
                        ? `${num(g.quantity)} ${item?.unit ?? ""} ${item?.code ?? "item"}`.trim()
                        : t("common.none")}
                    </TD>
                  </TR>
                )
              })}
              {goodsReceipts.data?.length === 0 ? (
                <TR>
                  <TD colSpan={5} className="text-muted-foreground">
                    {t("cc.grn.empty")}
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

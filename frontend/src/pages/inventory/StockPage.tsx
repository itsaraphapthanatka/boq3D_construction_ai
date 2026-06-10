import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"
import type { ManualMoveKind } from "@/types"

const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })
const selectCls = "h-9 rounded-md border border-input bg-transparent px-3 text-sm"

export function InventoryStockPage() {
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"

  // Stock move form
  const [mItem, setMItem] = useState("")
  const [mWh, setMWh] = useState("")
  const [mKind, setMKind] = useState<ManualMoveKind>("receipt")
  const [mQty, setMQty] = useState("")
  const [mCost, setMCost] = useState("")
  const [mNote, setMNote] = useState("")
  const [mErr, setMErr] = useState<string | null>(null)
  // Transfer form
  const [tItem, setTItem] = useState("")
  const [tFrom, setTFrom] = useState("")
  const [tTo, setTTo] = useState("")
  const [tQty, setTQty] = useState("")
  const [tNote, setTNote] = useState("")
  const [tErr, setTErr] = useState<string | null>(null)

  const items = useQuery({ queryKey: ["inventory-items"], queryFn: api.listInventoryItems })
  const warehouses = useQuery({ queryKey: ["warehouses"], queryFn: api.listWarehouses })
  const stock = useQuery({ queryKey: ["stock-report"], queryFn: api.stockReport })

  const moveNeedsCost = mKind === "receipt" || mKind === "adjustment"
  const refreshStock = () => void queryClient.invalidateQueries({ queryKey: ["stock-report"] })

  const recordMove = useMutation({
    mutationFn: () =>
      api.recordStockMove(mItem, {
        warehouse_id: mWh,
        kind: mKind,
        quantity: Number(mQty),
        unit_cost: moveNeedsCost && mCost !== "" ? Number(mCost) : null,
        note: mNote || undefined,
      }),
    onSuccess: () => {
      setMQty("")
      setMCost("")
      setMNote("")
      setMErr(null)
      refreshStock()
    },
    onError: (e) => setMErr(e instanceof Error ? e.message : t("inv.moveFailed")),
  })

  const recordTransfer = useMutation({
    mutationFn: () =>
      api.recordTransfer({
        item_id: tItem,
        from_warehouse_id: tFrom,
        to_warehouse_id: tTo,
        quantity: Number(tQty),
        note: tNote || undefined,
      }),
    onSuccess: () => {
      setTQty("")
      setTNote("")
      setTErr(null)
      refreshStock()
    },
    onError: (e) => setTErr(e instanceof Error ? e.message : t("inv.transferFailed")),
  })

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">{t("inv.nav.stock")}</h1>

      <Card>
        <CardHeader>
          <CardTitle>{t("inv.stock.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {stock.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("inv.item")}</TH>
                  <TH>{t("inv.warehouse")}</TH>
                  <TH className="text-right">{t("inv.onHand")}</TH>
                  <TH className="text-right">{t("inv.avgCost")}</TH>
                  <TH className="text-right">{t("inv.value")}</TH>
                </TR>
              </THead>
              <TBody>
                {stock.data?.map((r) => (
                  <TR key={`${r.item_id}-${r.warehouse_id}`}>
                    <TD className="font-medium">
                      {r.item_code}{" "}
                      <span className="font-normal text-muted-foreground">{r.item_name}</span>
                    </TD>
                    <TD>{r.warehouse_code}</TD>
                    <TD className="text-right tabular-nums">
                      {num(r.on_hand)} {r.unit}
                    </TD>
                    <TD className="text-right tabular-nums">{num(r.avg_cost)}</TD>
                    <TD className="text-right tabular-nums">{num(r.value)}</TD>
                  </TR>
                ))}
                {stock.data && stock.data.length > 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-right font-medium">
                      {t("inv.totalValue")}
                    </TD>
                    <TD className="text-right font-semibold tabular-nums">
                      {num(stock.data.reduce((s, r) => s + r.value, 0))}
                    </TD>
                  </TR>
                ) : null}
                {stock.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={5} className="text-muted-foreground">
                      {t("inv.stock.empty")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {canEdit ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("inv.move.title")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="m-item">{t("inv.item")}</Label>
                <select
                  id="m-item"
                  className={`${selectCls} w-56`}
                  value={mItem}
                  onChange={(e) => setMItem(e.target.value)}
                >
                  <option value="">{t("inv.selectItem")}</option>
                  {items.data?.map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.code} — {it.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="m-wh">{t("inv.warehouse")}</Label>
                <select
                  id="m-wh"
                  className={`${selectCls} w-44`}
                  value={mWh}
                  onChange={(e) => setMWh(e.target.value)}
                >
                  <option value="">{t("inv.select")}</option>
                  {warehouses.data?.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="m-kind">{t("inv.kind")}</Label>
                <select
                  id="m-kind"
                  className={`${selectCls} capitalize`}
                  value={mKind}
                  onChange={(e) => setMKind(e.target.value as ManualMoveKind)}
                >
                  <option value="receipt">{t("inv.kind.receipt")}</option>
                  <option value="issue">{t("inv.kind.issue")}</option>
                  <option value="adjustment">{t("inv.kind.adjustment")}</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="m-qty">{t("common.quantity")}</Label>
                <Input
                  id="m-qty"
                  type="number"
                  className="w-28"
                  value={mQty}
                  onChange={(e) => setMQty(e.target.value)}
                  placeholder={mKind === "adjustment" ? "±" : ""}
                />
              </div>
              {moveNeedsCost ? (
                <div className="space-y-1.5">
                  <Label htmlFor="m-cost">{t("inv.unitCost")}</Label>
                  <Input
                    id="m-cost"
                    type="number"
                    className="w-28"
                    value={mCost}
                    onChange={(e) => setMCost(e.target.value)}
                  />
                </div>
              ) : null}
              <div className="space-y-1.5">
                <Label htmlFor="m-note">{t("common.note")}</Label>
                <Input
                  id="m-note"
                  className="w-44"
                  value={mNote}
                  onChange={(e) => setMNote(e.target.value)}
                  placeholder={t("common.optional")}
                />
              </div>
              <Button
                disabled={!mItem || !mWh || mQty === "" || Number(mQty) === 0 || recordMove.isPending}
                onClick={() => recordMove.mutate()}
              >
                {recordMove.isPending ? t("inv.saving") : t("inv.recordMove")}
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">{t("inv.move.help")}</p>
            {mErr ? <p className="text-sm text-destructive">{mErr}</p> : null}
          </CardContent>
        </Card>
      ) : null}

      {canEdit ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("inv.transfer.title")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="t-item">{t("inv.item")}</Label>
                <select
                  id="t-item"
                  className={`${selectCls} w-56`}
                  value={tItem}
                  onChange={(e) => setTItem(e.target.value)}
                >
                  <option value="">{t("inv.selectItem")}</option>
                  {items.data?.map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.code} — {it.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="t-from">{t("inv.from")}</Label>
                <select
                  id="t-from"
                  className={`${selectCls} w-44`}
                  value={tFrom}
                  onChange={(e) => setTFrom(e.target.value)}
                >
                  <option value="">{t("inv.select")}</option>
                  {warehouses.data?.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="t-to">{t("inv.to")}</Label>
                <select
                  id="t-to"
                  className={`${selectCls} w-44`}
                  value={tTo}
                  onChange={(e) => setTTo(e.target.value)}
                >
                  <option value="">{t("inv.select")}</option>
                  {warehouses.data?.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="t-qty">{t("common.quantity")}</Label>
                <Input
                  id="t-qty"
                  type="number"
                  className="w-28"
                  value={tQty}
                  onChange={(e) => setTQty(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="t-note">{t("common.note")}</Label>
                <Input
                  id="t-note"
                  className="w-44"
                  value={tNote}
                  onChange={(e) => setTNote(e.target.value)}
                  placeholder={t("common.optional")}
                />
              </div>
              <Button
                disabled={
                  !tItem ||
                  !tFrom ||
                  !tTo ||
                  tFrom === tTo ||
                  tQty === "" ||
                  Number(tQty) <= 0 ||
                  recordTransfer.isPending
                }
                onClick={() => recordTransfer.mutate()}
              >
                {recordTransfer.isPending ? t("inv.transferring") : t("inv.transfer")}
              </Button>
            </div>
            {tFrom && tTo && tFrom === tTo ? (
              <p className="text-sm text-destructive">{t("inv.transfer.sameWarehouse")}</p>
            ) : null}
            {tErr ? <p className="text-sm text-destructive">{tErr}</p> : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}

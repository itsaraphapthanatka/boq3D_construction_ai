import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type FormEvent, useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Modal } from "@/components/ui/modal"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"
import type { BoqDetail, BoqItem } from "@/types"

export function BoqPage() {
  const { t } = useI18n()
  const { boqId = "" } = useParams()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"

  const boq = useQuery({ queryKey: ["boq", boqId], queryFn: () => api.getBoq(boqId) })
  const items = useQuery({ queryKey: ["boqItems", boqId], queryFn: () => api.listBoqItems(boqId) })

  const [editing, setEditing] = useState<BoqItem | null>(null)
  const [quantity, setQuantity] = useState("")
  const [rate, setRate] = useState("")
  const [reason, setReason] = useState("")
  const [overrideError, setOverrideError] = useState<string | null>(null)

  const isFinal = boq.data?.status === "final"

  function openEditor(item: BoqItem) {
    setEditing(item)
    setQuantity(String(item.quantity))
    setRate(item.rate === null ? "" : String(item.rate))
    setReason("")
    setOverrideError(null)
  }

  const override = useMutation({
    mutationFn: () => {
      if (!editing) throw new Error("No item selected")
      return api.overrideItem(boqId, editing.id, {
        row_version: editing.row_version,
        override_reason: reason,
        quantity: quantity === "" ? undefined : Number(quantity),
        rate: rate === "" ? undefined : Number(rate),
      })
    },
    onSuccess: () => {
      setEditing(null)
      void queryClient.invalidateQueries({ queryKey: ["boqItems", boqId] })
      void queryClient.invalidateQueries({ queryKey: ["boq", boqId] })
    },
    onError: (err) => setOverrideError(err instanceof Error ? err.message : t("boq.overrideFailed")),
  })

  const finalize = useMutation({
    mutationFn: () => api.finalizeBoq(boqId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["boq", boqId] })
      void queryClient.invalidateQueries({ queryKey: ["boqItems", boqId] })
    },
  })

  const [confirmDelete, setConfirmDelete] = useState(false)
  const del = useMutation({
    mutationFn: () => api.deleteBoq(boqId),
    onSuccess: () => {
      const projectId = boq.data?.project_id
      void queryClient.invalidateQueries({ queryKey: ["boqs"] })
      navigate(projectId ? `/projects/${projectId}` : "/projects")
    },
  })

  async function download(fmt: "xlsx" | "csv") {
    const blob = await api.exportBoq(boqId, fmt)
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = `boq-${boqId}.${fmt}`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  function onOverrideSubmit(event: FormEvent) {
    event.preventDefault()
    override.mutate()
  }

  if (boq.isLoading) return <Spinner />
  if (boq.isError || !boq.data) return <p className="text-destructive">{t("boq.notFound")}</p>

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to={`/projects/${boq.data.project_id}`}
            className="text-sm text-muted-foreground underline"
          >
            ← {t("boq.project")}
          </Link>
          <h1 className="mt-1 flex items-center gap-3 text-2xl font-bold">
            {boq.data.name}
            <Badge variant={isFinal ? "default" : "secondary"}>{t(`boq.status.${boq.data.status}`)}</Badge>
          </h1>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => void download("xlsx")}>
            {t("boq.exportXlsx")}
          </Button>
          <Button variant="outline" onClick={() => void download("csv")}>
            {t("boq.exportCsv")}
          </Button>
          {canEdit && !isFinal ? (
            <Button onClick={() => finalize.mutate()} disabled={finalize.isPending}>
              {t("boq.finalize")}
            </Button>
          ) : null}
          {canEdit ? (
            <Button
              variant="outline"
              className="text-destructive hover:text-destructive"
              onClick={() => setConfirmDelete(true)}
            >
              {t("action.delete")}
            </Button>
          ) : null}
        </div>
      </div>

      <PricingPanel boq={boq.data} canPrice={canEdit && !isFinal} />

      <Card>
        <CardHeader>
          <CardTitle>{t("boq.items", { currency: boq.data.currency })}</CardTitle>
        </CardHeader>
        <CardContent>
          {items.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.code")}</TH>
                  <TH>{t("common.description")}</TH>
                  <TH>{t("common.unit")}</TH>
                  <TH className="text-right">{t("common.quantity")}</TH>
                  <TH className="text-right">{t("boq.rate")}</TH>
                  <TH className="text-right">{t("common.amount")}</TH>
                  <TH />
                </TR>
              </THead>
              <TBody>
                {items.data?.items.map((item) => (
                  <TR key={item.id}>
                    <TD className="font-medium">{item.classification_code}</TD>
                    <TD>
                      {item.description}
                      {item.is_overridden ? (
                        <Badge variant="outline" className="ml-2">
                          {t("boq.overridden")}
                        </Badge>
                      ) : null}
                    </TD>
                    <TD>{item.unit}</TD>
                    <TD className="text-right">{item.quantity}</TD>
                    <TD className="text-right">{item.rate ?? "—"}</TD>
                    <TD className="text-right">{item.amount ?? "—"}</TD>
                    <TD className="text-right">
                      {canEdit && !isFinal ? (
                        <Button variant="ghost" size="sm" onClick={() => openEditor(item)}>
                          {t("boq.edit")}
                        </Button>
                      ) : null}
                    </TD>
                  </TR>
                ))}
                {items.data && items.data.total === 0 ? (
                  <TR>
                    <TD colSpan={7} className="text-muted-foreground">
                      {t("boq.emptyItems")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Modal open={editing !== null} onClose={() => setEditing(null)} title={t("boq.overrideItem")}>
        <form onSubmit={onOverrideSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="qty">{t("common.quantity")}</Label>
            <Input
              id="qty"
              type="number"
              step="any"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rate">{t("boq.rateOptional")}</Label>
            <Input
              id="rate"
              type="number"
              step="any"
              value={rate}
              onChange={(e) => setRate(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reason">{t("boq.reasonRequired")}</Label>
            <Input
              id="reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              required
            />
          </div>
          {overrideError ? <p className="text-sm text-destructive">{overrideError}</p> : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditing(null)}>
              {t("action.cancel")}
            </Button>
            <Button type="submit" disabled={override.isPending || reason.trim() === ""}>
              {t("boq.saveOverride")}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={confirmDelete} onClose={() => setConfirmDelete(false)} title={t("boq.deleteTitle")}>
        <p className="text-sm text-muted-foreground">
          {t("boq.deleteConfirm", { name: boq.data.name })}
        </p>
        {del.isError ? (
          <p className="mt-2 text-sm text-destructive">
            {del.error instanceof Error ? del.error.message : t("boq.deleteFailed")}
          </p>
        ) : null}
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="outline" onClick={() => setConfirmDelete(false)}>
            {t("action.cancel")}
          </Button>
          <Button
            className="bg-destructive text-white hover:bg-destructive/90"
            onClick={() => del.mutate()}
            disabled={del.isPending}
          >
            {t("action.delete")}
          </Button>
        </div>
      </Modal>
    </div>
  )
}

function PricingPanel({ boq, canPrice }: { boq: BoqDetail; canPrice: boolean }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const rateCards = useQuery({ queryKey: ["rateCards"], queryFn: api.listRateCards })
  const [cardId, setCardId] = useState("")
  const [overhead, setOverhead] = useState(String(boq.overhead_pct))
  const [profit, setProfit] = useState(String(boq.profit_pct))
  const [contingency, setContingency] = useState(String(boq.contingency_pct))
  const [err, setErr] = useState<string | null>(null)

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["boq", boq.id] })
    void queryClient.invalidateQueries({ queryKey: ["boqItems", boq.id] })
  }

  const apply = useMutation({
    mutationFn: () => api.applyRateCard(boq.id, cardId),
    onSuccess: () => {
      setErr(null)
      invalidate()
    },
    onError: (e) => setErr(e instanceof Error ? e.message : t("boq.applyFailed")),
  })

  const saveMarkup = useMutation({
    mutationFn: () =>
      api.setMarkup(boq.id, {
        overhead_pct: Number(overhead) || 0,
        profit_pct: Number(profit) || 0,
        contingency_pct: Number(contingency) || 0,
      }),
    onSuccess: () => {
      setErr(null)
      invalidate()
    },
    onError: (e) => setErr(e instanceof Error ? e.message : t("boq.markupSaveFailed")),
  })

  const totals = boq.totals
  const money = (n: number) =>
    `${n.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${totals.currency}`
  const allCards = rateCards.data ?? []
  const matching = allCards.filter((c) => c.currency === boq.currency)

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("boq.pricingTitle")}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-4">
            {canPrice ? (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="rate-card">{t("boq.applyRateCard")}</Label>
                  <div className="flex gap-2">
                    <select
                      id="rate-card"
                      value={cardId}
                      onChange={(e) => setCardId(e.target.value)}
                      className="h-9 flex-1 rounded-md border border-input bg-background px-3 text-sm"
                    >
                      <option value="">{t("boq.selectRateCard", { currency: boq.currency })}</option>
                      {allCards.map((c) => (
                        <option key={c.id} value={c.id} disabled={c.currency !== boq.currency}>
                          {t("boq.rateCardOption", { name: c.name, currency: c.currency, count: c.item_count })}
                          {c.currency !== boq.currency ? t("boq.differentCurrency") : ""}
                        </option>
                      ))}
                    </select>
                    <Button onClick={() => apply.mutate()} disabled={apply.isPending || cardId === ""}>
                      {t("boq.apply")}
                    </Button>
                  </div>
                  {rateCards.isLoading ? (
                    <p className="text-xs text-muted-foreground">{t("boq.loadingRateCards")}</p>
                  ) : allCards.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      {t("boq.noRateCards")}
                    </p>
                  ) : matching.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      {t("boq.wrongCurrencyCards", { currency: boq.currency })}
                    </p>
                  ) : allCards.length > matching.length ? (
                    <p className="text-xs text-muted-foreground">
                      {t("boq.someWrongCurrency", { currency: boq.currency })}
                    </p>
                  ) : null}
                </div>
                <div className="space-y-1.5">
                  <Label>{t("boq.markup")}</Label>
                  <div className="flex flex-wrap items-end gap-2">
                    <PctField id="cont" label={t("boq.contingency")} value={contingency} onChange={setContingency} />
                    <PctField id="oh" label={t("boq.overhead")} value={overhead} onChange={setOverhead} />
                    <PctField id="profit" label={t("boq.profit")} value={profit} onChange={setProfit} />
                    <Button
                      variant="outline"
                      onClick={() => saveMarkup.mutate()}
                      disabled={saveMarkup.isPending}
                    >
                      {t("boq.saveMarkup")}
                    </Button>
                  </div>
                </div>
                {err ? <p className="text-sm text-destructive">{err}</p> : null}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                {boq.status === "final"
                  ? t("boq.lockedFinal")
                  : t("boq.noPricingPermission")}
              </p>
            )}
          </div>

          <dl className="space-y-1 text-sm">
            <CostRow label={t("boq.directCost")} value={money(totals.direct_total)} />
            {totals.labor_total + totals.material_total + totals.equipment_total > 0 ? (
              <div className="space-y-0.5 border-l border-border pl-3 text-xs text-muted-foreground">
                <div className="flex justify-between">
                  <span>{t("boq.labor")}</span>
                  <span>{money(totals.labor_total)}</span>
                </div>
                <div className="flex justify-between">
                  <span>{t("boq.material")}</span>
                  <span>{money(totals.material_total)}</span>
                </div>
                <div className="flex justify-between">
                  <span>{t("boq.equipment")}</span>
                  <span>{money(totals.equipment_total)}</span>
                </div>
                {totals.unallocated_total > 0.005 ? (
                  <div className="flex justify-between">
                    <span>{t("boq.unallocated")}</span>
                    <span>{money(totals.unallocated_total)}</span>
                  </div>
                ) : null}
              </div>
            ) : null}
            <CostRow label={t("boq.contingencyLine", { pct: boq.contingency_pct })} value={money(totals.contingency_amount)} />
            <CostRow label={t("boq.overheadLine", { pct: boq.overhead_pct })} value={money(totals.overhead_amount)} />
            <CostRow label={t("boq.profitLine", { pct: boq.profit_pct })} value={money(totals.profit_amount)} />
            <div className="flex justify-between border-t pt-1 font-semibold">
              <dt>{t("boq.grandTotal")}</dt>
              <dd>{money(totals.grand_total)}</dd>
            </div>
            {totals.unpriced_item_count > 0 ? (
              <p className="pt-2 text-xs text-amber-600">
                {t("boq.unpricedItems", { count: totals.unpriced_item_count })}
              </p>
            ) : null}
          </dl>
        </div>
      </CardContent>
    </Card>
  )
}

function PctField({
  id,
  label,
  value,
  onChange,
}: {
  id: string
  label: string
  value: string
  onChange: (v: string) => void
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="text-xs">
        {label}
      </Label>
      <Input
        id={id}
        type="number"
        step="any"
        className="w-24"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}

function CostRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <dt className="text-muted-foreground">{label}</dt>
      <dd>{value}</dd>
    </div>
  )
}

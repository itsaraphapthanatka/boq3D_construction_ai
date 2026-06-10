import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { Link, useParams } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"
import type { CostCategory } from "@/types"

const CATEGORIES: CostCategory[] = ["labor", "material", "equipment", "other"]

function CostRow({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between ${strong ? "border-t pt-1 font-semibold" : ""}`}>
      <dt className={strong ? undefined : "text-muted-foreground"}>{label}</dt>
      <dd>{value}</dd>
    </div>
  )
}

const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })

export function CostControlPage() {
  const { costControlId = "" } = useParams()
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [lineId, setLineId] = useState("")
  const [category, setCategory] = useState<CostCategory>("labor")
  const [amount, setAmount] = useState("")
  const [desc, setDesc] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [voCode, setVoCode] = useState("")
  const [voDesc, setVoDesc] = useState("")
  const [voLine, setVoLine] = useState("")
  const [voCat, setVoCat] = useState<CostCategory>("material")
  const [voAmount, setVoAmount] = useState("")
  const [voErr, setVoErr] = useState<string | null>(null)
  const [issLine, setIssLine] = useState("")
  const [issItem, setIssItem] = useState("")
  const [issWh, setIssWh] = useState("")
  const [issQty, setIssQty] = useState("")
  const [issErr, setIssErr] = useState<string | null>(null)

  const cc = useQuery({
    queryKey: ["cost-control", costControlId],
    queryFn: () => api.getCostControl(costControlId),
  })
  const entries = useQuery({
    queryKey: ["cost-entries", costControlId],
    queryFn: () => api.listCostEntries(costControlId),
  })
  const variations = useQuery({
    queryKey: ["variations", costControlId],
    queryFn: () => api.listVariations(costControlId),
  })
  const inventoryItems = useQuery({ queryKey: ["inventory-items"], queryFn: api.listInventoryItems })
  const warehouses = useQuery({ queryKey: ["warehouses"], queryFn: api.listWarehouses })

  const record = useMutation({
    mutationFn: () =>
      api.recordCostEntry(costControlId, {
        cost_control_line_id: lineId,
        category,
        description: desc,
        amount: Number(amount) || 0,
      }),
    onSuccess: () => {
      setAmount("")
      setDesc("")
      setErr(null)
      void queryClient.invalidateQueries({ queryKey: ["cost-control", costControlId] })
      void queryClient.invalidateQueries({ queryKey: ["cost-entries", costControlId] })
    },
    onError: (e) => setErr(e instanceof Error ? e.message : t("cc.error.record")),
  })

  const recordVo = useMutation({
    mutationFn: () =>
      api.recordVariation(costControlId, {
        code: voCode,
        description: voDesc,
        lines: [
          { cost_control_line_id: voLine || null, category: voCat, amount: Number(voAmount) || 0 },
        ],
      }),
    onSuccess: () => {
      setVoCode("")
      setVoDesc("")
      setVoAmount("")
      setVoErr(null)
      void queryClient.invalidateQueries({ queryKey: ["cost-control", costControlId] })
      void queryClient.invalidateQueries({ queryKey: ["variations", costControlId] })
    },
    onError: (e) => setVoErr(e instanceof Error ? e.message : t("cc.error.variation")),
  })

  const issueMat = useMutation({
    mutationFn: () =>
      api.issueMaterial(costControlId, {
        cost_control_line_id: issLine,
        item_id: issItem,
        warehouse_id: issWh,
        quantity: Number(issQty) || 0,
      }),
    onSuccess: () => {
      setIssItem("")
      setIssWh("")
      setIssQty("")
      setIssErr(null)
      void queryClient.invalidateQueries({ queryKey: ["cost-control", costControlId] })
      void queryClient.invalidateQueries({ queryKey: ["cost-entries", costControlId] })
      void queryClient.invalidateQueries({ queryKey: ["stock-report"] })
    },
    onError: (e) => setIssErr(e instanceof Error ? e.message : t("cc.error.issue")),
  })

  if (cc.isLoading) return <Spinner />
  if (cc.isError || !cc.data) return <p className="text-destructive">{t("cc.notFound")}</p>

  const data = cc.data
  const r = data.report
  const money = (n: number) => `${num(n)} ${r.currency}`
  const lineLabel = (id: string) => {
    const line = data.lines.find((x) => x.id === id)
    return line ? `${line.classification_code} — ${line.description}` : id
  }
  const catLabel = (c: CostCategory) => t(`cc.cat.${c}`)
  const procBase = `/projects/${data.project_id}/procurement`

  return (
    <div className="space-y-6">
      <div>
        <Link
          to={`/projects/${data.project_id}`}
          className="text-sm text-muted-foreground underline"
        >
          ← {t("cc.backToProject")}
        </Link>
        <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold">
          {data.name}
          <Badge variant={data.status === "open" ? "default" : "secondary"}>
            {t(`cc.status.${data.status}`)}
          </Badge>
        </h1>
        <p className="text-sm text-muted-foreground">
          {t("cc.subtitle")} · {data.line_count} {t("cc.linesSuffix")} · {data.currency}
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("cc.report.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 md:grid-cols-2">
            <dl className="space-y-1 text-sm">
              <div className="font-medium">{t("cc.report.budgetByType")}</div>
              <CostRow label={t("cc.cat.labor")} value={money(r.budget.labor)} />
              <CostRow label={t("cc.cat.material")} value={money(r.budget.material)} />
              <CostRow label={t("cc.cat.equipment")} value={money(r.budget.equipment)} />
              <CostRow label={t("cc.unallocated")} value={money(r.budget.unallocated)} />
              <CostRow label={t("cc.budgetTotal")} value={money(r.budget_total)} strong />
            </dl>
            <dl className="space-y-1 text-sm">
              <div className="font-medium">{t("cc.report.position")}</div>
              <CostRow label={t("cc.variationsApproved")} value={money(r.variation_total)} />
              <CostRow label={t("cc.revisedBudget")} value={money(r.revised_budget_total)} />
              <CostRow label={t("cc.committed")} value={money(r.committed_total)} />
              <CostRow label={t("cc.actual")} value={money(r.actual_total)} />
              <CostRow label={t("cc.remaining")} value={money(r.remaining_total)} />
              <CostRow label={t("cc.forecastEac")} value={money(r.forecast_total)} />
              <CostRow label={t("cc.variance")} value={money(r.variance_total)} strong />
              <div className="pt-1 text-xs text-muted-foreground">{t("cc.report.formula")}</div>
            </dl>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("cc.actual.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="ce-line">{t("cc.budgetLine")}</Label>
                  <select
                    id="ce-line"
                    className="h-9 w-64 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={lineId}
                    onChange={(e) => setLineId(e.target.value)}
                  >
                    <option value="">{t("cc.selectLine")}</option>
                    {data.lines.map((line) => (
                      <option key={line.id} value={line.id}>
                        {line.classification_code} — {line.description}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ce-cat">{t("cc.category")}</Label>
                  <select
                    id="ce-cat"
                    className="h-9 rounded-md border border-input bg-transparent px-3 text-sm capitalize"
                    value={category}
                    onChange={(e) => setCategory(e.target.value as CostCategory)}
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c} className="capitalize">
                        {catLabel(c)}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ce-amt">{t("common.amount")}</Label>
                  <Input
                    id="ce-amt"
                    type="number"
                    className="w-32"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    placeholder="0.00"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ce-desc">{t("common.description")}</Label>
                  <Input
                    id="ce-desc"
                    value={desc}
                    onChange={(e) => setDesc(e.target.value)}
                    placeholder={t("cc.actual.descPlaceholder")}
                  />
                </div>
                <Button
                  disabled={!lineId || amount === "" || record.isPending}
                  onClick={() => record.mutate()}
                >
                  {record.isPending ? t("cc.actual.recording") : t("cc.actual.record")}
                </Button>
              </div>
              {err ? <p className="text-sm text-destructive">{err}</p> : null}
            </div>
          ) : null}
          {canEdit ? (
            <div className="space-y-2 border-t pt-4">
              <div className="text-sm font-medium">{t("cc.issue.heading")}</div>
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="iss-line">{t("cc.budgetLine")}</Label>
                  <select
                    id="iss-line"
                    className="h-9 w-56 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={issLine}
                    onChange={(e) => setIssLine(e.target.value)}
                  >
                    <option value="">{t("cc.selectLine")}</option>
                    {data.lines.map((line) => (
                      <option key={line.id} value={line.id}>
                        {line.classification_code} — {line.description}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="iss-item">{t("cc.issue.item")}</Label>
                  <select
                    id="iss-item"
                    className="h-9 w-44 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={issItem}
                    onChange={(e) => setIssItem(e.target.value)}
                  >
                    <option value="">{t("cc.issue.selectItem")}</option>
                    {inventoryItems.data?.map((it) => (
                      <option key={it.id} value={it.id}>
                        {it.code} — {it.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="iss-wh">{t("cc.warehouse")}</Label>
                  <select
                    id="iss-wh"
                    className="h-9 w-40 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={issWh}
                    onChange={(e) => setIssWh(e.target.value)}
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
                  <Label htmlFor="iss-qty">{t("cc.qty")}</Label>
                  <Input
                    id="iss-qty"
                    type="number"
                    className="w-24"
                    value={issQty}
                    onChange={(e) => setIssQty(e.target.value)}
                    placeholder={t("cc.qtyPlaceholder")}
                  />
                </div>
                <Button
                  disabled={!issLine || !issItem || !issWh || issQty === "" || issueMat.isPending}
                  onClick={() => issueMat.mutate()}
                >
                  {issueMat.isPending ? t("cc.issue.recording") : t("cc.issue.record")}
                </Button>
              </div>
              {issErr ? <p className="text-sm text-destructive">{issErr}</p> : null}
              <p className="text-xs text-muted-foreground">{t("cc.issue.hint")}</p>
            </div>
          ) : null}
          {entries.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("cc.line")}</TH>
                  <TH>{t("cc.category")}</TH>
                  <TH>{t("common.description")}</TH>
                  <TH className="text-right">{t("common.amount")}</TH>
                </TR>
              </THead>
              <TBody>
                {entries.data?.map((entry) => (
                  <TR key={entry.id}>
                    <TD>{lineLabel(entry.cost_control_line_id)}</TD>
                    <TD className="capitalize">{catLabel(entry.category)}</TD>
                    <TD>{entry.description}</TD>
                    <TD className="text-right">{num(entry.amount)}</TD>
                  </TR>
                ))}
                {entries.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-muted-foreground">
                      {t("cc.actual.empty")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("cc.procDocs.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">{t("cc.procDocs.note")}</p>
          <div className="flex flex-wrap gap-2">
            <Link
              to={`${procBase}/orders`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              {t("proc.nav.orders")}
            </Link>
            <Link
              to={`${procBase}/receipts`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              {t("proc.nav.receipts")}
            </Link>
            <Link
              to={`${procBase}/invoices`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              {t("proc.nav.invoices")}
            </Link>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("cc.vo.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="vo-code">{t("cc.voCode")}</Label>
                  <Input
                    id="vo-code"
                    className="w-32"
                    value={voCode}
                    onChange={(e) => setVoCode(e.target.value)}
                    placeholder="VO-001"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="vo-desc">{t("common.description")}</Label>
                  <Input
                    id="vo-desc"
                    className="w-40"
                    value={voDesc}
                    onChange={(e) => setVoDesc(e.target.value)}
                    placeholder={t("cc.vo.descPlaceholder")}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="vo-line">{t("cc.budgetLine")}</Label>
                  <select
                    id="vo-line"
                    className="h-9 w-56 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={voLine}
                    onChange={(e) => setVoLine(e.target.value)}
                  >
                    <option value="">{t("cc.vo.newScope")}</option>
                    {data.lines.map((line) => (
                      <option key={line.id} value={line.id}>
                        {line.classification_code} — {line.description}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="vo-cat">{t("cc.category")}</Label>
                  <select
                    id="vo-cat"
                    className="h-9 rounded-md border border-input bg-transparent px-3 text-sm capitalize"
                    value={voCat}
                    onChange={(e) => setVoCat(e.target.value as CostCategory)}
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c} className="capitalize">
                        {catLabel(c)}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="vo-amt">{t("cc.vo.amountSigned")}</Label>
                  <Input
                    id="vo-amt"
                    type="number"
                    className="w-32"
                    value={voAmount}
                    onChange={(e) => setVoAmount(e.target.value)}
                    placeholder="0.00"
                  />
                </div>
                <Button
                  disabled={!voCode || voAmount === "" || recordVo.isPending}
                  onClick={() => recordVo.mutate()}
                >
                  {recordVo.isPending ? t("cc.vo.saving") : t("cc.vo.add")}
                </Button>
              </div>
              {voErr ? <p className="text-sm text-destructive">{voErr}</p> : null}
              <p className="text-xs text-muted-foreground">{t("cc.vo.hint")}</p>
            </div>
          ) : null}
          {variations.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("cc.vo")}</TH>
                  <TH>{t("common.description")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH className="text-right">{t("cc.lines")}</TH>
                  <TH className="text-right">{t("common.total")}</TH>
                </TR>
              </THead>
              <TBody>
                {variations.data?.map((v) => (
                  <TR key={v.id}>
                    <TD className="font-medium">{v.code}</TD>
                    <TD>{v.description}</TD>
                    <TD>{t(`cc.voStatus.${v.status}`)}</TD>
                    <TD className="text-right">{v.line_count}</TD>
                    <TD className="text-right">{num(v.total)}</TD>
                  </TR>
                ))}
                {variations.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={5} className="text-muted-foreground">
                      {t("cc.vo.empty")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("cc.budgetLines")}</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <THead>
              <TR>
                <TH>{t("field.code")}</TH>
                <TH>{t("common.description")}</TH>
                <TH>{t("common.unit")}</TH>
                <TH className="text-right">{t("cc.qty")}</TH>
                <TH className="text-right">{t("cc.cat.labor")}</TH>
                <TH className="text-right">{t("cc.cat.material")}</TH>
                <TH className="text-right">{t("cc.cat.equipment")}</TH>
                <TH className="text-right">{t("cc.unallocShort")}</TH>
                <TH className="text-right">{t("cc.budget")}</TH>
              </TR>
            </THead>
            <TBody>
              {data.lines.map((line) => (
                <TR key={line.id}>
                  <TD className="font-medium">{line.classification_code}</TD>
                  <TD>{line.description}</TD>
                  <TD>{line.unit}</TD>
                  <TD className="text-right">{num(line.quantity)}</TD>
                  <TD className="text-right">{num(line.budget.labor)}</TD>
                  <TD className="text-right">{num(line.budget.material)}</TD>
                  <TD className="text-right">{num(line.budget.equipment)}</TD>
                  <TD className="text-right">{num(line.budget.unallocated)}</TD>
                  <TD className="text-right font-medium">{num(line.budget.total)}</TD>
                </TR>
              ))}
              {data.lines.length === 0 ? (
                <TR>
                  <TD colSpan={9} className="text-muted-foreground">
                    {t("cc.noBudgetLines")}
                  </TD>
                </TR>
              ) : null}
            </TBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { Link, useParams } from "react-router-dom"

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
import type { RfqStatus } from "@/types"

const STATUSES: RfqStatus[] = ["draft", "sent", "closed"]
const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })

export function RfqPage() {
  const { t } = useI18n()
  const { rfqId = "" } = useParams()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [desc, setDesc] = useState("")
  const [qty, setQty] = useState("")
  const [unit, setUnit] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [quoteSupplier, setQuoteSupplier] = useState("")
  const [rates, setRates] = useState<Record<string, string>>({})
  const [quoteErr, setQuoteErr] = useState<string | null>(null)

  const rfq = useQuery({ queryKey: ["rfq", rfqId], queryFn: () => api.getRfq(rfqId) })
  const suppliers = useQuery({ queryKey: ["suppliers"], queryFn: api.listSuppliers })
  const quotes = useQuery({ queryKey: ["quotes", rfqId], queryFn: () => api.listQuotes(rfqId) })
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["rfq", rfqId] })

  const addLine = useMutation({
    mutationFn: () =>
      api.addRfqLine(rfqId, { description: desc, quantity: Number(qty) || 0, unit }),
    onSuccess: () => {
      setDesc("")
      setQty("")
      setUnit("")
      setErr(null)
      void invalidate()
    },
    onError: (e) => setErr(e instanceof Error ? e.message : t("rfq.addLineFailed")),
  })

  const setStatus = useMutation({
    mutationFn: (s: RfqStatus) => api.updateRfqStatus(rfqId, s),
    onSuccess: () => void invalidate(),
  })

  const createQuote = useMutation({
    mutationFn: () =>
      api.createQuote(rfqId, {
        supplier_id: quoteSupplier,
        lines: (rfq.data?.lines ?? []).map((l) => ({
          rfq_line_id: l.id,
          rate: Number(rates[l.id]) || 0,
        })),
      }),
    onSuccess: () => {
      setQuoteSupplier("")
      setRates({})
      setQuoteErr(null)
      void queryClient.invalidateQueries({ queryKey: ["quotes", rfqId] })
    },
    onError: (e) => setQuoteErr(e instanceof Error ? e.message : t("rfq.submitQuoteFailed")),
  })

  const award = useMutation({
    mutationFn: (id: string) => api.awardQuote(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["quotes", rfqId] })
      void invalidate()
    },
  })

  if (rfq.isLoading) return <Spinner />
  if (rfq.isError || !rfq.data) return <p className="text-destructive">{t("rfq.notFound")}</p>

  const data = rfq.data

  return (
    <div className="space-y-6">
      <div>
        <Link
          to={`/projects/${data.project_id}`}
          className="text-sm text-muted-foreground underline"
        >
          ← {t("rfq.project")}
        </Link>
        <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold">
          {data.code}
          <Badge variant={data.status === "draft" ? "secondary" : "default"}>{t(`rfq.status.${data.status}`)}</Badge>
        </h1>
        <p className="text-sm text-muted-foreground">
          {t("rfq.lineCount", { title: data.title, count: data.line_count })}
        </p>
      </div>

      {canEdit ? (
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">{t("rfq.statusLabel")}</span>
          {STATUSES.map((s) => (
            <Button
              key={s}
              variant={s === data.status ? "default" : "outline"}
              size="sm"
              className="capitalize"
              disabled={s === data.status || setStatus.isPending}
              onClick={() => setStatus.mutate(s)}
            >
              {t(`rfq.status.${s}`)}
            </Button>
          ))}
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>{t("rfq.lineItems")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="rl-desc">{t("common.description")}</Label>
                  <Input
                    id="rl-desc"
                    className="w-64"
                    value={desc}
                    onChange={(e) => setDesc(e.target.value)}
                    placeholder={t("rfq.descPlaceholder")}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rl-qty">{t("common.quantity")}</Label>
                  <Input
                    id="rl-qty"
                    type="number"
                    className="w-28"
                    value={qty}
                    onChange={(e) => setQty(e.target.value)}
                    placeholder={t("rfq.qtyPlaceholder")}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rl-unit">{t("common.unit")}</Label>
                  <Input
                    id="rl-unit"
                    className="w-24"
                    value={unit}
                    onChange={(e) => setUnit(e.target.value)}
                    placeholder={t("rfq.unitPlaceholder")}
                  />
                </div>
                <Button
                  disabled={!desc || qty === "" || !unit || addLine.isPending}
                  onClick={() => addLine.mutate()}
                >
                  {addLine.isPending ? t("rfq.adding") : t("rfq.addLine")}
                </Button>
              </div>
              {err ? <p className="text-sm text-destructive">{err}</p> : null}
            </div>
          ) : null}
          <Table>
            <THead>
              <TR>
                <TH>#</TH>
                <TH>{t("common.description")}</TH>
                <TH className="text-right">{t("common.quantity")}</TH>
                <TH>{t("common.unit")}</TH>
              </TR>
            </THead>
            <TBody>
              {data.lines.map((line, i) => (
                <TR key={line.id}>
                  <TD className="text-muted-foreground">{i + 1}</TD>
                  <TD>{line.description}</TD>
                  <TD className="text-right">{num(line.quantity)}</TD>
                  <TD>{line.unit}</TD>
                </TR>
              ))}
              {data.lines.length === 0 ? (
                <TR>
                  <TD colSpan={4} className="text-muted-foreground">
                    {t("rfq.emptyLines")}
                  </TD>
                </TR>
              ) : null}
            </TBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("rfq.quotesTitle")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit && data.lines.length > 0 ? (
            <div className="space-y-3 rounded-md border border-border p-3">
              <div className="space-y-1.5">
                <Label htmlFor="q-sup">{t("rfq.supplier")}</Label>
                <select
                  id="q-sup"
                  className="h-9 w-72 rounded-md border border-input bg-transparent px-3 text-sm"
                  value={quoteSupplier}
                  onChange={(e) => setQuoteSupplier(e.target.value)}
                >
                  <option value="">{t("rfq.selectSupplier")}</option>
                  {(suppliers.data ?? [])
                    .filter((s) => s.status === "active")
                    .map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.code} — {s.name}
                      </option>
                    ))}
                </select>
              </div>
              <div className="space-y-1">
                <Label>{t("rfq.unitRates")}</Label>
                {data.lines.map((line) => (
                  <div key={line.id} className="flex items-center gap-2 text-sm">
                    <span className="flex-1 text-muted-foreground">
                      {t("rfq.lineSummary", {
                        description: line.description,
                        quantity: num(line.quantity),
                        unit: line.unit,
                      })}
                    </span>
                    <Input
                      type="number"
                      className="w-28"
                      value={rates[line.id] ?? ""}
                      onChange={(e) =>
                        setRates((r) => ({ ...r, [line.id]: e.target.value }))
                      }
                      placeholder={t("rfq.ratePlaceholder")}
                    />
                  </div>
                ))}
              </div>
              <Button
                disabled={!quoteSupplier || createQuote.isPending}
                onClick={() => createQuote.mutate()}
              >
                {createQuote.isPending ? t("rfq.submitting") : t("rfq.submitQuote")}
              </Button>
              {quoteErr ? <p className="text-sm text-destructive">{quoteErr}</p> : null}
            </div>
          ) : null}
          {quotes.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("rfq.supplier")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH className="text-right">{t("rfq.lines")}</TH>
                  <TH className="text-right">{t("common.total")}</TH>
                  <TH />
                </TR>
              </THead>
              <TBody>
                {quotes.data?.map((q) => (
                  <TR key={q.id}>
                    <TD className="font-medium">{q.supplier_name}</TD>
                    <TD>
                      <Badge
                        variant={
                          q.status === "awarded"
                            ? "default"
                            : q.status === "rejected"
                              ? "destructive"
                              : "secondary"
                        }
                      >
                        {t(`rfq.quoteStatus.${q.status}`)}
                      </Badge>
                    </TD>
                    <TD className="text-right">{q.line_count}</TD>
                    <TD className="text-right">{num(q.total)}</TD>
                    <TD className="text-right">
                      {canEdit && q.status === "received" ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={award.isPending}
                          onClick={() => award.mutate(q.id)}
                        >
                          {t("rfq.award")}
                        </Button>
                      ) : null}
                    </TD>
                  </TR>
                ))}
                {quotes.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={5} className="text-muted-foreground">
                      {t("rfq.emptyQuotes")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type FormEvent, useState } from "react"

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

export function RateCardsPage() {
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const cards = useQuery({ queryKey: ["rateCards"], queryFn: api.listRateCards })

  const [name, setName] = useState("")
  const [currency, setCurrency] = useState("USD")
  const [version, setVersion] = useState("1.0")
  const [createError, setCreateError] = useState<string | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const create = useMutation({
    mutationFn: () => api.createRateCard({ name, currency, version }),
    onSuccess: (card) => {
      setName("")
      setCreateError(null)
      setSelectedId(card.id)
      void queryClient.invalidateQueries({ queryKey: ["rateCards"] })
    },
    onError: (err) => setCreateError(err instanceof Error ? err.message : t("rate.createFailed")),
  })

  function onCreate(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{t("rate.title")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{t("rate.subtitle")}</p>
      </div>

      {canEdit ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("rate.new.title")}</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={onCreate} className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="rc-name">{t("field.name")}</Label>
                <Input id="rc-name" value={name} onChange={(e) => setName(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rc-currency">{t("field.currency")}</Label>
                <Input
                  id="rc-currency"
                  value={currency}
                  maxLength={3}
                  className="w-20"
                  onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rc-version">{t("rate.field.version")}</Label>
                <Input
                  id="rc-version"
                  value={version}
                  className="w-24"
                  onChange={(e) => setVersion(e.target.value)}
                  required
                />
              </div>
              <Button type="submit" disabled={create.isPending || name.trim() === ""}>
                {t("action.create")}
              </Button>
              {createError ? <p className="text-sm text-destructive">{createError}</p> : null}
            </form>
          </CardContent>
        </Card>
      ) : null}

      {cards.isLoading ? (
        <Spinner />
      ) : cards.isError ? (
        <p className="text-destructive">{t("rate.loadCardsFailed")}</p>
      ) : (
        <Card>
          <CardContent className="pt-6">
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("field.currency")}</TH>
                  <TH>{t("rate.field.version")}</TH>
                  <TH className="text-right">{t("rate.col.rates")}</TH>
                  <TH />
                </TR>
              </THead>
              <TBody>
                {cards.data?.map((card) => (
                  <TR key={card.id}>
                    <TD className="font-medium">{card.name}</TD>
                    <TD>{card.currency}</TD>
                    <TD>{card.version}</TD>
                    <TD className="text-right">{card.item_count}</TD>
                    <TD className="text-right">
                      <Button variant="ghost" size="sm" onClick={() => setSelectedId(card.id)}>
                        {selectedId === card.id ? t("rate.viewing") : t("rate.viewRates")}
                      </Button>
                    </TD>
                  </TR>
                ))}
                {cards.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={5} className="text-muted-foreground">
                      {t("rate.empty")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {selectedId ? <RateCardDetailPanel cardId={selectedId} canEdit={canEdit} /> : null}
    </div>
  )
}

function RateCardDetailPanel({ cardId, canEdit }: { cardId: string; canEdit: boolean }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const detail = useQuery({
    queryKey: ["rateCard", cardId],
    queryFn: () => api.getRateCard(cardId),
  })

  const [code, setCode] = useState("")
  const [unit, setUnit] = useState("")
  const [rate, setRate] = useState("")
  const [labor, setLabor] = useState("")
  const [material, setMaterial] = useState("")
  const [equipment, setEquipment] = useState("")
  const [addError, setAddError] = useState<string | null>(null)

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["rateCard", cardId] })
    void queryClient.invalidateQueries({ queryKey: ["rateCards"] })
  }

  const addLine = useMutation({
    mutationFn: () =>
      api.addRateCardItems(cardId, [
        {
          classification_code: code,
          unit: unit === "" ? null : unit,
          rate: Number(rate) || 0,
          labor: Number(labor) || 0,
          material: Number(material) || 0,
          equipment: Number(equipment) || 0,
        },
      ]),
    onSuccess: () => {
      setCode("")
      setUnit("")
      setRate("")
      setLabor("")
      setMaterial("")
      setEquipment("")
      setAddError(null)
      invalidate()
    },
    onError: (err) => setAddError(err instanceof Error ? err.message : t("rate.addFailed")),
  })

  const removeLine = useMutation({
    mutationFn: (itemId: string) => api.deleteRateCardItem(cardId, itemId),
    onSuccess: invalidate,
  })

  function onAdd(event: FormEvent) {
    event.preventDefault()
    addLine.mutate()
  }

  if (detail.isLoading) return <Spinner />
  if (detail.isError || !detail.data)
    return <p className="text-destructive">{t("rate.loadCardFailed")}</p>

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {detail.data.name} <Badge variant="secondary">{detail.data.currency}</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {canEdit ? (
          <div className="space-y-2">
            <form onSubmit={onAdd} className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="rl-code">{t("field.code")}</Label>
                <Input
                  id="rl-code"
                  value={code}
                  className="w-28"
                  placeholder="B2010"
                  onChange={(e) => setCode(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rl-unit">{t("common.unit")}</Label>
                <Input
                  id="rl-unit"
                  value={unit}
                  className="w-20"
                  placeholder="m3"
                  onChange={(e) => setUnit(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rl-rate">{t("rate.field.rateFlat")}</Label>
                <Input
                  id="rl-rate"
                  type="number"
                  step="any"
                  value={rate}
                  className="w-24"
                  onChange={(e) => setRate(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rl-labor">{t("rate.field.labor")}</Label>
                <Input
                  id="rl-labor"
                  type="number"
                  step="any"
                  value={labor}
                  className="w-24"
                  onChange={(e) => setLabor(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rl-material">{t("rate.field.material")}</Label>
                <Input
                  id="rl-material"
                  type="number"
                  step="any"
                  value={material}
                  className="w-24"
                  onChange={(e) => setMaterial(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rl-equipment">{t("rate.field.equipment")}</Label>
                <Input
                  id="rl-equipment"
                  type="number"
                  step="any"
                  value={equipment}
                  className="w-24"
                  onChange={(e) => setEquipment(e.target.value)}
                />
              </div>
              <Button
                type="submit"
                disabled={
                  addLine.isPending ||
                  code === "" ||
                  (rate === "" && labor === "" && material === "" && equipment === "")
                }
              >
                {t("rate.addRate")}
              </Button>
            </form>
            <p className="text-xs text-muted-foreground">
              {t("rate.breakdown.before")}
              <b>{t("rate.breakdown.rate")}</b>
              {t("rate.breakdown.mid")}
              <b>{t("rate.breakdown.lme")}</b>
              {t("rate.breakdown.after")}
            </p>
            {addError ? <p className="text-sm text-destructive">{addError}</p> : null}
          </div>
        ) : null}

        <Table>
          <THead>
            <TR>
              <TH>{t("field.code")}</TH>
              <TH>{t("common.unit")}</TH>
              <TH className="text-right">{t("rate.field.rate")}</TH>
              <TH className="text-right">{t("rate.col.lme")}</TH>
              <TH />
            </TR>
          </THead>
          <TBody>
            {detail.data.items.map((item) => (
              <TR key={item.id}>
                <TD className="font-medium">{item.classification_code}</TD>
                <TD>{item.unit ?? t("rate.unitAny")}</TD>
                <TD className="text-right">{item.rate}</TD>
                <TD className="text-right text-muted-foreground">
                  {item.labor || item.material || item.equipment
                    ? `${item.labor} · ${item.material} · ${item.equipment}`
                    : "—"}
                </TD>
                <TD className="text-right">
                  {canEdit ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => removeLine.mutate(item.id)}
                    >
                      {t("rate.remove")}
                    </Button>
                  ) : null}
                </TD>
              </TR>
            ))}
            {detail.data.items.length === 0 ? (
              <TR>
                <TD colSpan={5} className="text-muted-foreground">
                  {t("rate.items.empty")}
                </TD>
              </TR>
            ) : null}
          </TBody>
        </Table>
      </CardContent>
    </Card>
  )
}

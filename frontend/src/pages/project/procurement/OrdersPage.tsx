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
import type { CostCategory } from "@/types"

import { BudgetContextBar, NoBudgetsNotice, useBudgetContext } from "./budgetContext"

const CATEGORIES: CostCategory[] = ["labor", "material", "equipment", "other"]
const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })

export function ProcurementOrdersPage() {
  const { projectId = "" } = useParams()
  const { t } = useI18n()
  const { me } = useAuth()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const { ccs, list, costControlId, setSelected } = useBudgetContext(projectId)
  const commitments = useQuery({
    queryKey: ["commitments", "project", projectId],
    queryFn: () => api.listProjectCommitments(projectId),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("cc.commit.title")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {canEdit ? (
          ccs.isLoading ? (
            <Spinner />
          ) : list.length === 0 ? (
            <NoBudgetsNotice projectId={projectId} />
          ) : (
            <div className="space-y-3">
              <BudgetContextBar list={list} value={costControlId} onChange={setSelected} />
              <OrderForm key={costControlId} costControlId={costControlId} projectId={projectId} />
            </div>
          )
        ) : null}
        {commitments.isLoading ? (
          <Spinner />
        ) : (
          <Table>
            <THead>
              <TR>
                <TH>{t("cc.po")}</TH>
                <TH>{t("field.vendor")}</TH>
                <TH>{t("field.status")}</TH>
                <TH className="text-right">{t("cc.lines")}</TH>
                <TH className="text-right">{t("common.total")}</TH>
              </TR>
            </THead>
            <TBody>
              {commitments.data?.map((c) => (
                <TR key={c.id}>
                  <TD className="font-medium">{c.code}</TD>
                  <TD>{c.vendor}</TD>
                  <TD>{t(`cc.commitStatus.${c.status}`)}</TD>
                  <TD className="text-right">{c.line_count}</TD>
                  <TD className="text-right">{num(c.total)}</TD>
                </TR>
              ))}
              {commitments.data?.length === 0 ? (
                <TR>
                  <TD colSpan={5} className="text-muted-foreground">
                    {t("cc.commit.empty")}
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

function OrderForm({ costControlId, projectId }: { costControlId: string; projectId: string }) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const [poCode, setPoCode] = useState("")
  const [poVendor, setPoVendor] = useState("")
  const [poLine, setPoLine] = useState("")
  const [poCat, setPoCat] = useState<CostCategory>("material")
  const [poAmount, setPoAmount] = useState("")
  const [poErr, setPoErr] = useState<string | null>(null)

  const cc = useQuery({
    queryKey: ["cost-control", costControlId],
    queryFn: () => api.getCostControl(costControlId),
  })

  const recordPo = useMutation({
    mutationFn: () =>
      api.recordCommitment(costControlId, {
        code: poCode,
        vendor: poVendor,
        lines: [{ cost_control_line_id: poLine, category: poCat, amount: Number(poAmount) || 0 }],
      }),
    onSuccess: () => {
      setPoCode("")
      setPoVendor("")
      setPoAmount("")
      setPoErr(null)
      void queryClient.invalidateQueries({ queryKey: ["commitments", "project", projectId] })
      void queryClient.invalidateQueries({ queryKey: ["cost-control", costControlId] })
    },
    onError: (e) => setPoErr(e instanceof Error ? e.message : t("cc.error.commit")),
  })

  const catLabel = (c: CostCategory) => t(`cc.cat.${c}`)
  const lines = cc.data?.lines ?? []

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="po-code">{t("cc.poCode")}</Label>
          <Input
            id="po-code"
            className="w-32"
            value={poCode}
            onChange={(e) => setPoCode(e.target.value)}
            placeholder="PO-001"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="po-vendor">{t("field.vendor")}</Label>
          <Input
            id="po-vendor"
            className="w-40"
            value={poVendor}
            onChange={(e) => setPoVendor(e.target.value)}
            placeholder={t("field.vendor")}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="po-line">{t("cc.budgetLine")}</Label>
          <select
            id="po-line"
            className="h-9 w-56 rounded-md border border-input bg-transparent px-3 text-sm"
            value={poLine}
            onChange={(e) => setPoLine(e.target.value)}
          >
            <option value="">{t("cc.selectLine")}</option>
            {lines.map((line) => (
              <option key={line.id} value={line.id}>
                {line.classification_code} — {line.description}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="po-cat">{t("cc.category")}</Label>
          <select
            id="po-cat"
            className="h-9 rounded-md border border-input bg-transparent px-3 text-sm capitalize"
            value={poCat}
            onChange={(e) => setPoCat(e.target.value as CostCategory)}
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c} className="capitalize">
                {catLabel(c)}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="po-amt">{t("common.amount")}</Label>
          <Input
            id="po-amt"
            type="number"
            className="w-32"
            value={poAmount}
            onChange={(e) => setPoAmount(e.target.value)}
            placeholder="0.00"
          />
        </div>
        <Button
          disabled={!poCode || !poLine || poAmount === "" || recordPo.isPending}
          onClick={() => recordPo.mutate()}
        >
          {recordPo.isPending ? t("cc.commit.saving") : t("cc.commit.add")}
        </Button>
      </div>
      {poErr ? <p className="text-sm text-destructive">{poErr}</p> : null}
      <p className="text-xs text-muted-foreground">{t("cc.commit.hint")}</p>
    </div>
  )
}

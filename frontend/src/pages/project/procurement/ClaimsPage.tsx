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

export function ProcurementClaimsPage() {
  const { projectId = "" } = useParams()
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [commitId, setCommitId] = useState("")
  const [period, setPeriod] = useState("")
  const [pct, setPct] = useState("")
  const [retention, setRetention] = useState("")
  const [err, setErr] = useState<string | null>(null)

  const commitments = useQuery({
    queryKey: ["commitments", "project", projectId],
    queryFn: () => api.listProjectCommitments(projectId),
  })
  const claims = useQuery({
    queryKey: ["progress-claims", "project", projectId],
    queryFn: () => api.listProjectProgressClaims(projectId),
  })

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["progress-claims", "project", projectId] })
    // An approved claim posts a cost actual — refresh cost-control views too.
    void queryClient.invalidateQueries({ queryKey: ["cost-control"] })
    void queryClient.invalidateQueries({ queryKey: ["cost-entries"] })
  }
  const record = useMutation({
    mutationFn: () =>
      api.recordProgressClaim(commitId, {
        period,
        cumulative_pct: Number(pct) || 0,
        retention_rate: Number(retention) || 0,
      }),
    onSuccess: () => {
      setPeriod("")
      setPct("")
      setRetention("")
      setErr(null)
      refresh()
    },
    onError: (e) => setErr(e instanceof Error ? e.message : t("cc.error.claim")),
  })
  const resolve = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      approve ? api.approveProgressClaim(id) : api.rejectProgressClaim(id),
    onSuccess: () => refresh(),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("cc.claim.title")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {canEdit ? (
          <div className="space-y-2">
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="cl-sub">{t("cc.claim.subcontract")}</Label>
                <select
                  id="cl-sub"
                  className="h-9 w-56 rounded-md border border-input bg-transparent px-3 text-sm"
                  value={commitId}
                  onChange={(e) => setCommitId(e.target.value)}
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
                <Label htmlFor="cl-period">{t("cc.claim.period")}</Label>
                <Input
                  id="cl-period"
                  className="w-28"
                  value={period}
                  onChange={(e) => setPeriod(e.target.value)}
                  placeholder={t("cc.claim.periodPlaceholder")}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cl-pct">{t("cc.claim.cumulativePct")}</Label>
                <Input
                  id="cl-pct"
                  type="number"
                  className="w-28"
                  value={pct}
                  onChange={(e) => setPct(e.target.value)}
                  placeholder="0–100"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cl-ret">{t("cc.si.retentionRate")}</Label>
                <Input
                  id="cl-ret"
                  type="number"
                  className="w-24"
                  value={retention}
                  onChange={(e) => setRetention(e.target.value)}
                  placeholder="0"
                />
              </div>
              <Button
                disabled={!commitId || pct === "" || record.isPending}
                onClick={() => record.mutate()}
              >
                {record.isPending ? t("cc.claim.recording") : t("cc.claim.record")}
              </Button>
            </div>
            {err ? <p className="text-sm text-destructive">{err}</p> : null}
            <p className="text-xs text-muted-foreground">{t("cc.claim.hint")}</p>
          </div>
        ) : null}
        {claims.isLoading ? (
          <Spinner />
        ) : (
          <Table>
            <THead>
              <TR>
                <TH>{t("cc.claim.subcontract")}</TH>
                <TH>{t("cc.claim.period")}</TH>
                <TH className="text-right">{t("cc.claim.cumulativePct")}</TH>
                <TH className="text-right">{t("cc.claim.gross")}</TH>
                <TH className="text-right">{t("cc.claim.net")}</TH>
                <TH>{t("field.status")}</TH>
                <TH />
              </TR>
            </THead>
            <TBody>
              {claims.data?.map((c) => (
                <TR key={c.id}>
                  <TD className="font-medium">{c.commitment_code}</TD>
                  <TD>{c.period || t("common.none")}</TD>
                  <TD className="text-right">{num(c.cumulative_pct)}%</TD>
                  <TD className="text-right">{num(c.gross_amount)}</TD>
                  <TD className="text-right">
                    {num(c.net_amount)}
                    {c.retention_amount > 0 ? (
                      <div className="text-xs text-muted-foreground">
                        {t("cc.claim.retentionLine", { ret: num(c.retention_amount) })}
                      </div>
                    ) : null}
                  </TD>
                  <TD>{t(`cc.voStatus.${c.status}`)}</TD>
                  <TD className="text-right">
                    {canEdit && c.status === "draft" ? (
                      <span className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={resolve.isPending}
                          onClick={() => resolve.mutate({ id: c.id, approve: true })}
                        >
                          {t("cc.approve")}
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={resolve.isPending}
                          onClick={() => resolve.mutate({ id: c.id, approve: false })}
                        >
                          {t("cc.reject")}
                        </Button>
                      </span>
                    ) : null}
                  </TD>
                </TR>
              ))}
              {claims.data?.length === 0 ? (
                <TR>
                  <TD colSpan={7} className="text-muted-foreground">
                    {t("cc.claim.empty")}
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

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"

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

export function ProjectCostPage() {
  const { projectId = "" } = useParams()
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [ccName, setCcName] = useState("")
  const [boqForCc, setBoqForCc] = useState("")
  const [ccError, setCcError] = useState<string | null>(null)

  const boqs = useQuery({ queryKey: ["boqs", projectId], queryFn: () => api.listBoqs(projectId) })
  const costControls = useQuery({
    queryKey: ["cost-controls", projectId],
    queryFn: () => api.listCostControls(projectId),
  })

  const createCc = useMutation({
    mutationFn: () =>
      api.createCostControl(projectId, { boq_id: boqForCc, name: ccName || "Cost control" }),
    onSuccess: (cc) => {
      setCcName("")
      setBoqForCc("")
      setCcError(null)
      void queryClient.invalidateQueries({ queryKey: ["cost-controls", projectId] })
      navigate(`/cost-controls/${cc.id}`)
    },
    onError: (err) => setCcError(err instanceof Error ? err.message : t("pd.cc.baselineFailed")),
  })

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pd.cc.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="cc-boq">{t("pd.cc.fromBoq")}</Label>
                  <select
                    id="cc-boq"
                    className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={boqForCc}
                    onChange={(e) => setBoqForCc(e.target.value)}
                  >
                    <option value="">{t("pd.cc.selectBoq")}</option>
                    {boqs.data?.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name} ({t(`pd.boq.status.${b.status}`)})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="cc-name">{t("field.name")}</Label>
                  <Input
                    id="cc-name"
                    value={ccName}
                    onChange={(e) => setCcName(e.target.value)}
                    placeholder={t("pd.cc.namePlaceholder")}
                  />
                </div>
                <Button disabled={!boqForCc || createCc.isPending} onClick={() => createCc.mutate()}>
                  {createCc.isPending ? t("pd.cc.baselining") : t("pd.cc.baseline")}
                </Button>
              </div>
              {ccError ? <p className="text-sm text-destructive">{ccError}</p> : null}
              <p className="text-xs text-muted-foreground">{t("pd.cc.footnote")}</p>
            </div>
          ) : null}
          {costControls.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH>{t("pd.cc.col.lines")}</TH>
                </TR>
              </THead>
              <TBody>
                {costControls.data?.map((cc) => (
                  <TR key={cc.id}>
                    <TD>
                      <Link className="underline" to={`/cost-controls/${cc.id}`}>
                        {cc.name}
                      </Link>
                    </TD>
                    <TD>
                      <Badge variant={cc.status === "open" ? "default" : "secondary"}>
                        {t(`pd.cc.status.${cc.status}`)}
                      </Badge>
                    </TD>
                    <TD>{cc.line_count}</TD>
                  </TR>
                ))}
                {costControls.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={3} className="text-muted-foreground">
                      {t("pd.cc.empty")}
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

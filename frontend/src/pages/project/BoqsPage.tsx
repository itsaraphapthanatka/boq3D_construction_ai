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

export function ProjectBoqsPage() {
  const { projectId = "" } = useParams()
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [boqError, setBoqError] = useState<string | null>(null)
  const [boqName, setBoqName] = useState("")
  const [modelForBoq, setModelForBoq] = useState("")

  const models = useQuery({
    queryKey: ["models", projectId],
    queryFn: () => api.listModels(projectId),
  })
  const boqs = useQuery({ queryKey: ["boqs", projectId], queryFn: () => api.listBoqs(projectId) })
  const systems = useQuery({ queryKey: ["systems"], queryFn: api.listSystems })
  const defaultSystemId =
    systems.data?.find((s) => s.is_default)?.id ?? systems.data?.[0]?.id ?? ""

  const generate = useMutation({
    mutationFn: () =>
      api.generateBoq(projectId, {
        model_version_id: modelForBoq,
        classification_system_id: defaultSystemId,
        name: boqName || "BOQ",
      }),
    onSuccess: (boq) => {
      setBoqName("")
      setBoqError(null)
      void queryClient.invalidateQueries({ queryKey: ["boqs", projectId] })
      navigate(`/boqs/${boq.id}`)
    },
    onError: (err) => setBoqError(err instanceof Error ? err.message : t("pd.boq.generateFailed")),
  })

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pd.boq.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="boq-model">{t("pd.boq.modelReadyLabel")}</Label>
                  <select
                    id="boq-model"
                    className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                    value={modelForBoq}
                    onChange={(e) => setModelForBoq(e.target.value)}
                  >
                    <option value="">{t("pd.boq.selectModel")}</option>
                    {models.data
                      ?.filter((m) => m.status === "ready")
                      .map((m) => (
                        <option key={m.id} value={m.id}>
                          v{m.version_no} — {m.original_filename}
                        </option>
                      ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="boq-name">{t("field.name")}</Label>
                  <Input
                    id="boq-name"
                    value={boqName}
                    onChange={(e) => setBoqName(e.target.value)}
                    placeholder={t("pd.boq.namePlaceholder")}
                  />
                </div>
                <Button
                  disabled={!modelForBoq || !defaultSystemId || generate.isPending}
                  onClick={() => generate.mutate()}
                >
                  {generate.isPending ? t("pd.boq.generating") : t("pd.boq.generate")}
                </Button>
              </div>
              {boqError ? <p className="text-sm text-destructive">{boqError}</p> : null}
              {!systems.isLoading && !defaultSystemId ? (
                <p className="text-sm text-destructive">{t("pd.boq.noSystem")}</p>
              ) : !modelForBoq ? (
                <p className="text-sm text-muted-foreground">
                  {models.data?.some((m) => m.status === "ready")
                    ? t("pd.boq.selectReadyHint")
                    : t("pd.boq.uploadFirstHint")}
                </p>
              ) : null}
            </div>
          ) : null}
          {boqs.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH>{t("pd.boq.col.items")}</TH>
                </TR>
              </THead>
              <TBody>
                {boqs.data?.map((boq) => (
                  <TR key={boq.id}>
                    <TD>
                      <Link className="underline" to={`/boqs/${boq.id}`}>
                        {boq.name}
                      </Link>
                    </TD>
                    <TD>
                      <Badge variant={boq.status === "final" ? "default" : "secondary"}>
                        {t(`pd.boq.status.${boq.status}`)}
                      </Badge>
                    </TD>
                    <TD>{boq.item_count}</TD>
                  </TR>
                ))}
                {boqs.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={3} className="text-muted-foreground">
                      {t("pd.boq.empty")}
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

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

export function ProjectProcurementPage() {
  const { projectId = "" } = useParams()
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [rfqCode, setRfqCode] = useState("")
  const [rfqTitle, setRfqTitle] = useState("")
  const [rfqError, setRfqError] = useState<string | null>(null)

  const rfqs = useQuery({ queryKey: ["rfqs", projectId], queryFn: () => api.listRfqs(projectId) })

  const createRfq = useMutation({
    mutationFn: () => api.createRfq(projectId, { code: rfqCode, title: rfqTitle }),
    onSuccess: (rfq) => {
      setRfqCode("")
      setRfqTitle("")
      setRfqError(null)
      void queryClient.invalidateQueries({ queryKey: ["rfqs", projectId] })
      navigate(`/rfqs/${rfq.id}`)
    },
    onError: (err) => setRfqError(err instanceof Error ? err.message : t("pd.rfq.createFailed")),
  })

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pd.rfq.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="rfq-code">{t("field.code")}</Label>
                  <Input
                    id="rfq-code"
                    className="w-32"
                    value={rfqCode}
                    onChange={(e) => setRfqCode(e.target.value)}
                    placeholder="RFQ-001"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rfq-title">{t("pd.rfq.titleLabel")}</Label>
                  <Input
                    id="rfq-title"
                    className="w-64"
                    value={rfqTitle}
                    onChange={(e) => setRfqTitle(e.target.value)}
                    placeholder={t("pd.rfq.titlePlaceholder")}
                  />
                </div>
                <Button
                  disabled={!rfqCode || !rfqTitle || createRfq.isPending}
                  onClick={() => createRfq.mutate()}
                >
                  {createRfq.isPending ? t("pd.rfq.creating") : t("pd.rfq.new")}
                </Button>
              </div>
              {rfqError ? <p className="text-sm text-destructive">{rfqError}</p> : null}
              <p className="text-xs text-muted-foreground">{t("pd.rfq.footnote")}</p>
            </div>
          ) : null}
          {rfqs.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.code")}</TH>
                  <TH>{t("pd.rfq.titleLabel")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH className="text-right">{t("pd.rfq.col.lines")}</TH>
                </TR>
              </THead>
              <TBody>
                {rfqs.data?.map((rfq) => (
                  <TR key={rfq.id}>
                    <TD>
                      <Link className="underline" to={`/rfqs/${rfq.id}`}>
                        {rfq.code}
                      </Link>
                    </TD>
                    <TD>{rfq.title}</TD>
                    <TD>
                      <Badge variant={rfq.status === "draft" ? "secondary" : "default"}>
                        {t(`pd.rfq.status.${rfq.status}`)}
                      </Badge>
                    </TD>
                    <TD className="text-right">{rfq.line_count}</TD>
                  </TR>
                ))}
                {rfqs.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-muted-foreground">
                      {t("pd.rfq.empty")}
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

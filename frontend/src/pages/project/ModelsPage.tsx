import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type ChangeEvent, useRef, useState } from "react"
import { Link, useParams } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"
import type { ModelStatus } from "@/types"

function statusVariant(status: ModelStatus): "default" | "secondary" | "destructive" {
  if (status === "ready") return "default"
  if (status === "failed") return "destructive"
  return "secondary"
}

export function ProjectModelsPage() {
  const { projectId = "" } = useParams()
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const fileRef = useRef<HTMLInputElement>(null)
  const [error, setError] = useState<string | null>(null)

  const models = useQuery({
    queryKey: ["models", projectId],
    queryFn: () => api.listModels(projectId),
  })

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadModel(projectId, file),
    onSuccess: () => {
      setError(null)
      void queryClient.invalidateQueries({ queryKey: ["models", projectId] })
    },
    onError: (err) => setError(err instanceof Error ? err.message : t("pd.models.uploadFailed")),
  })

  function onFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (file) upload.mutate(file)
    if (fileRef.current) fileRef.current.value = ""
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pd.models.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="flex items-center gap-3">
              <input
                ref={fileRef}
                type="file"
                accept=".ifc"
                onChange={onFile}
                className="text-sm"
              />
              {upload.isPending ? <Spinner label={t("pd.models.uploading")} /> : null}
            </div>
          ) : null}
          {error ? <p className="text-sm text-destructive">{error}</p> : null}
          {models.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("pd.models.col.version")}</TH>
                  <TH>{t("pd.models.col.file")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH>{t("pd.models.col.elements")}</TH>
                </TR>
              </THead>
              <TBody>
                {models.data?.map((model) => (
                  <TR key={model.id}>
                    <TD>
                      <Link className="underline" to={`/models/${model.id}`}>
                        v{model.version_no}
                      </Link>
                    </TD>
                    <TD>{model.original_filename}</TD>
                    <TD>
                      <Badge variant={statusVariant(model.status)}>
                        {t(`model.status.${model.status}`)}
                      </Badge>
                    </TD>
                    <TD>{model.element_count}</TD>
                  </TR>
                ))}
                {models.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-muted-foreground">
                      {t("pd.models.empty")}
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

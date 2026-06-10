import { useQuery } from "@tanstack/react-query"
import { Suspense, lazy, useState } from "react"
import { Link, useParams } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"

// Lazy so three.js + web-ifc (a multi-MB chunk) load only when the viewer is opened.
const IfcViewer = lazy(() =>
  import("@/components/IfcViewer").then((module) => ({ default: module.IfcViewer })),
)

export function ModelPage() {
  const { modelId = "" } = useParams()
  const { t } = useI18n()
  const [showViewer, setShowViewer] = useState(false)

  const model = useQuery({
    queryKey: ["model", modelId],
    queryFn: () => api.getModel(modelId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === "uploaded" || status === "parsing" ? 2000 : false
    },
  })

  const ready = model.data?.status === "ready"
  const elements = useQuery({
    queryKey: ["elements", modelId],
    queryFn: () => api.listElements(modelId, 200, 0),
    enabled: ready,
  })

  if (model.isLoading) return <Spinner />
  if (model.isError || !model.data) return <p className="text-destructive">{t("model.notFound")}</p>

  const data = model.data

  return (
    <div className="space-y-6">
      <div>
        <Link to={`/projects/${data.project_id}`} className="text-sm text-muted-foreground underline">
          {t("model.backToProject")}
        </Link>
        <h1 className="mt-1 flex items-center gap-3 text-2xl font-bold">
          {data.original_filename} (v{data.version_no})
          <Badge variant={data.status === "ready" ? "default" : data.status === "failed" ? "destructive" : "secondary"}>
            {t(`model.status.${data.status}`)}
          </Badge>
        </h1>
        <p className="text-sm text-muted-foreground">
          {t("model.schemaMeta", { schema: data.ifc_schema, count: data.element_count })}
          {data.status === "parsing" || data.status === "uploaded" ? t("model.parsingSuffix") : ""}
        </p>
        {data.parse_error ? (
          <p className="mt-1 text-sm text-destructive">
            {t("model.parseError", { error: data.parse_error })}
          </p>
        ) : null}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("model.viewer.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {!ready ? (
            <div className="flex h-48 items-center justify-center rounded-md border border-dashed text-sm text-muted-foreground">
              {t("model.viewer.availableAfterParsing")}
            </div>
          ) : showViewer ? (
            <Suspense fallback={<Spinner />}>
              <IfcViewer modelId={modelId} />
            </Suspense>
          ) : (
            <div className="flex h-48 flex-col items-center justify-center gap-3 rounded-md border border-dashed text-center text-sm text-muted-foreground">
              <p>{t("model.viewer.intro")}</p>
              <Button onClick={() => setShowViewer(true)}>{t("model.viewer.load")}</Button>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("model.elements.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {!ready ? (
            <p className="text-sm text-muted-foreground">
              {t("model.elements.availableAfterParsing")}
            </p>
          ) : elements.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("model.col.type")}</TH>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("model.col.storey")}</TH>
                  <TH>{t("model.col.quantities")}</TH>
                </TR>
              </THead>
              <TBody>
                {elements.data?.items.map((element) => (
                  <TR key={element.id}>
                    <TD className="font-medium">{element.ifc_type}</TD>
                    <TD>{element.name ?? "—"}</TD>
                    <TD>{element.storey ?? "—"}</TD>
                    <TD className="text-muted-foreground">
                      {element.quantities
                        .map((q) => `${q.name}: ${q.value} ${q.unit}`)
                        .join(", ") || "—"}
                    </TD>
                  </TR>
                ))}
                {elements.data && elements.data.total === 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-muted-foreground">
                      {t("model.elements.empty")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          )}
          {elements.data && elements.data.total > elements.data.items.length ? (
            <p className="mt-2 text-xs text-muted-foreground">
              {t("model.elements.showing", {
                shown: elements.data.items.length,
                total: elements.data.total,
              })}
            </p>
          ) : null}
        </CardContent>
      </Card>
    </div>
  )
}

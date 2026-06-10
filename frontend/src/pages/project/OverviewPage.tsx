import { useQuery } from "@tanstack/react-query"
import { Link, useParams } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import type { InsightSeverity } from "@/types"

const insightVariant: Record<InsightSeverity, "default" | "secondary" | "destructive"> = {
  info: "secondary",
  warning: "default",
  critical: "destructive",
}

export function ProjectOverviewPage() {
  const { projectId = "" } = useParams()
  const { t } = useI18n()

  const insights = useQuery({
    queryKey: ["insights", projectId],
    queryFn: () => api.projectInsights(projectId),
  })

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pd.attention.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {insights.isLoading ? (
            <Spinner />
          ) : insights.data && insights.data.length > 0 ? (
            <ul className="space-y-2">
              {insights.data.map((it, idx) => (
                <li key={idx}>
                  <Link
                    to={it.link}
                    className="flex items-start gap-3 rounded-md border p-3 hover:bg-muted"
                  >
                    <Badge variant={insightVariant[it.severity]}>
                      {t(`pd.insight.severity.${it.severity}`)}
                    </Badge>
                    <span className="min-w-0">
                      <span className="block text-sm font-medium">{it.title}</span>
                      <span className="block text-xs text-muted-foreground">
                        <span className="capitalize">{t(`pd.insight.category.${it.category}`)}</span>{" "}
                        · {it.detail}
                      </span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">{t("pd.attention.empty")}</p>
          )}
          <p className="mt-3 text-xs text-muted-foreground">{t("pd.attention.footnote")}</p>
        </CardContent>
      </Card>
    </div>
  )
}

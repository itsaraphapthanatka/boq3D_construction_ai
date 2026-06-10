import { useQuery } from "@tanstack/react-query"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Spinner } from "@/components/ui/spinner"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"

const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 2 })

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="space-y-0.5">
      <div className="text-sm text-muted-foreground">{label}</div>
      <div className="text-2xl font-semibold tabular-nums">{value}</div>
      {sub ? <div className="text-xs text-muted-foreground">{sub}</div> : null}
    </div>
  )
}

export function DashboardPage() {
  const { t } = useI18n()
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: api.getDashboard })

  if (dash.isLoading) return <Spinner />
  if (dash.isError || !dash.data)
    return <p className="text-destructive">{t("dash.loadFailed")}</p>

  const d = dash.data
  const money = (n: number) => `${num(n)} ${d.currency || ""}`.trim()
  const varianceClass = d.variance_total < 0 ? "text-destructive" : undefined

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{t("dash.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("dash.subtitle")}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="pt-6">
            <Stat label={t("dash.projects")} value={num(d.project_count)} />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <Stat label={t("dash.inventoryValue")} value={money(d.inventory_value)} />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <Stat
              label={t("dash.apOutstanding")}
              value={money(d.ap_outstanding_total)}
              sub={t("dash.openInvoices", { count: num(d.open_invoice_count) })}
            />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <Stat
              label={t("dash.variance")}
              value={money(d.variance_total)}
              sub={t("dash.varianceHint")}
            />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("dash.costRollup")}</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 text-sm">
            <div>
              <dt className="text-muted-foreground">{t("dash.budget")}</dt>
              <dd className="text-lg font-medium tabular-nums">{money(d.budget_total)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">{t("dash.committed")}</dt>
              <dd className="text-lg font-medium tabular-nums">{money(d.committed_total)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">{t("dash.actual")}</dt>
              <dd className="text-lg font-medium tabular-nums">{money(d.actual_total)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">{t("dash.variance")}</dt>
              <dd className={`text-lg font-medium tabular-nums ${varianceClass ?? ""}`}>
                {money(d.variance_total)}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>
    </div>
  )
}

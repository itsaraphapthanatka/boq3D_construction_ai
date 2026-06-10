import { useQuery } from "@tanstack/react-query"
import { useState } from "react"
import { Link } from "react-router-dom"

import { Card, CardContent } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import type { CostControl } from "@/types"

/** Procurement documents (PO/GRN/invoice) are scoped to a Cost Control budget on the backend, so the
 * procurement sub-pages share a budget selector. Defaults to the project's first budget. */
export function useBudgetContext(projectId: string) {
  const ccs = useQuery({
    queryKey: ["cost-controls", projectId],
    queryFn: () => api.listCostControls(projectId),
  })
  const [selected, setSelected] = useState("")
  const list = ccs.data ?? []
  const costControlId = selected || list[0]?.id || ""
  return { ccs, list, costControlId, setSelected }
}

export function BudgetContextBar({
  list,
  value,
  onChange,
}: {
  list: CostControl[]
  value: string
  onChange: (id: string) => void
}) {
  const { t } = useI18n()
  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="space-y-1.5">
        <Label htmlFor="bc-select">{t("proc.budgetContext")}</Label>
        <select
          id="bc-select"
          className="h-9 w-72 rounded-md border border-input bg-transparent px-3 text-sm"
          value={value}
          onChange={(e) => onChange(e.target.value)}
        >
          {list.map((cc) => (
            <option key={cc.id} value={cc.id}>
              {cc.name} · {cc.currency}
            </option>
          ))}
        </select>
      </div>
    </div>
  )
}

export function NoBudgetsNotice({ projectId }: { projectId: string }) {
  const { t } = useI18n()
  return (
    <Card>
      <CardContent className="space-y-1 py-6 text-sm">
        <p className="font-medium">{t("proc.noBudgets")}</p>
        <p className="text-muted-foreground">
          {t("proc.noBudgetsHint")}{" "}
          <Link to={`/projects/${projectId}/cost`} className="text-primary underline">
            {t("proj.nav.cost")}
          </Link>
        </p>
      </CardContent>
    </Card>
  )
}

import { Link, Outlet, useLocation, useParams } from "react-router-dom"

import { useI18n } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const SUBNAV: { seg: string; key: string }[] = [
  { seg: "", key: "proc.nav.sourcing" },
  { seg: "orders", key: "proc.nav.orders" },
  { seg: "receipts", key: "proc.nav.receipts" },
  { seg: "invoices", key: "proc.nav.invoices" },
  { seg: "claims", key: "proc.nav.claims" },
]

export function ProcurementLayout() {
  const { projectId = "" } = useParams()
  const { pathname } = useLocation()
  const { t } = useI18n()

  const base = `/projects/${projectId}/procurement`
  const isActive = (seg: string) =>
    seg ? pathname.startsWith(`${base}/${seg}`) : pathname === base

  return (
    <div className="space-y-5">
      <nav className="-mx-1 flex gap-1 overflow-x-auto border-b px-1 pb-2">
        {SUBNAV.map(({ seg, key }) => {
          const active = isActive(seg)
          return (
            <Link
              key={key}
              to={seg ? `${base}/${seg}` : base}
              className={cn(
                "whitespace-nowrap rounded-md px-3 py-1.5 text-sm transition-colors",
                active
                  ? "bg-primary/10 font-medium text-primary"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
            >
              {t(key)}
            </Link>
          )
        })}
      </nav>
      <Outlet />
    </div>
  )
}

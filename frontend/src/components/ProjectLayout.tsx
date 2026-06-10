import { useQuery } from "@tanstack/react-query"
import { Link, Outlet, useLocation, useParams } from "react-router-dom"

import { Spinner } from "@/components/ui/spinner"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import { cn } from "@/lib/utils"

const SUBNAV: { seg: string; key: string }[] = [
  { seg: "", key: "proj.nav.overview" },
  { seg: "models", key: "proj.nav.models" },
  { seg: "boq", key: "proj.nav.boq" },
  { seg: "cost", key: "proj.nav.cost" },
  { seg: "procurement", key: "proj.nav.procurement" },
  { seg: "twin", key: "proj.nav.twin" },
  { seg: "ai", key: "proj.nav.ai" },
]

export function ProjectLayout() {
  const { projectId = "" } = useParams()
  const { pathname } = useLocation()
  const { t } = useI18n()
  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId),
  })

  const base = `/projects/${projectId}`
  const isActive = (seg: string) =>
    seg ? pathname.startsWith(`${base}/${seg}`) : pathname === base

  if (project.isLoading) return <Spinner />
  if (project.isError || !project.data)
    return <p className="text-destructive">{t("pd.notFound")}</p>

  return (
    <div className="space-y-5">
      <div>
        <Link to="/projects" className="text-sm text-muted-foreground hover:text-foreground">
          {t("pd.backToProjects")}
        </Link>
        <h1 className="mt-1 text-2xl font-bold">
          {project.data.name}{" "}
          <span className="font-normal text-muted-foreground">({project.data.code})</span>
        </h1>
      </div>
      <div className="flex flex-col gap-6 md:flex-row">
        <nav className="-mx-1 flex gap-1 overflow-x-auto px-1 md:mx-0 md:w-48 md:flex-col md:gap-0.5 md:overflow-visible md:px-0">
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
        <div className="min-w-0 flex-1">
          <Outlet />
        </div>
      </div>
    </div>
  )
}

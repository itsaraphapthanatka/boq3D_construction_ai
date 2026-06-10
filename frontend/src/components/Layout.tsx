import type { ComponentType, SVGProps } from "react"
import { Link, Outlet, useLocation } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/lib/auth"
import { type Lang, useI18n } from "@/lib/i18n"
import { useTheme } from "@/lib/theme"
import { cn } from "@/lib/utils"

type Icon = ComponentType<SVGProps<SVGSVGElement>>

const iconBase = {
  width: 18,
  height: 18,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.75,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
}

const IconLayers: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="m12 2 9 5-9 5-9-5 9-5Z" />
    <path d="m3 12 9 5 9-5" />
    <path d="m3 17 9 5 9-5" />
  </svg>
)
const IconTag: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="M3 3h7l11 11-7 7L3 10V3Z" />
    <circle cx="7" cy="7" r="1.4" />
  </svg>
)
const IconTruck: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="M3 6h11v9H3z" />
    <path d="M14 9h4l3 3v3h-7z" />
    <circle cx="7" cy="18" r="1.6" />
    <circle cx="17" cy="18" r="1.6" />
  </svg>
)
const IconBox: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="M21 8 12 3 3 8v8l9 5 9-5V8Z" />
    <path d="m3 8 9 5 9-5" />
    <path d="M12 13v8" />
  </svg>
)
const IconGrid: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <rect x="3" y="3" width="7" height="7" rx="1" />
    <rect x="14" y="3" width="7" height="7" rx="1" />
    <rect x="3" y="14" width="7" height="7" rx="1" />
    <rect x="14" y="14" width="7" height="7" rx="1" />
  </svg>
)
const IconWarehouse: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="M3 21V8l9-4 9 4v13" />
    <path d="M3 21h18" />
    <path d="M8 21v-6h8v6" />
  </svg>
)
const IconSun: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  </svg>
)
const IconMoon: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z" />
  </svg>
)

const IconChart: Icon = (p) => (
  <svg {...iconBase} {...p}>
    <path d="M3 3v18h18" />
    <path d="M7 15l3-4 3 2 4-6" />
  </svg>
)

type NavItem = { to: string; key: string; icon: Icon }

const DASHBOARD_ITEM: NavItem = { to: "/dashboard", key: "nav.dashboard", icon: IconChart }
const PROJECTS_ITEM: NavItem = { to: "/projects", key: "nav.projects", icon: IconLayers }

const GROUPS: { header: string; items: NavItem[] }[] = [
  {
    header: "group.commercial",
    items: [
      { to: "/rate-cards", key: "nav.rates", icon: IconTag },
      { to: "/suppliers", key: "nav.suppliers", icon: IconTruck },
    ],
  },
  {
    header: "group.inventory",
    items: [
      { to: "/inventory/stock", key: "inv.nav.stock", icon: IconBox },
      { to: "/inventory/items", key: "inv.nav.items", icon: IconGrid },
      { to: "/inventory/warehouses", key: "inv.nav.warehouses", icon: IconWarehouse },
    ],
  },
]

const FLAT_NAV: NavItem[] = [
  DASHBOARD_ITEM,
  PROJECTS_ITEM,
  ...GROUPS.flatMap((g) => g.items),
]

function isActive(pathname: string, to: string): boolean {
  return pathname === to || pathname.startsWith(`${to}/`)
}

function Brand() {
  const { t } = useI18n()
  return (
    <Link to="/projects" className="flex items-center gap-2.5">
      <span className="grid h-7 w-7 place-items-center rounded-md bg-primary text-sm font-bold text-primary-foreground">
        b
      </span>
      <span className="flex flex-col leading-none">
        <span className="text-sm font-semibold tracking-tight">boq3D</span>
        <span className="text-[11px] text-muted-foreground">{t("brand.subtitle")}</span>
      </span>
    </Link>
  )
}

function ThemeToggle() {
  const { theme, toggle } = useTheme()
  const { t } = useI18n()
  const Glyph = theme === "dark" ? IconSun : IconMoon
  const label = theme === "dark" ? t("shell.themeLight") : t("shell.themeDark")
  return (
    <Button variant="ghost" size="icon" onClick={toggle} aria-label={label} title={label}>
      <Glyph />
    </Button>
  )
}

function LanguageSwitcher() {
  const { lang, setLang } = useI18n()
  const opts: { code: Lang; label: string }[] = [
    { code: "en", label: "EN" },
    { code: "th", label: "ไทย" },
  ]
  return (
    <div className="inline-flex items-center rounded-md border border-border p-0.5">
      {opts.map(({ code, label }) => (
        <button
          key={code}
          type="button"
          onClick={() => setLang(code)}
          className={cn(
            "rounded px-2 py-0.5 text-xs font-medium transition-colors",
            lang === code
              ? "bg-primary text-primary-foreground"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {label}
        </button>
      ))}
    </div>
  )
}

export function Layout() {
  const { me, logout } = useAuth()
  const { pathname } = useLocation()
  const { t } = useI18n()

  const renderSideLink = ({ to, key, icon: Glyph }: NavItem) => {
    const active = isActive(pathname, to)
    return (
      <Link
        key={to}
        to={to}
        className={cn(
          "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
          active
            ? "bg-primary/10 font-medium text-primary"
            : "text-muted-foreground hover:bg-accent hover:text-foreground",
        )}
      >
        <Glyph className={active ? "text-primary" : "text-muted-foreground"} />
        {t(key)}
      </Link>
    )
  }

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-sidebar-border bg-sidebar md:flex">
        <div className="flex h-14 items-center px-4">
          <Brand />
        </div>
        <nav className="flex-1 space-y-4 px-3 py-3">
          <div className="space-y-0.5">
            {renderSideLink(DASHBOARD_ITEM)}
            {renderSideLink(PROJECTS_ITEM)}
          </div>
          {GROUPS.map((g) => (
            <div key={g.header} className="space-y-0.5">
              <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground/70">
                {t(g.header)}
              </p>
              {g.items.map(renderSideLink)}
            </div>
          ))}
        </nav>
        <div className="space-y-3 border-t border-sidebar-border p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">{t("shell.appearance")}</span>
            <ThemeToggle />
          </div>
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">{t("shell.language")}</span>
            <LanguageSwitcher />
          </div>
          <div className="flex items-center justify-between gap-2">
            {me ? (
              <Badge variant="secondary">{t(`role.${me.role}`)}</Badge>
            ) : (
              <span />
            )}
            <Button variant="outline" size="sm" onClick={logout}>
              {t("shell.signOut")}
            </Button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile top bar */}
        <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-border bg-background/95 px-4 py-2.5 backdrop-blur md:hidden">
          <Brand />
          <div className="flex items-center gap-1">
            <LanguageSwitcher />
            <ThemeToggle />
            <Button variant="outline" size="sm" onClick={logout}>
              {t("shell.signOut")}
            </Button>
          </div>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b border-border px-2 py-1.5 md:hidden">
          {FLAT_NAV.map(({ to, key }) => (
            <Link
              key={to}
              to={to}
              className={cn(
                "whitespace-nowrap rounded-md px-3 py-1.5 text-sm transition-colors",
                isActive(pathname, to)
                  ? "bg-primary/10 font-medium text-primary"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
            >
              {t(key)}
            </Link>
          ))}
        </nav>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-8 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

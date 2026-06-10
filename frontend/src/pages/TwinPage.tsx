import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Suspense, lazy, useMemo, useState } from "react"
import { useParams } from "react-router-dom"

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
import type {
  BaselinePoint,
  BaselinePointInput,
  IssueSeverity,
  ProgressSnapshot,
  Zone,
  ZoneStatus,
} from "@/types"

const IfcViewer = lazy(() =>
  import("@/components/IfcViewer").then((module) => ({ default: module.IfcViewer })),
)

const selectCls = "h-9 rounded-md border border-input bg-transparent px-3 text-sm"
const num = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 1 })

const STATUS_COLOR: Record<ZoneStatus, string> = {
  not_started: "#9ca3af",
  in_progress: "#f59e0b",
  complete: "#22c55e",
}
const LEGEND: { key: string; color: string }[] = [
  { key: "twin.zoneStatus.not_started", color: STATUS_COLOR.not_started },
  { key: "twin.zoneStatus.in_progress", color: STATUS_COLOR.in_progress },
  { key: "twin.zoneStatus.complete", color: STATUS_COLOR.complete },
  { key: "twin.legend.openIssue", color: "#dc2626" },
]

const severityVariant: Record<IssueSeverity, "default" | "secondary" | "destructive"> = {
  low: "secondary",
  medium: "default",
  high: "destructive",
  critical: "destructive",
}
const SEVERITIES: IssueSeverity[] = ["low", "medium", "high", "critical"]

// Planned-vs-actual S-curve on a shared real-date x-axis so the two series line up in time.
function SCurve({ actual, planned }: { actual: ProgressSnapshot[]; planned: BaselinePoint[] }) {
  const { t } = useI18n()
  const W = 640
  const H = 200
  const padL = 32
  const padR = 12
  const padT = 12
  const padB = 28
  const innerW = W - padL - padR
  const innerH = H - padT - padB
  const actualSorted = [...actual].sort((a, b) => a.captured_on.localeCompare(b.captured_on))
  const plannedSorted = [...planned].sort((a, b) => a.planned_on.localeCompare(b.planned_on))
  const times = [
    ...actualSorted.map((d) => Date.parse(d.captured_on)),
    ...plannedSorted.map((p) => Date.parse(p.planned_on)),
  ]
  const minT = Math.min(...times)
  const maxT = Math.max(...times)
  const span = maxT - minT
  const x = (tm: number) => padL + (span <= 0 ? innerW / 2 : ((tm - minT) / span) * innerW)
  const y = (v: number) => padT + innerH - (Math.max(0, Math.min(100, v)) / 100) * innerH
  const fmt = (tm: number) => new Date(tm).toISOString().slice(5, 10)

  const actualXY = actualSorted.map((d) => ({
    x: x(Date.parse(d.captured_on)),
    y: y(d.overall_progress),
    key: d.id,
  }))
  const plannedXY = plannedSorted.map((p) => ({
    x: x(Date.parse(p.planned_on)),
    y: y(p.planned_pct),
    key: p.id,
  }))
  const poly = (xy: { x: number; y: number }[]) =>
    xy.length ? `M ${xy.map((p) => `${p.x},${p.y}`).join(" L ")}` : ""
  const area = actualXY.length
    ? `M ${actualXY[0].x},${y(0)} L ${actualXY.map((p) => `${p.x},${p.y}`).join(" L ")} L ${
        actualXY[actualXY.length - 1].x
      },${y(0)} Z`
    : ""
  const labelTimes = Array.from(
    new Set([
      minT,
      maxT,
      ...(actualSorted.length <= 8 ? actualSorted.map((d) => Date.parse(d.captured_on)) : []),
    ]),
  ).filter((tm) => Number.isFinite(tm))

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={t("twin.scurve.aria")}>
      {[0, 50, 100].map((g) => (
        <g key={g}>
          <line
            x1={padL}
            x2={W - padR}
            y1={y(g)}
            y2={y(g)}
            className="stroke-border"
            strokeWidth={1}
          />
          <text x={padL - 6} y={y(g) + 3} textAnchor="end" className="fill-muted-foreground text-[10px]">
            {g}
          </text>
        </g>
      ))}
      {area ? <path d={area} className="fill-blue-500/10" /> : null}
      {plannedXY.length ? (
        <path
          d={poly(plannedXY)}
          fill="none"
          className="stroke-indigo-400"
          strokeWidth={2}
          strokeDasharray="5 4"
        />
      ) : null}
      {actualXY.length ? (
        <path d={poly(actualXY)} fill="none" className="stroke-blue-500" strokeWidth={2} />
      ) : null}
      {plannedXY.map((p) => (
        <circle key={`p-${p.key}`} cx={p.x} cy={p.y} r={2.5} className="fill-indigo-400" />
      ))}
      {actualXY.map((p) => (
        <circle key={`a-${p.key}`} cx={p.x} cy={p.y} r={3} className="fill-blue-500" />
      ))}
      {labelTimes.map((tm) => (
        <text
          key={`x-${tm}`}
          x={x(tm)}
          y={H - padB + 14}
          textAnchor="middle"
          className="fill-muted-foreground text-[10px]"
        >
          {fmt(tm)}
        </text>
      ))}
    </svg>
  )
}

function ProgressBar({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(100, value))
  const color = pct >= 100 ? "bg-emerald-500" : pct > 0 ? "bg-blue-500" : "bg-muted-foreground/30"
  return (
    <div className="h-2 w-full rounded-full bg-muted">
      <div className={`h-2 rounded-full ${color}`} style={{ width: `${pct}%` }} />
    </div>
  )
}

export function TwinPage() {
  const { t } = useI18n()
  const { projectId = "" } = useParams<{ projectId: string }>()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"

  const zones = useQuery({ queryKey: ["zones", projectId], queryFn: () => api.listZones(projectId) })
  const issues = useQuery({
    queryKey: ["twin-issues", projectId],
    queryFn: () => api.listTwinIssues(projectId),
  })
  const summary = useQuery({
    queryKey: ["twin-summary", projectId],
    queryFn: () => api.twinSummary(projectId),
  })
  const earnedValue = useQuery({
    queryKey: ["twin-earned-value", projectId],
    queryFn: () => api.twinEarnedValue(projectId),
  })
  const heatmap = useQuery({
    queryKey: ["twin-heatmap", projectId],
    queryFn: () => api.twinHeatmap(projectId),
  })

  const snapshots = useQuery({
    queryKey: ["twin-snapshots", projectId],
    queryFn: () => api.listSnapshots(projectId),
  })
  const baseline = useQuery({
    queryKey: ["twin-baseline", projectId],
    queryFn: () => api.twinBaseline(projectId),
  })

  const colorByGuid = useMemo(() => {
    const map: Record<string, string> = {}
    for (const e of heatmap.data?.elements ?? []) map[e.guid] = STATUS_COLOR[e.status]
    return map
  }, [heatmap.data])
  const issueGuids = useMemo(() => heatmap.data?.issue_guids ?? [], [heatmap.data])

  const [draft, setDraft] = useState<Record<string, string>>({})
  const [iTitle, setITitle] = useState("")
  const [iDesc, setIDesc] = useState("")
  const [iSeverity, setISeverity] = useState<IssueSeverity>("medium")
  const [iZone, setIZone] = useState("")
  const [iGuid, setIGuid] = useState("")
  const [iErr, setIErr] = useState<string | null>(null)
  const [bDate, setBDate] = useState("")
  const [bPct, setBPct] = useState("")
  const [bErr, setBErr] = useState<string | null>(null)

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["zones", projectId] })
    void queryClient.invalidateQueries({ queryKey: ["twin-issues", projectId] })
    void queryClient.invalidateQueries({ queryKey: ["twin-summary", projectId] })
    void queryClient.invalidateQueries({ queryKey: ["twin-heatmap", projectId] })
  }

  const sync = useMutation({
    mutationFn: () => api.syncZones(projectId),
    onSuccess: invalidateAll,
  })
  const capture = useMutation({
    mutationFn: () => api.captureSnapshot(projectId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["twin-snapshots", projectId] }),
  })
  const setProgress = useMutation({
    mutationFn: ({ zoneId, value }: { zoneId: string; value: number }) =>
      api.updateZoneProgress(projectId, zoneId, value),
    onSuccess: invalidateAll,
  })
  const createIssue = useMutation({
    mutationFn: () =>
      api.createTwinIssue(projectId, {
        title: iTitle,
        description: iDesc,
        severity: iSeverity,
        zone_id: iZone || undefined,
        element_guid: iGuid || undefined,
      }),
    onSuccess: () => {
      setITitle("")
      setIDesc("")
      setIGuid("")
      setIZone("")
      setISeverity("medium")
      setIErr(null)
      invalidateAll()
    },
    onError: (e) => setIErr(e instanceof Error ? e.message : t("twin.issue.raiseFailed")),
  })
  const toggleIssue = useMutation({
    mutationFn: ({ id, close }: { id: string; close: boolean }) =>
      api.updateTwinIssue(projectId, id, { status: close ? "closed" : "open" }),
    onSuccess: invalidateAll,
  })
  // Baseline is a full-replace resource: every add/remove PUTs the complete desired list, then
  // re-derives PV/SV/SPI in the EV card.
  const saveBaseline = useMutation({
    mutationFn: (points: BaselinePointInput[]) => api.setTwinBaseline(projectId, points),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["twin-baseline", projectId] })
      void queryClient.invalidateQueries({ queryKey: ["twin-earned-value", projectId] })
    },
  })
  const baselineInputs = (): BaselinePointInput[] =>
    (baseline.data ?? []).map((p) => ({ planned_on: p.planned_on, planned_pct: p.planned_pct }))
  const addBaselinePoint = () => {
    const pct = Number(bPct)
    if (!bDate || bPct === "" || Number.isNaN(pct) || pct < 0 || pct > 100) {
      setBErr(t("twin.baseline.invalid"))
      return
    }
    const next = [...baselineInputs(), { planned_on: bDate, planned_pct: pct }].sort((a, b) =>
      a.planned_on.localeCompare(b.planned_on),
    )
    saveBaseline.mutate(next, {
      onSuccess: () => {
        setBDate("")
        setBPct("")
        setBErr(null)
      },
    })
  }
  const removeBaselinePoint = (id: string) => {
    saveBaseline.mutate(
      (baseline.data ?? [])
        .filter((p) => p.id !== id)
        .map((p) => ({ planned_on: p.planned_on, planned_pct: p.planned_pct })),
    )
  }

  const draftFor = (z: Zone) =>
    draft[z.id] ?? (z.progress_percent === 0 ? "" : String(z.progress_percent))

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">{t("twin.title")}</h1>
          <p className="text-sm text-muted-foreground">{t("twin.subtitle")}</p>
        </div>
        {canEdit ? (
          <Button variant="outline" disabled={sync.isPending} onClick={() => sync.mutate()}>
            {sync.isPending ? t("twin.syncing") : t("twin.syncZones")}
          </Button>
        ) : null}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.status.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {summary.isLoading ? (
            <Spinner />
          ) : summary.data ? (
            <div className="flex flex-wrap items-center gap-8">
              <div>
                <div className="text-3xl font-bold tabular-nums">
                  {num(summary.data.overall_progress)}%
                </div>
                <div className="text-sm text-muted-foreground">{t("twin.status.overallComplete")}</div>
              </div>
              <div>
                <div className="text-3xl font-bold tabular-nums">{summary.data.zone_count}</div>
                <div className="text-sm text-muted-foreground">{t("twin.status.zones")}</div>
              </div>
              <div>
                <div className="text-3xl font-bold tabular-nums">
                  {summary.data.open_issue_count}
                </div>
                <div className="text-sm text-muted-foreground">{t("twin.status.openIssues")}</div>
              </div>
              <div className="flex flex-wrap gap-2">
                {SEVERITIES.filter((s) => (summary.data.open_by_severity[s] ?? 0) > 0).map((s) => (
                  <Badge key={s} variant={severityVariant[s]}>
                    {t(`twin.sev.${s}`)}: {summary.data.open_by_severity[s]}
                  </Badge>
                ))}
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.ev.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {earnedValue.isLoading ? (
            <Spinner />
          ) : earnedValue.data ? (
            <>
              <div className="flex flex-wrap items-center gap-8">
                <div>
                  <div className="text-3xl font-bold tabular-nums">
                    {num(earnedValue.data.earned_value)} {earnedValue.data.currency}
                  </div>
                  <div className="text-sm text-muted-foreground">{t("twin.ev.ev")}</div>
                </div>
                {(baseline.data?.length ?? 0) > 0 ? (
                  <div>
                    <div className="text-3xl font-bold tabular-nums">
                      {num(earnedValue.data.planned_value)} {earnedValue.data.currency}
                    </div>
                    <div className="text-sm text-muted-foreground">{t("twin.ev.pv")}</div>
                  </div>
                ) : null}
                <div>
                  <div className="text-3xl font-bold tabular-nums">
                    {num(earnedValue.data.actual_cost)} {earnedValue.data.currency}
                  </div>
                  <div className="text-sm text-muted-foreground">{t("twin.ev.ac")}</div>
                </div>
                <div>
                  <div
                    className={`text-3xl font-bold tabular-nums ${
                      earnedValue.data.cost_variance < 0 ? "text-destructive" : ""
                    }`}
                  >
                    {num(earnedValue.data.cost_variance)} {earnedValue.data.currency}
                  </div>
                  <div className="text-sm text-muted-foreground">{t("twin.ev.cv")}</div>
                </div>
                <div>
                  <div
                    className={`text-3xl font-bold tabular-nums ${
                      earnedValue.data.cpi != null && earnedValue.data.cpi < 1
                        ? "text-destructive"
                        : ""
                    }`}
                  >
                    {earnedValue.data.cpi != null ? num(earnedValue.data.cpi) : t("common.none")}
                  </div>
                  <div className="text-sm text-muted-foreground">{t("twin.ev.cpi")}</div>
                </div>
                {(baseline.data?.length ?? 0) > 0 ? (
                  <>
                    <div>
                      <div
                        className={`text-3xl font-bold tabular-nums ${
                          earnedValue.data.schedule_variance < 0 ? "text-destructive" : ""
                        }`}
                      >
                        {num(earnedValue.data.schedule_variance)} {earnedValue.data.currency}
                      </div>
                      <div className="text-sm text-muted-foreground">{t("twin.ev.sv")}</div>
                    </div>
                    <div>
                      <div
                        className={`text-3xl font-bold tabular-nums ${
                          earnedValue.data.spi != null && earnedValue.data.spi < 1
                            ? "text-destructive"
                            : ""
                        }`}
                      >
                        {earnedValue.data.spi != null
                          ? num(earnedValue.data.spi)
                          : t("common.none")}
                      </div>
                      <div className="text-sm text-muted-foreground">{t("twin.ev.spi")}</div>
                    </div>
                  </>
                ) : null}
              </div>
              <p className="mt-3 text-xs text-muted-foreground">
                {t("twin.ev.hint", {
                  progress: num(earnedValue.data.overall_progress),
                  budget: `${num(earnedValue.data.budget)} ${earnedValue.data.currency}`,
                })}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {(baseline.data?.length ?? 0) > 0
                  ? t("twin.ev.scheduleHint", {
                      planned: num(earnedValue.data.planned_progress),
                    })
                  : t("twin.ev.noBaselineHint")}
              </p>
            </>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.heatmap.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {heatmap.isLoading ? (
            <Spinner />
          ) : heatmap.data?.model_version_id ? (
            <>
              <div className="flex flex-wrap gap-4 text-xs">
                {LEGEND.map((l) => (
                  <span key={l.key} className="flex items-center gap-1.5">
                    <span
                      className="inline-block h-3 w-3 rounded-sm"
                      style={{ backgroundColor: l.color }}
                    />
                    {t(l.key)}
                  </span>
                ))}
              </div>
              <Suspense fallback={<Spinner />}>
                <IfcViewer
                  modelId={heatmap.data.model_version_id}
                  colorByGuid={colorByGuid}
                  issueGuids={issueGuids}
                />
              </Suspense>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">{t("twin.heatmap.empty")}</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.scurve.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {canEdit ? (
            <div className="flex justify-end">
              <Button
                size="sm"
                variant="outline"
                disabled={capture.isPending}
                onClick={() => capture.mutate()}
              >
                {capture.isPending ? t("twin.capturing") : t("twin.captureSnapshot")}
              </Button>
            </div>
          ) : null}
          {snapshots.isLoading || baseline.isLoading ? (
            <Spinner />
          ) : (snapshots.data?.length ?? 0) > 0 || (baseline.data?.length ?? 0) > 0 ? (
            <>
              <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-0 w-4 border-t-2 border-blue-500 align-middle" />
                  {t("twin.scurve.actual")}
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-0 w-4 border-t-2 border-dashed border-indigo-400 align-middle" />
                  {t("twin.scurve.planned")}
                </span>
              </div>
              <SCurve actual={snapshots.data ?? []} planned={baseline.data ?? []} />
              {(snapshots.data?.length ?? 0) === 1 ? (
                <p className="text-xs text-muted-foreground">{t("twin.scurve.oneHint")}</p>
              ) : null}
            </>
          ) : (
            <p className="text-sm text-muted-foreground">
              {t("twin.scurve.empty")} {canEdit ? t("twin.scurve.emptyHint") : ""}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.baseline.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">{t("twin.baseline.subtitle")}</p>
          {canEdit ? (
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="b-date">{t("twin.baseline.colDate")}</Label>
                <Input
                  id="b-date"
                  type="date"
                  className="w-44"
                  value={bDate}
                  onChange={(e) => setBDate(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="b-pct">{t("twin.baseline.colPct")}</Label>
                <Input
                  id="b-pct"
                  type="number"
                  className="w-28"
                  value={bPct}
                  onChange={(e) => setBPct(e.target.value)}
                  placeholder="0–100"
                />
              </div>
              <Button disabled={saveBaseline.isPending} onClick={addBaselinePoint}>
                {saveBaseline.isPending ? t("twin.baseline.adding") : t("twin.baseline.add")}
              </Button>
            </div>
          ) : null}
          {bErr ? <p className="text-sm text-destructive">{bErr}</p> : null}
          {baseline.isLoading ? (
            <Spinner />
          ) : baseline.data && baseline.data.length > 0 ? (
            <Table>
              <THead>
                <TR>
                  <TH>{t("twin.baseline.colDate")}</TH>
                  <TH className="text-right">{t("twin.baseline.colPct")}</TH>
                  {canEdit ? <TH /> : null}
                </TR>
              </THead>
              <TBody>
                {baseline.data.map((p) => (
                  <TR key={p.id}>
                    <TD className="font-medium tabular-nums">{p.planned_on}</TD>
                    <TD className="text-right tabular-nums">{num(p.planned_pct)}%</TD>
                    {canEdit ? (
                      <TD className="text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={saveBaseline.isPending}
                          onClick={() => removeBaselinePoint(p.id)}
                        >
                          {t("twin.baseline.remove")}
                        </Button>
                      </TD>
                    ) : null}
                  </TR>
                ))}
              </TBody>
            </Table>
          ) : (
            <p className="text-sm text-muted-foreground">
              {canEdit ? t("twin.baseline.empty") : t("twin.baseline.emptyView")}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.zones.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          {zones.isLoading ? (
            <Spinner />
          ) : zones.data && zones.data.length > 0 ? (
            <Table>
              <THead>
                <TR>
                  <TH>{t("twin.zone")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH className="w-1/3">{t("twin.progress")}</TH>
                  <TH className="text-right">%</TH>
                  {canEdit ? <TH className="text-right">{t("twin.setPercent")}</TH> : null}
                </TR>
              </THead>
              <TBody>
                {zones.data.map((z) => (
                  <TR key={z.id}>
                    <TD className="font-medium">{z.name}</TD>
                    <TD>
                      <Badge variant={z.status === "complete" ? "default" : "secondary"}>
                        {t(`twin.zoneStatus.${z.status}`)}
                      </Badge>
                    </TD>
                    <TD>
                      <ProgressBar value={z.progress_percent} />
                    </TD>
                    <TD className="text-right tabular-nums">{num(z.progress_percent)}</TD>
                    {canEdit ? (
                      <TD className="text-right">
                        <div className="flex items-center justify-end gap-2">
                          <Input
                            type="number"
                            className="w-20"
                            value={draftFor(z)}
                            onChange={(e) => setDraft((d) => ({ ...d, [z.id]: e.target.value }))}
                          />
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={setProgress.isPending}
                            onClick={() =>
                              setProgress.mutate({
                                zoneId: z.id,
                                value: Number(draftFor(z)) || 0,
                              })
                            }
                          >
                            {t("action.save")}
                          </Button>
                        </div>
                      </TD>
                    ) : null}
                  </TR>
                ))}
              </TBody>
            </Table>
          ) : (
            <p className="text-sm text-muted-foreground">
              {t("twin.zones.empty")}{" "}
              {canEdit ? t("twin.zones.emptyEdit") : t("twin.zones.emptyView")}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("twin.issues.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="i-title">{t("twin.issue.titleLabel")}</Label>
                  <Input
                    id="i-title"
                    className="w-56"
                    value={iTitle}
                    onChange={(e) => setITitle(e.target.value)}
                    placeholder={t("twin.issue.titlePlaceholder")}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="i-zone">{t("twin.zone")}</Label>
                  <select
                    id="i-zone"
                    className={`${selectCls} w-44`}
                    value={iZone}
                    onChange={(e) => setIZone(e.target.value)}
                  >
                    <option value="">{t("twin.issue.noZone")}</option>
                    {zones.data?.map((z) => (
                      <option key={z.id} value={z.id}>
                        {z.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="i-sev">{t("field.severity")}</Label>
                  <select
                    id="i-sev"
                    className={`${selectCls} capitalize`}
                    value={iSeverity}
                    onChange={(e) => setISeverity(e.target.value as IssueSeverity)}
                  >
                    {SEVERITIES.map((s) => (
                      <option key={s} value={s}>
                        {t(`twin.sev.${s}`)}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="i-guid">{t("twin.issue.elementGuid")}</Label>
                  <Input
                    id="i-guid"
                    className="w-44"
                    value={iGuid}
                    onChange={(e) => setIGuid(e.target.value)}
                    placeholder={t("common.optional")}
                  />
                </div>
                <Button disabled={!iTitle || createIssue.isPending} onClick={() => createIssue.mutate()}>
                  {createIssue.isPending ? t("twin.issue.raising") : t("twin.issue.raise")}
                </Button>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="i-desc">{t("common.description")}</Label>
                <Input
                  id="i-desc"
                  className="w-full max-w-2xl"
                  value={iDesc}
                  onChange={(e) => setIDesc(e.target.value)}
                  placeholder={t("twin.issue.descPlaceholder")}
                />
              </div>
              {iErr ? <p className="text-sm text-destructive">{iErr}</p> : null}
            </div>
          ) : null}
          {issues.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("twin.issue.col")}</TH>
                  <TH>{t("twin.zone")}</TH>
                  <TH>{t("field.severity")}</TH>
                  <TH>{t("field.status")}</TH>
                  {canEdit ? <TH /> : null}
                </TR>
              </THead>
              <TBody>
                {issues.data?.map((i) => (
                  <TR key={i.id}>
                    <TD className="font-medium">
                      {i.title}
                      {i.element_guid ? (
                        <span className="ml-2 font-mono text-xs text-muted-foreground">
                          {i.element_guid}
                        </span>
                      ) : null}
                    </TD>
                    <TD>{i.zone_name ?? t("common.none")}</TD>
                    <TD>
                      <Badge variant={severityVariant[i.severity]}>{t(`twin.sev.${i.severity}`)}</Badge>
                    </TD>
                    <TD>
                      <Badge variant={i.status === "closed" ? "outline" : "secondary"}>
                        {t(`twin.issueStatus.${i.status}`)}
                      </Badge>
                    </TD>
                    {canEdit ? (
                      <TD className="text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={toggleIssue.isPending}
                          onClick={() =>
                            toggleIssue.mutate({ id: i.id, close: i.status !== "closed" })
                          }
                        >
                          {i.status === "closed" ? t("twin.issue.reopen") : t("twin.issue.close")}
                        </Button>
                      </TD>
                    ) : null}
                  </TR>
                ))}
                {issues.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={canEdit ? 5 : 4} className="text-muted-foreground">
                      {t("twin.issues.empty")}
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

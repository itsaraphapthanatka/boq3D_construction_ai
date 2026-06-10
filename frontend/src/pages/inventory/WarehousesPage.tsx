import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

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
import type { Warehouse } from "@/types"

export function InventoryWarehousesPage() {
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"

  const [wCode, setWCode] = useState("")
  const [wName, setWName] = useState("")
  const [wErr, setWErr] = useState<string | null>(null)

  const warehouses = useQuery({ queryKey: ["warehouses"], queryFn: api.listWarehouses })

  const createWh = useMutation({
    mutationFn: () => api.createWarehouse({ code: wCode, name: wName }),
    onSuccess: () => {
      setWCode("")
      setWName("")
      setWErr(null)
      void queryClient.invalidateQueries({ queryKey: ["warehouses"] })
    },
    onError: (e) => setWErr(e instanceof Error ? e.message : t("inv.createFailed")),
  })
  const toggleWh = useMutation({
    mutationFn: (w: Warehouse) =>
      api.updateWarehouse(w.id, { status: w.status === "active" ? "archived" : "active" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["warehouses"] }),
  })

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">{t("inv.nav.warehouses")}</h1>

      <Card>
        <CardHeader>
          <CardTitle>{t("inv.warehouses.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="w-code">{t("field.code")}</Label>
                  <Input
                    id="w-code"
                    className="w-32"
                    value={wCode}
                    onChange={(e) => setWCode(e.target.value)}
                    placeholder="WH-MAIN"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="w-name">{t("field.name")}</Label>
                  <Input
                    id="w-name"
                    className="w-56"
                    value={wName}
                    onChange={(e) => setWName(e.target.value)}
                    placeholder={t("inv.warehouses.namePlaceholder")}
                  />
                </div>
                <Button
                  disabled={!wCode || !wName || createWh.isPending}
                  onClick={() => createWh.mutate()}
                >
                  {createWh.isPending ? t("inv.creating") : t("inv.addWarehouse")}
                </Button>
              </div>
              {wErr ? <p className="text-sm text-destructive">{wErr}</p> : null}
            </div>
          ) : null}
          {warehouses.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.code")}</TH>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH />
                </TR>
              </THead>
              <TBody>
                {warehouses.data?.map((w) => (
                  <TR key={w.id}>
                    <TD className="font-medium">{w.code}</TD>
                    <TD>{w.name}</TD>
                    <TD>
                      <Badge variant={w.status === "active" ? "default" : "secondary"}>
                        {w.status === "active" ? t("status.active") : t("status.archived")}
                      </Badge>
                    </TD>
                    <TD className="text-right">
                      {canEdit ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={toggleWh.isPending}
                          onClick={() => toggleWh.mutate(w)}
                        >
                          {w.status === "active" ? t("action.archive") : t("action.activate")}
                        </Button>
                      ) : null}
                    </TD>
                  </TR>
                ))}
                {warehouses.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-muted-foreground">
                      {t("inv.warehouses.empty")}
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

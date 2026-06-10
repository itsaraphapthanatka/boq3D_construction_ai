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
import type { InventoryItem } from "@/types"

export function InventoryItemsPage() {
  const { t } = useI18n()
  const { me } = useAuth()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"

  const [iCode, setICode] = useState("")
  const [iName, setIName] = useState("")
  const [iUnit, setIUnit] = useState("")
  const [iErr, setIErr] = useState<string | null>(null)

  const items = useQuery({ queryKey: ["inventory-items"], queryFn: api.listInventoryItems })

  const createItem = useMutation({
    mutationFn: () => api.createInventoryItem({ code: iCode, name: iName, unit: iUnit }),
    onSuccess: () => {
      setICode("")
      setIName("")
      setIUnit("")
      setIErr(null)
      void queryClient.invalidateQueries({ queryKey: ["inventory-items"] })
    },
    onError: (e) => setIErr(e instanceof Error ? e.message : t("inv.createFailed")),
  })
  const toggleItem = useMutation({
    mutationFn: (it: InventoryItem) =>
      api.updateInventoryItem(it.id, { status: it.status === "active" ? "archived" : "active" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["inventory-items"] }),
  })

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">{t("inv.nav.items")}</h1>

      <Card>
        <CardHeader>
          <CardTitle>{t("inv.items.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="i-code">{t("field.code")}</Label>
                  <Input
                    id="i-code"
                    className="w-32"
                    value={iCode}
                    onChange={(e) => setICode(e.target.value)}
                    placeholder="CEM-OPC"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="i-name">{t("field.name")}</Label>
                  <Input
                    id="i-name"
                    className="w-56"
                    value={iName}
                    onChange={(e) => setIName(e.target.value)}
                    placeholder={t("inv.items.namePlaceholder")}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="i-unit">{t("common.unit")}</Label>
                  <Input
                    id="i-unit"
                    className="w-24"
                    value={iUnit}
                    onChange={(e) => setIUnit(e.target.value)}
                    placeholder={t("inv.items.unitPlaceholder")}
                  />
                </div>
                <Button
                  disabled={!iCode || !iName || !iUnit || createItem.isPending}
                  onClick={() => createItem.mutate()}
                >
                  {createItem.isPending ? t("inv.creating") : t("inv.addItem")}
                </Button>
              </div>
              {iErr ? <p className="text-sm text-destructive">{iErr}</p> : null}
            </div>
          ) : null}
          {items.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.code")}</TH>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("common.unit")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH />
                </TR>
              </THead>
              <TBody>
                {items.data?.map((it) => (
                  <TR key={it.id}>
                    <TD className="font-medium">{it.code}</TD>
                    <TD>{it.name}</TD>
                    <TD>{it.unit}</TD>
                    <TD>
                      <Badge variant={it.status === "active" ? "default" : "secondary"}>
                        {it.status === "active" ? t("status.active") : t("status.archived")}
                      </Badge>
                    </TD>
                    <TD className="text-right">
                      {canEdit ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={toggleItem.isPending}
                          onClick={() => toggleItem.mutate(it)}
                        >
                          {it.status === "active" ? t("action.archive") : t("action.activate")}
                        </Button>
                      ) : null}
                    </TD>
                  </TR>
                ))}
                {items.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={5} className="text-muted-foreground">
                      {t("inv.items.empty")}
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

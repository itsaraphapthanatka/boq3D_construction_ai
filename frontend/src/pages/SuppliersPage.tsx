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
import type { Supplier } from "@/types"

export function SuppliersPage() {
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"
  const [code, setCode] = useState("")
  const [name, setName] = useState("")
  const [email, setEmail] = useState("")
  const [phone, setPhone] = useState("")
  const [err, setErr] = useState<string | null>(null)

  const suppliers = useQuery({ queryKey: ["suppliers"], queryFn: api.listSuppliers })
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["suppliers"] })

  const create = useMutation({
    mutationFn: () =>
      api.createSupplier({
        code,
        name,
        contact_email: email || null,
        contact_phone: phone || null,
      }),
    onSuccess: () => {
      setCode("")
      setName("")
      setEmail("")
      setPhone("")
      setErr(null)
      void invalidate()
    },
    onError: (e) => setErr(e instanceof Error ? e.message : t("sup.createFailed")),
  })

  const toggle = useMutation({
    mutationFn: (s: Supplier) =>
      api.updateSupplier(s.id, { status: s.status === "active" ? "archived" : "active" }),
    onSuccess: () => void invalidate(),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{t("sup.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("sup.subtitle")}</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{t("sup.master.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {canEdit ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-end gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="sp-code">{t("field.code")}</Label>
                  <Input
                    id="sp-code"
                    className="w-32"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    placeholder="ACME"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="sp-name">{t("field.name")}</Label>
                  <Input
                    id="sp-name"
                    className="w-48"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Acme Co., Ltd."
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="sp-email">{t("sup.field.email")}</Label>
                  <Input
                    id="sp-email"
                    className="w-48"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="sales@acme.test"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="sp-phone">{t("sup.field.phone")}</Label>
                  <Input
                    id="sp-phone"
                    className="w-36"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+66…"
                  />
                </div>
                <Button disabled={!code || !name || create.isPending} onClick={() => create.mutate()}>
                  {create.isPending ? t("sup.creating") : t("action.create")}
                </Button>
              </div>
              {err ? <p className="text-sm text-destructive">{err}</p> : null}
            </div>
          ) : null}
          {suppliers.isLoading ? (
            <Spinner />
          ) : (
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.code")}</TH>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("sup.field.email")}</TH>
                  <TH>{t("sup.field.phone")}</TH>
                  <TH>{t("field.status")}</TH>
                  <TH />
                </TR>
              </THead>
              <TBody>
                {suppliers.data?.map((s) => (
                  <TR key={s.id}>
                    <TD className="font-medium">{s.code}</TD>
                    <TD>{s.name}</TD>
                    <TD>{s.contact_email ?? "—"}</TD>
                    <TD>{s.contact_phone ?? "—"}</TD>
                    <TD>
                      <Badge variant={s.status === "active" ? "default" : "secondary"}>
                        {t(`sup.status.${s.status}`)}
                      </Badge>
                    </TD>
                    <TD className="text-right">
                      {canEdit ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={toggle.isPending}
                          onClick={() => toggle.mutate(s)}
                        >
                          {s.status === "active" ? t("action.archive") : t("action.activate")}
                        </Button>
                      ) : null}
                    </TD>
                  </TR>
                ))}
                {suppliers.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={6} className="text-muted-foreground">
                      {t("sup.empty")}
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

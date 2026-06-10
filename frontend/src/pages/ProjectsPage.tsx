import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type FormEvent, useState } from "react"
import { Link } from "react-router-dom"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Spinner } from "@/components/ui/spinner"
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { useI18n } from "@/lib/i18n"

export function ProjectsPage() {
  const { me } = useAuth()
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const projects = useQuery({ queryKey: ["projects"], queryFn: api.listProjects })
  const [code, setCode] = useState("")
  const [name, setName] = useState("")
  const [currency, setCurrency] = useState("USD")
  const [error, setError] = useState<string | null>(null)
  const canEdit = me?.role === "admin" || me?.role === "commercial_lead"

  const create = useMutation({
    mutationFn: () => api.createProject({ code, name, currency: currency.toUpperCase() }),
    onSuccess: () => {
      setCode("")
      setName("")
      setError(null)
      void queryClient.invalidateQueries({ queryKey: ["projects"] })
    },
    onError: (err) => setError(err instanceof Error ? err.message : t("projects.createFailed")),
  })

  function onCreate(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">{t("projects.title")}</h1>

      {canEdit ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("projects.new")}</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={onCreate} className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="code">{t("field.code")}</Label>
                <Input id="code" value={code} onChange={(e) => setCode(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="name">{t("field.name")}</Label>
                <Input id="name" value={name} onChange={(e) => setName(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="currency">{t("field.currency")}</Label>
                <Input
                  id="currency"
                  value={currency}
                  maxLength={3}
                  className="w-20"
                  onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                  required
                />
              </div>
              <Button type="submit" disabled={create.isPending}>
                {t("projects.create")}
              </Button>
              {error ? <p className="text-sm text-destructive">{error}</p> : null}
            </form>
          </CardContent>
        </Card>
      ) : null}

      {projects.isLoading ? (
        <Spinner />
      ) : projects.isError ? (
        <p className="text-destructive">{t("projects.loadFailed")}</p>
      ) : (
        <Card>
          <CardContent className="pt-6">
            <Table>
              <THead>
                <TR>
                  <TH>{t("field.code")}</TH>
                  <TH>{t("field.name")}</TH>
                  <TH>{t("field.currency")}</TH>
                  <TH>{t("field.status")}</TH>
                </TR>
              </THead>
              <TBody>
                {projects.data?.map((project) => (
                  <TR key={project.id}>
                    <TD>
                      <Link className="font-medium underline" to={`/projects/${project.id}`}>
                        {project.code}
                      </Link>
                    </TD>
                    <TD>{project.name}</TD>
                    <TD>{project.currency}</TD>
                    <TD>{t(`status.${project.status}`)}</TD>
                  </TR>
                ))}
                {projects.data?.length === 0 ? (
                  <TR>
                    <TD colSpan={4} className="text-muted-foreground">
                      {t("projects.empty")}
                    </TD>
                  </TR>
                ) : null}
              </TBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

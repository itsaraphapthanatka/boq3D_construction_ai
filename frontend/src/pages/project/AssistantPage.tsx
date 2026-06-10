import { useMutation, useQuery } from "@tanstack/react-query"
import { useState } from "react"
import { useParams } from "react-router-dom"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"

export function ProjectAssistantPage() {
  const { projectId = "" } = useParams()
  const { t } = useI18n()

  const assistantStatus = useQuery({
    queryKey: ["assistant-status", projectId],
    queryFn: () => api.assistantStatus(projectId),
  })
  const [question, setQuestion] = useState("")
  const [answer, setAnswer] = useState<string | null>(null)
  const [askErr, setAskErr] = useState<string | null>(null)
  const ask = useMutation({
    mutationFn: () => api.assistantAsk(projectId, question),
    onSuccess: (res) => {
      setAnswer(res.answer)
      setAskErr(null)
    },
    onError: (e) => setAskErr(e instanceof Error ? e.message : t("pd.assistant.error")),
  })

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pd.assistant.title")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {assistantStatus.data && !assistantStatus.data.configured ? (
            <p className="text-sm text-muted-foreground">
              {t("pd.assistant.notConfigured.before")}
              <code>BOQ_LLM_API_KEY</code>
              {t("pd.assistant.notConfigured.after", {
                provider: assistantStatus.data.provider,
              })}
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-end gap-3">
                <div className="flex-1 space-y-1.5">
                  <Label htmlFor="ask-q">{t("pd.assistant.askLabel")}</Label>
                  <Input
                    id="ask-q"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder={t("pd.assistant.askPlaceholder")}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && question && !ask.isPending) ask.mutate()
                    }}
                  />
                </div>
                <Button disabled={!question || ask.isPending} onClick={() => ask.mutate()}>
                  {ask.isPending ? t("pd.assistant.thinking") : t("pd.assistant.ask")}
                </Button>
              </div>
              {askErr ? <p className="text-sm text-destructive">{askErr}</p> : null}
              {answer ? (
                <div className="whitespace-pre-wrap rounded-md border bg-muted/40 p-3 text-sm">
                  {answer}
                </div>
              ) : null}
              <p className="text-xs text-muted-foreground">
                {t("pd.assistant.grounded")}
                {assistantStatus.data
                  ? t("pd.assistant.modelSuffix", { model: assistantStatus.data.model })
                  : ""}
              </p>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

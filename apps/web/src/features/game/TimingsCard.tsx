import { SettingsIcon } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useT, type TFunction } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import type { GameConfig } from "@/types/contracts"
import { TIMING_FIELDS, parseForm, toForm, type TimingForm, type TimingProblem } from "./timings"

function problemText(t: TFunction, problem: TimingProblem): string {
  switch (problem.kind) {
    case "number":
      return t("timings.err.number", { label: t(problem.label) })
    case "zeroOrMore":
      return t("timings.err.zeroOrMore", { label: t(problem.label) })
    case "positive":
      return t("timings.err.positive", { label: t(problem.label) })
    case "greenRange":
      return t("timings.err.greenRange")
    case "redRange":
      return t("timings.err.redRange")
  }
}

export function TimingsForm({ config, editable }: { config: GameConfig; editable: boolean }) {
  const t = useT()
  const saveConfig = useGameStore((s) => s.saveConfig)
  const [form, setForm] = useState<TimingForm>(() => toForm(config))
  const [errors, setErrors] = useState<TimingProblem[]>([])

  const dirty = TIMING_FIELDS.some((f) => form[f.key] !== String(config[f.key] / 1000))

  async function apply() {
    const { values, errors: problems } = parseForm(form)
    setErrors(problems)
    if (problems.length === 0) await saveConfig(values)
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        void apply()
      }}
    >
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {TIMING_FIELDS.map((field) => (
          <div key={field.key} className="grid gap-1.5">
            <Label htmlFor={`t-${field.key}`}>
              {t("timings.fieldLabel", { label: t(field.label) })}
            </Label>
            <Input
              id={`t-${field.key}`}
              inputMode="decimal"
              value={form[field.key]}
              disabled={!editable}
              onChange={(e) => setForm({ ...form, [field.key]: e.target.value })}
            />
          </div>
        ))}
      </div>
      {errors.length > 0 && (
        <ul role="alert" className="text-sm text-red-300">
          {errors.map((problem, index) => (
            <li key={index}>{problemText(t, problem)}</li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" size="sm" disabled={!editable || !dirty}>
          {t("timings.apply")}
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          disabled={!editable || !dirty}
          onClick={() => {
            setForm(toForm(config))
            setErrors([])
          }}
        >
          {t("timings.revert")}
        </Button>
        <p className="text-xs text-zinc-500">{t("timings.note")}</p>
      </div>
    </form>
  )
}

/** Whether the timings can be edited right now: only while idle and connected. */
function useTimingsEditable(): boolean {
  const game = useGameStore((s) => s.game)
  const connection = useGameStore((s) => s.connection)
  const busy = useGameStore((s) => s.busy)
  return connection === "live" && !busy && game?.phase === "idle"
}

/** The timings in a pop-up, opened from a gear button (the landing's host toolbar). */
export function TimingsDialog({ className }: { className?: string }) {
  const t = useT()
  const config = useGameStore((s) => s.config)
  const editable = useTimingsEditable()

  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button
          type="button"
          size="icon"
          variant="secondary"
          className={className}
          aria-label={t("timings.title")}
          title={t("timings.title")}
        >
          <SettingsIcon />
        </Button>
      </DialogTrigger>
      <DialogContent closeLabel={t("common.close")}>
        <DialogTitle className="text-lg font-semibold">{t("timings.title")}</DialogTitle>
        <DialogDescription className="sr-only">{t("timings.note")}</DialogDescription>
        {config ? (
          <TimingsForm
            key={TIMING_FIELDS.map((f) => config[f.key]).join("-")}
            config={config}
            editable={editable}
          />
        ) : (
          <p className="text-sm text-zinc-500">{t("common.loading")}</p>
        )}
      </DialogContent>
    </Dialog>
  )
}

export function TimingsCard() {
  const t = useT()
  const config = useGameStore((s) => s.config)
  const editable = useTimingsEditable()

  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle>{t("timings.title")}</CardTitle>
      </CardHeader>
      <CardContent>
        {config ? (
          // Re-mount when the server-side values change so the form never shows stale numbers.
          <TimingsForm
            key={TIMING_FIELDS.map((f) => config[f.key]).join("-")}
            config={config}
            editable={editable}
          />
        ) : (
          <p className="text-sm text-zinc-500">{t("common.loading")}</p>
        )}
      </CardContent>
    </Card>
  )
}

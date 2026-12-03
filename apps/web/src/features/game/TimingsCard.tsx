import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useGameStore } from "@/stores/gameStore"
import type { GameConfig } from "@/types/contracts"
import { TIMING_FIELDS, parseForm, toForm, type TimingForm } from "./timings"

function TimingsForm({ config, editable }: { config: GameConfig; editable: boolean }) {
  const saveConfig = useGameStore((s) => s.saveConfig)
  const [form, setForm] = useState<TimingForm>(() => toForm(config))
  const [errors, setErrors] = useState<string[]>([])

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
            <Label htmlFor={`t-${field.key}`}>{field.label} (s)</Label>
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
          {errors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      )}
      <div className="flex items-center gap-3">
        <Button type="submit" size="sm" disabled={!editable || !dirty}>
          Apply timings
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
          Revert
        </Button>
        <p className="text-xs text-zinc-500">
          Engineering defaults, not agreed game-design values. Green and red durations are drawn at
          random between min and max (reproducible with a seed). Changes apply in IDLE only.
        </p>
      </div>
    </form>
  )
}

export function TimingsCard() {
  const config = useGameStore((s) => s.config)
  const game = useGameStore((s) => s.game)
  const connection = useGameStore((s) => s.connection)
  const busy = useGameStore((s) => s.busy)
  const editable = connection === "live" && !busy && game?.phase === "idle"

  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle>Round timings</CardTitle>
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
          <p className="text-sm text-zinc-500">Loading…</p>
        )}
      </CardContent>
    </Card>
  )
}

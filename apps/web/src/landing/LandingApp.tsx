import { useEffect, type ReactNode } from "react"
import { Badge } from "@/components/ui/badge"
import type { DemoServer } from "@/demo/server"
import { Dashboard } from "@/features/game/Dashboard"
import { LanguageSwitch } from "@/features/game/LanguageSwitch"
import { DEFAULT_SCENARIOS, ScenarioOptions } from "@/features/game/scenarioOptions"
import type { MessageKey } from "@/i18n"
import { useT } from "@/i18n/useT"
import { LOCAL_RUN, REPO_URL } from "./content"
import { PlayPanel } from "./TryItCard"

const SCENARIOS = ["interactive", ...DEFAULT_SCENARIOS]

const STEPS = [1, 2, 3, 4] as const
const STACK = ["engine", "backend", "frontend", "viz", "firmware", "quality"] as const
const TEAM = ["sw", "lead", "qa", "mech"] as const

function Section({ id, title, children }: { id?: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6 py-10">
      <h2 className="mb-5 text-2xl font-semibold tracking-tight">{title}</h2>
      {children}
    </section>
  )
}

function Lights() {
  return (
    <div className="flex gap-3" aria-hidden="true">
      <span className="size-10 rounded-full bg-red-500 shadow-[0_0_28px_6px_rgba(239,68,68,0.5)]" />
      <span className="size-10 rounded-full bg-green-500 shadow-[0_0_28px_6px_rgba(34,197,94,0.5)]" />
    </div>
  )
}

export function LandingApp({ demo }: { demo: DemoServer }) {
  const t = useT()
  useEffect(() => {
    document.title = t("landing.pageTitle")
  }, [t])

  const buildPoints = (build: "A" | "B") =>
    ([1, 2, 3, 4] as const).map((n) => t(`landing.build${build}.${n}` as MessageKey))

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <div className="mx-auto max-w-6xl px-4">
        <div className="flex justify-end pt-4">
          <LanguageSwitch />
        </div>
        <header className="flex flex-col gap-6 py-12 sm:flex-row sm:items-center sm:justify-between">
          <div className="max-w-2xl">
            <Badge variant="outline" className="mb-4">
              {t("landing.tagline")}
            </Badge>
            <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
              RED LIGHT / GREEN LIGHT
            </h1>
            <p className="mt-4 text-lg text-zinc-300">{t("landing.heroText")}</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <a
                href="#demo"
                className="rounded-md bg-zinc-100 px-4 py-2 text-sm font-medium text-zinc-900 hover:bg-white"
              >
                {t("landing.tryDemo")}
              </a>
              <a
                href={REPO_URL}
                className="rounded-md border border-zinc-600 px-4 py-2 text-sm font-medium hover:bg-zinc-800"
              >
                {t("landing.source")}
              </a>
            </div>
          </div>
          <Lights />
        </header>

        <main>
          <Section title={t("landing.idea.title")}>
            <div className="grid gap-4 text-zinc-300 sm:grid-cols-2">
              <p>{t("landing.idea.1")}</p>
              <p>{t("landing.idea.2")}</p>
            </div>
          </Section>

          <Section title={t("landing.how.title")}>
            <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((n) => (
                <li key={n} className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
                  <span className="text-xs text-zinc-500">{t("landing.step", { n })}</span>
                  <h3 className="mt-1 font-medium">{t(`landing.step${n}.title` as MessageKey)}</h3>
                  <p className="mt-2 text-sm text-zinc-400">
                    {t(`landing.step${n}.text` as MessageKey)}
                  </p>
                </li>
              ))}
            </ol>
          </Section>

          <Section title={t("landing.builds.title")}>
            <div className="grid gap-4 sm:grid-cols-2">
              {(["B", "A"] as const).map((build) => (
                <div key={build} className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-5">
                  <h3 className="text-lg font-medium">
                    {t(`landing.build${build}.name` as MessageKey)}{" "}
                    <span className="text-sm text-zinc-500">
                      · {t(`landing.build${build}.tagline` as MessageKey)}
                    </span>
                  </h3>
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-zinc-300">
                    {buildPoints(build).map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </Section>

          <Section id="demo" title={t("landing.demo.title")}>
            <div
              role="note"
              className="mb-4 rounded-md border border-amber-700/60 bg-amber-950/40 px-4 py-3 text-sm text-amber-200"
            >
              <strong>{t("landing.demo.noteStrong")}</strong> {t("landing.demo.note")}
            </div>
            <ScenarioOptions.Provider value={SCENARIOS}>
              <Dashboard
                transport={demo.connect}
                embedded
                csi={demo.lab}
                play={<PlayPanel server={demo} />}
              />
            </ScenarioOptions.Provider>
          </Section>

          <Section title={t("landing.stack.title")}>
            <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
              {STACK.map((name) => (
                <div key={name} className="border-b border-zinc-800 pb-3">
                  <dt className="text-sm font-medium">
                    {t(`landing.stack.${name}` as MessageKey)}
                  </dt>
                  <dd className="text-sm text-zinc-400">
                    {t(`landing.stack.${name}Text` as MessageKey)}
                  </dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-sm text-zinc-400">{t("landing.stack.note")}</p>
          </Section>

          <Section title={t("landing.local.title")}>
            <p className="mb-3 text-sm text-zinc-300">{t("landing.local.text")}</p>
            <pre className="overflow-x-auto rounded-md border border-zinc-800 bg-zinc-900 p-4 text-sm text-zinc-200">
              <code>{LOCAL_RUN}</code>
            </pre>
          </Section>

          <Section title={t("landing.team.title")}>
            <ul className="grid gap-4 sm:grid-cols-2">
              {TEAM.map((role) => (
                <li key={role} className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
                  <h3 className="font-medium">{t(`landing.team.${role}` as MessageKey)}</h3>
                  <p className="mt-1 text-sm text-zinc-400">
                    {t(`landing.team.${role}Text` as MessageKey)}
                  </p>
                </li>
              ))}
            </ul>
          </Section>
        </main>

        <footer className="border-t border-zinc-800 py-8 text-sm text-zinc-500">
          {t("landing.footer")}
        </footer>
      </div>
    </div>
  )
}

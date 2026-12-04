import type { ReactNode } from "react"
import { Badge } from "@/components/ui/badge"
import type { DemoServer } from "@/demo/server"
import { Dashboard } from "@/features/game/Dashboard"
import { ScenarioOptions, DEFAULT_SCENARIOS } from "@/features/game/scenarioOptions"
import { BUILDS, LOCAL_RUN, PIPELINE, REPO_URL, STACK, TEAM } from "./content"
import { TryItCard } from "./TryItCard"

const SCENARIOS = [
  { id: "interactive", label: "Interactive (you control the player)" },
  ...DEFAULT_SCENARIOS,
]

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
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <div className="mx-auto max-w-5xl px-4">
        <header className="flex flex-col gap-6 py-16 sm:flex-row sm:items-center sm:justify-between">
          <div className="max-w-2xl">
            <Badge variant="outline" className="mb-4">
              R Team · “We see beyond the visible.”
            </Badge>
            <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
              RED LIGHT / GREEN LIGHT
            </h1>
            <p className="mt-4 text-lg text-zinc-300">
              The classic game, refereed by Wi-Fi instead of a person or a camera. Players move on
              green and freeze on red; the radio channel notices who didn’t.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <a
                href="#demo"
                className="rounded-md bg-zinc-100 px-4 py-2 text-sm font-medium text-zinc-900 hover:bg-white"
              >
                Try the simulation
              </a>
              <a
                href={REPO_URL}
                className="rounded-md border border-zinc-600 px-4 py-2 text-sm font-medium hover:bg-zinc-800"
              >
                Source code
              </a>
            </div>
          </div>
          <Lights />
        </header>

        <main>
          <Section title="The idea">
            <div className="grid gap-4 text-zinc-300 sm:grid-cols-2">
              <p>
                In traditional games a referee or cameras watch the players. That is hard to
                automate, can restrict movement and raises privacy questions. Wi-Fi sensing offers a
                contactless alternative: no phones, wristbands, cameras or personal sensors.
              </p>
              <p>
                Movement changes how radio waves travel between devices. The system reads those
                changes (Channel State Information), decides whether someone is moving, and plays
                the game around that decision, with a grace period after RED and an honest UNKNOWN
                when the signal is not good enough.
              </p>
            </div>
          </Section>

          <Section title="How it works">
            <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {PIPELINE.map((step, index) => (
                <li
                  key={step.title}
                  className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-4"
                >
                  <span className="text-xs text-zinc-500">Step {index + 1}</span>
                  <h3 className="mt-1 font-medium">{step.title}</h3>
                  <p className="mt-2 text-sm text-zinc-400">{step.text}</p>
                </li>
              ))}
            </ol>
          </Section>

          <Section title="Two builds, one engine">
            <div className="grid gap-4 sm:grid-cols-2">
              {BUILDS.map((build) => (
                <div
                  key={build.name}
                  className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-5"
                >
                  <h3 className="text-lg font-medium">
                    {build.name} <span className="text-sm text-zinc-500">· {build.tagline}</span>
                  </h3>
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-zinc-300">
                    {build.points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </Section>

          <Section id="demo" title="Try it: the simulation runs in your browser">
            <div
              role="note"
              className="mb-4 rounded-md border border-amber-700/60 bg-amber-950/40 px-4 py-3 text-sm text-amber-200"
            >
              <strong>This is a simulation.</strong> Everything below runs locally in this page on
              simulated observations: there is no server and no real Wi-Fi measurement. It shows the
              game logic, the host dashboard and the traffic-light controller. How well real radio
              sensing works is verified separately on physical hardware.
            </div>
            <ScenarioOptions.Provider value={SCENARIOS}>
              <div className="flex flex-col gap-4">
                <TryItCard server={demo} />
                <Dashboard transport={demo.connect} embedded />
              </div>
            </ScenarioOptions.Provider>
          </Section>

          <Section title="Under the hood">
            <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
              {STACK.map(([name, text]) => (
                <div key={name} className="border-b border-zinc-800 pb-3">
                  <dt className="text-sm font-medium">{name}</dt>
                  <dd className="text-sm text-zinc-400">{text}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-sm text-zinc-400">
              The simulation above uses a TypeScript port of the game engine. It is checked step by
              step against recorded traces of the Python reference engine, so the rules on this page
              are the rules of the real system.
            </p>
          </Section>

          <Section title="Run the full system locally">
            <p className="mb-3 text-sm text-zinc-300">
              The complete system (backend, dashboard, replay sources, virtual controller) runs on
              your own machine. Nothing is deployed; this page only hosts the static demo.
            </p>
            <pre className="overflow-x-auto rounded-md border border-zinc-800 bg-zinc-900 p-4 text-sm text-zinc-200">
              <code>{LOCAL_RUN}</code>
            </pre>
          </Section>

          <Section title="Team">
            <ul className="grid gap-4 sm:grid-cols-2">
              {TEAM.map(([role, text]) => (
                <li key={role} className="rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
                  <h3 className="font-medium">{role}</h3>
                  <p className="mt-1 text-sm text-zinc-400">{text}</p>
                </li>
              ))}
            </ul>
          </Section>
        </main>

        <footer className="border-t border-zinc-800 py-8 text-sm text-zinc-500">
          Simulated data only; no claim about real-world sensing accuracy is made on this page.
          Hardware and accuracy results are reported separately.
        </footer>
      </div>
    </div>
  )
}

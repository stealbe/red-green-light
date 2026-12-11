import { useEffect, type ReactNode } from "react"
import type { DemoServer } from "@/demo/server"
import { Dashboard } from "@/features/game/Dashboard"
import { LanguageSwitch } from "@/features/game/LanguageSwitch"
import type { MessageKey } from "@/i18n"
import { useT } from "@/i18n/useT"
import { cn } from "@/lib/utils"
import { LOCAL_RUN, REPO_URL } from "./content"
import { ProductStory } from "./product/ProductStory"
import { PlayHint, PlayPad } from "./TryItCard"

const STEPS = [1, 2, 3, 4] as const
const STACK = ["engine", "backend", "frontend", "viz", "firmware", "quality"] as const
const TEAM = ["sw", "lead", "qa", "mech"] as const
const SPECS = [1, 2, 3, 4, 5, 6] as const
const NAV = [
  ["product", "landing.nav.product"],
  ["demo", "landing.nav.demo"],
  ["inside", "landing.nav.inside"],
  ["how", "landing.nav.how"],
] as const

function Logo() {
  return (
    <a href="#product" className="flex items-center gap-2 font-semibold tracking-tight text-white">
      <span aria-hidden="true" className="flex flex-col gap-0.5">
        <span className="size-2 rounded-full bg-red-500" />
        <span className="size-2 rounded-full bg-green-500" />
      </span>
      RLGL
    </a>
  )
}

function Header() {
  const t = useT()
  return (
    <header className="fixed inset-x-0 top-0 z-30 flex items-center justify-between gap-3 px-4 py-3 md:px-8">
      <Logo />
      <nav
        aria-label={t("landing.nav.label")}
        className="hidden rounded-full border border-zinc-800 bg-zinc-950/70 p-1 backdrop-blur-md md:flex"
      >
        {NAV.map(([id, key]) => (
          <a
            key={id}
            href={`#${id}`}
            className="rounded-full px-3.5 py-1.5 text-sm text-zinc-300 transition-colors hover:bg-zinc-800 hover:text-white"
          >
            {t(key)}
          </a>
        ))}
      </nav>
      <div className="flex items-center gap-3">
        <LanguageSwitch />
        <a
          href="#demo"
          className="rounded-full bg-amber-500 px-4 py-2 text-sm font-semibold text-zinc-950 transition-colors hover:bg-amber-400"
        >
          {t("landing.tryDemo")}
        </a>
      </div>
    </header>
  )
}

function Band({
  id,
  tone = "base",
  children,
}: {
  id?: string
  tone?: "base" | "raised"
  children: ReactNode
}) {
  return (
    <section
      id={id}
      className={cn("scroll-mt-14 py-20 md:py-28", tone === "raised" ? "bg-zinc-900/40" : "")}
    >
      <div className="mx-auto max-w-6xl px-4 md:px-8">{children}</div>
    </section>
  )
}

function Heading({ kicker, title, lead }: { kicker?: string; title: string; lead?: string }) {
  return (
    <div className="mb-10 max-w-3xl">
      {kicker && (
        <p className="mb-3 font-mono text-xs tracking-wide text-amber-400 uppercase">{kicker}</p>
      )}
      <h2 className="text-3xl font-semibold tracking-tight text-white md:text-5xl">{title}</h2>
      {lead && <p className="mt-4 text-lg text-zinc-400">{lead}</p>}
    </div>
  )
}

function FlowNode({
  title,
  sub,
  tone,
}: {
  title: string
  sub: string
  tone: "sky" | "amber" | "zinc"
}) {
  const border = {
    sky: "border-sky-500/60",
    amber: "border-amber-500/60",
    zinc: "border-zinc-600",
  }[tone]
  return (
    <li className={cn("flex-1 rounded-xl border bg-zinc-900/60 p-4 text-center", border)}>
      <p className="font-medium text-white">{title}</p>
      <p className="mt-1 text-xs text-zinc-400">{sub}</p>
    </li>
  )
}

function FlowLink({ label }: { label: string }) {
  return (
    <li
      aria-hidden="true"
      className="flex flex-col items-center justify-center gap-1 px-2 py-1 text-center font-mono text-[11px] text-zinc-400 md:w-28"
    >
      <span className="text-zinc-500 md:hidden">↓</span>
      <span>{label}</span>
      <span className="hidden text-zinc-500 md:block">→</span>
    </li>
  )
}

/** Transmitter -> receiver -> host computer -> lights: who talks to whom, and over what. */
function Flow() {
  const t = useT()
  return (
    <div className="mt-12">
      <h3 className="mb-4 text-lg font-medium text-white">{t("flow.title")}</h3>
      <ol className="flex flex-col items-stretch gap-1 md:flex-row md:items-center">
        <FlowNode tone="sky" title={t("flow.tx")} sub={t("flow.txSub")} />
        <FlowLink label={t("flow.link")} />
        <FlowNode tone="amber" title={t("flow.rx")} sub={t("flow.rxSub")} />
        <FlowLink label={t("flow.usbCsi")} />
        <FlowNode tone="zinc" title={t("flow.pc")} sub={t("flow.pcSub")} />
        <FlowLink label={t("flow.usbCtl")} />
        <FlowNode tone="zinc" title={t("flow.lamp")} sub={t("flow.lampSub")} />
      </ol>
      <p className="mt-4 text-sm text-zinc-500">{t("flow.note")}</p>
    </div>
  )
}

export function LandingApp({ demo }: { demo: DemoServer }) {
  const t = useT()
  useEffect(() => {
    document.title = t("landing.pageTitle")
  }, [t])

  return (
    <div className="min-h-svh bg-zinc-950 text-zinc-100">
      <Header />

      <main>
        <ProductStory />

        <Band id="demo">
          <Heading title={t("landing.demo.title")} />
          <div
            role="note"
            className="mb-4 rounded-md border border-amber-700/60 bg-amber-950/40 px-4 py-3 text-sm text-amber-200"
          >
            <strong>{t("landing.demo.noteStrong")}</strong> {t("landing.demo.note")}
          </div>
          <Dashboard
            transport={demo.connect}
            embedded
            csi={demo.lab}
            overlay={<PlayPad server={demo} />}
            hint={<PlayHint />}
          />
        </Band>

        <Band id="inside" tone="raised">
          <Heading kicker={t("inside.kicker")} title={t("inside.title")} lead={t("inside.lead")} />
          <dl className="grid gap-px overflow-hidden rounded-xl border border-zinc-800 bg-zinc-800 sm:grid-cols-2">
            {SPECS.map((n) => (
              <div key={n} className="bg-zinc-950 p-5">
                <dt className="font-mono text-xs tracking-wide text-zinc-500 uppercase">
                  {t(`inside.spec.${n}.label` as MessageKey)}
                </dt>
                <dd className="mt-1 text-lg text-zinc-100">
                  {t(`inside.spec.${n}.value` as MessageKey)}
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-6 rounded-md border border-amber-700/60 bg-amber-950/40 px-4 py-3 text-sm text-amber-200">
            <strong>{t("inside.status.strong")}</strong> {t("inside.status.text")}
          </p>
        </Band>

        <Band id="how">
          <Heading title={t("landing.how.title")} />
          <div className="grid gap-6 text-zinc-300 sm:grid-cols-2">
            <p>{t("landing.idea.1")}</p>
            <p>{t("landing.idea.2")}</p>
          </div>
          <ol className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((n) => (
              <li key={n} className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
                <span className="font-mono text-xs text-zinc-500">{t("landing.step", { n })}</span>
                <h3 className="mt-1 font-medium text-white">
                  {t(`landing.step${n}.title` as MessageKey)}
                </h3>
                <p className="mt-2 text-sm text-zinc-400">
                  {t(`landing.step${n}.text` as MessageKey)}
                </p>
              </li>
            ))}
          </ol>
          <Flow />
        </Band>

        <Band tone="raised">
          <Heading title={t("landing.stack.title")} />
          <dl className="grid gap-x-10 gap-y-4 sm:grid-cols-2">
            {STACK.map((name) => (
              <div key={name} className="border-b border-zinc-800 pb-4">
                <dt className="text-sm font-medium text-white">
                  {t(`landing.stack.${name}` as MessageKey)}
                </dt>
                <dd className="text-sm text-zinc-400">
                  {t(`landing.stack.${name}Text` as MessageKey)}
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-4 text-sm text-zinc-400">{t("landing.stack.note")}</p>

          <h3 className="mt-14 mb-3 text-xl font-medium text-white">{t("landing.local.title")}</h3>
          <p className="mb-3 text-sm text-zinc-300">{t("landing.local.text")}</p>
          <pre className="overflow-x-auto rounded-md border border-zinc-800 bg-zinc-900 p-4 text-sm text-zinc-200">
            <code>{LOCAL_RUN}</code>
          </pre>
          <a
            href={REPO_URL}
            className="mt-5 inline-block rounded-full border border-zinc-600 px-5 py-2 text-sm font-medium hover:bg-zinc-800"
          >
            {t("landing.source")}
          </a>

          <h3 className="mt-14 mb-4 text-xl font-medium text-white">{t("landing.team.title")}</h3>
          <ul className="grid gap-4 sm:grid-cols-2">
            {TEAM.map((role) => (
              <li key={role} className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
                <h4 className="font-medium text-white">
                  {t(`landing.team.${role}` as MessageKey)}
                </h4>
                <p className="mt-1 text-sm text-zinc-400">
                  {t(`landing.team.${role}Text` as MessageKey)}
                </p>
              </li>
            ))}
          </ul>
        </Band>
      </main>

      <footer className="border-t border-zinc-800 px-4 py-8 text-sm text-zinc-500 md:px-8">
        <div className="mx-auto flex max-w-6xl flex-col gap-3">
          <Logo />
          <p>{t("landing.footer")}</p>
          <p>{t("landing.tagline")}</p>
        </div>
      </footer>
    </div>
  )
}

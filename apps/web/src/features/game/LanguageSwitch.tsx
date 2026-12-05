import { useLangStore, type Lang } from "@/i18n"
import { useT } from "@/i18n/useT"
import { cn } from "@/lib/utils"

const LANGS: Lang[] = ["uk", "en"]

/** UA / EN toggle; the choice is remembered in the browser. */
export function LanguageSwitch() {
  const t = useT()
  const lang = useLangStore((s) => s.lang)
  const setLang = useLangStore((s) => s.setLang)

  return (
    <div
      role="group"
      aria-label={t("lang.switch")}
      className="flex overflow-hidden rounded-md border border-zinc-700"
    >
      {LANGS.map((code) => (
        <button
          key={code}
          type="button"
          aria-pressed={lang === code}
          onClick={() => setLang(code)}
          className={cn(
            "px-2.5 py-1 text-xs font-medium transition-colors",
            lang === code ? "bg-zinc-100 text-zinc-900" : "text-zinc-400 hover:bg-zinc-800",
          )}
        >
          {t(code === "uk" ? "lang.uk" : "lang.en")}
        </button>
      ))}
    </div>
  )
}

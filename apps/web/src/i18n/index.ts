import { create } from "zustand"
import { en } from "./en"
import { uk } from "./uk"

export type Lang = "uk" | "en"
export type MessageKey = keyof typeof en
export type Params = Record<string, string | number>

const dictionaries: Record<Lang, Record<MessageKey, string>> = { en, uk }
const STORAGE_KEY = "rlgl.lang"
export const DEFAULT_LANG: Lang = "uk"

export function hasKey(key: string): key is MessageKey {
  return key in en
}

/** Look a message up and fill {placeholders}. Missing params stay visible, never throw. */
export function translate(lang: Lang, key: MessageKey, params?: Params): string {
  const template = dictionaries[lang][key]
  if (!params) return template
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  )
}

function readStoredLang(): Lang {
  try {
    const stored = globalThis.localStorage?.getItem(STORAGE_KEY)
    if (stored === "uk" || stored === "en") return stored
  } catch {
    // storage can be blocked (private mode): fall back to the default
  }
  return DEFAULT_LANG
}

function applyToDocument(lang: Lang): void {
  if (typeof document !== "undefined") document.documentElement.lang = lang
}

interface LangStore {
  lang: Lang
  setLang(lang: Lang): void
}

export const useLangStore = create<LangStore>((set) => {
  const initial = readStoredLang()
  applyToDocument(initial)
  return {
    lang: initial,
    setLang(lang) {
      try {
        globalThis.localStorage?.setItem(STORAGE_KEY, lang)
      } catch {
        // ignore: the choice just won't persist
      }
      applyToDocument(lang)
      set({ lang })
    },
  }
})

import { useCallback } from "react"
import { translate, useLangStore, type MessageKey, type Params } from "./index"

export type TFunction = (key: MessageKey, params?: Params) => string

/** Translation function bound to the current language; re-renders when the language changes. */
export function useT(): TFunction {
  const lang = useLangStore((state) => state.lang)
  return useCallback((key, params) => translate(lang, key, params), [lang])
}

import { hasKey } from "@/i18n"
import type { TFunction } from "@/i18n/useT"

/**
 * Text for a server/API error: translated by its code, with the server's own message kept as
 * detail for validation problems and as the fallback for codes we have no translation for.
 */
export function errorText(t: TFunction, code: string, message: string): string {
  const key = `error.${code}`
  if (!hasKey(key)) return message || t("error.unknown")
  const base = t(key)
  return code === "VALIDATION_ERROR" && message ? `${base} (${message})` : base
}

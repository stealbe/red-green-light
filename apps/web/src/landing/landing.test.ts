import { describe, expect, it } from "vitest"
import { lanesFor } from "./lanes"

// The landing page must never talk to a server: the whole backend is the in-browser simulator.
// Source files are loaded as text (Vite's glob) and scanned for network APIs.
const sources = {
  ...import.meta.glob<string>("../demo/*.ts", { eager: true, query: "?raw", import: "default" }),
  ...import.meta.glob<string>("../engine/*.ts", { eager: true, query: "?raw", import: "default" }),
  ...import.meta.glob<string>("../csi/*.ts", { eager: true, query: "?raw", import: "default" }),
  ...import.meta.glob<string>("../features/csi/*.{ts,tsx}", {
    eager: true,
    query: "?raw",
    import: "default",
  }),

  ...import.meta.glob<string>("./*.{ts,tsx}", { eager: true, query: "?raw", import: "default" }),
  ...import.meta.glob<string>("./product/*.{ts,tsx}", {
    eager: true,
    query: "?raw",
    import: "default",
  }),
  ...import.meta.glob<string>("../features/game/three/*.{ts,tsx}", {
    eager: true,
    query: "?raw",
    import: "default",
  }),
  ...import.meta.glob<string>("../../landing/*.tsx", {
    eager: true,
    query: "?raw",
    import: "default",
  }),
}

/** Code only: comments may legitimately mention the very APIs this page avoids. */
function stripComments(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'`\\])\/\/.*$/gm, "$1")
}

const NETWORK_APIS = [
  /\bfetch\s*\(/,
  /\bWebSocket\b/,
  /\bXMLHttpRequest\b/,
  /\bEventSource\b/,
  /\bsendBeacon\b/,
  /\bimport\s*\(\s*["']https?:/,
]

const isContent = (path: string) => path.endsWith("/content.ts") || path === "./content.ts"

describe("the landing page is network-free", () => {
  const files = Object.entries(sources).filter(
    ([path]) => !path.endsWith(".test.ts") && !isContent(path),
  )

  it("scans the demo, engine and landing sources", () => {
    expect(files.length).toBeGreaterThanOrEqual(12)
  })

  it.each(files)("%s uses no network API", (_path, text) => {
    const code = stripComments(text)
    for (const pattern of NETWORK_APIS) expect(code).not.toMatch(pattern)
  })

  it("never loads anything but its own code: no remote URLs outside the content file", () => {
    for (const [path, text] of files) {
      expect(stripComments(text), path).not.toMatch(/["'`]https?:\/\//)
    }
  })

  it("links out only to the project repository (plus a localhost hint)", () => {
    const content = Object.entries(sources).find(([path]) => isContent(path))?.[1] ?? ""
    const urls = [...content.matchAll(/https?:\/\/[^\s"'`)]+/g)].map((m) => m[0])
    expect(urls.length).toBeGreaterThan(0)
    for (const url of urls) {
      expect(
        url.startsWith("https://github.com/stealbe/red-green-light") ||
          url.startsWith("http://localhost:"),
      ).toBe(true)
    }
  })
})

describe("lanesFor", () => {
  it("is one zone lane in mode B and one lane per player in mode A", () => {
    expect(lanesFor("B", 3)).toEqual(["zone"])
    expect(lanesFor("A", 3)).toEqual(["track-1", "track-2", "track-3"])
  })
})

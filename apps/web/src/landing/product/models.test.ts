import { readFileSync, statSync } from "node:fs"
import path from "node:path"
import { describe, expect, it } from "vitest"
import { RX_PARTS } from "./chapters"
import { MATERIALS, MODEL_FILES, SCREW_NAME } from "./models"

// The page finds parts and materials in the models by name. If a new export renames something, the
// page does not break loudly: the part simply stops moving or glowing. These checks read the JSON
// part of the shipped .glb files (no decoding needed) and fail instead.

// RLGL_MODELS_DIR points the checks at another folder, e.g. the output of
// scripts/optimize-models.ps1 -Out <folder>, before it replaces the shipped files.
const MODELS_DIR =
  process.env.RLGL_MODELS_DIR ?? path.resolve(import.meta.dirname, "../../../landing/public/models")

interface Glb {
  nodes: string[]
  materials: string[]
  scenes: number
  extensionsUsed: string[]
}

function readGlb(file: string): Glb {
  const bytes = readFileSync(path.join(MODELS_DIR, path.basename(file)))
  expect(bytes.subarray(0, 4).toString("ascii"), `${file} is not a GLB`).toBe("glTF")
  const jsonLength = bytes.readUInt32LE(12)
  const json = JSON.parse(bytes.subarray(20, 20 + jsonLength).toString("utf8"))
  return {
    nodes: (json.nodes ?? []).map((n: { name?: string }) => n.name ?? ""),
    materials: (json.materials ?? []).map((m: { name?: string }) => m.name ?? ""),
    scenes: (json.scenes ?? []).length,
    extensionsUsed: json.extensionsUsed ?? [],
  }
}

const rx = readGlb(MODEL_FILES.rx)
const tx = readGlb(MODEL_FILES.tx)

describe("the receiver model has what the page looks for", () => {
  it.each(RX_PARTS.map((p) => p.name))("node %s", (name) => {
    expect(rx.nodes).toContain(name)
  })

  it("has screws to hide while it is taken apart", () => {
    expect(rx.nodes.some((name) => SCREW_NAME.test(name))).toBe(true)
  })

  it("has the two lenses as materials of their own", () => {
    expect(rx.materials).toContain(MATERIALS.lensRed)
    expect(rx.materials).toContain(MATERIALS.lensGreen)
  })
})

describe("the transmitter model has what the page looks for", () => {
  it("has the role ring and the power LED as materials of their own", () => {
    expect(tx.materials).toContain(MATERIALS.roleRing)
    expect(tx.materials).toContain(MATERIALS.powerLed)
  })
})

describe("the shipped models", () => {
  it("are single-scene files that the page can decode without a network request", () => {
    for (const model of [rx, tx]) {
      expect(model.scenes).toBe(1)
      // meshopt is decoded by the bundled decoder, WebP by the browser; nothing else is needed
      expect(model.extensionsUsed).not.toContain("KHR_draco_mesh_compression")
      expect(model.extensionsUsed).not.toContain("KHR_texture_basisu")
    }
  })

  it("stay small enough for a page (compressed: 1.8 and 1.0 MB, the raw exports were 4 to 8 MB)", () => {
    for (const file of Object.values(MODEL_FILES)) {
      expect(statSync(path.join(MODELS_DIR, path.basename(file))).size).toBeLessThan(
        3 * 1024 * 1024,
      )
    }
  })
})

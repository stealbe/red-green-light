import { readFileSync, statSync } from "node:fs"
import path from "node:path"
import { describe, expect, it } from "vitest"
import { RX_EXPLODE_END, TX_EXPLODE_END } from "./chapters"
import { EXPLODE_CLIP, LENS_NODES, MATERIALS, MODEL_FILES } from "./models"

// The page finds parts and materials in the models by name. If a new export renames something, the
// page does not break loudly: the part simply stops moving or glowing. These checks read the JSON
// part of the shipped .glb files (no decoding needed) and fail instead.

// RLGL_MODELS_DIR points the checks at another folder, e.g. the output of
// scripts/optimize-models.ps1 -Out <folder>, before it replaces the shipped files.
const MODELS_DIR =
  process.env.RLGL_MODELS_DIR ?? path.resolve(import.meta.dirname, "../../../landing/public/models")

interface Animation {
  name: string
  /** The last key time over all channels (seconds = explode units). */
  duration: number
  /** Names of the nodes the channels move. */
  targets: string[]
}

interface Glb {
  nodes: string[]
  materials: string[]
  scenes: number
  extensionsUsed: string[]
  animations: Animation[]
}

interface GltfJson {
  nodes?: { name?: string }[]
  materials?: { name?: string }[]
  scenes?: unknown[]
  extensionsUsed?: string[]
  accessors?: { max?: number[] }[]
  animations?: {
    name?: string
    samplers: { input: number }[]
    channels: { target: { node?: number } }[]
  }[]
}

function readGlb(file: string): Glb {
  const bytes = readFileSync(path.join(MODELS_DIR, path.basename(file)))
  expect(bytes.subarray(0, 4).toString("ascii"), `${file} is not a GLB`).toBe("glTF")
  const jsonLength = bytes.readUInt32LE(12)
  const json = JSON.parse(bytes.subarray(20, 20 + jsonLength).toString("utf8")) as GltfJson
  const nodes = (json.nodes ?? []).map((n) => n.name ?? "")
  return {
    nodes,
    materials: (json.materials ?? []).map((m) => m.name ?? ""),
    scenes: (json.scenes ?? []).length,
    extensionsUsed: json.extensionsUsed ?? [],
    animations: (json.animations ?? []).map((a) => ({
      name: a.name ?? "",
      duration: Math.max(...a.samplers.map((s) => json.accessors?.[s.input]?.max?.[0] ?? 0)),
      targets: a.channels.map((c) => (c.target.node === undefined ? "" : nodes[c.target.node])),
    })),
  }
}

const rx = readGlb(MODEL_FILES.rx)
const tx = readGlb(MODEL_FILES.tx)

describe("the receiver model has what the page looks for", () => {
  it("has the two lenses as materials and as nodes of their own", () => {
    expect(rx.materials).toContain(MATERIALS.lensRed)
    expect(rx.materials).toContain(MATERIALS.lensGreen)
    expect(rx.nodes).toContain(LENS_NODES.red)
    expect(rx.nodes).toContain(LENS_NODES.green)
  })
})

describe("the transmitter model has what the page looks for", () => {
  it("has the role ring and the power LED as materials of their own", () => {
    expect(tx.materials).toContain(MATERIALS.roleRing)
    expect(tx.materials).toContain(MATERIALS.powerLed)
  })
})

describe("the explode animations (design/blender/explode)", () => {
  it.each([
    ["receiver", rx, RX_EXPLODE_END],
    ["transmitter", tx, TX_EXPLODE_END],
  ] as const)("the %s has one, as long as the page expects", (_, model, end) => {
    const clips = model.animations.filter((a) => a.name === EXPLODE_CLIP)
    expect(clips).toHaveLength(1)
    expect(clips[0].duration).toBeCloseTo(end, 3)
  })

  it.each([
    ["receiver", rx],
    ["transmitter", tx],
  ] as const)("every channel of the %s moves a node that exists, by name", (_, model) => {
    const targets = model.animations.flatMap((a) => a.targets)
    expect(targets.length).toBeGreaterThan(0)
    for (const name of targets)
      expect(name, "an unnamed node cannot be found by the page").not.toBe("")
    // compression adds unnamed helper nodes under moving meshes; the named ones must be unique
    const named = model.nodes.filter(Boolean)
    expect(new Set(named).size, "node names must be unique to bind by name").toBe(named.length)
  })

  it("no screw is hidden: each is a part of its own and the ones that come out move", () => {
    const moved = new Set(rx.animations.flatMap((a) => a.targets))
    const screws = rx.nodes.filter((n) => /screw/i.test(n))
    expect(screws.length).toBeGreaterThanOrEqual(29) // 21 in the housing, 8 in the visors
    for (const name of [
      "light_red_screw_low_l",
      "light_green_screw_high_r",
      "rear_cover_screw_l",
      "partition_screw_c",
      "cell_bar_screw_r",
    ]) {
      expect(moved.has(name), name).toBe(true)
    }
    const txMoved = new Set(tx.animations.flatMap((a) => a.targets))
    expect(txMoved.has("lid_screw_l") && txMoved.has("lid_screw_r")).toBe(true)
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

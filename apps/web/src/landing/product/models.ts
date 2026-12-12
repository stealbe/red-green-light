import type { AnimationClip, Group } from "three"
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"

export type ModelKind = "rx" | "tx"

/**
 * The two devices, exported from CAD (design/blender/web) with their exploded-view animation
 * (design/blender/explode). Units are metres, y is up, the origin is the middle of the footprint on
 * the ground, and the front of both devices is +z. Geometry is meshopt-compressed and textures are
 * WebP, so nothing is fetched except these files: the decoder is bundled with the page, not loaded
 * from a CDN.
 */
export const MODEL_FILES: Record<ModelKind, string> = {
  rx: "models/rlgl_rx.glb",
  tx: "models/rlgl_tx.glb",
}

/**
 * What the page looks for by name in the models. A rename in the CAD or Blender export does not
 * fail loudly: the part just stops moving or glowing. `models.test.ts` checks the shipped files
 * against these lists, and a development build warns about anything it cannot find.
 */
export const MATERIALS = {
  lensRed: "M_lens_red",
  lensGreen: "M_lens_green",
  roleRing: "M_role_ring",
  powerLed: "M_led_power",
} as const

/**
 * The animation in each model that takes it apart: its time (seconds) is how far along the page is
 * (0 = assembled; the receiver's runs to 2, the transmitter's to 1, see chapters.ts).
 */
export const EXPLODE_CLIP = "explode"

/** The lens nodes of the receiver: the coloured glow follows the lit one when it slides out. */
export const LENS_NODES = { red: "lens_red", green: "lens_green" } as const

export const POSTERS = {
  rx: "models/rx_hero.webp",
  rxInside: "models/rx_inside.webp",
  tx: "models/tx_hero.webp",
} as const

export function assetUrl(path: string): string {
  return `${import.meta.env.BASE_URL}${path}`
}

export interface LoadedModel {
  scene: Group
  /** The model's explode animation (null if the file has none: then it just stays assembled). */
  explode: AnimationClip | null
}

const cache = new Map<ModelKind, Promise<LoadedModel>>()

/** One download and one parse per model for the lifetime of the page. */
export function loadModel(kind: ModelKind): Promise<LoadedModel> {
  let pending = cache.get(kind)
  if (!pending) {
    const loader = new GLTFLoader()
    loader.setMeshoptDecoder(MeshoptDecoder)
    pending = loader.loadAsync(assetUrl(MODEL_FILES[kind])).then((gltf) => ({
      scene: gltf.scene,
      explode: gltf.animations.find((clip) => clip.name === EXPLODE_CLIP) ?? null,
    }))
    // A failed download must not be cached: the next attempt (a quality change) tries again.
    pending.catch(() => cache.delete(kind))
    cache.set(kind, pending)
  }
  return pending
}

import type { Group } from "three"
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"

export type ModelKind = "rx" | "tx"

/**
 * The two devices, exported from CAD (see design/blender/web). Units are metres, y is up, the
 * origin is the middle of the footprint on the ground, and the front of both devices is +z.
 * Geometry is meshopt-compressed and textures are WebP, so nothing is fetched except these files:
 * the decoder is bundled with the page, not loaded from a CDN.
 */
export const MODEL_FILES: Record<ModelKind, string> = {
  rx: "models/rlgl_rx.glb",
  tx: "models/rlgl_tx.glb",
}

export const POSTERS = {
  rx: "models/rx_hero.webp",
  rxInside: "models/rx_inside.webp",
  tx: "models/tx_hero.webp",
} as const

export function assetUrl(path: string): string {
  return `${import.meta.env.BASE_URL}${path}`
}

const cache = new Map<ModelKind, Promise<Group>>()

/** One download and one parse per model for the lifetime of the page. */
export function loadModel(kind: ModelKind): Promise<Group> {
  let pending = cache.get(kind)
  if (!pending) {
    const loader = new GLTFLoader()
    loader.setMeshoptDecoder(MeshoptDecoder)
    pending = loader.loadAsync(assetUrl(MODEL_FILES[kind])).then((gltf) => gltf.scene)
    // A failed download must not be cached: the next attempt (a quality change) tries again.
    pending.catch(() => cache.delete(kind))
    cache.set(kind, pending)
  }
  return pending
}

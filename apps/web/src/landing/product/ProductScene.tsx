import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { useCallback, useEffect, useMemo, useRef, useState, type MutableRefObject } from "react"
import {
  type AnimationAction,
  type AnimationClip,
  AnimationMixer,
  Box3,
  BufferGeometry,
  CanvasTexture,
  Color,
  Float32BufferAttribute,
  Group,
  Line,
  LineDashedMaterial,
  LoopOnce,
  Mesh,
  MeshBasicMaterial,
  type MeshPhysicalMaterial,
  MeshStandardMaterial,
  NeutralToneMapping,
  Object3D,
  PMREMGenerator,
  PlaneGeometry,
  type PerspectiveCamera,
  SphereGeometry,
  Vector3,
  type Material,
  type PointLight,
} from "three"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
import { FrameDriver } from "@/features/game/three/FrameDriver"
import { PROFILES, SLOW_MS, type Quality } from "@/features/game/quality"
import {
  NODE_AWAY_X,
  NODE_X,
  RX_AWAY_X,
  RX_EXPLODE_END,
  TX_EXPLODE_END,
  lensTargets,
  lightState,
  stageAt,
  stageSettled,
  type LightMode,
  type LightState,
  type Stage,
} from "./chapters"
import { EXPLODE_CLIP, LENS_NODES, MATERIALS, loadModel, type LoadedModel } from "./models"

const GLOW: Record<LightState, string> = { green: "#22c55e", red: "#ef4444", off: "#000000" }

/** A soft dark disc under a device: it is what makes the object stand on something. */
function useShadowTexture(): CanvasTexture {
  return useMemo(() => {
    const size = 128
    const canvas = document.createElement("canvas")
    canvas.width = canvas.height = size
    const ctx = canvas.getContext("2d")!
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
    g.addColorStop(0, "rgba(0,0,0,0.85)")
    g.addColorStop(0.55, "rgba(0,0,0,0.35)")
    g.addColorStop(1, "rgba(0,0,0,0)")
    ctx.fillStyle = g
    ctx.fillRect(0, 0, size, size)
    return new CanvasTexture(canvas)
  }, [])
}

function addShadow(device: Object3D, size: number, texture: CanvasTexture) {
  // the model is cached and reused by the next canvas (another quality): one disc, not one per canvas
  if (device.userData.shadow) return
  device.userData.shadow = true
  const disc = new Mesh(
    new PlaneGeometry(size, size),
    new MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false }),
  )
  disc.position.y = 0.0004
  disc.rotation.x = -Math.PI / 2
  disc.renderOrder = -1
  device.add(disc)
}

/**
 * Image based lighting from a built-in room: no file, no network, made once. Both qualities need
 * it: the screws, the reflectors and the handle are metal, and a metal shows what it reflects;
 * with lamps alone it is black except for a tiny highlight.
 */
function Environment() {
  const gl = useThree((s) => s.gl)
  const target = useMemo(() => {
    const pmrem = new PMREMGenerator(gl)
    const room = new RoomEnvironment()
    const result = pmrem.fromScene(room, 0.04)
    room.dispose()
    pmrem.dispose()
    return result
  }, [gl])
  useEffect(() => () => target.dispose(), [target])
  return <primitive object={target.texture} attach="environment" />
}

/**
 * The explode animation of one device, held still and set to a time each frame (the scroll is the
 * clock): paused, so the mixer never advances it by itself.
 */
interface Scrub {
  mixer: AnimationMixer
  action: AnimationAction
  end: number
}

function scrubber(root: Object3D, clip: AnimationClip | null, end: number): Scrub | null {
  if (!clip) return null
  const mixer = new AnimationMixer(root)
  const action = mixer.clipAction(clip)
  action.setLoop(LoopOnce, 1)
  action.clampWhenFinished = true
  action.play()
  action.paused = true
  return { mixer, action, end: Math.min(end, clip.duration) }
}

function scrubTo(scrub: Scrub | null, time: number) {
  if (!scrub) return
  // the mixer does not clamp a time that is set by hand
  scrub.action.time = Math.min(scrub.end, Math.max(0, time))
  scrub.mixer.update(0)
}

interface Rig {
  rx: Group
  tx: Group
  rxExplode: Scrub | null
  txExplode: Scrub | null
  /** Each lens and its centre in its own coordinates (the geometry is not centred on the node). */
  lensNodes: Partial<Record<"red" | "green", { node: Object3D; centre: Vector3 }>>
  lenses: Record<"red" | "green", MeshStandardMaterial[]>
  ring: MeshStandardMaterial[]
  powerLed: MeshStandardMaterial[]
  link: ReturnType<typeof createLink>
}

function materialsNamed(root: Object3D, name: string): MeshStandardMaterial[] {
  const found = new Set<MeshStandardMaterial>()
  root.traverse((o) => {
    const material = (o as Mesh).material as Material | Material[] | undefined
    for (const m of Array.isArray(material) ? material : material ? [material] : []) {
      if (m.name === name) found.add(m as MeshStandardMaterial)
    }
  })
  return [...found]
}

/** What lite takes off the materials: extra shading layers that cost every pixel they cover. */
interface RichParts {
  clearcoat: number
  sheen: number
  anisotropy: number
  normalMap: MeshPhysicalMaterial["normalMap"]
  clearcoatNormalMap: MeshPhysicalMaterial["clearcoatNormalMap"]
}

/**
 * Full: the materials as exported. Lite: no clear coat, sheen, anisotropy or normal maps (the
 * colour, metalness and roughness stay). The models are cached for the page's lifetime and reused
 * by the next canvas, so the original values are kept on the material and put back for full.
 */
function setMaterialDetail(roots: Object3D[], lite: boolean) {
  for (const root of roots) {
    root.traverse((node) => {
      const material = (node as Mesh).material as Material | Material[] | undefined
      for (const m of Array.isArray(material) ? material : material ? [material] : []) {
        const p = m as MeshPhysicalMaterial
        if (!p.isMeshStandardMaterial) continue
        const rich = (p.userData.rich ??= {
          clearcoat: p.clearcoat ?? 0,
          sheen: p.sheen ?? 0,
          anisotropy: p.anisotropy ?? 0,
          normalMap: p.normalMap,
          clearcoatNormalMap: p.clearcoatNormalMap ?? null,
        }) as RichParts
        const want: RichParts = lite
          ? { clearcoat: 0, sheen: 0, anisotropy: 0, normalMap: null, clearcoatNormalMap: null }
          : rich
        if (p.normalMap === want.normalMap && (p.clearcoat ?? 0) === want.clearcoat) {
          if ((p.sheen ?? 0) === want.sheen && (p.anisotropy ?? 0) === want.anisotropy) continue
        }
        p.normalMap = want.normalMap
        if (p.isMeshPhysicalMaterial) {
          p.clearcoat = want.clearcoat
          p.sheen = want.sheen
          p.anisotropy = want.anisotropy
          p.clearcoatNormalMap = want.clearcoatNormalMap
        }
        p.needsUpdate = true // another shader
      }
    })
  }
}

function buildRig(
  rxModel: LoadedModel,
  txModel: LoadedModel,
  shadow: CanvasTexture,
  quality: Exclude<Quality, "off">,
): Rig {
  const rx = rxModel.scene
  const tx = txModel.scene
  addShadow(rx, 0.3, shadow)
  addShadow(tx, 0.17, shadow)
  setMaterialDetail([rx, tx], quality === "lite")
  const missing: string[] = []
  const rxExplode = scrubber(rx, rxModel.explode, RX_EXPLODE_END)
  const txExplode = scrubber(tx, txModel.explode, TX_EXPLODE_END)
  if (!rxExplode) missing.push(`animation "${EXPLODE_CLIP}" in the receiver`)
  if (!txExplode) missing.push(`animation "${EXPLODE_CLIP}" in the transmitter`)
  const lensNodes: Rig["lensNodes"] = {}
  rx.updateMatrixWorld(true)
  for (const colour of ["red", "green"] as const) {
    const node = rx.getObjectByName(LENS_NODES[colour])
    if (node) {
      const centre = node.worldToLocal(new Box3().setFromObject(node).getCenter(new Vector3()))
      lensNodes[colour] = { node, centre }
    } else {
      missing.push(`node "${LENS_NODES[colour]}"`)
    }
  }
  const lenses = {
    red: materialsNamed(rx, MATERIALS.lensRed),
    green: materialsNamed(rx, MATERIALS.lensGreen),
  }
  for (const m of [...lenses.red, ...lenses.green]) m.depthWrite = false // blended, sorts behind
  // Glass (lenses, role ring, LED dome) is exported with transmission, which makes three draw the
  // whole scene a second time into a buffer on EVERY frame to see through it: twice the cost for
  // a few small parts. Plain alpha blending looks the same at this size (the lenses' look is set
  // per frame in animateRig anyway).
  for (const root of [rx, tx]) {
    root.traverse((node) => {
      const material = (node as Mesh).material as Material | Material[] | undefined
      for (const m of Array.isArray(material) ? material : material ? [material] : []) {
        const glass = m as MeshPhysicalMaterial
        if (glass.transmission > 0) {
          glass.opacity = Math.min(glass.opacity, 1 - 0.6 * glass.transmission)
          glass.transmission = 0
          glass.transparent = true
          glass.depthWrite = false
        }
      }
    })
  }
  const ring = materialsNamed(tx, MATERIALS.roleRing)
  const powerLed = materialsNamed(tx, MATERIALS.powerLed)

  if (import.meta.env.DEV) {
    // A rename in the model export is silent otherwise: the part just stops moving or glowing.
    const lookups: [string, unknown[]][] = [
      [MATERIALS.lensRed, lenses.red],
      [MATERIALS.lensGreen, lenses.green],
      [MATERIALS.roleRing, ring],
      [MATERIALS.powerLed, powerLed],
    ]
    for (const [name, found] of lookups) if (found.length === 0) missing.push(`material "${name}"`)
    if (missing.length > 0) {
      console.warn(`[product story] not found in the models: ${missing.join(", ")}`)
    }
  }
  return { rx, tx, rxExplode, txExplode, lensNodes, lenses, ring, powerLed, link: createLink() }
}

/** The radio link: a dashed line from the transmitter's antenna to the receiver, with packets. */
function createLink() {
  const a = new Vector3(NODE_X, 0.236, 0)
  const b = new Vector3(0.0, 0.158, 0.02)
  const geometry = new BufferGeometry()
  geometry.setAttribute("position", new Float32BufferAttribute([a.x, a.y, a.z, b.x, b.y, b.z], 3))
  const material = new LineDashedMaterial({
    color: "#7dd3fc",
    dashSize: 0.008,
    gapSize: 0.006,
    transparent: true,
    opacity: 0,
  })
  const line = new Line(geometry, material)
  line.computeLineDistances()
  line.frustumCulled = false
  const dotGeometry = new SphereGeometry(0.0021, 10, 10)
  const dots = Array.from({ length: 6 }, () => {
    const m = new Mesh(dotGeometry, new MeshBasicMaterial({ color: "#38bdf8", transparent: true }))
    m.frustumCulled = false
    return m
  })
  const group = new Group()
  group.add(line, ...dots)
  group.visible = false
  return { group, a, b, material, dots }
}

/** Frames with the models in the scene before the page drops the stand-in picture. */
const SHOWN_AFTER_FRAMES = 3

/** Moves the loaded objects for one frame (plain three.js objects, outside React's rules). */
function animateRig(rig: Rig, now: Stage, lens: { red: number; green: number }, time: number) {
  // An unlit lens is dark and nearly opaque (otherwise the silver reflector shows through and it
  // looks frosted white); a lit one is tinted, translucent and glowing.
  for (const [materials, on] of [
    [rig.lenses.red, lens.red],
    [rig.lenses.green, lens.green],
  ] as const) {
    for (const m of materials) {
      m.emissiveIntensity = 0.04 + 0.85 * on
      // dim the lens' own tint (red / green); do not replace it with grey
      const tint = (m.userData.tint ??= m.color.clone()) as Color
      // (blended, not transmissive: nothing dark shows through an unlit lens, so dim it more)
      m.color.copy(tint).multiplyScalar(0.12 + 0.88 * on)
      m.opacity = 0.97 - 0.19 * on
      // A glossy lens mirrors the bright "room" and turns white: keep it satin and low on glare.
      const glass = m as MeshPhysicalMaterial
      glass.clearcoat = 0.08
      glass.roughness = 0.45
      glass.specularIntensity = 0.3
    }
  }

  // how far each device is taken apart: a time in its own animation (made in Blender)
  scrubTo(rig.rxExplode, now.explode)
  scrubTo(rig.txExplode, now.txExplode)

  rig.rx.position.x = -RX_AWAY_X * now.rxAway
  rig.tx.position.x = NODE_AWAY_X + (NODE_X - NODE_AWAY_X) * Math.min(1, now.node)
  rig.tx.visible = now.node > 0.002

  // role ring breathes while the radio link is up; the power LED blinks slowly
  const pulse = 0.55 + 0.45 * Math.sin(time * 5)
  for (const m of rig.ring) m.emissiveIntensity = 0.5 + now.link * 1.6 * pulse
  for (const m of rig.powerLed) {
    m.emissiveIntensity = 1.2 + 2.4 * (Math.sin(time * 2.2) > 0.2 ? 1 : 0)
  }

  // the radio link: dashed line plus packets running along it
  const { link } = rig
  link.group.visible = now.link > 0.01
  link.material.opacity = now.link * 0.9
  link.dots.forEach((dot, i) => {
    const f = (time * 0.45 + i / link.dots.length) % 1
    dot.position.lerpVectors(link.a, link.b, f)
    ;(dot.material as MeshBasicMaterial).opacity = now.link * Math.sin(Math.PI * f)
  })
}

const damp = (current: number, target: number, rate: number, dt: number) =>
  current + (target - current) * (1 - Math.exp(-rate * dt))

/**
 * Keeps the model out from under the text: to the right of the card on a wide screen, in the upper
 * part of the picture on a narrow one. A view offset moves the picture without moving the camera.
 */
function Framing() {
  const camera = useThree((s) => s.camera)
  const size = useThree((s) => s.size)
  useEffect(() => {
    const cam = camera as PerspectiveCamera
    const wide = size.width >= 900
    cam.setViewOffset(
      size.width,
      size.height,
      wide ? -size.width * 0.17 : 0,
      wide ? 0 : size.height * 0.16,
      size.width,
      size.height,
    )
    return () => cam.clearViewOffset()
  }, [camera, size.width, size.height])
  return null
}

function Devices({
  progressRef,
  lightRef,
  onLight,
  quality,
  onReady,
  onError,
  registerBusy,
}: {
  progressRef: MutableRefObject<number>
  lightRef: MutableRefObject<LightMode>
  onLight: (state: LightState) => void
  quality: Exclude<Quality, "off">
  onReady: () => void
  onError: () => void
  /** Hands the frame driver a question it can ask: is anything on the picture still changing? */
  registerBusy: (isBusy: () => boolean) => void
}) {
  const camera = useThree((s) => s.camera)
  const gl = useThree((s) => s.gl)
  const scene = useThree((s) => s.scene)
  const shadow = useShadowTexture()
  const [rig, setRig] = useState<Rig | null>(null)
  const rigRef = useRef<Rig | null>(null) // the same object, for the frame loop
  const glowLight = useRef<PointLight>(null)
  const stage = useRef<Stage | null>(null)
  const lens = useRef({ red: 0, green: 0 })
  const framesWithModels = useRef(0)
  const announced = useRef(false)
  const startedAt = useRef<number | null>(null)
  const lastProgress = useRef(-1)
  const ledOn = useRef(false)
  /** Our own clock: the renderer's stands still while no frames are drawn. */
  const seconds = () => {
    startedAt.current ??= performance.now()
    return (performance.now() - startedAt.current) / 1000
  }
  const rich = PROFILES[quality].richLighting

  useEffect(() => {
    let cancelled = false
    Promise.all([loadModel("rx"), loadModel("tx")])
      .then(async ([rx, tx]) => {
        if (cancelled) return
        const built = buildRig(rx, tx, shadow, quality)
        try {
          // Compile the shaders where the browser can do it in parallel: the first frame would
          // otherwise freeze the whole page for as long as it takes (seconds on a weak machine).
          await Promise.all([
            gl.compileAsync(built.rx, camera, scene),
            gl.compileAsync(built.tx, camera, scene),
          ])
        } catch {
          // the first frame compiles them instead
        }
        if (cancelled) return
        rigRef.current = built
        setRig(built)
      })
      .catch(() => !cancelled && onError())
    return () => {
      cancelled = true
    }
  }, [onError, shadow, gl, camera, scene, quality])

  // Frames are drawn only while something changes: the scroll moved, the camera or a part has not
  // arrived yet, a lens is fading, the radio link is shown, the first frames of the models.
  useEffect(() => {
    registerBusy(() => {
      if (!rigRef.current) return false // nothing to draw yet
      if (!announced.current) return true // the first frames: shaders, then the stand-in goes away
      const progress = progressRef.current
      const current = stage.current
      if (!current || progress !== lastProgress.current) return true
      if (!stageSettled(current, stageAt(progress))) return true
      if (current.link > 0.01) return true // packets run along the link, the ring pulses
      const want = lensTargets(lightState(lightRef.current, seconds()))
      if (Math.abs(lens.current.red - want.red) > 0.01) return true
      if (Math.abs(lens.current.green - want.green) > 0.01) return true
      // the power LED of the transmitter blinks (a frame only when it toggles)
      return current.node > 0.5 && Math.sin(seconds() * 2.2) > 0.2 !== ledOn.current
    })
  }, [registerBusy, progressRef, lightRef])

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.1)
    lastProgress.current = progressRef.current
    const target = stageAt(progressRef.current)
    const s = stage.current
    if (!s) {
      stage.current = { ...target }
    } else {
      const k = 6.5
      stage.current = {
        camera: [
          damp(s.camera[0], target.camera[0], k, dt),
          damp(s.camera[1], target.camera[1], k, dt),
          damp(s.camera[2], target.camera[2], k, dt),
        ],
        look: [
          damp(s.look[0], target.look[0], k, dt),
          damp(s.look[1], target.look[1], k, dt),
          damp(s.look[2], target.look[2], k, dt),
        ],
        explode: damp(s.explode, target.explode, k, dt),
        txExplode: damp(s.txExplode, target.txExplode, k, dt),
        node: damp(s.node, target.node, k, dt),
        link: damp(s.link, target.link, k, dt),
        rxAway: damp(s.rxAway, target.rxAway, k, dt),
      }
    }
    const now = stage.current!
    // a narrow (portrait) screen needs the camera further back to fit the same picture
    const aspect = state.size.width / state.size.height
    const fit = 1 + Math.max(0, 1.25 - aspect) * 1.15
    camera.position.set(
      now.look[0] + (now.camera[0] - now.look[0]) * fit,
      now.look[1] + (now.camera[1] - now.look[1]) * fit,
      now.look[2] + (now.camera[2] - now.look[2]) * fit,
    )
    camera.lookAt(...now.look)

    const time = seconds()
    ledOn.current = Math.sin(time * 2.2) > 0.2
    const light = lightState(lightRef.current, time)
    onLight(light)

    // lenses glow towards the state of the light, with a short fade
    lens.current.red = damp(lens.current.red, light === "red" ? 1 : 0, 14, dt)
    lens.current.green = damp(lens.current.green, light === "green" ? 1 : 0, 14, dt)
    if (rigRef.current) {
      animateRig(rigRef.current, now, lens.current, time)
      // "Ready" means the models have actually been drawn, not just parsed: the first frames
      // compile the shaders, and until then the canvas is empty (the stand-in picture must stay).
      if (!announced.current && ++framesWithModels.current >= SHOWN_AFTER_FRAMES) {
        announced.current = true
        onReady()
      }
    }

    // a coloured glow in front of the lit lens (full quality only)
    const glow = glowLight.current
    if (glow) {
      const lit = light === "off" ? "off" : light
      glow.color.set(new Color(GLOW[lit]))
      glow.intensity = lit === "off" ? 0 : 0.12
      // in front of the lit lens, wherever the animation has taken it
      const lens = lit === "off" ? undefined : rigRef.current?.lensNodes[lit]
      if (lens) {
        lens.node.updateWorldMatrix(true, false)
        lens.node.localToWorld(glow.position.copy(lens.centre))
        glow.position.z += 0.06
      }
    }
  })

  return (
    <>
      {rich && <pointLight ref={glowLight} distance={0.5} decay={1.6} />}
      {rig && <primitive object={rig.rx} />}
      {rig && <primitive object={rig.tx} />}
      {rig && <primitive object={rig.link.group} />}
    </>
  )
}

export default function ProductScene({
  progressRef,
  lightRef,
  onLight,
  quality,
  onSlow,
  onReady,
  onError,
}: {
  progressRef: MutableRefObject<number>
  lightRef: MutableRefObject<LightMode>
  /** Called every frame with what the lights show (for the glow behind the canvas). */
  onLight: (state: LightState) => void
  quality: Exclude<Quality, "off">
  onSlow: () => void
  onReady: () => void
  onError: () => void
}) {
  const profile = PROFILES[quality]
  const busy = useRef<() => boolean>(() => true)
  const isBusy = useCallback(() => busy.current(), [])
  const registerBusy = useCallback((fn: () => boolean) => {
    busy.current = fn
  }, [])
  return (
    <Canvas
      // Antialiasing cannot change once the context exists: a new quality is a new canvas.
      key={quality}
      data-testid="product-canvas"
      frameloop="demand"
      camera={{ fov: 30, near: 0.02, far: 6, position: [0.2, 0.15, 0.44] }}
      dpr={profile.dpr}
      gl={{ antialias: profile.antialias, alpha: true, powerPreference: "default" }}
      onCreated={({ gl, scene }) => {
        gl.toneMapping = NeutralToneMapping
        gl.setClearColor(0x000000, 0)
        scene.environmentIntensity = 0.55
      }}
    >
      <FrameDriver fps={profile.fps} slowMs={SLOW_MS[quality]} onSlow={onSlow} isBusy={isBusy} />
      {/* the same light in both qualities (lite only draws fewer pixels and skips the lens glow) */}
      <Environment />
      <hemisphereLight args={["#cbd5e1", "#1b1b22", 0.35]} />
      <directionalLight position={[0.6, 0.8, 1.0]} intensity={1.7} />
      <directionalLight position={[-0.8, 0.4, -0.6]} intensity={0.9} color="#93c5fd" />
      <Framing />
      <Devices
        progressRef={progressRef}
        lightRef={lightRef}
        onLight={onLight}
        quality={quality}
        onReady={onReady}
        onError={onError}
        registerBusy={registerBusy}
      />
    </Canvas>
  )
}

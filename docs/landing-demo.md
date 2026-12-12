# Landing page and the in-browser demo

The project landing page (`apps/web/landing`, sources in `apps/web/src/landing`) is the only part
meant to be hosted. It is static and embeds an interactive demo that runs entirely in the visitor's
browser on **simulated** data: no backend, no WebSocket, no network request. A browser test and a
source scan enforce this (`e2e-landing/landing.spec.ts`, `src/landing/landing.test.ts`).

The interface is Ukrainian by default with an English switch (`UA` / `EN`, remembered in the
browser). All texts live in `src/i18n/{en,uk}.ts`; the Ukrainian dictionary must define every key
and use the same placeholders (checked by the compiler and `i18n.test.ts`).

## What the demo shows

| Part | What it is |
|---|---|
| Game | A TypeScript port of the Python game engine, checked against `simulation/golden` traces in CI. |
| Backend roles | `src/demo/server.ts` plays coordinator, source and virtual controller in the page. |
| Radio channel (CSI) | A synthetic channel model, a detector and three live views (below). |
| 3D room | The play field inside a room (walls, window, furniture) with the router (TX) and receiver (RX): waves radiating from the router, the direct path, wall/floor/ceiling reflections with their reflection points, and the reflection off each person. |
| Play it yourself | Hold a footprints button on the picture (one per player, numbered; Space moves player 1): the simulated person walks at 1.4 m/s. |
| Controls on the picture | The host's icon toolbar (start, stop, confirm finish, reset, simulate a lost link to the device, round timings in a pop-up) and the hold-to-move button are drawn on the 3D view; names are tooltips and accessible labels. X / Y / Z (top-right) snap the camera to an axis view, the house resets it, dragging rotates the room (no zoom or pan, so the wheel keeps scrolling the page). |
| What the landing leaves out | The engineering selectors (game mode, players, source, scenario), the virtual-controller card, the motion timeline and the timings card: they stay in the host dashboard (`npm run dev`). The landing always runs build A (two players, each with a radio link and a position; the finish is decided by position, so there is no host "confirm finish" button there); mode B stays in the engine, the demo backend and the dashboard. |

## The synthetic CSI model (`src/csi`)

This is a **teaching model**, not a propagation simulator and not measured data. It shows how CSI
sensing works in principle.

* **Room.** `src/csi/room.ts` describes an 8 × 10 × 3 m room with the router (TX) and the receiver
  (RX) on shelves at the finish end. The static channel is computed from it with the image method:
  the direct path plus the six first-order reflections (four walls, floor, ceiling), each with its
  true length and a reflection loss. The 3D view draws exactly these paths (and the reflection
  points), so the picture and the numbers are the same thing. A wave pulse crossing the room is
  slowed about 60 million times so that the eye can follow it; distances are true, so a longer
  reflected path visibly arrives later (the delay spread that shapes the channel).
* **Channel.** 52 subcarriers (Wi-Fi HT20), 2.437 GHz, one measurement every 10 ms. A person adds
  one reflection whose path length (TX → person → RX) changes with their position:
  `H_k = Σ a_i e^{−j 2π (f_c + f_k) L_i / c} + A e^{−j 2π (f_c + f_k) L(t) / c} + noise`.
  Walking at 1.4 m/s spins the phase at about 20 Hz, so the amplitude `|H_k|` swings; a still
  person only adds a small breathing term (±1.5 mm of path length).
* **Calibration.** On an *empty* room for 1.5 s: per-subcarrier mean and the noise floor σ².
  A round can only start when the source is ready (calibrating sources are shown as such).
* **Detector.** Score = mean per-subcarrier amplitude variance over the last 0.4 s divided by the
  empty-room noise floor; refreshed 10 times a second. **MOVE** above 20, **STILL** below 5, in
  between **UNKNOWN** (the detector does not guess). Thresholds were chosen from simulated data:
  an empty or standing person scores 1.0–1.6, walking (even at 0.2 m/s) 170–260.
* **Latency.** The window is 0.4 s, so letting go of the button is noticed after about 0.4 s.
  That is the practical reason for the grace period after RED (the demo default is 1 s).
* **Interference.** A slider multiplies the noise (×1, ×3, ×5, ×7). Moderate interference makes
  a still person score ≈ 9 (UNKNOWN, nobody is punished); strong interference scores ≈ 25 (MOVE:
  a false alarm). The simple detector cannot tell high noise from motion; a real one would also
  estimate the noise floor adaptively.
* **Mode A.** Every player gets a separate radio link and a position from a stand-in for the
  experimental tracking layer. Telling real people apart from one channel is an open research
  question of the real project; the card says so.
* **Mode B.** No spatial view: the zone glows when it senses motion, nothing about position is shown.

The three views: the **waterfall** (subcarrier × time, colour = deviation from the recent average,
so a standing person is background and only change lights up), the **spectrum** (amplitude per
subcarrier now vs. the empty room), and the **motion score** on a log scale with the thresholds and
the game phase behind it.

## Performance and weak devices

The 3D scene is the costliest part of the page, so it is built to be cheap and to give way:

* **Switch and warning.** Under the picture: *Full / Economy / Off* and a warning that the scene keeps
  the processor and the graphics chip busy and drains the battery. The choice is remembered
  (`localStorage` `rlgl.quality`); `?quality=full|lite|off` in the URL overrides it.
* **Start-up guess.** A weak device (≤ 2 cores or ≤ 2 GB, data saver, reduced motion) starts with the
  scene **off** and a button to turn it on; a modest one (≤ 4 cores or ≤ 4 GB, a touch screen) starts in
  *Economy*; the rest in *Full*. Off means no WebGL context and no scene memory; the simulation, the
  controls and the radio channel work the same.
* **Frame-rate watchdog.** If a whole window of frames comes out too slowly the scene steps down
  (Full → Economy → Off) and says so; this is not remembered, so the next visit tries again. Only
  frames drawn one right after the other are timed (`FrameGaps` in `quality.ts`): a scene drawn on
  demand pauses whenever nothing changes, and such a pause is not a slow frame; the first 20 frames
  (shaders, textures) are left out too.
* **Economy** renders at pixel ratio 1 without antialiasing, without the warm point light and the 3D
  wave shell, at ≤ 24 fps with one pulse per path. **Full**: ≤ 40 fps, pixel ratio ≤ 1.5.
* **No wasted work.** The scene is drawn on demand and not at all while it is scrolled out of view or
  the tab is hidden; the 2D radio views do the same, at 20 fps, with no allocations in the paint loop.
  Snapshots for React are rebuilt ten times a second, not on every simulation tick.
* **Waves stay in the room.** The router's waves are clipped by the walls, floor and ceiling
  (`three/clip.ts`) and solid furniture hides the part of a wave behind it.

Measured on the built landing in headless Chromium (software GL, so absolute numbers are pessimistic),
30 s idle: live WebGL buffers 2 231 → 8 303 and growing (a leak: the room rebuilt its geometries ten
times a second without releasing them) before, constant at 215 after; main-thread load 27–54 % → 9–11 %.
Those measurements came from throw-away scripts that are not in the repository; the e2e test
`quality.spec.ts` only checks that a scrolled-away scene issues no draw calls.

## The product story and the 3D models (`src/landing/product`)

The top of the page is a tall section with a picture that stays on screen while six chapters change
with the scroll: the receiver tower, its lenses, the housing coming apart, the inside, the
transmitter node, and the radio link between the two. The scroll only writes a number (0..1) into a
ref; `chapters.ts` turns it into a camera pose, an "explode" amount and so on (pure functions, tested
in `chapters.test.ts`), and the scene follows on its own frame loop. React state changes once per
chapter, not per frame.

* **Models.** `rlgl_rx.glb` (the receiver tower) and `rlgl_tx.glb` (the transmitter node) come from the
  CAD export in `design/blender/web` (about 200 k and 103 k triangles). `design/blender/explode`
  builds `rlgl_explode.blend` from them and adds the **exploded view as a glTF animation**
  ("explode"): every screw is a part of its own that turns out of its hole, each part leaves along
  the direction it is assembled in (print guides), and a script checks that no two parts run into
  each other and that every part a chapter talks about is seen from that chapter's camera (see its
  README). They are recompressed for the page without touching the scene graph or the animation by
  `scripts/optimize-models.ps1` (`dedup`, `prune`, WebP textures, quantised and meshopt-compressed
  geometry): 2.0 and 1.0 MB in `apps/web/landing/public/models`. The meshopt decoder is bundled with
  the page and the textures are unpacked into `blob:` URLs, so the page still makes no request to
  anything but its own origin (the e2e test allows `data:` and `blob:` and nothing else).
* **How the parts move is not in the page's code.** The scene holds each model's "explode" action
  paused and sets its time every frame: the receiver's runs 0 -> 1 (the optics come out, chapter
  "housing") -> 2 (optics back in, rear cover, partition and charger out, the body lifted off the
  front panel so the LED board shows; chapter "inside"), the transmitter's 0 -> 1 (antenna, lid,
  board, charge module, cell). A device is taken apart or put together only while it is out of the
  picture or in its own chapter, never by playing the animation backwards in view. The camera of each
  chapter is in `cameras.json` (editable in the .blend, `export_explode.py -- cameras` writes it
  back); in the chapters about the parts (`shell`, `inside`, `node`) the camera goes round the
  subject as you scroll through the chapter (`sweep`), always along an arc, never through a device
  (`chapters.test.ts` checks the distance along the whole scroll).
* **After changing a model** rebuild the .blend and export (see `design/blender/explode/README.md`),
  run the script, then `npm run test` in `apps/web`. The page finds parts, materials and the
  animation **by name** (`lens_green`, `M_lens_red`, `M_role_ring`, the clip `explode`, ... see
  `models.ts`); a rename in the export would not fail loudly, the part would just stop moving or
  glowing, so `models.test.ts` checks the shipped files (the clip, its length, that every channel
  moves a named node, that the screws are separate moving parts; with `RLGL_MODELS_DIR=<folder>`, a
  candidate folder before it replaces them), and a development build prints a warning for every name
  it cannot find. The export keeps every material definition, extension and triangle of the source
  (compared file by file: 75/75 and 62/62 materials identical, 200 303 and 103 387 triangles).
* **A still picture costs no frames.** The frame driver asks the scene whether anything is changing
  (the scroll moved, the camera or a part has not arrived, a lens is fading, the radio link is
  shown, the transmitter's LED toggles) and draws only then: with the lights held and nobody
  scrolling, the canvas draws nothing at all (`story.spec.ts` counts the draw calls). The models are
  fetched and compiled only once the story is near the screen, and the shaders are compiled with
  `compileAsync` (in parallel where the browser can).
* **Why it matters: the first frames freeze a machine without a GPU.** The first real draw of the
  models (about 170 materials) blocked the main thread for 1.5 s with software rendering (a CI
  runner, an old PC), and the simulated radio channel is driven by timers on the same thread. The
  empty-room calibration (1.5 s) therefore took 3 to 5 s locally and more than 10 s on a CI runner,
  which is what broke nine landing e2e tests. Now: less work, and the calibration may catch up its
  whole length after a stall (`lab.ts`; a calibrated lab still replays at most 250 ms, so a sleeping
  tab does not replay minutes). Measured at one CPU core: calibration 5.2 s → 3.7 s with 3D (1.9 s
  without it). Known and not fixed: opening `/#demo` does not scroll to the anchor, because the
  content is built by script after the browser looked for it.
* **"Ready" means drawn.** The stand-in picture stays until the models have been on screen for three
  frames (the first frames compile the shaders), so there is never an empty canvas between the picture
  and the models. A canvas rebuilt for another quality (also when coming back to an earlier one)
  starts again from the picture.
* **Pictures instead of 3D.** `rx_hero`, `rx_inside` and `tx_hero` (WebP, 8 to 22 KB) are the CAD
  renders (`design/blender/web/previews`). They stand in while the models load and draw, when 3D
  quality is *Off* (a weak device, data saver, reduced motion) and when a model cannot be loaded (the
  page says so, and tries again if the quality is changed).
* **Quality.** The scene uses the same switch, frame limiter, off-screen pause and automatic
  step-down as the demo field (`features/game/three/FrameDriver.tsx` is shared). Both qualities keep
  the image-based lighting (`RoomEnvironment`, made once, no request): the screws, reflectors and
  handle are metal and turn black without something to reflect. *Economy* drops the coloured glow and
  simplifies the materials (no clear coat, sheen, anisotropy or normal maps; colour, metalness and
  roughness stay; *Full* gets them back, the cached models are restored).
* **No transmission pass.** The glass in the models (lenses, role ring, LED dome) is exported with
  transmission, which makes three.js draw the whole scene a second time on every frame. The page turns
  it into plain alpha blending: about half the draw calls (≈ 125 instead of ≈ 240 per frame), no
  off-screen pass. Measured on an RTX 2060 SUPER at 4K: 3.3 → 14.2 frames/s in *Full*; in a normal
  window both qualities reach their caps (≈ 30 and ≈ 20 frames/s while scrolling) before and after.
* **Lights.** The lenses are driven through their own materials (`M_lens_red`, `M_lens_green`): the
  tint is dimmed and the glow raised, never replaced. An unlit lens is dark and almost opaque.
* **Where the facts come from.** The texts use the final print guides in `design/print` (one ESP32-S3
  in the receiver, three protected 18650 cells in parallel, PETG or ASA, 78 × 54 × 165 mm) and the
  sizes measured on the models. The older `RLGL_Tower_parameters.md` (two cells, about 380 g, tipping
  angles) is superseded, so those figures are deliberately not shown. Every device figure on the page is
  marked as a CAD value or an estimate, and the hero says nothing is printed, assembled or measured.

Not checked: how it looks and runs on a real GPU or a phone. All pictures and timings so far are
from headless Chromium with software rendering.

## What it proves and what it does not

It proves that the explanation is coherent and that the game logic reacts to a detector's decisions
the way the real pipeline would (latency, UNKNOWN, false alarms). It proves nothing about how well
real Wi-Fi hardware senses people: that is validated separately on physical equipment, and every
screen says so.

## Running and publishing

```powershell
cd apps/web
npm run dev:landing      # http://localhost:5174/red-green-light/
npm run build:landing    # apps/web/dist-landing
npm run preview:landing  # http://localhost:4173/red-green-light/
npm run e2e:landing      # builds, serves under /red-green-light/ and tests it in Chromium
```

`.github/workflows/pages.yml` deploys `dist-landing` to GitHub Pages on pushes to `main`
(one-time: repository Settings → Pages → Source: GitHub Actions).

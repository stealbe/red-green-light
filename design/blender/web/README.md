# Web models for the landing page (Blender → GLB)

Shaded, web-sized copies of the two devices, made from the final Fusion exports (`../../print/*/…step` and the printed-part STLs).
Nothing in `apps/web` uses them yet.

| File | What |
|---|---|
| `rlgl_tx.glb` / `rlgl_tx.blend` | **transmitter** (Node TX), 4.2 MB, 103 k triangles |
| `rlgl_rx.glb` / `rlgl_rx.blend` | **receiver** (traffic-light tower), 7.1 MB, 184 k triangles |
| `previews/*.png` | Cycles previews (outside, back, cut-away without the shell; `tx_detail_front` = ring and LED) |
| `web_prepare.py` | the whole preparation in one script |
| `render_preview.py` | studio lighting + previews |
| `glb_info.py` | prints what a `.glb` holds (size, triangles, extensions, node tree) |

Units: metres, **y up** (glTF). The origin is the centre of the footprint on the ground (z = 0 in CAD). The receiver is 0.078 × 0.054 × 0.165 m,
the transmitter 0.046 × 0.032 × 0.243 m with the antenna.

## Rebuild

```
# once: STEP -> raw GLB (cascadio, installed into the project folder, nothing outside it)
python -m pip install --target _pylib cascadio numpy
python -I -c "import sys; sys.path.insert(0,'_pylib'); import cascadio; cascadio.step_to_glb(r'..\..\print\transmitter\RLGL_node_tx_assembly.step', r'_work\tx_raw.glb', tol_linear=0.05, tol_angular=0.35, merge_primitives=False)"
python -I -c "import sys; sys.path.insert(0,'_pylib'); import cascadio; cascadio.step_to_glb(r'..\..\print\receiver\RLGL_assembly.step', r'_work\rx_raw.glb', tol_linear=0.05, tol_angular=0.35, merge_primitives=False)"
# Blender 5.1: shading, grouping, decimation, GLB
blender -b --factory-startup --python web_prepare.py -- tx build        # or rx; "report" only lists the parts
blender -b --factory-startup rlgl_tx.blend --python render_preview.py -- tx 64
python -I glb_info.py rlgl_tx.glb rlgl_rx.glb
```

How it works: the raw GLB keeps the STEP colours, which are used to recognise parts; the printed parts are not taken from it but from the named STLs
(`BODY`, `SLEEVE`, `LID`, `LENS_red` …), so they carry stable names and their own materials. Everything small (board, cells, wires) is merged by group and colour.
Meshes are decimated per part (`caps` in the script), shaded smooth by angle, and the grain normal map is a generated, tileable 512 px texture.

## Scene structure (what the page can address)

Transmitter `RLGL_NODE_TX`: `printed` (`sleeve`, `lid`, `base`), `lights` (`role_ring`, `power_led`, `led_leads`, `led_resistor`), `rf` (`antenna`, `sma_connector`, `pigtail`),
`fasteners` (`screws`, `inserts`), `board` (≈30 meshes by material, `board_pcb`, `board_gold`, …), `power` (`battery_wrap`, `battery_steel`, `battery_tabs`, `charger_pcb`, `charger_usbc_*`, `wires_*`).

Receiver `RLGL_RX_TOWER`: `shell` (`body`, `front_panel`, `rear_cover`, `partition`, `handle`, `cell_bar`, `accent_inlay`), `light_red` / `light_green` (`lens_*`, `reflector_*`, `flange_*`, `visor_*`),
`feet` (`foot_fl/fr/rl/rr`), `controls` (`slider_knob`, `pipe_bezel`, switch and LED parts), `board`, `ledboard`, `batteries`, `charger`, `buzzer`, `fasteners` (`screws`), `wiring` (`wire_*`).
Each group is an empty at the origin, so the page can move a whole group (explode view) or one part.

## Materials the page is expected to drive

| Material | Where | Default | Suggested use |
|---|---|---|---|
| `M_role_ring` | transmitter role ring | amber, emissive 0.6 | set `emissive` / `emissiveIntensity` to the role colour and the pulse |
| `M_led_power` | transmitter power LED | red, emissive 3 | blink or dim it |
| `M_lens_red`, `M_lens_green` | receiver lenses | tinted, `alphaMode: BLEND`, emissive 0.8 | on / off by `emissiveIntensity` (0 = dark lens) |
| `M_graphite`, `M_graphite_light` | printed shell | PETG graphite with a fine grain normal map | static |
| `M_knob_orange`, `M_accent_amber` | slider knob, front inlay | orange / amber | static |

Extensions used: `KHR_materials_clearcoat`, `KHR_materials_emissive_strength`, `KHR_materials_sheen` (all in three r187, the version of `apps/web`). No Draco or meshopt:
the landing page must not load decoders from a CDN (it is checked to make no network request). Serve the files gzip/brotli compressed.

## Not done / not verified

- **Not tested in three.js or in the landing page.** Only Cycles renders (Khronos PBR Neutral, the same tone mapping as three's `NeutralToneMapping`) and the file structure were checked.
- Internals are cut down for size: the board and its parts are merged by colour and decimated, screw threads are coarse. They are for an exploded or cut-away view, not for a close-up.
- Colours of the board and part materials come from the STEP, the PBR recipes (metal / glossy / matte) are my choice by colour, not measured.
- Receiver lenses are alpha-blended, not true transmission (three would need an extra pass); sorting against the reflector may need `depthWrite=false` on the lens.
- Handle of the receiver is exported folded (as in the CAD); its pivot is not set up for animation.
- Model sizes are heavy for a first-paint asset (4–7 MB before compression): load them lazily, or ask me for a lighter "exterior only" variant.
- The Fusion documents were not open while this was done: the models come from the STEP files exported earlier, which match the last transmitter changes (LED, clipped ribs) and the receiver export.

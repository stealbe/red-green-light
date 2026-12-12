"""
Exports from rlgl_explode.blend (read only, the .blend is not saved):

    blender -b --factory-startup rlgl_explode.blend --scene RX --python export_explode.py -- glb out/rlgl_rx.glb
    blender -b --factory-startup rlgl_explode.blend --scene TX --python export_explode.py -- glb out/rlgl_tx.glb
    blender -b --factory-startup rlgl_explode.blend --python export_explode.py -- cameras

glb      the active scene's device with one glTF animation "explode" (time in seconds = the page's
         explode value; fps is 100, sampled every frame). The two devices share this .blend, so
         Blender gave the transmitter's duplicate names a ".001" suffix: it is removed in the file
         (and the names are checked to be unique per file).
cameras  writes the chapter cameras of the STORY scene (moved by hand in Blender) back to the
         page's cameras.json.

Then: ..\\..\\..\\scripts\\optimize-models.ps1 compresses the GLBs into the page.
"""

import json
import os
import re
import struct
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CAMERAS_JSON = os.path.join(REPO, "apps", "web", "src", "landing", "product", "cameras.json")
SUFFIX = re.compile(r"\.\d{3}$")


def export_glb(path):
    scene = bpy.context.scene
    assert scene.name in ("RX", "TX"), "run with --scene RX or --scene TX (got %s)" % scene.name
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.frame_set(0)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_active_scene=True,
        export_apply=True,
        export_yup=True,
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_extras=False,
        export_animations=True,
        export_animation_mode="ACTIVE_ACTIONS",
        export_nla_strips_merged_animation_name="explode",
        export_force_sampling=True,
        export_frame_step=1,
        export_frame_range=False,
        export_optimize_animation_size=True,
        export_anim_slide_to_zero=False,
    )
    fix_names(path)


def fix_names(path):
    """Drops Blender's .001 suffixes from every name in the GLB's JSON; names must stay unique."""
    with open(path, "rb") as f:
        data = f.read()
    magic, version, _ = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67, "not a GLB"
    json_len, json_type = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20 : 20 + json_len].decode("utf-8"))
    rest = data[20 + json_len :]
    changed = 0
    for key in ("nodes", "meshes", "materials", "images", "textures", "animations", "scenes"):
        seen = set()
        for item in doc.get(key, []):
            name = item.get("name")
            if name is None:
                continue
            clean = SUFFIX.sub("", name)
            if clean != name:
                changed += 1
            if key in ("nodes", "materials", "animations"):
                assert clean not in seen, "two %s named %s in %s" % (key, clean, path)
                seen.add(clean)
            item["name"] = clean
    raw = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    raw += b" " * ((4 - len(raw) % 4) % 4)
    out = struct.pack("<III", magic, version, 12 + 8 + len(raw) + len(rest)) + struct.pack("<II", len(raw), json_type) + raw + rest
    with open(path, "wb") as f:
        f.write(out)
    anims = doc.get("animations", [])
    accessors = doc["accessors"]
    for a in anims:
        times = [accessors[s["input"]]["max"][0] for s in a["samplers"]]
        print("EXPORT %s: animation %r, %d channels, %.2f s" % (os.path.basename(path), a.get("name"), len(a["channels"]), max(times)))
    print("EXPORT %s: %d KB, %d nodes, %d names cleaned" % (path, len(out) // 1024, len(doc["nodes"]), changed))


def r4(v):
    return [round(x, 4) for x in v]


def export_cameras():
    story = bpy.data.scenes["STORY"]
    with open(CAMERAS_JSON, encoding="utf-8") as f:
        cams = json.load(f)
    for i, chapter in enumerate(cams):
        for key, suffix in (("", ""), ("sweep", "_sweep")):
            name = "cam_%d_%s%s" % (i, chapter, suffix)
            cam = story.objects.get(name)
            if cam is None:
                continue
            look = story.objects[name + "_look"]
            pose = cams[chapter] if not key else cams[chapter].setdefault("sweep", {})
            gl = lambda v: [v.x, v.z, -v.y]
            pose["camera"] = r4(gl(cam.matrix_world.translation))
            pose["look"] = r4(gl(look.matrix_world.translation))
    with open(CAMERAS_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(cams, f, indent=2)
        f.write("\n")
    print("EXPORT cameras ->", CAMERAS_JSON)


args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
if args[:1] == ["glb"]:
    export_glb(os.path.join(HERE, args[1]) if not os.path.isabs(args[1]) else args[1])
elif args[:1] == ["cameras"]:
    export_cameras()
else:
    raise SystemExit("usage: ... --python export_explode.py -- glb <file> | cameras")

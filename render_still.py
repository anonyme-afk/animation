# -*- coding: utf-8 -*-
"""
render_still.py — Rend une image clé du .blend en headless.

Exemple :
  blender -b blend/observateur.blend -P render_still.py -- \
      --frame 480 --out outputs/stills/test.png --preset preview --res 960x540

Options : --frame, --out, --preset (final_still|preview|animation), --res WxH,
          --samples N, --volumes 0|1, --exposure X, --threads N
"""

import os
import sys
import time

import bpy

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
from observateur import render  # noqa: E402


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {}
    i = 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        v = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("--") else "1"
        out[k] = v
        i += 2
    return out


def main():
    a = _args()
    scene = bpy.context.scene
    preset = a.get("preset", "preview")
    rx = ry = None
    if "res" in a:
        rx, ry = [int(v) for v in a["res"].lower().split("x")]
    samples = int(a["samples"]) if "samples" in a else None
    q = render.setup_render(scene, preset=preset, res_x=rx, res_y=ry, res_percent=100,
                            samples=samples)
    if "volumes" in a:
        show = a["volumes"] not in ("0", "false", "False")
        for name in ('Vol_Nuages_Principaux', 'Vol_Halo_Fissure', 'Vol_Brume_Vallée'):
            ob = bpy.data.objects.get(name)
            if ob is not None:
                ob.hide_render = not show
    if "exposure" in a:
        scene.view_settings.exposure = float(a["exposure"])
    if "threads" in a:
        scene.render.threads_mode = 'FIXED'
        scene.render.threads = int(a["threads"])
    frame = int(a.get("frame", 1))
    scene.frame_set(frame)
    out = a.get("out", os.path.join(ROOT, "outputs", "stills", f"still_f{frame:03d}.png"))
    if not os.path.isabs(out):
        out = os.path.join(ROOT, out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    scene.render.filepath = out
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDER_OK frame={frame} preset={preset} samples={scene.cycles.samples} "
          f"res={scene.render.resolution_x}x{scene.render.resolution_y} "
          f"time={time.time() - t:.1f}s -> {out}", flush=True)


if __name__ == "__main__":
    main()

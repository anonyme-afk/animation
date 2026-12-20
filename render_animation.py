# -*- coding: utf-8 -*-
"""
render_animation.py — Rend l'animation image par image (reprise possible).

Exemple :
  blender -b blend/observateur.blend -P render_animation.py -- \
      --preset animation --start 1 --end 600 --outdir outputs/frames_anim \
      --res 1280x720 --samples 12

Chaque image est écrite dans <outdir>/f_0001.png … f_0600.png.
Les images déjà présentes sont ignorées (reprise après interruption).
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
    preset = a.get("preset", "animation")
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
    if a.get("denoise", "1") in ("0", "false", "False"):
        scene.cycles.use_denoising = False
    start = int(a.get("start", scene.frame_start))
    end = int(a.get("end", scene.frame_end))
    step = int(a.get("step", 1))
    outdir = a.get("outdir", os.path.join(ROOT, "outputs", "frames_anim"))
    if not os.path.isabs(outdir):
        outdir = os.path.join(ROOT, outdir)
    os.makedirs(outdir, exist_ok=True)
    skip_existing = a.get("overwrite", "0") not in ("1", "true")
    renumber = a.get("renumber", "1") not in ("0", "false")
    scene.render.image_settings.file_format = 'PNG'
    t_all = time.time()
    done = 0
    for idx, f in enumerate(range(start, end + 1, step), start=1):
        fname = f"f_{idx:04d}.png" if renumber else f"f_{f:04d}.png"
        path = os.path.join(outdir, fname)
        if skip_existing and os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        scene.frame_set(f)
        scene.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        done += 1
        print(f"ANIM_FRAME {f} ({fname}) time={time.time() - t:.1f}s total={time.time() - t_all:.0f}s",
              flush=True)
    print(f"ANIM_DONE frames={done} elapsed={time.time() - t_all:.0f}s outdir={outdir}", flush=True)


if __name__ == "__main__":
    main()

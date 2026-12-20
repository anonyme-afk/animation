# -*- coding: utf-8 -*-
"""
render_heros.py — Rend les images clés 1920x1080 de « L'Observateur ».

À lancer sur le .blend sauvegardé :
  blender -b blend/observateur.blend -P render_heros.py -- --samples 4 --volumes 0

Les images sont écrites dans outputs/stills/heros/hero_fXXXX.png.
Le preset « final_still » est utilisé ; sur la machine CPU 4 cœurs du mini-PC,
les volumes sont désactivés (--volumes 0) pour rester dans un temps raisonnable :
le ciel pré-calculé, les rayons additifs, la nébuleuse et la fissure fournissent
l'atmosphère. Sur une station GPU, relancer avec --volumes 1.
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

HERO_FRAMES = [1, 240, 330, 470, 600]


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
    samples = int(a.get("samples", 4))
    q = render.setup_render(scene, preset="final_still", res_x=1920, res_y=1080, res_percent=100,
                            samples=samples)
    scene.cycles.adaptive_threshold = 0.09
    scene.cycles.adaptive_min_samples = 2
    show_vol = a.get("volumes", "0") not in ("0", "false")
    for name in ('Vol_Nuages_Principaux', 'Vol_Halo_Fissure', 'Vol_Brume_Vallée'):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            ob.hide_render = not show_vol
    outdir = a.get("outdir", os.path.join(ROOT, "outputs", "stills", "heros"))
    if not os.path.isabs(outdir):
        outdir = os.path.join(ROOT, outdir)
    os.makedirs(outdir, exist_ok=True)
    frames = [int(x) for x in a["frames"].split(",")] if "frames" in a else HERO_FRAMES
    for f in frames:
        path = os.path.join(outdir, f"hero_f{f:04d}.png")
        if a.get("overwrite", "1") == "0" and os.path.exists(path):
            continue
        scene.frame_set(f)
        scene.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"HERO_DONE frame={f} time={time.time() - t:.0f}s -> {path}", flush=True)


if __name__ == "__main__":
    main()

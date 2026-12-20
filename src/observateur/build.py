# -*- coding: utf-8 -*-
"""
build.py — Orchestrateur de la scène « L'Observateur ».

Construit l'intégralité de la scène dans l'ordre des dépendances :
  1. Monde / ciel procédural + volumes de nuages + voile « au-delà » ;
  2. Fissure surnaturelle ;
  3. Œil organique colossal ;
  4. Environnement terrestre (terrain, lac, rochers, arbres morts, monolithes,
     forêt, village) ;
  5. Humains, campement, oiseaux ;
  6. Particules Geometry Nodes ;
  7. Éclairage + rayons volumétriques ;
  8. Caméra + animation ;
  9. Compositing + colorimétrie ;
 10. Réglages de rendu Cycles et sauvegarde .blend.

Chaque système vit dans son propre module et expose une fonction build_*().
"""

import os
import time

import bpy

from . import utils as U
from .config import P, DIRS
from . import sky, fissure, oeil, environnement, humains, particules, eclairage, camera, \
    compositing, animation, render


def _project_root():
    # src/observateur/build.py → racine du projet
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _make_collections():
    names = [
        "00_CAMERA", "01_CIEL_VOLUMES", "02_FISSURE", "03_OEIL", "04_AU_DELA",
        "05_TERRAIN", "06_EAU", "07_ROCHERS_ARBRES", "08_FORET", "09_VILLAGE",
        "10_RUINES", "11_HUMAINS", "12_CAMPEMENT", "13_OISEAUX", "14_PARTICULES",
        "15_ECLAIRAGE", "16_RAYONS_VOLUMETRIQUES",
    ]
    return {n: U.get_collection(n) for n in names}


def _scene_basics(scene):
    scene.name = "Observateur"
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.frame_start = P.frame_start
    scene.frame_end = P.frame_end
    scene.render.fps = P.fps
    scene.render.fps_base = 1.0


def build_all(save_path=None, preset="final_still"):
    t0 = time.time()
    scene = U.reset_scene()
    _scene_basics(scene)
    cols = _make_collections()

    print("[Observateur] 1/10 Ciel procédural + volumes…", flush=True)
    sky.build_world(scene)
    sky.build_cloud_volumes(cols["01_CIEL_VOLUMES"])
    sky.build_nebula_veil(cols["04_AU_DELA"])

    print("[Observateur] 2/10 Fissure…", flush=True)
    fissure.build_fissure(cols["02_FISSURE"], cols["02_FISSURE"])

    print("[Observateur] 3/10 Œil…", flush=True)
    oeil.build_eye(cols["03_OEIL"], cols["03_OEIL"])

    print("[Observateur] 4/10 Environnement…", flush=True)
    environnement.build_environment(cols["05_TERRAIN"], cols["06_EAU"], cols["07_ROCHERS_ARBRES"],
                                    cols["08_FORET"], cols["09_VILLAGE"], cols["10_RUINES"])

    print("[Observateur] 5/10 Humains + campement + oiseaux…", flush=True)
    humains.build_humans_system(cols["11_HUMAINS"], cols["12_CAMPEMENT"], cols["13_OISEAUX"])

    print("[Observateur] 6/10 Particules…", flush=True)
    particules.build_particles(cols["14_PARTICULES"])

    print("[Observateur] 7/10 Éclairage + rayons…", flush=True)
    eclairage.build_lighting(cols["15_ECLAIRAGE"], cols["16_RAYONS_VOLUMETRIQUES"])

    print("[Observateur] 8/10 Caméra…", flush=True)
    camera.build_camera(scene, cols["00_CAMERA"])

    print("[Observateur] 9/10 Compositing…", flush=True)
    compositing.build_compositing(scene)

    print("[Observateur] 10/10 Animation + rendu…", flush=True)
    animation.animate_all(scene)
    render.setup_render(scene, preset=preset)

    # statistiques
    nb_obj = len(bpy.data.objects)
    nb_mesh = len(bpy.data.meshes)
    tris = 0
    for m in bpy.data.meshes:
        tris += sum(max(1, len(p.vertices) - 2) for p in m.polygons)
    print(f"[Observateur] Scène construite : {nb_obj} objets, {nb_mesh} maillages, "
          f"~{tris} triangles, {len(bpy.data.materials)} matériaux, "
          f"{len(bpy.data.node_groups)} node groups — {time.time() - t0:.1f}s", flush=True)

    if save_path is None:
        save_path = os.path.join(_project_root(), DIRS.blend, "observateur.blend")
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=save_path, compress=True)
    print(f"[Observateur] Sauvegardé : {save_path} ({os.path.getsize(save_path) / 1e6:.1f} Mo)",
          flush=True)
    return scene


def main():
    preset = os.environ.get("OBS_PRESET", "final_still")
    save_path = os.environ.get("OBS_SAVE", None)
    build_all(save_path=save_path, preset=preset)


if __name__ == "__main__":
    main()

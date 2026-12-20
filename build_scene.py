# -*- coding: utf-8 -*-
"""
build_scene.py — Point d'entrée pour construire la scène « L'Observateur ».

Utilisable de deux façons :
  1. En ligne de commande :
        blender -b -P build_scene.py
  2. Dans une session Blender ouverte (MCP Blender) :
        exec(compile(open('/config/projects/observateur/build_scene.py').read(),
                     '/config/projects/observateur/build_scene.py', 'exec'),
             {'__file__': '/config/projects/observateur/build_scene.py', '__name__': '__main__'})

Variables d'environnement :
  OBS_PRESET : preset de rendu (final_still | preview | animation)
  OBS_SAVE   : chemin de sauvegarde du .blend (défaut : blend/observateur.blend)
"""

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

# Rechargement propre des modules lors des itérations dans une session vivante
import importlib
import observateur
from observateur import config, utils, sky, fissure, oeil, environnement, humains, \
    particules, eclairage, camera, compositing, animation, render, build

for _m in (config, utils, sky, fissure, oeil, environnement, humains, particules, eclairage,
           camera, compositing, animation, render, build):
    importlib.reload(_m)

if __name__ == "__main__":
    build.main()

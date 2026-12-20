# -*- coding: utf-8 -*-
"""
hdri.py — Vrais environnements HDRI (Poly Haven, CC0) pour le ciel.

Deux HDRI équirectangulaires « pure sky » 2k sont utilisés :
  * assets/hdri/qwantani_sunset_puresky_2k.hdr  → ciel naturel de jour (coucher)
  * assets/hdri/qwantani_night_puresky_2k.hdr   → ciel nocturne étoilé
Ils remplacent (ou complètent) les cartes procédurales de skyworld.py et sont
mélangés par le paramètre animé `Darkness` dans le shader de Monde.

Crédit : HDRI par Poly Haven (polyhaven.com), licence CC0.
"""

import os

import bpy

from . import utils as U

ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "assets", "hdri")

HDRI_FILES = {
    "jour": "qwantani_sunset_puresky_2k.hdr",
    "nuit": "qwantani_night_puresky_2k.hdr",
}


def load_hdri(kind):
    """Charge (ou récupère) un HDRI, l'emballe dans le .blend et le retourne."""
    fn = HDRI_FILES[kind]
    name = "HDRI_" + fn.replace(".hdr", "")
    img = bpy.data.images.get(name)
    if img is not None:
        return img
    path = os.path.join(ASSET_DIR, fn)
    if not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=False)
    img.name = name
    try:
        img.colorspace_settings.name = 'Linear Rec.709'
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def available():
    return all(os.path.exists(os.path.join(ASSET_DIR, fn)) for fn in HDRI_FILES.values())

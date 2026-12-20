# -*- coding: utf-8 -*-
"""
camera.py — Caméra cinématographique et animation de travelling.

Un seul plan-séquence de 25 s : la caméra commence en plan large derrière les
silhouettes humaines (ciel naturel, vallée, montagnes), avance lentement,
s'élève et bascule vers le ciel lorsque la fissure s'ouvre, puis pousse vers
l'Œil qui émerge et abaisse son regard sur le monde.

Les clés (position, cible, focale) sont définies dans config.CAMERA_KEYS.
"""

import bpy
from mathutils import Vector

from . import utils as U
from .config import P, CAMERA_KEYS


def build_camera(scene, col):
    cam_data = bpy.data.cameras.new("Camera_Observateur")
    cam_data.lens = 24.0
    cam_data.sensor_fit = 'HORIZONTAL'
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.5
    cam_data.clip_end = 40000.0
    # profondeur de champ douce (f/8) : garde le premier plan et l'Œil nets
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 8.0
    cam_data.dof.focus_distance = 60.0

    cam = bpy.data.objects.new("Camera_Observateur", cam_data)
    U.link_object(cam, col)
    cam.rotation_mode = 'QUATERNION'
    scene.camera = cam

    prev_q = None
    for frame, pos, target, lens in CAMERA_KEYS:
        p = Vector(pos)
        t = Vector(target)
        cam.location = p
        q = (t - p).to_track_quat('-Z', 'Y')
        if prev_q is not None:
            q.make_compatible(prev_q)
        prev_q = q.copy()
        cam.rotation_quaternion = q
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_quaternion', frame=frame)
        cam_data.lens = lens
        cam_data.keyframe_insert('lens', frame=frame)
        # mise au point : sur les humains au début, sur la fissure/œil ensuite
        focus = (t - p).length * (0.10 if frame <= 200 else 1.0)
        cam_data.dof.focus_distance = max(10.0, focus)
        cam_data.dof.keyframe_insert('focus_distance', frame=frame)

    U.set_interpolation(cam, interp='BEZIER', handle='AUTO_CLAMPED')
    U.set_interpolation(cam_data, interp='BEZIER', handle='AUTO_CLAMPED')

    # ---- repères de timeline (lisibilité du .blend) ----------------------------
    markers = [
        ("00_Ciel_naturel", 1), ("01_Assombrissement", 90), ("02_Naissance_fissure", 196),
        ("03_Dechirure", 262), ("04_Reveil_oeil", 350), ("05_Regard", 450),
        ("06_Conclusion", 545),
    ]
    for name, f in markers:
        scene.timeline_markers.new(name, frame=f)

    U.REGISTRY['camera'] = {'objet': cam, 'data': cam_data}
    return cam

# -*- coding: utf-8 -*-
"""
organique.py — Mouvements organiques et micro-détails animés de la scène.

Presets de respiration (BREATH) appliqués aux rigs, plus :
  * hésitations de la caméra (micro-secousses + respiration du cadre) ;
  * clignements et micro-saccades de l'Œil, pulsations de l'iris ;
  * frémissement de la fissure et des tentacules ;
  * dérive des nuages, de la nébuleuse et de la brume ;
  * flammes du feu de camp (balancement + vacillement de la lumière) ;
  * balancement de la lanterne.
Toutes les clés sont déterministes (seed du projet).
"""

import math
import random

import bpy

from . import utils as U
from .config import P


def _fcurves(idb):
    return U.iter_fcurves(idb)


def _add_offset(idb, data_path, index, offsets, base_at):
    """Ajoute des offsets (frame, delta) à une F-Curve existante (clés additionnelles)."""
    for fc in _fcurves(idb):
        if fc.data_path == data_path and fc.array_index == index:
            for frame, delta in offsets:
                val = fc.evaluate(frame) + delta
                fc.keyframe_points.insert(frame, val, options={'FAST'})
            fc.update()
            return True
    return False


def breath(idb, amp, period, phase=0.0, path='location', index=1, frames=None):
    """Respiration : oscillation sinusoïdale douce ajoutée à une F-Curve."""
    frames = frames or range(P.frame_start, P.frame_end + 1, 6)
    offs = [(f, amp * math.sin(2.0 * math.pi * (f - P.frame_start) / period + phase)) for f in frames]
    return _add_offset(idb, path, index, offs, None)


def apply_camera_life():
    """Micro-mouvements « caméra tenue à l'épaule » : translations + rotation subtile."""
    cam = U.REGISTRY.get('camera', {}).get('objet')
    if cam is None:
        return
    rnd = random.Random(P.seed + 777)
    for f in range(P.frame_start, P.frame_end + 1, 5):
        t = (f - P.frame_start) / 24.0
        # respiration du cadre (très faible, 1–2 cm), + hésitations
        dx = 0.012 * math.sin(t * 0.9 + 0.4) + 0.006 * math.sin(t * 2.3 + 1.1)
        dz = 0.010 * math.sin(t * 1.3 + 2.0) + 0.004 * math.sin(t * 3.1)
        if rnd.random() < 0.06:
            dx += rnd.uniform(-0.01, 0.01)
            dz += rnd.uniform(-0.008, 0.008)
        _add_offset(cam, 'location', 0, [(f, dx)], None)
        _add_offset(cam, 'location', 2, [(f, dz)], None)
    # micro-roulis du cadre
    for f in range(P.frame_start, P.frame_end + 1, 7):
        t = (f - P.frame_start) / 24.0
        roll = 0.0022 * math.sin(t * 0.75 + 0.8) + 0.0008 * math.sin(t * 2.9 + 0.3)
        q = cam.rotation_quaternion.copy()
        from mathutils import Quaternion
        q_roll = Quaternion((0.0, 1.0, 0.0), roll)  # axe de visée approx. -Z → Y local
        qq = q @ q_roll
        cam.rotation_quaternion = qq
        cam.keyframe_insert('rotation_quaternion', frame=f)
    U.set_interpolation(cam, interp='BEZIER', handle='AUTO_CLAMPED')


def apply_eye_life():
    """Clignements, saccades, pulsation de l'iris et frémissement de la paupière."""
    e = U.REGISTRY.get('oeil', {})
    rig = e.get('rig')
    if rig is None:
        return
    rnd = random.Random(P.seed + 888)
    # blinks après l'ouverture de l'œil (image 452+)
    for f in (470, 512, 561, 589):
        dur = rnd.uniform(4, 7)
        for k, (df, amt) in enumerate(((0, 0.0), (dur * 0.35, 0.85), (dur * 0.6, 0.95),
                                      (dur, 0.0))):
            fr = int(f + df)
            pitch = math.radians(38.0) * amt
            e['paup_h'].rotation_euler = (pitch, 0.0, 0.0)
            e['paup_h'].keyframe_insert('rotation_euler', frame=fr)
            e['paup_b'].rotation_euler = (-math.radians(15.0) * amt * 0.6, 0.0, 0.0)
            e['paup_b'].keyframe_insert('rotation_euler', frame=fr)
    # micro-saccades du globe (variation fine de yaw/pitch)
    for f in range(455, P.frame_end + 1, 9):
        jitter_p = rnd.uniform(-0.0018, 0.0018)
        jitter_y = rnd.uniform(-0.0022, 0.0022)
        _add_offset(rig, 'rotation_euler', 0, [(f, jitter_p)], None)
        _add_offset(rig, 'rotation_euler', 2, [(f, jitter_y)], None)
    # pulsation de la lueur de l'iris (battements de cœur de l'entité)
    v = e.get('Iris_Lueur')
    if v is not None:
        for k in range(0, 16):
            f = 455 + k * 9
            base = v.outputs[0].default_value
            # la valeur a déjà été animée : léger sur-éclat périodique
            _add_offset(v.id_data, 'nodes["Iris_Lueur"].outputs[0].default_value', 0,
                        [(f, 0.22)], None)
    # frémissement des paupières (micro-tenseur)
    for f in range(460, P.frame_end + 1, 11):
        _add_offset(e['paup_h'], 'rotation_euler', 0, [(f, rnd.uniform(-0.004, 0.004))], None)
    U.set_interpolation(e['paup_h'], interp='BEZIER', handle='AUTO_CLAMPED')
    U.set_interpolation(e['paup_b'], interp='BEZIER', handle='AUTO_CLAMPED')
    U.set_interpolation(rig, interp='BEZIER', handle='AUTO_CLAMPED')


def apply_fissure_life():
    """Frémissement des lèvres de la fissure, des éclats et des tentacules."""
    f = U.REGISTRY.get('fissure', {})
    rnd = random.Random(P.seed + 999)
    rim = f.get('rim')
    if rim is not None:
        for fr in range(230, P.frame_end + 1, 8):
            amp = 0.012 * (0.4 + 0.6 * abs(math.sin(fr * 0.05)))
            _add_offset(rim, 'scale', 2, [(fr, rnd.uniform(-amp, amp))], None)
            _add_offset(rim, 'scale', 0, [(fr, rnd.uniform(-amp, amp) * 0.6)], None)
    for i, ob in enumerate(f.get('shards', [])[:42]):
        period = rnd.uniform(30, 90)
        phase = rnd.uniform(0, 6.28)
        axis = rnd.choice((0, 1, 2))
        for fr in range(230, P.frame_end + 1, 10):
            amp = 0.10 * math.sin(2 * math.pi * fr / period + phase)
            _add_offset(ob, 'rotation_euler', axis, [(fr, amp)], None)
            _add_offset(ob, 'location', axis, [(fr, amp * 0.6)], None)
    for ob in f.get('tendrils', []):
        for fr in range(230, P.frame_end + 1, 12):
            amp = 0.02 * math.sin(fr * 0.08 + rnd.uniform(0, 6))
            _add_offset(ob, 'scale', 1, [(fr, amp)], None)


def apply_atmosphere_life():
    """Dérive des nuages/nébuleuse et vacillement du feu + lanterne."""
    vol = U.REGISTRY.get('volumes', {}).get('Vol_Nuages_Principaux')
    if vol is not None:
        v = vol['Temps'].outputs[0]
        # micro-rafales du vent : sinus irrégulier ajouté à la dérive linéaire
        for k in range(12):
            fr = P.frame_start + k * 50
            t = v.evaluate(fr) if hasattr(v, 'evaluate') else 0.0
            U.key_socket(v, fr, t + 0.08 * math.sin(k * 1.7))
    neb = U.REGISTRY.get('nebuleuse')
    if neb:
        for fr in range(220, P.frame_end + 1, 15):
            amp = 0.015 * math.sin(fr * 0.03)
            _add_offset(neb['objet'], 'rotation_euler', 1, [(fr, amp)], None)
    lum = U.REGISTRY.get('lumieres', {})
    feu = lum.get('feu')
    if feu is not None:
        rnd = random.Random(P.seed + 1234)
        for fr in range(P.frame_start, 310, 3):
            base = feu.data.energy
            fk = 0.85 + 0.30 * abs(math.sin(fr * 0.53) * math.cos(fr * 0.21 + 1.4))
            _add_offset(feu.data, 'energy', 0, [(fr, base * (fk - 1.0) * 0.5)], None)
    lant = lum.get('lanterne')
    if lant is not None:
        for fr in range(P.frame_start, P.frame_end + 1, 8):
            swing = 0.04 * math.sin(fr * 0.09)
            _add_offset(lant, 'location', 0, [(fr, swing)], None)


def apply_all():
    apply_camera_life()
    apply_eye_life()
    apply_fissure_life()
    apply_atmosphere_life()

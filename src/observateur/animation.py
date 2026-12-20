# -*- coding: utf-8 -*-
"""
animation.py — Chef d'orchestre de l'animation (600 images / 25 s / 24 fps).

Toutes les valeurs sont issues de config.TIMELINE. Ce module applique les
keyframes à chaque système via le registre partagé (U.REGISTRY) :
  * ciel (monde) et volumes de nuages ;
  * fissure (étirement, émissions, éclairs) ;
  * œil (apparition, paupières, pupille, regard, lueur de l'iris) ;
  * lumières, rayons volumétriques, particules, village, feu de camp ;
  * exposition du compositing.
"""

import math

import bpy

from . import utils as U
from .config import P, TIMELINE


# ---------------------------------------------------------------------------
#  HELPERS
# ---------------------------------------------------------------------------
def _tl(name):
    return TIMELINE[name]


def _interp(name, frame):
    keys = TIMELINE[name]
    if frame <= keys[0][0]:
        return keys[0][1]
    if frame >= keys[-1][0]:
        return keys[-1][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= frame <= f1:
            t = (frame - f0) / (f1 - f0) if f1 > f0 else 1.0
            return v0 + (v1 - v0) * t
    return keys[-1][1]


def _scaled(name, factor, offset=0.0):
    return [(f, v * factor + offset) for f, v in TIMELINE[name]]


def _linear(name, v0, v1):
    return [(P.frame_start, v0), (P.frame_end, v1)]


# ---------------------------------------------------------------------------
#  CIEL & VOLUMES
# ---------------------------------------------------------------------------
def animate_sky():
    sky = U.REGISTRY['sky']
    U.key_sequence(sky['Darkness'].outputs[0], _tl('darkness'))
    if sky.get('Storm') is not None:
        U.key_sequence(sky['Storm'].outputs[0], _tl('storm'))
    if sky.get('Temps') is not None:
        U.key_sequence(sky['Temps'].outputs[0], _linear('temps', 0.0, 3.2))
    # halo solaire : s'éteint avec l'assombrissement
    U.key_sequence(sky['SunGlow'].outputs[0],
                   [(f, max(0.0, 1.0 - d * 1.15)) for f, d in _tl('darkness')])
    U.key_sequence(sky['FissureGlow'].outputs[0], _scaled('fissure_em', 0.08))
    if sky.get('Stars') is not None:
        U.key_sequence(sky['Stars'].outputs[0],
                       [(f, min(1.0, d * d * 0.85)) for f, d in _tl('darkness')])
    U.key_sequence(sky['SkyStrength'].outputs[0],
                   [(f, 1.0 - 0.38 * d) for f, d in _tl('darkness')])

    # ---- volumes --------------------------------------------------------------
    vols = U.REGISTRY.get('volumes', {})
    vn = vols.get('Vol_Nuages_Principaux')
    if vn:
        U.key_sequence(vn['Temps'].outputs[0], _linear('t', 0.0, 2.4))
        U.key_sequence(vn['Ouverture'].outputs[0], _tl('ouverture'))
        # nuages plus denses quand l'orage monte, puis percés par la fissure
        U.key_sequence(vn['Densite'].outputs[0],
                       [(f, 0.0034 + 0.0018 * s) for f, s in _tl('storm')])
        U.key_sequence(vn['Orage'].outputs[0], _tl('storm'))
    vh = vols.get('Vol_Halo_Fissure')
    if vh:
        U.key_sequence(vh['Temps'].outputs[0], _linear('t', 0.0, 5.0))
        U.key_sequence(vh['Lueur'].outputs[0], _scaled('fissure_em', 1.0 / 6.5))
    vf = vols.get('Vol_Brume_Vallée')
    if vf:
        U.key_sequence(vf['Temps'].outputs[0], _linear('t', 0.0, 1.4))
        U.key_sequence(vf['Brouillard'].outputs[0], _tl('fog'))

    # ---- nébuleuse « au-delà » -------------------------------------------------
    neb = U.REGISTRY.get('nebuleuse')
    if neb:
        U.key_sequence(neb['Temps'].outputs[0], _linear('t', 0.0, 2.6))
        U.key_sequence(neb['Lueur'].outputs[0], _tl('nebuleuse'))
        # le voile reste réduit à néant avant l'ouverture de la fissure
        ob = neb['objet']
        for frame, sc in [(1, (0.001, 1.0, 0.001)), (214, (0.001, 1.0, 0.001)),
                          (240, (0.30, 1.0, 0.14)), (280, (0.62, 1.0, 0.48)),
                          (325, (0.88, 1.0, 0.82)), (370, (1.0, 1.0, 1.0)), (600, (1.0, 1.0, 1.0))]:
            ob.scale = sc
            ob.keyframe_insert('scale', frame=frame)
        U.set_interpolation(ob, interp='BEZIER', handle='AUTO_CLAMPED')


# ---------------------------------------------------------------------------
#  FISSURE
# ---------------------------------------------------------------------------
def animate_fissure():
    f = U.REGISTRY['fissure']
    rig = f['rig']

    # --- la déchirure s'étire verticalement puis s'ouvre en grand -------------
    scale_keys = [
        (1, (0.03, 1.0, 0.0008)), (190, (0.03, 1.0, 0.0008)), (200, (0.52, 1.0, 0.004)),
        (222, (0.68, 1.0, 0.10)), (258, (0.86, 1.0, 0.46)), (300, (0.96, 1.0, 0.84)),
        (338, (1.0, 1.0, 1.0)), (600, (1.0, 1.0, 1.0)),
    ]
    for frame, sc in scale_keys:
        rig.scale = sc
        rig.keyframe_insert('scale', frame=frame)
    U.set_interpolation(rig, interp='BEZIER', handle='AUTO_CLAMPED')

    vals = f['values']
    em_keys = _tl('fissure_em')
    U.key_sequence(vals['Fissure_Emission'].outputs[0], em_keys)
    U.key_sequence(vals['Fissure_Ramif_Emission'].outputs[0], _scaled('fissure_em', 0.65))
    U.key_sequence(vals['Fissure_Tentacule_Emission'].outputs[0], _scaled('fissure_em', 0.45))
    U.key_sequence(vals['Fissure_Eclat_Emission'].outputs[0], _scaled('fissure_em', 0.8))
    U.key_sequence(vals['Fissure_Roche_Veines'].outputs[0], _scaled('fissure_em', 0.06))
    U.key_sequence(vals['Temps_Plasma'].outputs[0], _linear('t', 0.0, 9.0))
    U.key_sequence(vals['Temps_Plasma2'].outputs[0], _linear('t', 4.0, 12.0))
    U.key_sequence(vals['Temps_Plasma3'].outputs[0], _linear('t', 8.0, 16.0))

    # --- éclairs : valeur de base + pics brutaux --------------------------------
    v_ec = vals['Eclairs_Intensite'].outputs[0]
    for frame, val in _tl('eclairs'):
        U.key_socket(v_ec, frame, val)
    spikes = [(224, 3.2), (230, 0.25), (247, 4.5), (252, 0.3), (289, 3.8), (296, 0.4),
              (318, 5.5), (324, 0.35), (356, 3.0), (390, 4.2), (398, 0.4), (441, 3.4),
              (476, 5.0), (484, 0.4), (521, 3.6), (556, 4.4), (563, 0.5), (588, 3.2)]
    for frame, mult in spikes:
        base = _interp('eclairs', frame)
        U.key_socket(v_ec, frame, base * mult, interp='LINEAR')


# ---------------------------------------------------------------------------
#  ŒIL
# ---------------------------------------------------------------------------
def animate_eye():
    e = U.REGISTRY['oeil']
    rig = e['rig']
    cx, cy, cz = P.oeil_centre

    # --- apparition : l'œil avance depuis la profondeur et grandit -------------
    for frame in (1, 288, 292, 318, 370, 425, 462, 600):
        p = _interp('oeil_avance', frame)
        ps = p * p * (3 - 2 * p)
        if p <= 0.0:
            # œil absent (réduit à néant derrière les nuages) avant son apparition
            rig.location = (cx, cy + 1400.0, cz)
            rig.scale = (0.001, 0.001, 0.001)
        else:
            rig.location = (cx, U.lerp(P.oeil_y_debut, cy, ps), cz)
            s = U.lerp(0.06, 1.0, ps)
            rig.scale = (s, s, s)
        rig.keyframe_insert('location', frame=frame)
        rig.keyframe_insert('scale', frame=frame)
    U.set_interpolation(rig, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- regard : rotation (pitch vers le bas + micro-saccades en yaw) ---------
    rig.rotation_mode = 'XYZ'
    frames = sorted(set([f for f, _ in TIMELINE['gaze_pitch']] + [f for f, _ in TIMELINE['gaze_yaw']]))
    for frame in frames:
        pitch = math.radians(_interp('gaze_pitch', frame))
        yaw = math.radians(_interp('gaze_yaw', frame))
        rig.rotation_euler = (pitch, 0.0, yaw)
        rig.keyframe_insert('rotation_euler', frame=frame)
    U.set_interpolation(rig, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- paupières ---------------------------------------------------------------
    for frame, open_v in TIMELINE['paupieres']:
        e['paup_h'].rotation_euler = (math.radians(38.0) * (1.0 - open_v), 0.0, 0.0)
        e['paup_h'].keyframe_insert('rotation_euler', frame=frame)
        e['paup_b'].rotation_euler = (-math.radians(15.0) * (1.0 - open_v), 0.0, 0.0)
        e['paup_b'].keyframe_insert('rotation_euler', frame=frame)
    U.set_interpolation(e['paup_h'], interp='BEZIER', handle='AUTO_CLAMPED')
    U.set_interpolation(e['paup_b'], interp='BEZIER', handle='AUTO_CLAMPED')

    # --- pupille (shape key Dilatation) -----------------------------------------
    sk = e['shape_dilatation']
    for frame, dil in TIMELINE['pupille']:
        sk.value = U.clamp((dil - 1.0) / 0.6, 0.0, 1.0)
        sk.keyframe_insert('value', frame=frame)
    U.set_interpolation(e['pupille'].data.shape_keys, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- lueur de l'iris ----------------------------------------------------------
    U.key_sequence(e['Iris_Lueur'].outputs[0], _tl('iris_lueur'))


# ---------------------------------------------------------------------------
#  LUMIÈRES, PARTICULES, DÉCORS ANIMÉS
# ---------------------------------------------------------------------------
def animate_lights_and_misc():
    L = U.REGISTRY['lumieres']

    # --- soleil ------------------------------------------------------------------
    sun = L['soleil'].data
    U.key_sequence_sun = None
    for frame, energy in TIMELINE['sun_energy']:
        sun.energy = energy
        sun.keyframe_insert('energy', frame=frame)
    U.set_interpolation(sun, interp='BEZIER', handle='AUTO_CLAMPED')
    sun_cols = [(1, (1.0, 0.62, 0.34)), (140, (1.0, 0.55, 0.30)), (210, (1.0, 0.36, 0.22)),
                (280, (0.80, 0.22, 0.26)), (360, (0.50, 0.25, 0.42)), (600, (0.45, 0.28, 0.50))]
    for frame, col in sun_cols:
        sun.color = col
        sun.keyframe_insert('color', frame=frame)
    U.set_interpolation(sun, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- lune ----------------------------------------------------------------------
    lune = L['lune'].data
    for frame, e in [(1, 0.0), (220, 0.0), (300, 0.16), (380, 0.34), (470, 0.48), (600, 0.42)]:
        lune.energy = e
        lune.keyframe_insert('energy', frame=frame)
    U.set_interpolation(lune, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- surfaces lumineuses de la fissure ----------------------------------------
    for key, factor in (('area_violette', 1.05), ('area_cyan', 0.62)):
        light = L[key].data
        keys = [(1, 0.0), (214, 0.0), (240, 0.12), (270, 0.45), (320, 0.85), (400, 1.0),
                (480, 1.12), (600, 1.0)]
        for frame, v in keys:
            light.energy = 4.0e7 * factor * v
            light.keyframe_insert('energy', frame=frame)
        U.set_interpolation(light, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- lumière douce dédiée à l'Œil (reflet cornéen + modelé de l'iris) ------------
    if 'oeil_key' in L:
        ok = L['oeil_key'].data
        for frame, v in [(1, 0.0), (300, 0.0), (340, 0.25), (380, 0.65), (430, 1.0), (600, 1.0)]:
            ok.energy = 0.55e5 * v
            ok.keyframe_insert('energy', frame=frame)
        U.set_interpolation(ok, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- projecteur de l'Œil ---------------------------------------------------------
    spot = L['spot'].data
    for frame, e in TIMELINE['spot_energy']:
        spot.energy = e
        spot.keyframe_insert('energy', frame=frame)
    U.set_interpolation(spot, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- rayons crépusculaires --------------------------------------------------------
    for key in ('rayon_a', 'rayon_b'):
        light = L[key].data
        for frame, v in [(1, 0.0), (222, 0.0), (270, 0.25), (330, 0.7), (430, 1.0), (520, 1.25),
                         (600, 1.05)]:
            light.energy = 1.8e6 * v
            light.keyframe_insert('energy', frame=frame)
        U.set_interpolation(light, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- feu de camp + lanterne (avec scintillement) ----------------------------------
    for light_key, base in (('feu', 1400.0), ('lanterne', 140.0)):
        light = L[light_key].data
        for frame, v in TIMELINE['campfire']:
            light.energy = base * v
            light.keyframe_insert('energy', frame=frame)
        # scintillement
        if light_key == 'feu':
            for frame in range(1, 300, 7):
                v = _interp('campfire', frame)
                flick = 0.82 + 0.36 * abs(math.sin(frame * 0.37) * math.cos(frame * 0.13 + 1.0))
                light.energy = base * v * flick
                light.keyframe_insert('energy', frame=frame)
        U.set_interpolation(light, interp='BEZIER', handle='AUTO_CLAMPED')

    # --- particules -------------------------------------------------------------------
    pv = U.REGISTRY.get('particules', {}).get('values', {})
    if pv:
        U.key_sequence(pv['Particules_Lueur'].outputs[0], _scaled('fissure_em', 0.10))
        U.key_sequence(pv['Pluie_Lueur'].outputs[0], _scaled('fissure_em', 0.14))
        U.key_sequence(pv['Cendres_Lueur'].outputs[0], _scaled('fissure_em', 0.06))
        U.key_sequence(pv['Braises_Lueur'].outputs[0], _scaled('campfire', 8.0))

    # --- décor animé ------------------------------------------------------------------
    terr = U.REGISTRY.get('terrain', {})
    if 'Village_Lueur' in terr:
        U.key_sequence(terr['Village_Lueur'].outputs[0], _scaled('village', 24.0))
    if 'Terrain_Jour' in terr:
        U.key_sequence(terr['Terrain_Jour'].outputs[0],
                       [(f, 1.0 - d) for f, d in _tl('darkness')])
    if 'Runes_Lueur' in terr:
        U.key_sequence(terr['Runes_Lueur'].outputs[0],
                       [(1, 0.0), (220, 0.0), (290, 0.8), (350, 2.6), (430, 5.5), (520, 4.6),
                        (600, 5.0)])

    hum = U.REGISTRY.get('humains', {})
    if 'Feu_Intensite' in hum:
        U.key_sequence(hum['Feu_Intensite'].outputs[0], _scaled('campfire', 48.0))
        U.key_sequence(hum['Temps_Feu'].outputs[0], _linear('t', 0.0, 14.0))
        U.key_sequence(hum['Lanterne_Intensite'].outputs[0], _scaled('campfire', 30.0))

    # --- rayons volumétriques (toutes les copies de matériau) ------------------------
    ray = U.REGISTRY.get('rayons')
    if ray:
        keys_l = [(1, 0.0), (220, 0.0), (270, 0.08), (330, 0.17), (420, 0.26), (500, 0.32),
                  (600, 0.28)]
        for cv in ray['copies']:
            U.key_sequence(cv['Rayons_Lueur'].outputs[0], keys_l)
            U.key_sequence(cv['Temps_Rayons'].outputs[0], _linear('t', 0.0, 3.0))

    # --- exposition du compositing ---------------------------------------------------
    comp = U.REGISTRY.get('compositor', {})
    if 'expo' in comp:
        U.key_sequence(comp['expo'], _tl('compo_expo'))


# ---------------------------------------------------------------------------
#  ENTRÉE
# ---------------------------------------------------------------------------
def animate_all(scene):
    scene.frame_start = P.frame_start
    scene.frame_end = P.frame_end
    scene.render.fps = P.fps
    scene.render.fps_base = 1.0
    animate_sky()
    animate_fissure()
    animate_eye()
    animate_lights_and_misc()
    # micro-mouvements organiques (respiration, clignements, vent, vacillements)
    from . import organique
    organique.apply_all()
    scene.frame_set(P.frame_start)
    return True

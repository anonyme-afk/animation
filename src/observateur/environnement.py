# -*- coding: utf-8 -*-
"""
environnement.py — Le monde terrestre sous l'Observateur.

  * Terrain : heightfield non uniforme (dense au premier plan, étendu jusqu'aux
    montagnes lointaines) : crête, vallée, lac, contreforts, chaîne enneigée.
  * Lac      : plan d'eau réfléchissant.
  * Rochers  : blocs détaillés sur la crête et dans la vallée.
  * Arbres morts : silhouettes torturées sur la crête (générés récursivement).
  * Monolithes : cercle de pierres levées avec runes faiblement luminescentes.
  * Forêt    : centaines de conifères instanciés sur les pentes.
  * Village  : maisons, église, fenêtres chaudes animées (s'éteignent).
"""

import math
import random

import bpy
from mathutils import Vector

from . import utils as U
from .config import P

WATER_Z = -52.0


# ---------------------------------------------------------------------------
#  FONCTION DE HAUTEUR DU TERRAIN (utilisée aussi par les humains, arbres...)
# ---------------------------------------------------------------------------
def terrain_height(x, y):
    """Élévation du terrain (m) en coordonnée monde (x, y)."""
    # crête principale du premier plan
    ridge_mod = 1.0 + 0.16 * math.sin(x * 0.035 + 0.4) + 0.10 * math.sin(x * 0.011 + 1.3)
    ridge = P.crete_z * math.exp(-((y - P.crete_y - 2.0) / 24.0) ** 2) * ridge_mod
    # éminence derrière la caméra
    behind = 15.0 * math.exp(-((y + 170.0) / 62.0) ** 2) * (0.6 + 0.4 * math.cos(x * 0.02))
    ridge_noise = 1.7 * U.fbm(x * 0.06, y * 0.06, 1.7, 4)
    # descente vers la vallée
    drop = -46.0 * U.smoothstep(-25.0, 420.0, y)
    # cuvette du lac
    lake = -28.0 * math.exp(-((x + 60.0) / 420.0) ** 2 - ((y - 760.0) / 300.0) ** 2)
    # collines intermédiaires
    hills = 55.0 * U.smoothstep(650.0, 1900.0, y) * (0.4 + 0.6 * U.fbm(x * 0.0011 + 4.1, y * 0.0011, 0.3, 5))
    # ondulations de la vallée
    vn = 7.0 * U.fbm(x * 0.006, y * 0.006, 5.5, 4) * U.smoothstep(60.0, 300.0, y)
    # épaules montagneuses latérales qui encadrent la scène
    side = 120.0 * U.smoothstep(650.0, 1900.0, abs(x)) \
        * (0.5 + 0.5 * U.fbm(x * 0.0015 + 7.0, y * 0.0012, 2.2, 4)) * U.smoothstep(-200.0, 300.0, y)
    # contreforts puis haute chaîne
    mt_mask = U.smoothstep(2600.0, 5200.0, y)
    rid = U.ridged(x * 0.00085 + 0.3, y * 0.00085 + 1.2, 0.0, 5, 2.1, 0.52)
    mt = (260.0 + 560.0 * rid ** 1.4) * mt_mask * (0.55 + 0.45 * U.fbm(x * 0.0005, y * 0.0005, 9.0, 3))
    far_mask = U.smoothstep(5600.0, 7600.0, y)
    far = far_mask * (380.0 + 300.0 * U.ridged(x * 0.00045 + 11.0, y * 0.00045 + 3.0, 0.0, 4))
    # micro-relief de la crête
    micro = 0.9 * U.fbm(x * 0.18, y * 0.18, 3.3, 3) * math.exp(-((y - P.crete_y) / 35.0) ** 2)
    return ridge + behind + ridge_noise + drop + lake + hills + vn + side + mt + far + micro - 2.0


# ---------------------------------------------------------------------------
#  MATÉRIAU TERRAIN
# ---------------------------------------------------------------------------
def _mat_terrain():
    """Terrain : matériau procédural allégé (1 bruit) pour rester rendable CPU."""
    mat = U.new_material("Mat_Terrain")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.86
    p.inputs['Specular IOR Level'].default_value = 0.35

    geo = U.node(nt, 'ShaderNodeNewGeometry', (-1500, 0))
    sep_p = U.node(nt, 'ShaderNodeSeparateXYZ', (-1300, 160))
    sep_n = U.node(nt, 'ShaderNodeSeparateXYZ', (-1300, -80))
    nt.links.new(geo.outputs['Position'], sep_p.inputs[0])
    nt.links.new(geo.outputs['Normal'], sep_n.inputs[0])
    v_day = U.value_node(nt, "Terrain_Jour", 1.0, (-1500, 420))

    n1 = U.noise_node(nt, scale=0.014, detail=3.0, roughness=0.6, loc=(-1050, 260),
                      vector=geo.outputs['Position'])

    # herbe (vert sombre ↔ vert sec) et roche (grise ↔ brune)
    grass = U.mix_color(nt, n1.outputs['Fac'], (0.028, 0.046, 0.018, 1.0),
                        (0.085, 0.072, 0.032, 1.0), loc=(-800, 300))
    rock = U.mix_color(nt, n1.outputs['Fac'], (0.050, 0.045, 0.040, 1.0),
                       (0.145, 0.125, 0.105, 1.0), loc=(-800, 80))
    # pente → roche
    slope = U.node(nt, 'ShaderNodeMapRange', (-1050, -260))
    slope.interpolation_type = 'SMOOTHSTEP'
    slope.inputs['From Min'].default_value = 0.62
    slope.inputs['From Max'].default_value = 0.88
    slope.inputs['To Min'].default_value = 1.0
    slope.inputs['To Max'].default_value = 0.0
    nt.links.new(sep_n.outputs[2], slope.inputs['Value'])
    grass_rock = U.mix_color(nt, slope.outputs[0], grass.outputs[2], rock.outputs[2], loc=(-560, 200))

    # altitude : rive sombre → herbe → roc → neige
    h_map = U.node(nt, 'ShaderNodeMapRange', (-1050, -480))
    h_map.inputs['From Min'].default_value = -55.0
    h_map.inputs['From Max'].default_value = 260.0
    nt.links.new(sep_p.outputs[2], h_map.inputs['Value'])
    alt_ramp = U.ramp_node(nt, [
        (0.00, (0.035, 0.030, 0.024, 1.0)),
        (0.14, (0.075, 0.065, 0.045, 1.0)),
        (0.42, (0.115, 0.105, 0.090, 1.0)),
        (0.72, (0.20, 0.195, 0.20, 1.0)),
        (0.90, (0.52, 0.55, 0.60, 1.0)),
        (1.00, (0.78, 0.80, 0.86, 1.0)),
    ], loc=(-800, -480), input_socket=h_map.outputs[0])
    col_alt = U.mix_color(nt, 0.55, grass_rock.outputs[2], alt_ramp.outputs[0], loc=(-320, 160))

    # perspective aérienne
    dist = U.node(nt, 'ShaderNodeMapRange', (-1050, -760))
    dist.inputs['From Min'].default_value = 900.0
    dist.inputs['From Max'].default_value = 7000.0
    nt.links.new(sep_p.outputs[1], dist.inputs['Value'])
    dist2 = U.math_node(nt, 'MULTIPLY', dist.outputs[0], 0.80, loc=(-850, -760), clamp=True)
    haze_col = U.mix_color(nt, v_day.outputs[0], (0.42, 0.47, 0.58, 1.0), (0.028, 0.034, 0.062, 1.0),
                           loc=(-640, -760))
    col_final = U.mix_color(nt, dist2.outputs[0], col_alt.outputs[2], haze_col.outputs[2],
                            loc=(-80, 160))
    nt.links.new(col_final.outputs[2], p.inputs['Base Color'])

    bump = U.bump_node(nt, n1.outputs['Fac'], strength=0.55, distance=1.6, loc=(-320, -220))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    U.REGISTRY.setdefault('terrain', {})['Terrain_Jour'] = v_day
    return mat


def _mat_eau():
    mat = U.new_material("Mat_Eau_Lac")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.008, 0.022, 0.034, 1.0)
    p.inputs['Roughness'].default_value = 0.035
    p.inputs['IOR'].default_value = 1.333
    p.inputs['Specular IOR Level'].default_value = 0.75
    p.inputs['Coat Weight'].default_value = 0.25
    geo = U.node(nt, 'ShaderNodeNewGeometry', (-800, 0))
    n = U.noise_node(nt, scale=0.09, detail=4.0, roughness=0.55, distortion=0.4, loc=(-560, 0),
                     vector=geo.outputs['Position'])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.18, distance=1.5, loc=(-300, -120))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    return mat


def _mat_rocher():
    mat = U.new_material("Mat_Rocher")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.80
    geo = U.node(nt, 'ShaderNodeNewGeometry', (-900, 0))
    n = U.noise_node(nt, scale=0.9, detail=7.0, roughness=0.62, distortion=0.5, loc=(-680, 0),
                     vector=geo.outputs['Position'])
    ramp = U.ramp_node(nt, [
        (0.28, (0.028, 0.026, 0.025, 1.0)),
        (0.52, (0.085, 0.076, 0.068, 1.0)),
        (0.78, (0.17, 0.15, 0.13, 1.0)),
    ], loc=(-460, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.8, distance=0.35, loc=(-460, -200))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    return mat


def _mat_arbre_mort():
    mat = U.new_material("Mat_ArbreMort")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.88
    tc = U.node(nt, 'ShaderNodeTexCoord', (-900, 0))
    mp = U.mapping_node(nt, tc.outputs['Object'], scale=(2.5, 2.5, 0.35), loc=(-700, 0))
    n = U.noise_node(nt, scale=1.0, detail=6.0, roughness=0.62, distortion=0.4, loc=(-480, 0),
                     vector=mp.outputs[0])
    ramp = U.ramp_node(nt, [(0.3, (0.012, 0.010, 0.010, 1.0)), (0.7, (0.060, 0.048, 0.040, 1.0))],
                       loc=(-260, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.9, distance=0.08, loc=(-260, -180))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    return mat


def _mat_monolithe():
    mat = U.new_material("Mat_Monolithe")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.72
    tc = U.node(nt, 'ShaderNodeTexCoord', (-1000, 0))
    n = U.noise_node(nt, scale=0.35, detail=6.0, roughness=0.6, distortion=0.4, loc=(-780, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.3, (0.020, 0.022, 0.028, 1.0)), (0.7, (0.095, 0.095, 0.10, 1.0))],
                       loc=(-560, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.7, distance=0.12, loc=(-560, -180))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    # runes : réseau de Voronoi sur la face avant, émission cyan animée
    vor = U.node(nt, 'ShaderNodeTexVoronoi', (-780, -380), feature='DISTANCE_TO_EDGE')
    vor.inputs['Scale'].default_value = 2.4
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    rune_ramp = U.ramp_node(nt, [(0.0, (1, 1, 1, 1)), (0.055, (0, 0, 0, 1))], loc=(-560, -380),
                            input_socket=vor.outputs['Distance'])
    v_runes = U.value_node(nt, "Runes_Lueur", 0.0, (-780, -620))
    rs = U.math_node(nt, 'MULTIPLY', rune_ramp.outputs[0], v_runes.outputs[0], loc=(-320, -380))
    p.inputs['Emission Color'].default_value = (0.18, 0.65, 1.0, 1.0)
    nt.links.new(rs.outputs[0], p.inputs['Emission Strength'])
    U.REGISTRY.setdefault('terrain', {})['Runes_Lueur'] = v_runes
    return mat


def _mat_conifere():
    mat = U.new_material("Mat_Conifere")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.82
    tc = U.node(nt, 'ShaderNodeTexCoord', (-900, 0))
    n = U.noise_node(nt, scale=1.5, detail=5.0, roughness=0.6, loc=(-680, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.3, (0.006, 0.016, 0.010, 1.0)), (0.7, (0.028, 0.055, 0.026, 1.0))],
                       loc=(-460, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    return mat


def _mat_herbe():
    """Touffes d'herbe : lames vert sombre, translucides sous la lumière rasante."""
    mat = U.new_material("Mat_Herbe")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.75
    p.inputs['Specular IOR Level'].default_value = 0.4
    tc = U.node(nt, 'ShaderNodeTexCoord', (-800, 0))
    n = U.noise_node(nt, scale=8.0, detail=3.0, roughness=0.6, loc=(-600, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.25, (0.010, 0.030, 0.008, 1.0)), (0.6, (0.045, 0.075, 0.020, 1.0)),
                           (0.9, (0.11, 0.13, 0.045, 1.0))], loc=(-380, 0),
                      input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    # translucidité : la lumière traverse les lames
    p.inputs['Subsurface Weight'].default_value = 0.05
    p.inputs['Subsurface Radius'].default_value = (0.4, 0.6, 0.2)
    p.inputs['Subsurface Scale'].default_value = 0.05
    return mat


def _make_grass_tuft_mesh(name, rnd, mat, blades=9, h=0.55):
    """Touffe de lames courbées (triangles fins) pour le premier plan."""
    verts, faces = [], []
    for _ in range(blades):
        a = rnd.uniform(0, 6.283)
        lean = rnd.uniform(0.15, 0.6)
        hh = h * rnd.uniform(0.55, 1.25)
        w = rnd.uniform(0.018, 0.035)
        bx, by = rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05)
        base = len(verts)
        steps = 4
        for k in range(steps + 1):
            t = k / steps
            spread = lean * (t ** 1.6) * hh
            zz = hh * t
            xx = bx + math.cos(a) * spread
            yy = by + math.sin(a) * spread
            ww = w * (1.0 - t * 0.92)
            verts.append((xx - math.sin(a) * ww, yy + math.cos(a) * ww, zz))
            verts.append((xx + math.sin(a) * ww, yy - math.cos(a) * ww, zz))
        for k in range(steps):
            i = base + k * 2
            faces.append((i, i + 1, i + 3, i + 2))
    obj = U.new_mesh_object(name, verts, faces, None, materials=[mat], smooth=True)
    return obj


def build_foreground_grass(col, count=220):
    """Dense tapis d'herbe devant la caméra : donne de la profondeur au premier plan."""
    rnd = random.Random(P.seed + 777)
    mat = _mat_herbe()
    meshes = []
    for i in range(6):
        ob = _make_grass_tuft_mesh(f"Herbe_Mesh_{i}", rnd, mat, blades=rnd.randint(7, 13),
                                  h=rnd.uniform(0.35, 0.75))
        meshes.append(ob.data)
        bpy.data.objects.remove(ob)
    objs = []
    for i in range(count):
        # bords gauche/droit et avant de la crête (zone visible hors des humains)
        side = rnd.choice((-1, 1))
        x = side * rnd.uniform(1.5, 30.0)
        y = rnd.uniform(-95.0, -45.0)
        if abs(x) < 8.5 and abs(y + 67.0) < 8.0:
            continue
        z = terrain_height(x, y)
        s = rnd.uniform(0.7, 1.8)
        ob = bpy.data.objects.new(f"Herbe_{i:03d}", rnd.choice(meshes))
        ob.location = (x, y, z - 0.02)
        ob.rotation_euler = (0, 0, rnd.uniform(0, 6.283))
        ob.scale = (s, s, s * rnd.uniform(0.8, 1.3))
        U.link_object(ob, col)
        objs.append(ob)
    return objs


def _mat_village():
    mat = U.new_material("Mat_Village_Murs")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.85
    tc = U.node(nt, 'ShaderNodeTexCoord', (-900, 0))
    n = U.noise_node(nt, scale=1.2, detail=5.0, roughness=0.6, loc=(-680, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.3, (0.035, 0.030, 0.028, 1.0)), (0.7, (0.14, 0.12, 0.10, 1.0))],
                       loc=(-460, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    return mat


def _mat_vitres():
    mat = U.new_material("Mat_Vitres_Village")
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (400, 0))
    em = U.node(nt, 'ShaderNodeEmission', (160, 0))
    em.inputs['Color'].default_value = (1.0, 0.52, 0.18, 1.0)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    v = U.value_node(nt, "Village_Lueur", 22.0, (-120, 0))
    nt.links.new(v.outputs[0], em.inputs['Strength'])
    U.REGISTRY.setdefault('terrain', {})['Village_Lueur'] = v
    return mat


# ---------------------------------------------------------------------------
#  TERRAIN / EAU
# ---------------------------------------------------------------------------
def _grid_axis(segments):
    vals = []
    for a, b, step in segments:
        n = max(1, int(round((b - a) / step)))
        for i in range(n):
            vals.append(a + (b - a) * i / n)
    vals.append(segments[-1][1])
    return vals


def build_terrain(col):
    xs = _grid_axis([(-4200, -1400, 280), (-1400, -160, 62), (-160, 160, 4.0),
                     (160, 1400, 62), (1400, 4200, 280)])
    ys = _grid_axis([(-460, -150, 15.5), (-150, 130, 2.8), (130, 420, 14.5),
                     (420, 1400, 33), (1400, 3000, 80), (3000, 5400, 160),
                     (5400, 9000, 300)])
    nx, ny = len(xs), len(ys)
    verts = []
    for j in range(ny):
        y = ys[j]
        for i in range(nx):
            x = xs[i]
            verts.append((x, y, terrain_height(x, y)))
    faces = []
    for j in range(ny - 1):
        row = j * nx
        row2 = row + nx
        for i in range(nx - 1):
            faces.append((row + i, row + i + 1, row2 + i + 1, row2 + i))
    mat = _mat_terrain()
    obj = U.new_mesh_object("Terrain", verts, faces, col, materials=[mat], smooth=True)
    U.REGISTRY.setdefault('terrain', {})['objet'] = obj
    return obj


def build_water(col):
    mat = _mat_eau()
    w, h = 1900.0, 1100.0
    cx, cy = -20.0, 740.0
    verts = [(cx - w / 2, cy - h / 2, WATER_Z), (cx + w / 2, cy - h / 2, WATER_Z),
             (cx + w / 2, cy + h / 2, WATER_Z), (cx - w / 2, cy + h / 2, WATER_Z)]
    obj = U.new_mesh_object("Lac", verts, [(0, 1, 2, 3)], col, materials=[mat], smooth=False)
    return obj


# ---------------------------------------------------------------------------
#  ROCHERS
# ---------------------------------------------------------------------------
def _make_rock_mesh(name, rnd, mat, segs=20, rings=12):
    R = 1.0
    verts = [(0.0, 0.0, R)]
    for i in range(1, rings):
        phi = math.pi * i / rings
        for j in range(segs):
            th = 2 * math.pi * j / segs
            verts.append((R * math.sin(phi) * math.cos(th), R * math.sin(phi) * math.sin(th),
                          R * math.cos(phi)))
    verts.append((0.0, 0.0, -R))
    faces = []
    for j in range(segs):
        faces.append((0, 1 + j, 1 + (j + 1) % segs))
    for i in range(rings - 2):
        a = 1 + i * segs
        b = a + segs
        for j in range(segs):
            j2 = (j + 1) % segs
            faces.append((a + j, b + j, b + j2, a + j2))
    last = len(verts) - 1
    a = 1 + (rings - 2) * segs
    for j in range(segs):
        faces.append((last, a + (j + 1) % segs, a + j))
    # déformation rocheuse (facettes + bruit)
    sx, sy, sz = rnd.uniform(0.8, 1.5), rnd.uniform(0.8, 1.4), rnd.uniform(0.55, 1.0)
    off = rnd.uniform(0, 100)
    out = []
    for (x, y, z) in verts:
        d = 1.0 + 0.34 * U.fbm(x * 1.3 + off, y * 1.3, z * 1.3, 4) + 0.10 * U.fbm(x * 3.5, y * 3.5, z * 3.5 + off, 2)
        out.append((x * d * sx, y * d * sy, z * d * sz))
    obj = U.new_mesh_object(name, out, faces, None, materials=[mat], smooth=True)
    return obj


def build_rocks(col):
    rnd = random.Random(P.seed + 33)
    mat = _mat_rocher()
    meshes = []
    for i in range(4):
        ob = _make_rock_mesh(f"Rocher_Mesh_{i}", rnd, mat)
        meshes.append(ob.data)
        bpy.data.objects.remove(ob)
    objs = []
    # blocs sur la crête (premier plan)
    for i in range(46):
        x = rnd.uniform(-26.0, 26.0)
        y = rnd.uniform(-88.0, -52.0)
        if abs(x) < 7.0 and abs(y + 68.0) < 9.0:
            x += 12.0
        s = rnd.uniform(0.35, 1.9)
        z = terrain_height(x, y) + s * 0.15
        ob = bpy.data.objects.new(f"Rocher_Crete_{i:02d}", rnd.choice(meshes))
        ob.location = (x, y, z)
        ob.rotation_euler = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 6.28))
        ob.scale = (s, s * rnd.uniform(0.8, 1.2), s * rnd.uniform(0.7, 1.1))
        U.link_object(ob, col)
        objs.append(ob)
    # gros blocs dans la vallée / sur les pentes
    for i in range(70):
        x = rnd.uniform(-700.0, 700.0)
        y = rnd.uniform(60.0, 1500.0)
        z = terrain_height(x, y)
        if z < WATER_Z + 1.0:
            continue
        s = rnd.uniform(2.0, 9.0)
        ob = bpy.data.objects.new(f"Rocher_Vallée_{i:02d}", rnd.choice(meshes))
        ob.location = (x, y, z + s * 0.1)
        ob.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 6.28))
        ob.scale = (s, s * rnd.uniform(0.8, 1.3), s * rnd.uniform(0.6, 1.0))
        U.link_object(ob, col)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  ARBRES MORTS (génération récursive, maillage unique par variante)
# ---------------------------------------------------------------------------
def _append_tube(verts, faces, pts, radii, sides=5):
    n = len(pts)
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * n
    tangents = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized() if t.length > 1e-9 else Vector((0, 0, 1)))
    ref = Vector((0, 0, 1))
    if abs(tangents[0].dot(ref)) > 0.9:
        ref = Vector((1, 0, 0))
    nrm = tangents[0].cross(ref).normalized()
    base = len(verts)
    for i in range(n):
        t = tangents[i]
        nrm = nrm - t * nrm.dot(t)
        if nrm.length < 1e-6:
            nrm = t.orthogonal()
        nrm.normalize()
        binrm = t.cross(nrm).normalized()
        for j in range(sides):
            a = 2 * math.pi * j / sides
            verts.append(tuple(pts[i] + (nrm * math.cos(a) + binrm * math.sin(a)) * radii[i]))
    for i in range(n - 1):
        a = base + i * sides
        b = a + sides
        for j in range(sides):
            j2 = (j + 1) % sides
            faces.append((a + j, a + j2, b + j2, b + j))


def _make_dead_tree_mesh(name, rnd, mat, height=11.0):
    verts, faces = [], []

    def grow(start, direction, length, radius, depth):
        d = Vector(direction).normalized()
        pts = [start.copy()]
        n_seg = 5 if depth > 1 else 4
        cur = start.copy()
        twist = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)) * 0.35
        for i in range(n_seg):
            d = (d + twist * (0.15 + 0.1 * rnd.random()) + Vector((rnd.uniform(-0.18, 0.18),
                                                                  rnd.uniform(-0.18, 0.18),
                                                                  rnd.uniform(-0.05, 0.1)))).normalized()
            cur = cur + d * (length / n_seg)
            pts.append(cur.copy())
        radii = [radius * (1.0 - 0.72 * (i / n_seg)) + 0.015 for i in range(n_seg + 1)]
        _append_tube(verts, faces, pts, radii, sides=6 if depth >= 3 else 5)
        if depth <= 0:
            return
        n_child = rnd.choice((2, 2, 3))
        for c in range(n_child):
            idx = rnd.randint(max(1, n_seg // 2), n_seg)
            base = pts[idx]
            base_dir = (pts[min(idx + 1, n_seg)] - pts[idx - 1]).normalized()
            side = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.1, 0.6))).normalized()
            nd = (base_dir * 0.55 + side * 0.85).normalized()
            grow(base, nd, length * rnd.uniform(0.55, 0.78), radius * rnd.uniform(0.5, 0.68),
                 depth - 1)

    grow(Vector((0, 0, 0)), Vector((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 1.0)),
         height * 0.42, height * 0.045, depth=3)
    obj = U.new_mesh_object(name, verts, faces, None, materials=[mat], smooth=True)
    return obj


def build_dead_trees(col):
    rnd = random.Random(P.seed + 44)
    mat = _mat_arbre_mort()
    meshes = []
    for i in range(4):
        ob = _make_dead_tree_mesh(f"ArbreMort_Mesh_{i}", rnd, mat, height=rnd.uniform(9.0, 13.5))
        meshes.append(ob.data)
        bpy.data.objects.remove(ob)
    placements = [(-19.0, -62.0, 1.25, 0.4), (-24.0, -70.0, 0.95, 2.1), (-15.5, -74.0, 0.75, 4.0),
                  (16.0, -60.0, 1.2, 5.2), (21.5, -68.0, 1.05, 1.0), (13.0, -78.0, 0.7, 3.3),
                  (-30.0, -60.0, 1.1, 2.8), (28.0, -64.0, 1.0, 0.9), (-8.0, -92.0, 0.9, 5.9),
                  (9.0, -94.0, 0.85, 2.4)]
    objs = []
    for i, (x, y, s, rz) in enumerate(placements):
        ob = bpy.data.objects.new(f"ArbreMort_{i:02d}", meshes[i % len(meshes)])
        ob.location = (x, y, terrain_height(x, y) - 0.15)
        ob.rotation_euler = (rnd.uniform(-0.08, 0.08), rnd.uniform(-0.08, 0.08), rz)
        ob.scale = (s, s, s)
        U.link_object(ob, col)
        objs.append(ob)
    # quelques arbres morts dans la vallée
    for i in range(18):
        x = rnd.uniform(-400, 400)
        y = rnd.uniform(80, 900)
        z = terrain_height(x, y)
        if z < WATER_Z + 1.0:
            continue
        ob = bpy.data.objects.new(f"ArbreMort_Vallée_{i:02d}", rnd.choice(meshes))
        ob.location = (x, y, z - 0.2)
        ob.rotation_euler = (0, 0, rnd.uniform(0, 6.28))
        s = rnd.uniform(1.2, 2.4)
        ob.scale = (s, s, s)
        U.link_object(ob, col)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  MONOLITHES
# ---------------------------------------------------------------------------
def build_well_and_ruins(col, col_ruines):
    """Puits de pierre sur la crête + ruines d'un mur ancien dans la vallée."""
    rnd = random.Random(P.seed + 909)
    mat = bpy.data.materials.get("Mat_Monolithe") or _mat_monolithe()
    objs = []
    # ---- puits : assise de pierres empilées + margelle + eau sombre ----------
    wx, wy = 10.2, -63.6
    wz = terrain_height(wx, wy)
    for ring in range(4):
        zz = wz + ring * 0.32
        n = 10
        r0 = 0.85 - ring * 0.02
        for i in range(n):
            a = 2 * math.pi * i / n + ring * 0.31
            cx = wx + r0 * math.cos(a)
            cy = wy + r0 * math.sin(a)
            s = rnd.uniform(0.13, 0.21)
            vb = [(cx - s, cy - s * 0.7, zz), (cx + s, cy - s * 0.7, zz),
                  (cx + s, cy + s * 0.7, zz), (cx - s, cy + s * 0.7, zz),
                  (cx - s * 0.8, cy - s * 0.55, zz + 0.26), (cx + s * 0.8, cy - s * 0.55, zz + 0.26),
                  (cx + s * 0.8, cy + s * 0.55, zz + 0.26), (cx - s * 0.8, cy + s * 0.55, zz + 0.26)]
            fb = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            objs.append(U.new_mesh_object(f"Puits_Pierre_{ring}_{i}", vb, fb, col, materials=[mat],
                                          smooth=False))
    # eau du puits (noire, réfléchissante)
    eau = U.new_material("Mat_Puits_Eau")
    pp = U.principled_of(eau)
    pp.inputs['Base Color'].default_value = (0.002, 0.004, 0.005, 1)
    pp.inputs['Roughness'].default_value = 0.03
    pp.inputs['IOR'].default_value = 1.33
    n_s = 20
    v_eau = [(wx, wy, wz + 0.05)]
    f_eau = []
    for k in range(1, 4):
        rr = 0.72 * k / 3.0
        for j in range(n_s):
            a = 2 * math.pi * j / n_s
            v_eau.append((wx + rr * math.cos(a), wy + rr * math.sin(a), wz + 0.05))
    for j in range(n_s):
        f_eau.append((0, 1 + (j + 1) % n_s, 1 + j))
    for k in range(2):
        a0 = 1 + k * n_s
        b0 = a0 + n_s
        for j in range(n_s):
            j2 = (j + 1) % n_s
            f_eau.append((a0 + j, a0 + j2, b0 + j2, b0 + j))
    objs.append(U.new_mesh_object("Puits_Eau", v_eau, f_eau, col, materials=[eau], smooth=True))
    # ---- ruines : arcades d'un mur ancien ------------------------------------
    rx, ry = -120.0, 330.0
    for k in range(4):
        x = rx + k * 7.0
        z = terrain_height(x, ry)
        h = 5.0 + rnd.uniform(-1.2, 1.8)
        w = 1.6
        vb = [(-w / 2, -0.8, 0), (w / 2, -0.8, 0), (w / 2, 0.8, 0), (-w / 2, 0.8, 0),
              (-w / 2 * 0.8, -0.6, h), (w / 2 * 0.8, -0.6, h), (w / 2 * 0.8, 0.6, h),
              (-w / 2 * 0.8, 0.6, h)]
        fb = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        ob = U.new_mesh_object(f"Ruine_Pilier_{k}", vb, fb, col_ruines, materials=[mat], smooth=False)
        ob.location = (x, ry, z - 0.2)
        ob.rotation_euler = (rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), rnd.uniform(-0.2, 0.2))
        objs.append(ob)
    return objs


def build_monoliths(col):
    rnd = random.Random(P.seed + 55)
    mat = _mat_monolithe()
    cx, cy, ring_r = -13.5, -63.0, 6.2
    objs = []
    n = 7
    for i in range(n):
        ang = 2.0 * math.pi * i / n + 0.35
        x = cx + ring_r * math.cos(ang)
        y = cy + ring_r * math.sin(ang) * 0.75
        z = terrain_height(x, y)
        h = rnd.uniform(3.2, 5.2)
        w = rnd.uniform(0.75, 1.15)
        d = rnd.uniform(0.45, 0.7)
        # prisme irrégulier effilé vers le haut
        verts = []
        for k, (zz, sc) in enumerate(((0.0, 1.0), (h * 0.55, 0.92), (h, 0.68))):
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                verts.append((sx * w * 0.5 * sc + rnd.uniform(-0.06, 0.06),
                              sy * d * 0.5 * sc + rnd.uniform(-0.05, 0.05),
                              zz + rnd.uniform(-0.08, 0.08)))
        faces = [(0, 1, 2, 3)[::-1], (8, 9, 10, 11), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6),
                 (3, 0, 4, 7), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11)]
        ob = U.new_mesh_object(f"Monolithe_{i}", verts, faces, col, materials=[mat], smooth=False)
        ob.location = (x, y, z - 0.25)
        ob.rotation_euler = (rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06), ang + rnd.uniform(-0.3, 0.3))
        objs.append(ob)
    # pierre d'autel au centre
    verts = [(-1.4, -0.8, 0), (1.4, -0.8, 0), (1.4, 0.8, 0), (-1.4, 0.8, 0),
             (-1.1, -0.6, 0.75), (1.1, -0.6, 0.75), (1.1, 0.6, 0.75), (-1.1, 0.6, 0.75)]
    faces = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    autel = U.new_mesh_object("Monolithe_Autel", verts, faces, col, materials=[mat], smooth=False)
    autel.location = (cx, cy, terrain_height(cx, cy) - 0.1)
    objs.append(autel)
    return objs


# ---------------------------------------------------------------------------
#  FORÊT DE CONIFÈRES
# ---------------------------------------------------------------------------
def _make_conifer_mesh(name, rnd, mat, height=16.0):
    verts, faces = [], []
    # tronc
    sides = 6
    trunk_r = height * 0.022
    base = 0
    for k, zz in enumerate((0.0, height * 0.55)):
        for j in range(sides):
            a = 2 * math.pi * j / sides
            rr = trunk_r * (1.0 if k == 0 else 0.55)
            verts.append((rr * math.cos(a), rr * math.sin(a), zz))
    for j in range(sides):
        faces.append((base + j, base + (j + 1) % sides, base + sides + (j + 1) % sides,
                      base + sides + j))
    # étages de branches en étoile
    tiers = 9
    for t in range(tiers):
        f = t / (tiers - 1)
        z0 = height * (0.16 + 0.78 * f)
        rad = height * 0.30 * (1.0 - 0.82 * f) * rnd.uniform(0.88, 1.12) + 0.3
        n_sp = 11
        ring_base = len(verts)
        # anneau extérieur dentelé (pointes qui retombent)
        for j in range(n_sp):
            a = 2 * math.pi * j / n_sp + t * 0.55
            rr = rad * (1.0 if j % 2 == 0 else 0.62) * rnd.uniform(0.9, 1.08)
            zz = z0 - (0.9 if j % 2 == 0 else 0.1) * rad * 0.35
            verts.append((rr * math.cos(a), rr * math.sin(a), zz))
        # apex du cône de l'étage
        apex = len(verts)
        verts.append((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), z0 + height * 0.085))
        for j in range(n_sp):
            j2 = (j + 1) % n_sp
            faces.append((apex, ring_base + j, ring_base + j2))
    obj = U.new_mesh_object(name, verts, faces, None, materials=[mat], smooth=False)
    return obj


def build_forest(col, count=900):
    rnd = random.Random(P.seed + 66)
    mat = _mat_conifere()
    meshes = []
    for i in range(4):
        ob = _make_conifer_mesh(f"Conifere_Mesh_{i}", rnd, mat, height=rnd.uniform(13.0, 21.0))
        meshes.append(ob.data)
        bpy.data.objects.remove(ob)
    objs = []
    tries = 0
    while len(objs) < count and tries < count * 8:
        tries += 1
        x = rnd.uniform(-1500.0, 1500.0)
        y = rnd.uniform(140.0, 2800.0)
        # évite le village et le lac
        if -230 < x < 210 and 500 < y < 900:
            continue
        z = terrain_height(x, y)
        if z < WATER_Z + 1.5 or z > 210.0:
            continue
        # pente approximative
        dz = abs(terrain_height(x + 8, y) - z) + abs(terrain_height(x, y + 8) - z)
        if dz > 9.0:
            continue
        s = rnd.uniform(0.65, 1.45)
        ob = bpy.data.objects.new(f"Conifere_{len(objs):03d}", rnd.choice(meshes))
        ob.location = (x, y, z - 0.25)
        ob.rotation_euler = (0, 0, rnd.uniform(0, 6.28))
        ob.scale = (s, s, s)
        U.link_object(ob, col)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  VILLAGE
# ---------------------------------------------------------------------------
def _box_mesh(w, d, h, z0=0.0):
    x, y = w * 0.5, d * 0.5
    verts = [(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0),
             (-x, -y, z0 + h), (x, -y, z0 + h), (x, y, z0 + h), (-x, y, z0 + h)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return verts, faces


def build_village(col):
    rnd = random.Random(P.seed + 88)
    mat_murs = _mat_village()
    mat_vitres = _mat_vitres()
    mat_toit = U.new_material("Mat_Village_Toits")
    p = U.principled_of(mat_toit)
    p.inputs['Base Color'].default_value = (0.035, 0.026, 0.024, 1.0)
    p.inputs['Roughness'].default_value = 0.8

    objs = []
    houses = []
    tries = 0
    while len(houses) < 30 and tries < 400:
        tries += 1
        x = rnd.uniform(-190.0, 160.0)
        y = rnd.uniform(540.0, 870.0)
        z = terrain_height(x, y)
        if z < WATER_Z + 1.2:
            continue
        houses.append((x, y, z))

    for i, (x, y, z) in enumerate(houses):
        w = rnd.uniform(4.5, 8.0)
        d = rnd.uniform(4.0, 6.5)
        h = rnd.uniform(2.8, 4.2)
        rz = rnd.uniform(-0.5, 0.5)
        # corps
        v, f = _box_mesh(w, d, h)
        body = U.new_mesh_object(f"Maison_{i:02d}_Corps", v, f, col, materials=[mat_murs], smooth=False)
        body.location = (x, y, z - 0.3)
        body.rotation_euler = (0, 0, rz)
        # toit à deux pans
        rh = rnd.uniform(1.8, 2.8)
        xw, yd = w * 0.5 + 0.35, d * 0.5 + 0.35
        rv = [(-xw, -yd, h), (xw, -yd, h), (xw, yd, h), (-xw, yd, h),
              (-xw, 0, h + rh), (xw, 0, h + rh)]
        rf = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
        roof = U.new_mesh_object(f"Maison_{i:02d}_Toit", rv, rf, col, materials=[mat_toit], smooth=False)
        roof.location = (x, y, z - 0.3)
        roof.rotation_euler = (0, 0, rz)
        # fenêtres (petits panneaux émissifs sur la façade -Y)
        for k in range(rnd.randint(1, 3)):
            ww = rnd.uniform(0.5, 0.8)
            wh = rnd.uniform(0.6, 0.9)
            wx = rnd.uniform(-w * 0.32, w * 0.32)
            wy = -d * 0.5 - 0.04
            wz = rnd.uniform(1.0, h - 0.9)
            wv = [(wx - ww / 2, wy, wz - wh / 2), (wx + ww / 2, wy, wz - wh / 2),
                  (wx + ww / 2, wy, wz + wh / 2), (wx - ww / 2, wy, wz + wh / 2)]
            win = U.new_mesh_object(f"Maison_{i:02d}_Fenetre_{k}", wv, [(0, 1, 2, 3)], col,
                                    materials=[mat_vitres], smooth=False)
            win.location = (x, y, z - 0.3)
            win.rotation_euler = (0, 0, rz)
            objs.append(win)
        objs.extend([body, roof])

    # église : tour + flèche
    ex, ey = 28.0, 690.0
    ez = max(terrain_height(ex, ey), WATER_Z + 1.5)
    v, f = _box_mesh(9.0, 9.0, 19.0)
    tour = U.new_mesh_object("Eglise_Tour", v, f, col, materials=[mat_murs], smooth=False)
    tour.location = (ex, ey, ez - 0.4)
    spire_v = [(-4.8, -4.8, 19.0), (4.8, -4.8, 19.0), (4.8, 4.8, 19.0), (-4.8, 4.8, 19.0),
               (0.0, 0.0, 29.0)]
    spire_f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    spire = U.new_mesh_object("Eglise_Fleche", spire_v, spire_f, col, materials=[mat_toit], smooth=False)
    spire.location = (ex, ey, ez - 0.4)
    # fenêtre haute de l'église (œil de lumière)
    wv = [(ex - 0.9, ey - 4.56, ez + 14.5), (ex + 0.9, ey - 4.56, ez + 14.5),
          (ex + 0.9, ey - 4.56, ez + 17.5), (ex - 0.9, ey - 4.56, ez + 17.5)]
    ewin = U.new_mesh_object("Eglise_Fenetre", wv, [(0, 1, 2, 3)], col, materials=[mat_vitres],
                             smooth=False)
    objs.extend([tour, spire, ewin])
    return objs


# ---------------------------------------------------------------------------
#  ENTRÉE DU SYSTÈME
# ---------------------------------------------------------------------------
def build_environment(col_terrain, col_eau, col_rochers, col_foret, col_village, col_ruines):
    terrain = build_terrain(col_terrain)
    herbe = build_foreground_grass(col_terrain)
    eau = build_water(col_eau)
    rochers = build_rocks(col_rochers)
    arbres_morts = build_dead_trees(col_rochers)
    monolithes = build_monoliths(col_ruines)
    ruines = build_well_and_ruins(col_ruines, col_ruines)
    foret = build_forest(col_foret)
    village = build_village(col_village)
    return {
        'terrain': terrain, 'eau': eau, 'rochers': rochers, 'arbres_morts': arbres_morts,
        'monolithes': monolithes, 'foret': foret, 'village': village, 'herbe': herbe,
        'ruines': ruines,
    }

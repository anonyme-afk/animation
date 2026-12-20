# -*- coding: utf-8 -*-
"""
fissure.py — La fissure surnaturelle dans le ciel.

Géométrie 3D complète construite dans le repère local de FISSURE_RIG :
  * Fissure_Bord       : lèvres déchirées en volume (profil 3D, roche obsidienne
                         + plasma incandescent sur la tranche interne) ;
  * Fissure_Ramifications : ramifications fractales rayonnant hors de la déchirure ;
  * Fissure_Eclats     : éclats de réalité en lévitation autour des lèvres ;
  * Fissure_Tentacules : filaments d'énergie organiques traversant l'ouverture ;
  * Fissure_Eclairs    : arcs électriques animés (pulsations) ;
  * Fissure_Voile_Sombre : bord intérieur sombre pour donner de la profondeur.

Le rig est animé (étirement vertical progressif) par animation.py.
"""

import math
import random

import bmesh
import bpy
from mathutils import Vector

from . import utils as U
from .config import P


# ---------------------------------------------------------------------------
#  MATÉRIAUX
# ---------------------------------------------------------------------------
def _mat_roche_obsidienne():
    """Roche noire volcanique parcourue de veines de plasma."""
    mat = U.new_material("Mat_Fissure_Roche")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.010, 0.008, 0.016, 1.0)
    p.inputs['Roughness'].default_value = 0.42
    p.inputs['Specular IOR Level'].default_value = 0.6

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1100, 0))
    mp = U.mapping_node(nt, tc.outputs['Object'], scale=(0.010, 0.010, 0.018), loc=(-900, 0))
    n = U.noise_node(nt, scale=1.0, detail=8.0, roughness=0.62, distortion=0.6, loc=(-680, 0),
                     vector=mp.outputs[0])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.85, distance=14.0, loc=(-420, -160))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])

    # veines : Voronoi distance → réseau de fissures fines
    vmap = U.mapping_node(nt, tc.outputs['Object'], scale=(0.006, 0.006, 0.012), loc=(-900, -360))
    vor = U.node(nt, 'ShaderNodeTexVoronoi', (-680, -360), feature='DISTANCE_TO_EDGE')
    vor.inputs['Scale'].default_value = 1.0
    nt.links.new(vmap.outputs[0], vor.inputs['Vector'])
    vein_ramp = U.ramp_node(nt, [(0.0, (1, 1, 1, 1)), (0.10, (0, 0, 0, 1))], loc=(-460, -360),
                            input_socket=vor.outputs['Distance'])
    v_em = U.value_node(nt, "Fissure_Roche_Veines", 0.0, (-900, -600))
    ve1 = U.math_node(nt, 'MULTIPLY', vein_ramp.outputs[0], v_em.outputs[0], loc=(-220, -360))
    p.inputs['Emission Color'].default_value = (0.85, 0.18, 1.0, 1.0)
    nt.links.new(ve1.outputs[0], p.inputs['Emission Strength'])
    return mat, v_em


def _mat_plasma(name, value_name, strength_scale=1.0, emission_color=None):
    """Plasma incandescent animé : bruit 4D → dégradé magenta/violet/cyan/blanc."""
    mat = U.new_material(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (700, 0))
    em = U.node(nt, 'ShaderNodeEmission', (440, 0))
    nt.links.new(em.outputs[0], out.inputs['Surface'])

    v_em = U.value_node(nt, value_name, 0.0, (-900, -160))
    v_time = U.value_node(nt, "Temps_Plasma", 0.0, (-900, -260))

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1100, 0))
    mp = U.mapping_node(nt, tc.outputs['Object'], scale=(0.006, 0.004, 0.010), loc=(-880, 0))
    n = U.noise_node(nt, scale=1.0, detail=6.0, roughness=0.6, distortion=1.4, dims='4D',
                     loc=(-640, 0), vector=mp.outputs[0])
    nt.links.new(v_time.outputs[0], n.inputs['W'])
    ramp = U.ramp_node(nt, [
        (0.28, (0.25, 0.03, 0.65, 1.0)),
        (0.44, (0.95, 0.10, 0.72, 1.0)),
        (0.58, (0.60, 0.28, 1.0, 1.0)),
        (0.72, (0.25, 0.72, 1.0, 1.0)),
        (0.86, (1.0, 0.92, 1.0, 1.0)),
    ], loc=(-400, 0), input_socket=n.outputs['Fac'])
    if emission_color is not None:
        tint = U.mix_color(nt, 0.55, ramp.outputs[0], (*emission_color, 1.0), blend='MIX',
                           loc=(-140, 0))
        col = tint.outputs[2]
    else:
        col = ramp.outputs[0]
    nt.links.new(col, em.inputs['Color'])
    # intensité = valeur animée * (0.55 + 0.9 * bruit)
    nf = U.math_node(nt, 'MULTIPLY_ADD', n.outputs['Fac'], 0.9, loc=(-140, -240))
    nf.inputs[2].default_value = 0.55
    st = U.math_node(nt, 'MULTIPLY', v_em.outputs[0], nf.outputs[0], loc=(80, -240))
    st2 = U.math_node(nt, 'MULTIPLY', st.outputs[0], strength_scale, loc=(260, -240))
    nt.links.new(st2.outputs[0], em.inputs['Strength'])
    return mat, v_em, v_time


def _mat_eclairs():
    """Arcs électriques : émission blanc-bleuté pilotée par Eclairs."""
    mat = U.new_material("Mat_Fissure_Eclairs")
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (500, 0))
    em = U.node(nt, 'ShaderNodeEmission', (260, 0))
    em.inputs['Color'].default_value = (0.72, 0.86, 1.0, 1.0)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    v = U.value_node(nt, "Eclairs_Intensite", 0.0, (-200, 0))
    nt.links.new(v.outputs[0], em.inputs['Strength'])
    return mat, v


# ---------------------------------------------------------------------------
#  OUTLINE DE LA FISSURE
# ---------------------------------------------------------------------------
def _make_outline(width, height, rnd, n=112):
    """Contour fermé (u, v) en dents de scie, effilé aux deux extrémités."""
    top, bot = [], []
    for i in range(n + 1):
        t = i / n
        u = (t - 0.5) * width
        env = max(0.0, math.sin(math.pi * t)) ** 0.62
        env *= 1.0 + 0.10 * math.sin(9.0 * math.pi * t + 0.7)
        spine = -15.0 + 60.0 * math.sin(t * math.pi * 0.9 + 0.25)
        hh = height * 0.5 * env
        # dents principales + micro-déchirures
        jag_t = 0.62 * U.fbm(t * 10.0, 3.1, 0.5, 4) + 0.42 * U.ridged(t * 24.0, 7.7, 0.5, 3)
        jag_b = 0.62 * U.fbm(t * 10.0, 17.3, 0.5, 4) + 0.42 * U.ridged(t * 22.0, 27.7, 0.5, 3)
        # dents aiguës : créneaux triangulaires irréguliers
        saw_t = abs(((t * 13.0 + 0.35) % 1.0) - 0.5) * 2.0 - 0.5
        saw_b = abs(((t * 11.0 + 0.71) % 1.0) - 0.5) * 2.0 - 0.5
        top.append((u, spine + hh * (0.82 + 0.85 * jag_t + 0.30 * saw_t)))
        bot.append((u, spine - hh * (0.78 + 0.85 * jag_b + 0.30 * saw_b)))
    outline = top + list(reversed(bot[:-1]))
    return outline


def _outward_normals(outline):
    m = len(outline)
    # centroïde approximatif de la forme (pour orienter les normales)
    cu = sum(p[0] for p in outline) / m
    cv = sum(p[1] for p in outline) / m
    normals, tangents = [], []
    for i in range(m):
        p_prev = Vector(outline[(i - 1) % m])
        p_next = Vector(outline[(i + 1) % m])
        p = Vector(outline[i])
        t = (p_next - p_prev)
        if t.length < 1e-6:
            t = Vector((1, 0))
        t.normalize()
        n = Vector((-t.y, t.x))
        if n.dot(p - Vector((cu, cv))) < 0:
            n = -n
        normals.append(n)
        tangents.append(t)
    return normals, tangents


# ---------------------------------------------------------------------------
#  CONSTRUCTION DES MESH
# ---------------------------------------------------------------------------
def _build_rim(outline, normals, tangents, depth, mats, rnd):
    """Lèvres 3D : profil de 7 points balayé le long du contour."""
    K = 7
    # (décalage le long de la normale sortante, profondeur Y locale [+ = derrière])
    profile = [(170.0, 120.0), (78.0, 42.0), (22.0, -42.0), (-30.0, -78.0),
               (-6.0, 12.0), (62.0, 86.0), (165.0, 130.0)]
    # matériaux par bande : 0 roche, 1 liseré plasma, 2 cœur plasma
    band_mat = [0, 0, 1, 2, 1, 0]
    m = len(outline)
    verts, faces, fm = [], [], []
    for i in range(m):
        p = Vector(outline[i])
        n = normals[i]
        t = tangents[i]
        for k, (off, dy) in enumerate(profile):
            # déchiquetage : les lèvres ondulent en 3D
            jn = U.fbm(i * 0.21, k * 1.7, 4.2, 3)
            jt = U.fbm(i * 0.33, k * 0.9, 9.1, 3)
            scale = depth / 90.0
            pos = p + n * (off * scale + jn * 26.0) + t * (jt * 20.0)
            verts.append((pos.x, dy * scale + jn * 16.0, pos.y))
    for i in range(m):
        i2 = (i + 1) % m
        for k in range(K - 1):
            a = i * K + k
            b = i2 * K + k
            c = i2 * K + k + 1
            d = i * K + k + 1
            faces.append((a, b, c, d))
            fm.append(band_mat[k])
    return U.new_mesh_object("Fissure_Bord", verts, faces, None, materials=mats, face_mats=fm,
                             smooth=True)


def _grow_branch(start, angle, length, width, rnd, segs):
    pts = [Vector(start)]
    a = angle
    for i in range(segs):
        a += rnd.uniform(-0.34, 0.34) + 0.10 * math.sin(i * 1.7 + rnd.uniform(0, 6))
        step = length / segs
        p = pts[-1] + Vector((math.cos(a), math.sin(a))) * step
        pts.append(p)
    return pts, width


def _build_branches(outline, normals, rnd, mat):
    """Ramifications fractales : rubans 3D effilés avec relief central."""
    branches = []
    m = len(outline)

    def emit(start_idx, angle, length, width, depth):
        segs = max(6, int(8 + length / 90.0))
        pts, w0 = _grow_branch(outline[start_idx], angle, length, width, rnd, segs)
        branches.append((pts, w0))
        if depth <= 0:
            return
        n_child = 2 if rnd.random() < 0.55 else 1
        for _ in range(n_child):
            j = rnd.randint(max(1, len(pts) // 4), max(2, (len(pts) * 3) // 4))
            base_ang = math.atan2(pts[j].y - pts[j - 1].y, pts[j].x - pts[j - 1].x)
            emit_pt(pts[j], base_ang + rnd.choice((-1, 1)) * rnd.uniform(0.35, 0.95),
                    length * rnd.uniform(0.38, 0.62), w0 * rnd.uniform(0.45, 0.62), depth - 1)

    def emit_pt(pt, angle, length, width, depth):
        segs = max(5, int(6 + length / 70.0))
        pts, w0 = _grow_branch(pt, angle, length, width, rnd, segs)
        branches.append((pts, w0))
        if depth <= 0:
            return
        j = rnd.randint(1, max(1, len(pts) // 2))
        base_ang = math.atan2(pts[j].y - pts[j - 1].y, pts[j].x - pts[j - 1].x)
        emit_pt(pts[j], base_ang + rnd.choice((-1, 1)) * rnd.uniform(0.4, 1.0),
                length * rnd.uniform(0.4, 0.65), w0 * rnd.uniform(0.45, 0.65), depth - 1)

    # points de départ : plutôt sur les lèvres supérieure/inférieure et les pointes
    order = list(range(m))
    rnd.shuffle(order)
    starts = []
    for idx in order:
        u, v = outline[idx]
        if abs(v) > 60 and len(starts) < 12:
            # vérifie l'espacement
            if all(abs(idx - s) > 6 for s in starts):
                starts.append(idx)
    for idx in starts[:11]:
        ang = math.atan2(normals[idx].y, normals[idx].x) + rnd.uniform(-0.35, 0.35)
        length = rnd.uniform(260.0, 760.0)
        width = rnd.uniform(15.0, 34.0)
        emit(idx, ang, length, width, depth=2)

    # maillage : 3 sommets par point (gauche, crête vers la caméra, droite)
    verts, faces = [], []
    for pts, w0 in branches:
        n = len(pts)
        base = len(verts)
        for i, p in enumerate(pts):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == n - 1:
                t = pts[-1] - pts[-2]
            else:
                t = pts[i + 1] - pts[i - 1]
            if t.length < 1e-6:
                t = Vector((1, 0))
            t.normalize()
            nrm = Vector((-t.y, t.x))
            k = 1.0 - i / (n - 1)
            w = w0 * (k ** 0.8) + 1.2
            yb = 14.0 + 10.0 * rnd.random()   # vers l'arrière
            yf = -16.0 * (0.4 + 0.6 * k)      # crête vers la caméra
            pl = p + nrm * w
            pr = p - nrm * w
            verts.append((pl.x, yb, pl.y))
            verts.append((p.x, yf, p.y))
            verts.append((pr.x, yb, pr.y))
        for i in range(n - 1):
            a = base + i * 3
            b = a + 3
            faces.append((a, a + 1, b + 1, b))
            faces.append((a + 1, a + 2, b + 2, b + 1))
    return U.new_mesh_object("Fissure_Ramifications", verts, faces, None, materials=[mat],
                             smooth=True)


def _make_shard_mesh(name, rnd, mats, sx, sy, sz):
    bm = bmesh.new()
    for _ in range(10):
        bm.verts.new((rnd.gauss(0, 0.5) * sx, rnd.gauss(0, 0.5) * sy, rnd.gauss(0, 0.5) * sz))
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    interior = [g for g in res.get('geom_interior', []) if isinstance(g, bmesh.types.BMVert)]
    if interior:
        bmesh.ops.delete(bm, geom=interior, context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    for p in mesh.polygons:
        p.use_smooth = False
    return mesh


def _build_shards(outline, normals, col, mats, rnd, parent):
    """Éclats de réalité : polyèdres déchiquetés en lévitation autour des lèvres."""
    variants = []
    for i in range(4):
        sx = rnd.uniform(14.0, 42.0)
        sy = rnd.uniform(6.0, 18.0)
        sz = rnd.uniform(10.0, 30.0)
        variants.append(_make_shard_mesh(f"Fissure_Eclat_Mesh_{i}", rnd, mats, sx, sy, sz))
    m = len(outline)
    count = 42
    objs = []
    for i in range(count):
        idx = rnd.randrange(m)
        p = Vector(outline[idx])
        n = normals[idx]
        off = rnd.uniform(35.0, 190.0)
        pos = p + n * off
        y = rnd.uniform(-110.0, 70.0)
        ob = bpy.data.objects.new(f"Fissure_Eclat_{i:02d}", rnd.choice(variants))
        ob.location = (pos.x, y, pos.y)
        ob.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28))
        s = rnd.uniform(0.5, 1.8)
        ob.scale = (s, s, s)
        U.link_object(ob, col)
        ob.parent = parent
        objs.append(ob)
    return objs


def _build_tendrils(outline, normals, rnd, mat, col, parent):
    """Filaments d'énergie organiques traversant l'ouverture."""
    m = len(outline)
    objs = []
    for i in range(6):
        idx = rnd.randrange(m)
        p0 = Vector(outline[idx])
        # va vers un point opposé / le centre
        target = Vector((rnd.uniform(-350, 350), rnd.uniform(-80, 160)))
        pts = []
        n = 16
        for k in range(n + 1):
            t = k / n
            q = p0.lerp(target, t)
            perp = Vector((-(target - p0).y, (target - p0).x))
            if perp.length > 1e-3:
                perp.normalize()
            wig = math.sin(t * math.pi * rnd.uniform(1.5, 3.5) + i) * rnd.uniform(25, 70) * math.sin(math.pi * t)
            q += perp * wig
            y = 30.0 - 55.0 * math.sin(math.pi * t) + rnd.uniform(-8, 8)
            pts.append((q.x, y, q.y))
        radii = [U.lerp(3.2, 0.9, k / n) for k in range(n + 1)]
        ob = U.add_tube(f"Fissure_Tentacule_{i:02d}", pts, radii, 6, col, material=mat, parent=parent)
        objs.append(ob)
    return objs


def _build_lightning(outline, rnd, mat, col, parent):
    """Arcs électriques fins et brisés traversant l'ouverture."""
    m = len(outline)
    objs = []
    for i in range(6):
        a = Vector(outline[rnd.randrange(m)])
        b = Vector(outline[rnd.randrange(m)])
        if (a - b).length < 500:
            b = Vector((-b.x, -b.y * 0.5 + rnd.uniform(-80, 80)))
        n = 22
        pts = []
        for k in range(n + 1):
            t = k / n
            q = a.lerp(b, t)
            jitter = 55.0 * math.sin(math.pi * t)
            q += Vector((rnd.gauss(0, jitter), rnd.gauss(0, jitter)))
            pts.append((q.x, 20.0 - 60.0 * math.sin(math.pi * t) + rnd.uniform(-15, 15), q.y))
        radii = [rnd.uniform(1.4, 2.6) for _ in range(n + 1)]
        ob = U.add_tube(f"Fissure_Eclair_{i:02d}", pts, radii, 4, col, material=mat, parent=parent)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  ENTRÉE DU SYSTÈME
# ---------------------------------------------------------------------------
def build_fissure(col_rig, col_details):
    """Construit la fissure complète et retourne ses poignées."""
    rnd = random.Random(P.seed + 501)
    tilt = math.radians(P.fissure_tilt_deg)

    rig = U.new_empty("FISSURE_RIG", P.fissure_centre, col_rig, display='ARROWS', size=250.0)
    rig.rotation_euler = (0.0, -tilt, 0.0)

    # ---- matériaux -----------------------------------------------------------
    mat_roche, v_veines = _mat_roche_obsidienne()
    mat_plasma, v_plasma, v_tp = _mat_plasma("Mat_Fissure_Plasma", "Fissure_Emission", 1.0)
    mat_ramif, v_ramif, v_tr = _mat_plasma("Mat_Fissure_Ramification", "Fissure_Ramif_Emission",
                                           0.85, emission_color=(0.35, 0.45, 1.0))
    mat_eclair, v_eclair = _mat_eclairs()
    mat_tent, v_tent, v_tt = _mat_plasma("Mat_Fissure_Tentacule", "Fissure_Tentacule_Emission",
                                         0.75, emission_color=(0.55, 0.25, 1.0))
    mat_eclat, v_eclat, v_te = _mat_plasma("Mat_Fissure_Eclat_Plasma", "Fissure_Eclat_Emission", 1.1)

    # ---- contour & lèvres ----------------------------------------------------
    outline = _make_outline(P.fissure_largeur, P.fissure_hauteur, rnd)
    normals, tangents = _outward_normals(outline)
    rim = _build_rim(outline, normals, tangents, P.fissure_profondeur,
                     [mat_roche, mat_ramif, mat_plasma], rnd)
    U.link_object(rim, col_details)
    rim.parent = rig

    # ---- ramifications -------------------------------------------------------
    branches = _build_branches(outline, normals, rnd, mat_ramif)
    U.link_object(branches, col_details)
    branches.parent = rig

    # ---- éclats, tentacules, éclairs ----------------------------------------
    shards = _build_shards(outline, normals, col_details, [mat_roche, mat_eclat], rnd, rig)
    tendrils = _build_tendrils(outline, normals, rnd, mat_tent, col_details, rig)
    lightning = _build_lightning(outline, rnd, mat_eclair, col_details, rig)

    handles = {
        'rig': rig, 'rim': rim, 'branches': branches, 'shards': shards,
        'tendrils': tendrils, 'lightning': lightning,
        'values': {
            'Fissure_Emission': v_plasma, 'Fissure_Ramif_Emission': v_ramif,
            'Fissure_Tentacule_Emission': v_tent, 'Fissure_Eclat_Emission': v_eclat,
            'Eclairs_Intensite': v_eclair, 'Fissure_Roche_Veines': v_veines,
            'Temps_Plasma': v_tp, 'Temps_Plasma2': v_tr, 'Temps_Plasma3': v_tt,
        },
    }
    U.REGISTRY['fissure'] = handles
    return handles

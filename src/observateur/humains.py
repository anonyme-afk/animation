# -*- coding: utf-8 -*-
"""
humains.py — Silhouettes humaines, campement et oiseaux (échelle de la scène).

Les personnages sont construits procéduralement (membres, tête, vêtements)
à partir de poses articulées décrites en fractions de taille, puis regroupés
en maillages uniques (peau + tissu). Ils se tiennent sur la crête, face au
ciel, à ~30–60 m de la caméra : leurs silhouettes donnent l'échelle de l'Œil.
"""

import math
import random

import bpy
from mathutils import Vector

from . import utils as U
from .config import P
from .environnement import terrain_height, _append_tube


# ---------------------------------------------------------------------------
#  MATÉRIAUX
# ---------------------------------------------------------------------------
def _mat_tissu():
    mat = U.new_material("Mat_Humain_Tissu")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.92
    tc = U.node(nt, 'ShaderNodeTexCoord', (-800, 0))
    n = U.noise_node(nt, scale=14.0, detail=5.0, roughness=0.6, loc=(-600, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.3, (0.010, 0.010, 0.013, 1.0)), (0.7, (0.040, 0.036, 0.040, 1.0))],
                       loc=(-380, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.35, distance=0.01, loc=(-380, -180))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    return mat


def _mat_peau():
    """Peau humaine réaliste : SSS, pores, variation de teinte, léger vernis."""
    mat = U.new_material("Mat_Humain_Peau")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.55
    p.inputs['Subsurface Weight'].default_value = 0.22
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.16)
    p.inputs['Subsurface Scale'].default_value = 0.012
    p.inputs['Specular IOR Level'].default_value = 0.5
    p.inputs['Coat Weight'].default_value = 0.08
    p.inputs['Coat Roughness'].default_value = 0.35
    tc = U.node(nt, 'ShaderNodeTexCoord', (-900, 0))
    # teinte : bruni par le soleil, rougeurs aux extrémités
    n = U.noise_node(nt, scale=40.0, detail=3.0, roughness=0.55, loc=(-700, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.3, (0.17, 0.105, 0.075, 1.0)), (0.62, (0.26, 0.16, 0.115, 1.0)),
                           (0.85, (0.33, 0.17, 0.12, 1.0))], loc=(-480, 0),
                      input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    # pores + rides
    pores = U.noise_node(nt, scale=420.0, detail=2.0, roughness=0.5, loc=(-700, -280),
                         vector=tc.outputs['Object'])
    wrinkle = U.noise_node(nt, scale=90.0, detail=3.0, roughness=0.6, loc=(-700, -520),
                           vector=tc.outputs['Object'])
    add = U.math_node(nt, 'ADD', pores.outputs['Fac'], wrinkle.outputs['Fac'], loc=(-480, -400))
    bump = U.bump_node(nt, add.outputs[0], strength=0.12, distance=0.0015, loc=(-260, -400))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    return mat


def _mat_canvas():
    mat = U.new_material("Mat_Tente_Toile")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.9
    tc = U.node(nt, 'ShaderNodeTexCoord', (-800, 0))
    n = U.noise_node(nt, scale=3.0, detail=5.0, roughness=0.6, loc=(-600, 0),
                     vector=tc.outputs['Object'])
    ramp = U.ramp_node(nt, [(0.3, (0.050, 0.038, 0.028, 1.0)), (0.7, (0.16, 0.125, 0.09, 1.0))],
                       loc=(-380, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    return mat


def _mat_feu():
    mat = U.new_material("Mat_Feu_Camp")
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (500, 0))
    em = U.node(nt, 'ShaderNodeEmission', (260, 0))
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    tc = U.node(nt, 'ShaderNodeTexCoord', (-700, 0))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-520, 0))
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    n = U.noise_node(nt, scale=3.5, detail=3.0, roughness=0.6, distortion=0.6, dims='4D',
                     loc=(-520, -200), vector=tc.outputs['Object'])
    v_time = U.value_node(nt, "Temps_Feu", 0.0, (-700, -320))
    nt.links.new(v_time.outputs[0], n.inputs['W'])
    ramp = U.ramp_node(nt, [(0.25, (1.0, 0.16, 0.02, 1.0)), (0.55, (1.0, 0.52, 0.10, 1.0)),
                            (0.85, (1.0, 0.88, 0.55, 1.0))], loc=(-300, 0),
                       input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], em.inputs['Color'])
    v_int = U.value_node(nt, "Feu_Intensite", 45.0, (-300, -240))
    nt.links.new(v_int.outputs[0], em.inputs['Strength'])
    U.REGISTRY.setdefault('humains', {})['Feu_Intensite'] = v_int
    U.REGISTRY.setdefault('humains', {})['Temps_Feu'] = v_time
    return mat


def _mat_lanterne():
    mat = U.new_material("Mat_Lanterne")
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (400, 0))
    em = U.node(nt, 'ShaderNodeEmission', (160, 0))
    em.inputs['Color'].default_value = (1.0, 0.62, 0.26, 1.0)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    v = U.value_node(nt, "Lanterne_Intensite", 30.0, (-120, 0))
    nt.links.new(v.outputs[0], em.inputs['Strength'])
    U.REGISTRY.setdefault('humains', {})['Lanterne_Intensite'] = v
    return mat


# ---------------------------------------------------------------------------
#  CONSTRUCTION D'UN PERSONNAGE
# ---------------------------------------------------------------------------
def _append_ellipsoid(verts, faces, center, rx, ry, rz, segs=12, rings=8):
    cx, cy, cz = center
    base = len(verts)
    verts.append((cx, cy, cz + rz))
    for i in range(1, rings):
        phi = math.pi * i / rings
        for j in range(segs):
            th = 2 * math.pi * j / segs
            verts.append((cx + rx * math.sin(phi) * math.cos(th),
                          cy + ry * math.sin(phi) * math.sin(th),
                          cz + rz * math.cos(phi)))
    verts.append((cx, cy, cz - rz))
    for j in range(segs):
        faces.append((base, base + 1 + j, base + 1 + (j + 1) % segs))
    for i in range(rings - 2):
        a = base + 1 + i * segs
        b = a + segs
        for j in range(segs):
            j2 = (j + 1) % segs
            faces.append((a + j, b + j, b + j2, a + j2))
    last = len(verts) - 1
    a = base + 1 + (rings - 2) * segs
    for j in range(segs):
        faces.append((last, a + (j + 1) % segs, a + j))


def _human_mesh(name, H, pose, mats, rnd):
    """Construit un maillage humain à partir d'une pose (coordonnées en fractions de H)."""
    cloth, skin = mats
    verts, faces, fm = [], [], []

    def tube(pts, radii, sides, mat_idx):
        base_v, base_f = len(verts), len(faces)
        _append_tube(verts, faces, [Vector((p[0] * H, p[1] * H, p[2] * H)) for p in pts],
                     [r * H for r in radii], sides=sides)
        fm.extend([mat_idx] * (len(faces) - base_f))

    def ball(c, rx, ry, rz, mat_idx):
        base_f = len(faces)
        _append_ellipsoid(verts, faces, (c[0] * H, c[1] * H, c[2] * H), rx * H, ry * H, rz * H)
        fm.extend([mat_idx] * (len(faces) - base_f))

    J = {
        'foot_l': (-0.10, 0.02, 0.02), 'ankle_l': (-0.10, 0.0, 0.05), 'knee_l': (-0.10, 0.02, 0.28),
        'hip_l': (-0.085, 0.0, 0.52), 'foot_r': (0.10, 0.02, 0.02), 'ankle_r': (0.10, 0.0, 0.05),
        'knee_r': (0.10, 0.02, 0.28), 'hip_r': (0.085, 0.0, 0.52),
        'pelvis': (0.0, 0.0, 0.535), 'waist': (0.0, 0.008, 0.62), 'chest': (0.0, 0.012, 0.73),
        'neck': (0.0, 0.018, 0.835), 'head': (0.0, 0.03, 0.905),
        'sh_l': (-0.125, 0.012, 0.805), 'el_l': (-0.155, 0.02, 0.64), 'wr_l': (-0.15, 0.05, 0.49),
        'sh_r': (0.125, 0.012, 0.805), 'el_r': (0.155, 0.02, 0.64), 'wr_r': (0.15, 0.05, 0.49),
    }
    J.update(pose.get('joints', {}))
    cloak = pose.get('cloak', False)
    hood = pose.get('hood', False)

    # jambes
    for s in ('l', 'r'):
        tube([J[f'hip_{s}'], J[f'knee_{s}'], J[f'ankle_{s}']], [0.058, 0.044, 0.032], 8, 0)
        tube([J[f'ankle_{s}'], J[f'foot_{s}'], (J[f'foot_{s}'][0], J[f'foot_{s}'][1] + 0.07, 0.015)],
             [0.032, 0.036, 0.026], 6, 0)
    # bassin + torse
    tube([J['pelvis'], J['waist'], J['chest'], J['neck']], [0.098, 0.082, 0.105, 0.048], 12, 0)
    # bras
    for s in ('l', 'r'):
        tube([J[f'sh_{s}'], J[f'el_{s}'], J[f'wr_{s}']], [0.040, 0.033, 0.025], 8, 0)
        wr = J[f'wr_{s}']
        ball(wr, 0.020, 0.028, 0.032, 1)   # paume
        for k in range(5):
            off = (k - 2) * 0.013
            ln = 0.055 if k in (1, 2, 3) else (0.045 if k == 0 else 0.035)
            tube([(wr[0] + off * 0.5, wr[1] + 0.006, wr[2] - 0.020),
                  (wr[0] + off, wr[1] + 0.014, wr[2] - 0.020 - ln * 0.6),
                  (wr[0] + off * 1.15, wr[1] + 0.030, wr[2] - 0.024 - ln)],
                 [0.0065, 0.0055, 0.0035], 5, 1)
    # cou + tête + mâchoire
    tube([J['neck'], (J['head'][0], J['head'][1] - 0.005, J['head'][2] - 0.045)],
         [0.036, 0.034], 8, 1)
    hc = J['head']
    ball(hc, 0.058, 0.068, 0.078, 1)                           # crâne
    ball((hc[0], hc[1] + 0.022, hc[2] - 0.035), 0.048, 0.055, 0.050, 1)  # mâchoire / joues
    ball((hc[0], hc[1] + 0.062, hc[2] - 0.008), 0.012, 0.022, 0.030, 1)  # arête du nez
    ball((hc[0], hc[1] + 0.058, hc[2] - 0.052), 0.024, 0.020, 0.014, 1)  # menton
    ball((hc[0] - 0.052, hc[1] + 0.005, hc[2] - 0.005), 0.012, 0.018, 0.022, 1)  # oreille G
    ball((hc[0] + 0.052, hc[1] + 0.005, hc[2] - 0.005), 0.012, 0.018, 0.022, 1)  # oreille D
    ball((hc[0], hc[1] - 0.030, hc[2] - 0.055), 0.028, 0.022, 0.030, 1)   # nuque
    # cavités des yeux (deux petites sphères sombres en creux)
    ball((hc[0] - 0.024, hc[1] + 0.048, hc[2] + 0.014), 0.013, 0.012, 0.010, 1)
    ball((hc[0] + 0.024, hc[1] + 0.048, hc[2] + 0.014), 0.013, 0.012, 0.010, 1)
    if hood:
        ball((hc[0], hc[1] - 0.012, hc[2] + 0.012), 0.075, 0.085, 0.095, 0)
        tube([J['chest'], (0, -0.02, 0.80), (hc[0], hc[1] - 0.03, hc[2] + 0.01)],
             [0.09, 0.085, 0.07], 10, 0)
    if cloak:
        # longue cape / robe : cône irrégulier du col aux chevilles
        hem = pose.get('hem', 0.03)
        rings = [(J['neck'][2] - 0.02, 0.075), (0.66, 0.115), (0.42, 0.150), (hem + 0.12, 0.185),
                 (hem, 0.205)]
        n_s = 26
        base = len(verts)
        for ri, (zz, rr) in enumerate(rings):
            for j in range(n_s):
                a = 2 * math.pi * j / n_s
                wob = (1.0 + 0.10 * math.sin(a * 5.0 + ri) + 0.06 * math.sin(a * 9.0 + ri * 2.0)
                       + 0.035 * math.sin(a * 17.0 - ri * 1.7) + 0.025 * math.sin(a * 23.0 + ri * 3.1))
                yy = J['chest'][1] - 0.02 + rr * math.sin(a) * wob * 0.72
                verts.append((rr * math.cos(a) * wob * H, yy * H, zz * H))
        for ri in range(len(rings) - 1):
            a0 = base + ri * n_s
            b0 = a0 + n_s
            for j in range(n_s):
                j2 = (j + 1) % n_s
                faces.append((a0 + j, a0 + j2, b0 + j2, b0 + j))
                fm.append(0)
    if pose.get('staff'):
        hand = J['wr_r']
        tube([(hand[0] + 0.02, hand[1] + 0.02, 0.0), (hand[0] + 0.01, hand[1] + 0.03, 0.55),
              (hand[0], hand[1] + 0.035, 1.02)], [0.014, 0.013, 0.010], 6, 0)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(cloth)
    mesh.materials.append(skin)
    for poly, idx in zip(mesh.polygons, fm):
        poly.material_index = idx
        poly.use_smooth = True
    return mesh


# ---------------------------------------------------------------------------
#  POSES
# ---------------------------------------------------------------------------
def _poses():
    return {
        'Observateur': dict(pose=dict(
            joints={'head': (0.0, 0.055, 0.915), 'neck': (0.0, 0.022, 0.835)},
            cloak=True, hem=0.05)),
        'Pointeur': dict(pose=dict(
            joints={'head': (0.0, 0.050, 0.912),
                    'sh_r': (0.125, 0.02, 0.81), 'el_r': (0.165, 0.115, 0.925),
                    'wr_r': (0.145, 0.215, 1.045)},
            cloak=True, hem=0.08)),
        'Mere': dict(pose=dict(
            joints={'head': (0.0, 0.045, 0.905), 'sh_l': (-0.125, 0.015, 0.80),
                    'el_l': (-0.19, 0.03, 0.63), 'wr_l': (-0.245, 0.06, 0.50)},
            cloak=True, hem=0.02)),
        'Enfant': dict(pose=dict(
            joints={'head': (0.0, 0.05, 0.905), 'sh_l': (-0.125, 0.02, 0.81),
                    'el_l': (-0.17, 0.035, 0.70), 'wr_l': (-0.205, 0.06, 0.62),
                    'sh_r': (0.13, 0.01, 0.80), 'el_r': (0.16, 0.02, 0.64),
                    'wr_r': (0.15, 0.05, 0.49)})),
        'Agenouille': dict(pose=dict(
            joints={'hip_l': (-0.085, 0.0, 0.36), 'knee_l': (-0.10, 0.09, 0.07),
                    'ankle_l': (-0.10, -0.14, 0.06), 'foot_l': (-0.10, -0.20, 0.03),
                    'hip_r': (0.085, 0.0, 0.36), 'knee_r': (0.10, 0.09, 0.07),
                    'ankle_r': (0.10, -0.14, 0.06), 'foot_r': (0.10, -0.20, 0.03),
                    'pelvis': (0.0, 0.0, 0.375), 'waist': (0.0, 0.015, 0.46),
                    'chest': (0.0, 0.03, 0.57), 'neck': (0.0, 0.04, 0.675),
                    'head': (0.0, 0.075, 0.745),
                    'sh_l': (-0.125, 0.035, 0.645), 'el_l': (-0.115, 0.13, 0.52),
                    'wr_l': (-0.04, 0.16, 0.56),
                    'sh_r': (0.125, 0.035, 0.645), 'el_r': (0.115, 0.13, 0.52),
                    'wr_r': (0.04, 0.16, 0.56)},
            cloak=True, hem=0.0)),
        'Vieillard': dict(pose=dict(
            joints={'head': (0.0, 0.095, 0.86), 'neck': (0.0, 0.045, 0.82),
                    'chest': (0.0, 0.03, 0.73), 'waist': (0.0, 0.01, 0.62),
                    'sh_r': (0.125, 0.05, 0.80), 'el_r': (0.15, 0.11, 0.68),
                    'wr_r': (0.16, 0.17, 0.72)},
            cloak=True, hem=0.04, staff=True, hood=True)),
        'Berger': dict(pose=dict(
            joints={'head': (0.0, 0.05, 0.905),
                    'sh_l': (-0.125, 0.012, 0.805), 'el_l': (-0.17, 0.04, 0.66),
                    'wr_l': (-0.19, 0.10, 0.60)},
            cloak=True, hem=0.06, hood=True)),
    }


def build_humans(col):
    rnd = random.Random(P.seed + 111)
    cloth = _mat_tissu()
    skin = _mat_peau()
    mats = (cloth, skin)
    poses = _poses()

    # nom, pose, hauteur, (x, y), rotation Z
    placements = [
        ('Humain_Observateur', 'Observateur', 1.82, (1.4, -66.4), 0.05),
        ('Humain_Pointeur', 'Pointeur', 1.78, (-3.4, -66.6), -0.15),
        ('Humain_Mere', 'Mere', 1.66, (4.1, -67.0), 0.10),
        ('Humain_Enfant', 'Enfant', 1.08, (5.05, -66.2), 0.18),
        ('Humain_Agenouille', 'Agenouille', 1.74, (-0.7, -64.3), -0.05),
        ('Humain_Vieillard', 'Vieillard', 1.62, (7.6, -68.0), 0.30),
        ('Humain_Berger', 'Berger', 1.76, (-6.4, -68.6), -0.35),
    ]
    objs = []
    for idx, (name, pose_key, H, (x, y), rz) in enumerate(placements):
        mesh = _human_mesh(f"{name}_Mesh", H, poses[pose_key]['pose'], mats, rnd)
        ob = bpy.data.objects.new(name, mesh)
        ob.location = (x, y, terrain_height(x, y) - 0.04)
        ob.rotation_euler = (0.0, 0.0, rz)
        U.link_object(ob, col)
        # vent organique sur les vêtements : modificateur Wave animé
        wave = ob.modifiers.new("Vent_Tissu", 'WAVE')
        wave.use_x = True
        wave.use_y = False
        wave.use_normal = True
        wave.height = 0.010
        wave.width = 0.25
        wave.speed = 0.012 + 0.004 * idx
        wave.narrowness = 1.3
        wave.start_position_x = -1.0
        wave.time_offset = -idx * 9
        wave.falloff_radius = 0.9
        objs.append(ob)

    # ---- chien (silhouette basse près de l'enfant) ----------------------------
    verts, faces, fm = [], [], []
    Hd = 0.62

    def dtube(pts, radii):
        b = len(faces)
        _append_tube(verts, faces, [Vector(p) for p in pts], radii, sides=6)
        fm.extend([0] * (len(faces) - b))

    dtube([(0, -0.28, 0.36), (0, 0.0, 0.40), (0, 0.22, 0.38)], [0.10, 0.115, 0.085])
    dtube([(0, 0.20, 0.40), (0, 0.34, 0.55), (0, 0.45, 0.60)], [0.075, 0.06, 0.05])
    dtube([(0, 0.44, 0.60), (0, 0.56, 0.58)], [0.055, 0.035])
    for sx in (-0.075, 0.075):
        dtube([(sx, 0.17, 0.36), (sx, 0.16, 0.0)], [0.035, 0.024])
        dtube([(sx, -0.24, 0.36), (sx, -0.27, 0.0)], [0.045, 0.024])
    dtube([(0, -0.28, 0.40), (0, -0.42, 0.56), (0, -0.46, 0.66)], [0.035, 0.028, 0.018])
    mesh = bpy.data.meshes.new("Chien_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(cloth)
    for poly in mesh.polygons:
        poly.use_smooth = True
    chien = bpy.data.objects.new("Chien", mesh)
    cx, cy = 3.1, -64.9
    chien.location = (cx, cy, terrain_height(cx, cy) - 0.03)
    chien.rotation_euler = (0, 0, -0.25)
    U.link_object(chien, col)
    objs.append(chien)
    return objs


# ---------------------------------------------------------------------------
#  CAMPEMENT (tente, feu, lanterne)
# ---------------------------------------------------------------------------
def build_camp(col):
    rnd = random.Random(P.seed + 122)
    canvas = _mat_canvas()
    feu_mat = _mat_feu()
    lanterne_mat = _mat_lanterne()
    rocher_mat = bpy.data.materials.get("Mat_Rocher")

    objs = []
    # ---- tente A-frame ---------------------------------------------------------
    cx, cy = -9.2, -63.2
    cz = terrain_height(cx, cy) - 0.05
    w, d, h = 3.0, 2.6, 2.1
    v = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),
         (-w / 2 + 0.15, -d / 2, h * 0.55), (-w / 2 + 0.15, d / 2, h * 0.55),
         (0, -d / 2, h), (0, d / 2, h), (w / 2 - 0.15, -d / 2, h * 0.55), (w / 2 - 0.15, d / 2, h * 0.55)]
    f = [(0, 1, 8, 4), (4, 8, 6), (1, 2, 9, 8), (8, 9, 7, 6), (2, 3, 5, 9), (9, 5, 7),
         (3, 0, 4, 5), (5, 4, 6, 7), (0, 3, 2, 1)]
    tente = U.new_mesh_object("Tente", v, f, col, materials=[canvas], smooth=False)
    tente.location = (cx, cy, cz)
    tente.rotation_euler = (0, 0, 0.35)
    objs.append(tente)

    # ---- feu de camp -----------------------------------------------------------
    fx, fy = -5.6, -64.9
    fz = terrain_height(fx, fy)
    # cercle de pierres
    for i in range(8):
        a = 2 * math.pi * i / 8
        px, py = fx + 0.42 * math.cos(a), fy + 0.42 * math.sin(a)
        if rocher_mat is None:
            continue
        # petit galet
        verts, faces = [], []
        _append_ellipsoid(verts, faces, (px, py, fz + 0.08), 0.12, 0.10, 0.085, segs=8, rings=5)
        r = U.new_mesh_object(f"Feu_Pierre_{i}", verts, faces, col, materials=[rocher_mat])
        objs.append(r)
    # bûches
    for i in range(4):
        a = i * math.pi / 4 + 0.3
        dx, dy = 0.45 * math.cos(a), 0.45 * math.sin(a)
        pts = [(fx - dx, fy - dy, fz + 0.06), (fx + dx, fy + dy, fz + 0.16)]
        log = U.add_tube(f"Feu_Buche_{i}", pts, [0.06, 0.05], 6, col,
                         material=bpy.data.materials.get("Mat_ArbreMort"))
        objs.append(log)
    # flammes (2 volumes émissifs déformés)
    for k in range(3):
        n_s, n_r = 14, 8
        verts, faces = [], []
        hh = 0.85 - k * 0.18
        for i in range(n_r + 1):
            t = i / n_r
            rr = 0.24 * (1 - t) ** 0.8 * (1.0 + 0.25 * math.sin(t * 9 + k))
            for j in range(n_s):
                a = 2 * math.pi * j / n_s
                wob = 1.0 + 0.3 * math.sin(a * 3 + t * 6 + k * 2.0)
                verts.append((fx + rr * math.cos(a) * wob + 0.10 * math.sin(t * 5 + k),
                              fy + rr * math.sin(a) * wob * 0.8,
                              fz + 0.10 + hh * t))
        for i in range(n_r):
            for j in range(n_s):
                j2 = (j + 1) % n_s
                faces.append((i * n_s + j, i * n_s + j2, (i + 1) * n_s + j2, (i + 1) * n_s + j))
        fl = U.new_mesh_object(f"Feu_Flamme_{k}", verts, faces, col, materials=[feu_mat],
                               smooth=True)
        objs.append(fl)

    # ---- lanterne sur mât près des humains ------------------------------------
    lx, ly = 2.9, -65.2
    lz = terrain_height(lx, ly)
    mat_bark = bpy.data.materials.get("Mat_ArbreMort")
    mat_p = U.add_tube("Lanterne_Mat", [(lx, ly, lz), (lx, ly, lz + 1.75)], [0.035, 0.03], 6, col,
                       material=mat_bark)
    mat_p2 = U.add_tube("Lanterne_Bras", [(lx, ly, lz + 1.72), (lx - 0.35, ly, lz + 1.80),
                                          (lx - 0.42, ly, lz + 1.72)], [0.022, 0.022, 0.02], 5, col,
                        material=mat_bark)
    objs.extend([mat_p, mat_p2])
    bx, by, bz = lx - 0.42, ly, lz + 1.58
    v, f = [], []
    _append_ellipsoid(v, f, (bx, by, bz), 0.085, 0.085, 0.12, segs=10, rings=6)
    lanterne = U.new_mesh_object("Lanterne_Verre", v, f, col, materials=[lanterne_mat], smooth=True)
    objs.append(lanterne)
    cap = U.add_tube("Lanterne_Chapeau", [(bx, by, bz + 0.12), (bx, by, bz + 0.20), (bx, by, bz + 0.24)],
                     [0.12, 0.07, 0.01], 8, col, material=mat_bark)
    objs.append(cap)
    return objs


# ---------------------------------------------------------------------------
#  OISEAUX (fuite au début de la scène)
# ---------------------------------------------------------------------------
def build_birds(col, count=14):
    rnd = random.Random(P.seed + 133)
    mat = U.new_material("Mat_Oiseau")
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.01, 0.01, 0.012, 1.0)
    p.inputs['Roughness'].default_value = 0.8
    # oiseau en V plus détaillé : ailes en 3 plis + corps fuselé + queue
    verts = [(0, 0.22, 0), (0, -0.16, 0), (-0.30, -0.02, 0.04), (0.30, -0.02, 0.04),
             (-0.62, -0.05, 0.10), (0.62, -0.05, 0.10),
             (-0.48, -0.10, 0.070), (0.48, -0.10, 0.070),
             (-0.80, -0.16, 0.055), (0.80, -0.16, 0.055),
             (0, -0.26, 0.02), (0, 0.16, 0.035), (0, -0.20, -0.02)]
    faces = [(0, 1, 2), (0, 3, 1), (2, 1, 4), (3, 5, 1), (0, 4, 2), (0, 3, 5),
             (4, 1, 6), (5, 7, 1), (4, 6, 8), (5, 9, 7), (1, 10, 6), (1, 7, 10),
             (0, 11, 2), (0, 3, 11), (2, 12, 1), (3, 1, 12)]
    mesh = bpy.data.meshes.new("Oiseau_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    objs = []
    for i in range(count):
        ob = bpy.data.objects.new(f"Oiseau_{i:02d}", mesh)
        U.link_object(ob, col)
        s = rnd.uniform(0.9, 1.5)
        ob.scale = (s, s, s)
        # départ : vol circulaire au-dessus de la vallée
        x0 = rnd.uniform(-90, 90)
        y0 = rnd.uniform(180, 420)
        z0 = rnd.uniform(55, 110)
        delay = rnd.uniform(0, 26)
        # trajectoire de fuite vers le fond / la droite
        keys = [
            (1, (x0, y0, z0), rnd.uniform(-0.2, 0.2)),
            (30 + delay, (x0 + rnd.uniform(-20, 20), y0 + rnd.uniform(20, 60), z0 + rnd.uniform(5, 20)),
             rnd.uniform(-0.3, 0.3)),
            (95 + delay, (x0 + rnd.uniform(60, 140), y0 + rnd.uniform(140, 260), z0 + rnd.uniform(45, 95)),
             rnd.uniform(-0.5, 0.1)),
            (190 + delay, (x0 + rnd.uniform(240, 420), y0 + rnd.uniform(420, 700), z0 + rnd.uniform(150, 260)),
             rnd.uniform(-0.4, 0.2)),
            (260, (x0 + rnd.uniform(420, 700), y0 + rnd.uniform(800, 1200), z0 + rnd.uniform(260, 420)), 0.0),
        ]
        for f, loc, rz in keys:
            ob.location = loc
            ob.keyframe_insert('location', frame=f)
            ob.rotation_euler = (rnd.uniform(-0.15, 0.15), rnd.uniform(-0.25, 0.25), rz)
            ob.keyframe_insert('rotation_euler', frame=f)
        # ailes : léger battement via scale Z
        for f in range(1, 261, 9):
            ob.scale = (s, s, s * (0.55 if (f // 9 + i) % 2 == 0 else 1.25))
            ob.keyframe_insert('scale', frame=f)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  CORBEAUX ET PAPILLONS NOCTURNES (vie organique autour de la crête)
# ---------------------------------------------------------------------------
def build_crows(col, count=6):
    """Corbeaux posés sur les monolithes / pierres, avec hochements de tête."""
    rnd = random.Random(P.seed + 144)
    mat = U.new_material("Mat_Corbeau")
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.006, 0.006, 0.009, 1)
    p.inputs['Roughness'].default_value = 0.62
    p.inputs['Specular IOR Level'].default_value = 0.45
    p.inputs['Anisotropic'].default_value = 0.3
    verts, faces = [], []
    # corps ovoïde, tête, bec, queue, pattes
    _append_ellipsoid(verts, faces, (0, 0, 0.30), 0.055, 0.11, 0.06, segs=10, rings=6)
    _append_ellipsoid(verts, faces, (0, 0.10, 0.38), 0.032, 0.035, 0.032, segs=8, rings=5)
    _append_tube(verts, faces, [Vector((0, 0.13, 0.38)), Vector((0, 0.19, 0.375))], [0.010, 0.002], sides=5)
    _append_tube(verts, faces, [Vector((0, -0.08, 0.30)), Vector((0, -0.19, 0.26))], [0.030, 0.004], sides=5)
    for sx in (-0.015, 0.015):
        _append_tube(verts, faces, [Vector((sx, 0, 0.25)), Vector((sx, 0.01, 0.0))], [0.005, 0.004], sides=4)
    mesh = bpy.data.meshes.new("Corbeau_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True
    objs = []
    spots = [(11.6, -62.2), (12.6, -64.8), (-16.8, -60.5), (-18.2, -64.0),
             (9.0, -69.5), (-12.0, -71.0)]
    for i in range(min(count, len(spots))):
        x, y = spots[i]
        ob = bpy.data.objects.new(f"Corbeau_{i:02d}", mesh)
        ob.location = (x, y, terrain_height(x, y) + rnd.uniform(0.0, 1.2))
        ob.rotation_euler = (0, 0, rnd.uniform(0, 6.283))
        s = rnd.uniform(0.9, 1.25)
        ob.scale = (s, s, s)
        U.link_object(ob, col)
        # hochement de tête organique : rotation Y en rafales
        for f in range(1, 601, 10):
            burst = math.sin(f * 0.35 + i) ** 3
            ob.rotation_euler = (burst * 0.25, 0, ob.rotation_euler[2])
            ob.keyframe_insert('rotation_euler', frame=f)
        objs.append(ob)
    return objs


def build_moths(col, count=26):
    """Papillons nocturnes attirés par le feu et la lanterne (trajectoires en hélice)."""
    rnd = random.Random(P.seed + 155)
    mat = U.new_material("Mat_Papillon")
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.05, 0.035, 0.025, 1)
    p.inputs['Roughness'].default_value = 0.7
    p.inputs['Emission Color'].default_value = (1.0, 0.55, 0.25, 1)
    p.inputs['Emission Strength'].default_value = 0.6
    verts = [(-0.05, 0.0, 0.02), (0.05, 0.0, 0.02), (0.0, 0.06, 0.0), (0.0, -0.04, 0.0),
             (-0.07, 0.02, -0.01), (0.07, 0.02, -0.01)]
    faces = [(0, 2, 4), (2, 1, 5), (0, 3, 4), (3, 1, 5)]
    mesh = bpy.data.meshes.new("Papillon_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    objs = []
    centres = [(-5.6, -64.9, terrain_height(-5.6, -64.9) + 0.8), (2.5, -65.2, terrain_height(2.5, -65.2) + 1.6)]
    for i in range(count):
        cx, cy, cz = centres[i % 2]
        ob = bpy.data.objects.new(f"Papillon_{i:02d}", mesh)
        U.link_object(ob, col)
        r = rnd.uniform(0.2, 1.2)
        phase = rnd.uniform(0, 6.283)
        w = rnd.uniform(1.2, 3.0)
        for f in range(1, 601, 4):
            t = f / 24.0
            ang = phase + t * w
            x = cx + r * math.cos(ang * (1.0 + 0.3 * math.sin(t)))
            y = cy + r * 0.7 * math.sin(ang)
            z = cz + 0.25 * math.sin(t * 2.1 + phase) + 0.1 * r
            ob.location = (x, y, z)
            ob.rotation_euler = (0.2 * math.sin(t * 9 + phase), 0.4 * math.sin(t * 13 + phase), ang)
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('rotation_euler', frame=f)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  ENTRÉE DU SYSTÈME
# ---------------------------------------------------------------------------
def build_humans_system(col_humans, col_camp, col_oiseaux):
    humains = build_humans(col_humans)
    camp = build_camp(col_camp)
    oiseaux = build_birds(col_oiseaux)
    corbeaux = build_crows(col_oiseaux)
    papillons = build_moths(col_oiseaux)
    U.REGISTRY.setdefault('humains', {})['objets'] = humains
    U.REGISTRY['humains']['camp'] = camp
    U.REGISTRY['humains']['oiseaux'] = oiseaux
    return {'humains': humains, 'camp': camp, 'oiseaux': oiseaux, 'corbeaux': corbeaux,
            'papillons': papillons}

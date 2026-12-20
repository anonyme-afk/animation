# -*- coding: utf-8 -*-
"""
eclairage.py — Éclairage évolutif, rayons volumétriques et ombres.

Lumières :
  * Soleil doré (jour) qui faiblit et rougit ;
  * Lumière lunaire froide qui prend le relais ;
  * Deux grandes surfaces lumineuses à la fissure (violette / cyan) ;
  * Oeil_Projecteur : faisceau du regard de l'Œil balayant le monde et la crête ;
  * Feu_Camp_Lumiere / Lanterne_Lumiere : lumières chaudes du premier plan ;
  * Rayons_Peri : spots secondaires crépusculaires depuis la fissure.
Rayons volumétriques :
  * « Rayons_Volumetriques » : nappes coniques additives (transparentes + émission)
    qui donnent des faisceaux visibles même sans volume coûteux, complétées par
    la diffusion réelle des spots dans la brume.
"""

import math
import random

import bpy
from mathutils import Vector

from . import utils as U
from .config import P
from .environnement import terrain_height


def _look_at(obj, target, track='-Z'):
    d = Vector(target) - Vector(obj.location)
    obj.rotation_euler = d.to_track_quat(track, 'Y').to_euler()


def _add_light(name, ltype, location, col, energy=1.0, color=(1, 1, 1), target=None,
               size=1.0, spot_size=None, blend=0.4):
    data = bpy.data.lights.new(name, ltype)
    data.energy = energy
    data.color = color
    if ltype == 'AREA':
        data.shape = 'DISK'
        data.size = size
    elif ltype == 'SPOT':
        data.spot_size = spot_size or math.radians(12.0)
        data.spot_blend = blend
        data.shadow_soft_size = size
    elif ltype == 'POINT':
        data.shadow_soft_size = size
    elif ltype == 'SUN':
        data.angle = math.radians(2.2)
    ob = bpy.data.objects.new(name, data)
    ob.location = location
    U.link_object(ob, col)
    if target is not None:
        _look_at(ob, target)
    return ob


# ---------------------------------------------------------------------------
#  RAYONS VOLUMÉTRIQUES ADDITIFS
# ---------------------------------------------------------------------------
def _mat_rayon():
    mat = U.new_material("Mat_Rayon_Volumetrique")
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (900, 0))
    mix = U.node(nt, 'ShaderNodeMixShader', (660, 0))
    transp = U.node(nt, 'ShaderNodeBsdfTransparent', (400, 120))
    em = U.node(nt, 'ShaderNodeEmission', (400, -60))
    nt.links.new(transp.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])

    v_time = U.value_node(nt, "Temps_Rayons", 0.0, (-1100, -380))
    v_lueur = U.value_node(nt, "Rayons_Lueur", 0.0, (-1100, -480))

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1100, 120))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-920, 120))
    nt.links.new(tc.outputs['Object'], sep.inputs[0])

    # dégradé le long du rayon (z local de 0 à -1)
    grad = U.node(nt, 'ShaderNodeMapRange', (-720, 160))
    grad.inputs['From Min'].default_value = -1.0
    grad.inputs['From Max'].default_value = 0.0
    nt.links.new(sep.outputs[2], grad.inputs['Value'])
    grad_ramp = U.ramp_node(nt, [(0.0, (0, 0, 0, 1)), (0.10, (1, 1, 1, 1)), (0.55, (0.55, 0.55, 0.55, 1)),
                                 (1.0, (0, 0, 0, 1))], loc=(-520, 160),
                           input_socket=grad.outputs[0])

    # bord doux : fondu vers les silhouettes (Layer Weight - Facing)
    lw = U.node(nt, 'ShaderNodeLayerWeight', (-920, -140))
    lw.inputs['Blend'].default_value = 0.5
    face_ramp = U.ramp_node(nt, [(0.35, (1, 1, 1, 1)), (0.9, (0, 0, 0, 1))], loc=(-720, -140),
                            input_socket=lw.outputs['Facing'])

    # stries animées
    mp = U.mapping_node(nt, tc.outputs['Object'], scale=(6.0, 6.0, 0.6), loc=(-920, -420))
    n = U.noise_node(nt, scale=1.0, detail=4.0, roughness=0.55, distortion=0.6, dims='4D',
                     loc=(-720, -420), vector=mp.outputs[0])
    nt.links.new(v_time.outputs[0], n.inputs['W'])
    n_ramp = U.ramp_node(nt, [(0.35, (0.35, 0.35, 0.35, 1)), (0.75, (1, 1, 1, 1))], loc=(-520, -420),
                         input_socket=n.outputs['Fac'])

    f1 = U.math_node(nt, 'MULTIPLY', grad_ramp.outputs[0], face_ramp.outputs[0], loc=(-260, 60))
    f2 = U.math_node(nt, 'MULTIPLY', f1.outputs[0], n_ramp.outputs[0], loc=(-80, 60))
    f3 = U.math_node(nt, 'MULTIPLY', f2.outputs[0], v_lueur.outputs[0], loc=(100, 60), clamp=True)
    nt.links.new(f3.outputs[0], mix.inputs[0])

    # couleur du rayon
    col_in = U.node(nt, 'ShaderNodeRGB', (100, -200), label="Couleur_Rayon")
    col_in.outputs[0].default_value = (0.70, 0.50, 1.0, 1.0)
    nt.links.new(col_in.outputs[0], em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.0
    mat.use_backface_culling = False
    return mat, {'Temps_Rayons': v_time, 'Rayons_Lueur': v_lueur, 'couleur': col_in}


def _make_ray_mesh(name, origin, target, r0, r1, col, mat, sides=10):
    """Cône ouvert (sans bouchons) de origin vers target, normalisé en Z local [0, -1]."""
    o = Vector(origin)
    t = Vector(target)
    axis = t - o
    L = axis.length
    d = axis.normalized()
    # base orthonormée perpendiculaire
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    bx = d.cross(up).normalized()
    by = d.cross(bx).normalized()
    verts, faces = [], []
    for k, (p, r) in enumerate(((o, r0), (o + d * (L * 0.45), U.lerp(r0, r1, 0.55)), (t, r1))):
        for j in range(sides):
            a = 2 * math.pi * j / sides
            verts.append(tuple(p + (bx * math.cos(a) + by * math.sin(a)) * r))
    for k in range(2):
        for j in range(sides):
            j2 = (j + 1) % sides
            a = k * sides + j
            b = k * sides + j2
            faces.append((a, b, b + sides, a + sides))
    ob = U.new_mesh_object(name, verts, faces, col, materials=[mat], smooth=True)
    # coordonnées objet : z local de 0 (origine) à -1 (cible) pour le dégradé
    zs = [v.co.z for v in ob.data.vertices]
    zmin, zmax = min(zs), max(zs)
    for v in ob.data.vertices:
        v.co.z = -(v.co.z - zmin) / (zmax - zmin)
    ob.location = o
    return ob


def build_godrays(col):
    mat, handles = _mat_rayon()
    rnd = random.Random(P.seed + 144)
    fc = Vector(P.fissure_centre)
    specs = [
        # Les rayons naissent sur le bord SUPÉRIEUR de la déchirure et s'ouvrent
        # vers l'extérieur : l'ouverture reste ainsi dégagée pour révéler l'Œil.
        ((fc.x - 260, fc.y - 70, fc.z + 360), (-520, 700, -50), 20, 260, (0.68, 0.45, 1.0)),
        ((fc.x + 240, fc.y - 70, fc.z + 350), (480, 680, -50), 18, 230, (0.45, 0.62, 1.0)),
        ((fc.x - 760, fc.y - 70, fc.z + 230), (-1050, 1400, 20), 16, 210, (0.55, 0.40, 1.0)),
        ((fc.x + 780, fc.y - 70, fc.z + 200), (1020, 1450, 30), 16, 200, (0.40, 0.55, 1.0)),
    ]
    objs = []
    for i, (o, t, r0, r1, colr) in enumerate(specs):
        ob = _make_ray_mesh(f"Rayon_Volumetrique_{i}", o, t, r0, r1, col, mat)
        ob.visible_shadow = False
        # couleur par rayon via copie de matériau (même nœuds animés partagés ? non : valeurs par objet)
        m2 = mat.copy()
        m2.name = f"Mat_Rayon_Volumetrique_{i}"
        rgb = next(n for n in m2.node_tree.nodes if n.label == "Couleur_Rayon")
        rgb.outputs[0].default_value = (*colr, 1.0)
        ob.data.materials.clear()
        ob.data.materials.append(m2)
        objs.append(ob)
    # NOTE : chaque copie possède ses propres nœuds Value ; on enregistre la version
    # du matériau original pour l'animation et on duplique les clés sur les copies.
    copies_values = []
    for ob in objs:
        nt = ob.data.materials[0].node_tree
        copies_values.append({
            'Temps_Rayons': next(n for n in nt.nodes if n.type == 'VALUE' and n.label == "Temps_Rayons"),
            'Rayons_Lueur': next(n for n in nt.nodes if n.type == 'VALUE' and n.label == "Rayons_Lueur"),
        })
    U.REGISTRY['rayons'] = {'objets': objs, 'values_original': handles, 'copies': copies_values}
    return objs


# ---------------------------------------------------------------------------
#  ENTRÉE DU SYSTÈME
# ---------------------------------------------------------------------------
def build_lighting(col_lights, col_rays):
    handles = {}

    # ---- soleil ---------------------------------------------------------------
    sd = Vector(P.soleil_direction).normalized()
    soleil = _add_light("Soleil", 'SUN', (0, 2000, 1500), col_lights, energy=4.6,
                        color=(1.0, 0.62, 0.34))
    soleil.rotation_euler = sd.to_track_quat('Z', 'Y').to_euler()
    handles['soleil'] = soleil

    # ---- lune (fill froid nocturne) --------------------------------------------
    lune = _add_light("Lumiere_Lune", 'SUN', (0, -1500, 2500), col_lights, energy=0.0,
                      color=(0.50, 0.62, 1.0))
    ld = Vector((0.35, -0.45, 0.82)).normalized()
    lune.rotation_euler = ld.to_track_quat('Z', 'Y').to_euler()
    lune.data.angle = math.radians(6.0)
    handles['lune'] = lune

    # ---- surfaces lumineuses de la fissure -------------------------------------
    fc = P.fissure_centre
    area_v = _add_light("Fissure_Area_Violette", 'AREA', (fc[0] - 200, fc[1] - 160, fc[2] + 60),
                        col_lights, energy=0.0, color=(0.55, 0.22, 1.0), target=(0, 600, 300),
                        size=1700.0)
    area_c = _add_light("Fissure_Area_Cyan", 'AREA', (fc[0] + 260, fc[1] - 160, fc[2] - 140),
                        col_lights, energy=0.0, color=(0.22, 0.62, 1.0), target=(0, 500, 0),
                        size=1200.0)
    handles['area_violette'] = area_v
    handles['area_cyan'] = area_c

    # ---- lumière dédiée à l'Œil (placée devant lui, éclaire iris + cornée) ------
    eye = Vector(P.oeil_centre)
    oeil_key = _add_light("Oeil_Key", 'SPOT', (eye.x - 60.0, eye.y - 1250.0, eye.z + 220.0),
                          col_lights, energy=0.0, color=(1.0, 0.90, 0.80), target=tuple(eye),
                          size=45.0, spot_size=math.radians(22.0), blend=0.65)
    handles['oeil_key'] = oeil_key

    # ---- projecteur de l'Œil (regard) ------------------------------------------
    spot = _add_light("Oeil_Projecteur", 'SPOT', (eye.x, eye.y - 420.0, eye.z - 80.0), col_lights,
                      energy=0.0, color=(1.0, 0.86, 0.72), target=(0.0, -68.0, 12.0),
                      size=30.0, spot_size=math.radians(9.5), blend=0.55)
    handles['spot'] = spot

    # ---- rayons secondaires crépusculaires ------------------------------------
    ray_a = _add_light("Rayon_Peri_A", 'SPOT', (fc[0] - 380, fc[1] - 200, fc[2] - 180), col_lights,
                       energy=0.0, color=(0.62, 0.38, 1.0), target=(-420, 760, -50),
                       size=40.0, spot_size=math.radians(13.0), blend=0.6)
    ray_b = _add_light("Rayon_Peri_B", 'SPOT', (fc[0] + 330, fc[1] - 200, fc[2] - 220), col_lights,
                       energy=0.0, color=(0.35, 0.58, 1.0), target=(380, 720, -50),
                       size=40.0, spot_size=math.radians(12.0), blend=0.6)
    handles['rayon_a'] = ray_a
    handles['rayon_b'] = ray_b

    # ---- lumières chaudes du campement -----------------------------------------
    fx, fy = -5.6, -64.9
    fz = terrain_height(fx, fy)
    feu = _add_light("Feu_Camp_Lumiere", 'POINT', (fx, fy, fz + 0.55), col_lights, energy=1400.0,
                     color=(1.0, 0.42, 0.12), size=0.35)
    lx, ly = 2.9 - 0.42, -65.2
    lz = terrain_height(2.9, -65.2) + 1.58
    lanterne = _add_light("Lanterne_Lumiere", 'POINT', (lx, ly, lz), col_lights, energy=140.0,
                          color=(1.0, 0.58, 0.26), size=0.08)
    handles['feu'] = feu
    handles['lanterne'] = lanterne

    U.REGISTRY['lumieres'] = handles

    rayons = build_godrays(col_rays)
    return handles

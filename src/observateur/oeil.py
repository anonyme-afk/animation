# -*- coding: utf-8 -*-
"""
oeil.py — L'Œil colossal organique de « L'Observateur ».

L'œil vit dans le repère local de OEIL_RIG (origine = centre du globe,
l'avant de l'œil pointe vers -Y local, donc vers la caméra / le monde).

Composants :
  * Oeil_Globe        : sclère sphérique détaillée (vaisseaux, humidité, SSS) ;
  * Oeil_Iris         : calotte d'iris à relief radial (fibres, cryptes, collerette),
                        shader polaire procédural + lueur interne animée ;
  * Oeil_Pupille      : pupille avec shape key « Dilatation » animée ;
  * Oeil_Cornee       : calotte cornéenne transparente (transmission + reflets) ;
  * Oeil_Limbe        : anneau charnu de transition iris/sclère ;
  * Oeil_Paupiere_Haute / Basse : paupières organiques épaisses, rotatives ;
  * Oeil_Chair_Anneau : bourrelet de chair autour du globe ;
  * Oeil_Chairs_Tendrices : tentacules de chair rayonnant dans la nébuleuse.
"""

import math
import random

import bpy
from mathutils import Vector

from . import utils as U
from .config import P


# ---------------------------------------------------------------------------
#  MATÉRIAUX
# ---------------------------------------------------------------------------
def _mat_sclere():
    mat = U.new_material("Mat_Oeil_Sclere")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.20
    p.inputs['Subsurface Weight'].default_value = 0.10
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.18)
    p.inputs['Subsurface Scale'].default_value = 18.0
    p.inputs['Coat Weight'].default_value = 0.35
    p.inputs['Coat Roughness'].default_value = 0.04
    p.inputs['Specular IOR Level'].default_value = 0.55

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1300, 0))
    # --- base : ivoire malade, plus sombre vers l'arrière --------------------
    mp = U.mapping_node(nt, tc.outputs['Object'], scale=(1.0, 1.0, 1.0), loc=(-1100, 220))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-900, 220))
    nt.links.new(mp.outputs[0], sep.inputs[0])
    ymap = U.node(nt, 'ShaderNodeMapRange', (-700, 220))
    ymap.inputs['From Min'].default_value = -470.0
    ymap.inputs['From Max'].default_value = 470.0
    nt.links.new(sep.outputs[1], ymap.inputs['Value'])
    base_ramp = U.ramp_node(nt, [
        (0.00, (0.70, 0.62, 0.54, 1.0)),
        (0.35, (0.64, 0.55, 0.47, 1.0)),
        (0.70, (0.42, 0.28, 0.25, 1.0)),
        (1.00, (0.16, 0.06, 0.07, 1.0)),
    ], loc=(-480, 220), input_socket=ymap.outputs[0])

    # --- vaisseaux sanguins : bruit étiré + distorsion ------------------------
    vmap = U.mapping_node(nt, tc.outputs['Object'], scale=(0.012, 0.004, 0.016), loc=(-1100, -140))
    vn = U.noise_node(nt, scale=1.0, detail=7.0, roughness=0.62, distortion=1.6, loc=(-880, -140),
                      vector=vmap.outputs[0])
    vein_ramp = U.ramp_node(nt, [
        (0.54, (0, 0, 0, 1)),
        (0.60, (0.35, 0.35, 0.35, 1)),
        (0.66, (1, 1, 1, 1)),
    ], loc=(-660, -140), input_socket=vn.outputs['Fac'])
    vn2 = U.noise_node(nt, scale=2.6, detail=6.0, roughness=0.6, distortion=2.2, loc=(-880, -400),
                       vector=vmap.outputs[0])
    vein2_ramp = U.ramp_node(nt, [(0.58, (0, 0, 0, 1)), (0.68, (1, 1, 1, 1))], loc=(-660, -400),
                             input_socket=vn2.outputs['Fac'])
    veins_all = U.math_node(nt, 'MAXIMUM', vein_ramp.outputs[0], vein2_ramp.outputs[0],
                            loc=(-440, -260))
    # les vaisseaux sont plus denses sur les côtés / l'arrière
    v_strength = U.node(nt, 'ShaderNodeMapRange', (-660, -640))
    v_strength.inputs['From Min'].default_value = -0.3
    v_strength.inputs['From Max'].default_value = 0.5
    v_strength.inputs['To Min'].default_value = 0.35
    v_strength.inputs['To Max'].default_value = 1.0
    nt.links.new(ymap.outputs[0], v_strength.inputs['Value'])
    v_fac = U.math_node(nt, 'MULTIPLY', veins_all.outputs[0], v_strength.outputs[0],
                        loc=(-240, -340))
    v_fac2 = U.math_node(nt, 'MULTIPLY', v_fac.outputs[0], 0.82, loc=(-60, -340))
    col_vein = U.mix_color(nt, v_fac2.outputs[0], base_ramp.outputs[0], (0.36, 0.025, 0.025, 1.0),
                           loc=(160, 120))
    nt.links.new(col_vein.outputs[2], p.inputs['Base Color'])

    # --- micro-relief + petites imperfections ---------------------------------
    bn = U.noise_node(nt, scale=0.03, detail=6.0, roughness=0.6, loc=(-880, -660),
                      vector=tc.outputs['Object'])
    bump = U.bump_node(nt, bn.outputs['Fac'], strength=0.22, distance=6.0, loc=(-440, -660))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    return mat


def _mat_iris():
    """Iris : shader polaire procédural (rayon + angle) extrêmement riche."""
    mat = U.new_material("Mat_Oeil_Iris")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.34
    p.inputs['Specular IOR Level'].default_value = 0.45
    p.inputs['Coat Weight'].default_value = 0.25
    p.inputs['Coat Roughness'].default_value = 0.08

    R_iris = P.oeil_rayon * 0.66

    tc = U.node(nt, 'ShaderNodeTexCoord', (-2200, 0))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-2000, 0))
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    x, z = sep.outputs[0], sep.outputs[2]

    # rayon normalisé rn = sqrt(x²+z²) / R_iris
    x2 = U.math_node(nt, 'MULTIPLY', x, x, loc=(-1800, 120))
    z2 = U.math_node(nt, 'MULTIPLY', z, z, loc=(-1800, 0))
    r2 = U.math_node(nt, 'ADD', x2.outputs[0], z2.outputs[0], loc=(-1620, 60))
    r = U.math_node(nt, 'SQRT', r2.outputs[0], loc=(-1440, 60))
    rn = U.math_node(nt, 'DIVIDE', r.outputs[0], R_iris, loc=(-1260, 60))
    rn_c = U.math_node(nt, 'MINIMUM', rn.outputs[0], 1.0, loc=(-1080, 60))
    # cosθ = x/r, sinθ = z/r
    r_safe = U.math_node(nt, 'MAXIMUM', r.outputs[0], 0.001, loc=(-1440, -120))
    ct = U.math_node(nt, 'DIVIDE', x, r_safe.outputs[0], loc=(-1260, -120))
    st = U.math_node(nt, 'DIVIDE', z, r_safe.outputs[0], loc=(-1260, -220))

    # --- fibres radiales (bruit sur (cosθ, sinθ, rn)) --------------------------
    def radial_noise(k_theta, k_r, detail, rough, dist, loc, w=None):
        c1 = U.math_node(nt, 'MULTIPLY', ct.outputs[0], k_theta, loc=(loc[0] - 520, loc[1]))
        c2 = U.math_node(nt, 'MULTIPLY', st.outputs[0], k_theta, loc=(loc[0] - 520, loc[1] - 100))
        c3 = U.math_node(nt, 'MULTIPLY', rn_c.outputs[0], k_r, loc=(loc[0] - 520, loc[1] - 200))
        vec = U.node(nt, 'ShaderNodeCombineXYZ', (loc[0] - 340, loc[1] - 80))
        nt.links.new(c1.outputs[0], vec.inputs[0])
        nt.links.new(c2.outputs[0], vec.inputs[1])
        nt.links.new(c3.outputs[0], vec.inputs[2])
        nn = U.noise_node(nt, scale=1.0, detail=detail, roughness=rough, distortion=dist,
                          loc=loc, vector=vec.outputs[0])
        return nn

    f1 = radial_noise(7.5, 0.9, 5.0, 0.60, 0.4, (-800, -180))
    f2 = radial_noise(19.0, 1.6, 3.0, 0.55, 0.2, (-800, -520))
    f3 = radial_noise(3.6, 0.55, 4.0, 0.62, 1.2, (-800, -860))
    # cryptes : Voronoi sur les mêmes coordonnées angulaires
    c1v = U.math_node(nt, 'MULTIPLY', ct.outputs[0], 5.2, loc=(-1320, -1100))
    c2v = U.math_node(nt, 'MULTIPLY', st.outputs[0], 5.2, loc=(-1320, -1200))
    c3v = U.math_node(nt, 'MULTIPLY', rn_c.outputs[0], 4.5, loc=(-1320, -1300))
    vvec = U.node(nt, 'ShaderNodeCombineXYZ', (-1140, -1180))
    nt.links.new(c1v.outputs[0], vvec.inputs[0])
    nt.links.new(c2v.outputs[0], vvec.inputs[1])
    nt.links.new(c3v.outputs[0], vvec.inputs[2])
    vor = U.node(nt, 'ShaderNodeTexVoronoi', (-940, -1180), feature='F1')
    vor.inputs['Scale'].default_value = 1.0
    nt.links.new(vvec.outputs[0], vor.inputs['Vector'])
    crypt_ramp = U.ramp_node(nt, [(0.06, (1, 1, 1, 1)), (0.22, (0, 0, 0, 1))], loc=(-740, -1180),
                             input_socket=vor.outputs['Distance'])

    # --- palette radiale : ambre brûlé → olive malade → sarcelle → anneau noir --
    base_ramp = U.ramp_node(nt, [
        (0.00, (0.10, 0.04, 0.01, 1.0)),
        (0.20, (0.90, 0.46, 0.06, 1.0)),
        (0.38, (0.98, 0.66, 0.14, 1.0)),
        (0.52, (0.64, 0.46, 0.08, 1.0)),
        (0.66, (0.24, 0.38, 0.10, 1.0)),
        (0.80, (0.07, 0.34, 0.36, 1.0)),
        (0.90, (0.03, 0.10, 0.16, 1.0)),
        (0.97, (0.006, 0.008, 0.014, 1.0)),
        (1.00, (0.002, 0.002, 0.004, 1.0)),
    ], loc=(-700, 260), input_socket=rn_c.outputs[0])
    em_ramp = U.ramp_node(nt, [
        (0.00, (0.10, 0.02, 0.01, 1.0)),
        (0.22, (1.0, 0.36, 0.035, 1.0)),
        (0.42, (1.0, 0.66, 0.16, 1.0)),
        (0.62, (0.45, 0.72, 0.18, 1.0)),
        (0.80, (0.12, 0.62, 0.75, 1.0)),
        (0.93, (0.05, 0.18, 0.30, 1.0)),
        (1.00, (0.0, 0.0, 0.0, 1.0)),
    ], loc=(-700, -20), input_socket=rn_c.outputs[0])

    # --- modulation par les fibres ---------------------------------------------
    fib_mix = U.node(nt, 'ShaderNodeMix', (-360, -300), data_type='FLOAT')
    nt.links.new(f1.outputs['Fac'], fib_mix.inputs[0])
    nt.links.new(f2.outputs['Fac'], fib_mix.inputs[2])
    nt.links.new(f3.outputs['Fac'], fib_mix.inputs[3])
    fib_ramp = U.ramp_node(nt, [(0.28, (0.30, 0.30, 0.30, 1)), (0.55, (1.0, 1.0, 1.0, 1)),
                                (0.78, (1.9, 1.9, 1.9, 1))], loc=(-160, -300),
                           input_socket=fib_mix.outputs[0])
    # collerette : anneau irrégulier autour de rn ≈ 0.40
    col_ring = U.node(nt, 'ShaderNodeMapRange', (-360, -560))
    col_ring.interpolation_type = 'SMOOTHSTEP'
    col_ring.inputs['From Min'].default_value = 0.30
    col_ring.inputs['From Max'].default_value = 0.44
    col_ring.inputs['To Min'].default_value = 0.0
    col_ring.inputs['To Max'].default_value = 1.0
    nt.links.new(rn_c.outputs[0], col_ring.inputs['Value'])
    col_ring2 = U.node(nt, 'ShaderNodeMapRange', (-160, -560))
    col_ring2.interpolation_type = 'SMOOTHSTEP'
    col_ring2.inputs['From Min'].default_value = 0.42
    col_ring2.inputs['From Max'].default_value = 0.56
    col_ring2.inputs['To Min'].default_value = 1.0
    col_ring2.inputs['To Max'].default_value = 0.0
    nt.links.new(rn_c.outputs[0], col_ring2.inputs['Value'])
    col_r = U.math_node(nt, 'MULTIPLY', col_ring.outputs[0], col_ring2.outputs[0], loc=(40, -560))

    # couleur = base * fibres, éclaircie sur la collerette, assombrie par cryptes
    col_a = U.mix_color(nt, 1.0, base_ramp.outputs[0], fib_ramp.outputs[0], blend='MULTIPLY',
                        loc=(120, 220))
    col_b = U.mix_color(nt, 1.0, col_a.outputs[2], (1.25, 1.15, 0.9, 1.0), blend='MULTIPLY',
                        loc=(300, 220))
    col_c = U.mix_color(nt, col_r.outputs[0], col_a.outputs[2], col_b.outputs[2], loc=(480, 220))
    # cryptes sombres
    crypt_fac = U.math_node(nt, 'MULTIPLY', crypt_ramp.outputs[0], 0.72, loc=(480, -1180))
    col_d = U.mix_color(nt, crypt_fac.outputs[0], col_c.outputs[2], (0.015, 0.008, 0.006, 1.0),
                        loc=(680, 220))
    nt.links.new(col_d.outputs[2], p.inputs['Base Color'])

    # --- émission : lueur interne pilotée par Iris_Lueur -----------------------
    v_lueur = U.value_node(nt, "Iris_Lueur", 0.0, (-700, -1460))
    em_a = U.mix_color(nt, 1.0, em_ramp.outputs[0], fib_ramp.outputs[0], blend='MULTIPLY',
                       loc=(300, -60))
    # poids radial : cœur plus lumineux, limbe éteint
    rad_w = U.node(nt, 'ShaderNodeMapRange', (-360, -840))
    rad_w.interpolation_type = 'SMOOTHSTEP'
    rad_w.inputs['From Min'].default_value = 0.10
    rad_w.inputs['From Max'].default_value = 0.62
    rad_w.inputs['To Min'].default_value = 1.0
    rad_w.inputs['To Max'].default_value = 0.28
    nt.links.new(rn_c.outputs[0], rad_w.inputs['Value'])
    em_s1 = U.math_node(nt, 'MULTIPLY', v_lueur.outputs[0], rad_w.outputs[0], loc=(300, -260))
    em_s2 = U.math_node(nt, 'MULTIPLY', em_s1.outputs[0], 1.15, loc=(480, -260))
    nt.links.new(em_a.outputs[2], p.inputs['Emission Color'])
    nt.links.new(em_s2.outputs[0], p.inputs['Emission Strength'])

    # --- relief : fibres + cryptes ---------------------------------------------
    h1 = U.math_node(nt, 'MULTIPLY', f1.outputs['Fac'], 0.65, loc=(120, -980))
    h2 = U.math_node(nt, 'ADD', h1.outputs[0], f2.outputs['Fac'], loc=(300, -980))
    h3 = U.math_node(nt, 'MULTIPLY_ADD', crypt_ramp.outputs[0], -0.5, loc=(480, -980))
    nt.links.new(h2.outputs[0], h3.inputs[2])
    bump = U.bump_node(nt, h3.outputs[0], strength=0.55, distance=7.0, loc=(680, -980))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])

    U.REGISTRY.setdefault('oeil_values', {})['Iris_Lueur'] = v_lueur
    return mat, v_lueur


def _mat_pupille():
    mat = U.new_material("Mat_Oeil_Pupille")
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.0015, 0.0015, 0.003, 1.0)
    p.inputs['Roughness'].default_value = 0.12
    p.inputs['Specular IOR Level'].default_value = 0.5
    p.inputs['Coat Weight'].default_value = 0.6
    p.inputs['Coat Roughness'].default_value = 0.03
    return mat


def _mat_cornee():
    mat = U.new_material("Mat_Oeil_Cornee")
    p = U.principled_of(mat)
    p.inputs['Base Color'].default_value = (0.97, 0.985, 1.0, 1.0)
    p.inputs['Roughness'].default_value = 0.006
    p.inputs['IOR'].default_value = 1.376
    p.inputs['Transmission Weight'].default_value = 1.0
    p.inputs['Specular IOR Level'].default_value = 0.35
    p.inputs['Coat Weight'].default_value = 0.08
    p.inputs['Coat Roughness'].default_value = 0.01
    mat.use_backface_culling = False
    return mat


def _mat_chair():
    mat = U.new_material("Mat_Oeil_Chair")
    nt = mat.node_tree
    p = U.principled_of(mat)
    p.inputs['Roughness'].default_value = 0.24
    p.inputs['Subsurface Weight'].default_value = 0.22
    p.inputs['Subsurface Radius'].default_value = (0.6, 0.12, 0.08)
    p.inputs['Subsurface Scale'].default_value = 35.0
    p.inputs['Coat Weight'].default_value = 0.45
    p.inputs['Coat Roughness'].default_value = 0.06
    p.inputs['Specular IOR Level'].default_value = 0.55

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1100, 0))
    mp = U.mapping_node(nt, tc.outputs['Object'], scale=(0.006, 0.006, 0.009), loc=(-900, 0))
    n = U.noise_node(nt, scale=1.0, detail=7.0, roughness=0.62, distortion=1.2, loc=(-680, 0),
                     vector=mp.outputs[0])
    ramp = U.ramp_node(nt, [
        (0.25, (0.055, 0.012, 0.022, 1.0)),
        (0.50, (0.17, 0.035, 0.050, 1.0)),
        (0.72, (0.30, 0.075, 0.085, 1.0)),
        (0.90, (0.45, 0.16, 0.14, 1.0)),
    ], loc=(-460, 0), input_socket=n.outputs['Fac'])
    nt.links.new(ramp.outputs[0], p.inputs['Base Color'])
    bump = U.bump_node(nt, n.outputs['Fac'], strength=0.75, distance=12.0, loc=(-460, -220))
    nt.links.new(bump.outputs[0], p.inputs['Normal'])
    # veines plus fines
    vmap = U.mapping_node(nt, tc.outputs['Object'], scale=(0.02, 0.02, 0.02), loc=(-900, -400))
    vor = U.node(nt, 'ShaderNodeTexVoronoi', (-680, -400), feature='DISTANCE_TO_EDGE')
    vor.inputs['Scale'].default_value = 1.0
    nt.links.new(vmap.outputs[0], vor.inputs['Vector'])
    vr = U.ramp_node(nt, [(0.0, (0.9, 0.1, 0.12, 1)), (0.07, (0, 0, 0, 1))], loc=(-460, -400),
                     input_socket=vor.outputs['Distance'])
    p.inputs['Emission Color'].default_value = (0.55, 0.05, 0.10, 1.0)
    vs = U.math_node(nt, 'MULTIPLY', vr.outputs[0], 0.35, loc=(-200, -400))
    nt.links.new(vs.outputs[0], p.inputs['Emission Strength'])
    return mat


# ---------------------------------------------------------------------------
#  GÉOMÉTRIE
# ---------------------------------------------------------------------------
def _cap_mesh(name, R, r_max, n_theta, n_r, y_func, col, mat, parent, relief_fn=None):
    """Calotte sphérique orientée vers -Y (centre + anneaux)."""
    verts = [(0.0, y_func(0.0, 0.0), 0.0)]
    for i in range(1, n_r + 1):
        rr = r_max * (i / n_r)
        for j in range(n_theta):
            th = 2.0 * math.pi * j / n_theta
            x = rr * math.cos(th)
            z = rr * math.sin(th)
            y = y_func(rr, th)
            if relief_fn is not None:
                y -= relief_fn(rr, th)
            verts.append((x, y, z))
    faces = []
    for j in range(n_theta):
        faces.append((0, 1 + (j + 1) % n_theta, 1 + j))
    for i in range(n_r - 1):
        a = 1 + i * n_theta
        b = a + n_theta
        for j in range(n_theta):
            j2 = (j + 1) % n_theta
            faces.append((a + j, a + j2, b + j2, b + j))
    obj = U.new_mesh_object(name, verts, faces, col, materials=[mat] if mat else None,
                            smooth=True, parent=parent)
    return obj


def _iris_relief(rr, th, R):
    """Relief radial de l'iris : fibres, cryptes, collerette (unités mètres)."""
    rn = rr / (R * 0.66)
    if rn < 0.04 or rn > 0.995:
        return 0.0
    env = math.sin(math.pi * min(1.0, max(0.0, (rn - 0.04) / 0.955))) ** 0.55
    fib = (0.55 * math.sin(th * 31.0 + rn * 3.0) + 0.32 * math.sin(th * 57.0 - rn * 5.0 + 1.3)
           + 0.22 * math.sin(th * 89.0 + rn * 9.0 + 0.4))
    n = U.fbm(math.cos(th) * 4.5, math.sin(th) * 4.5, rn * 6.0, 3)
    crypt = -0.8 if 0.42 < rn < 0.78 and U.fbm(math.cos(th) * 9.0, math.sin(th) * 9.0, rn * 9.0, 2) > 0.26 else 0.0
    coll = 0.6 * math.exp(-((rn - 0.42) / 0.06) ** 2) * (0.6 + 0.4 * math.sin(th * 13.0 + 0.8))
    h = (0.020 * fib + 0.030 * n + 0.028 * crypt + 0.022 * coll) * env
    return h * R


def _eyelid_mesh(name, R, top, col, mat, parent):
    """Paupière organique épaisse (grille β × λ sur la sphère oculaire)."""
    n_beta, n_lam = 72, 12
    verts, faces = [], []
    for i in range(n_beta + 1):
        if top:
            beta = math.pi * i / n_beta          # 0 → π : arc supérieur
        else:
            beta = math.pi + math.pi * i / n_beta  # π → 2π : arc inférieur
        cb = abs(math.cos(beta))
        if top:
            th_in = math.radians(53.0 + 27.0 * cb ** 1.5)
            th_out = math.radians(106.0)
        else:
            th_in = math.radians(71.0 + 19.0 * cb ** 1.5)
            th_out = math.radians(108.0)
        for j in range(n_lam + 1):
            lam = j / n_lam
            th = U.lerp(th_in, th_out, lam)
            # épaisseur : bourrelet charnu au bord interne, s'affine vers l'orbite
            thick = 1.045 + 0.050 * math.sin(math.pi * lam) ** 0.8
            thick += 0.020 * U.fbm(math.cos(beta) * 3.0, math.sin(beta) * 3.0, lam * 4.0, 3)
            # lèvre interne légèrement rentrante (contact avec le globe)
            thick -= 0.030 * (1.0 - lam) ** 3
            rad = R * thick
            d = Vector((math.sin(th) * math.cos(beta), -math.cos(th), math.sin(th) * math.sin(beta)))
            verts.append(tuple(d * rad))
    row = n_lam + 1
    for i in range(n_beta):
        for j in range(n_lam):
            a = i * row + j
            b = (i + 1) * row + j
            faces.append((a, a + 1, b + 1, b))
    return U.new_mesh_object(name, verts, faces, col, materials=[mat], smooth=True, parent=parent)


def _build_socket_ring(R, col, mat, parent):
    """Bourrelet de chair entourant le globe (transition vers l'orbite)."""
    n_beta, n_lam = 96, 8
    verts, faces = [], []
    for i in range(n_beta + 1):
        beta = 2.0 * math.pi * i / n_beta
        for j in range(n_lam + 1):
            lam = j / n_lam
            th = math.radians(U.lerp(99.0, 138.0, lam))
            thick = 1.07 + 0.075 * math.sin(math.pi * lam) ** 0.9
            thick += 0.03 * U.fbm(math.cos(beta) * 2.5, math.sin(beta) * 2.5, lam * 3.0, 3)
            rad = R * thick
            d = Vector((math.sin(th) * math.cos(beta), -math.cos(th), math.sin(th) * math.sin(beta)))
            verts.append(tuple(d * rad))
    row = n_lam + 1
    for i in range(n_beta):
        for j in range(n_lam):
            a = i * row + j
            b = (i + 1) * row + j
            faces.append((a, a + 1, b + 1, b))
    return U.new_mesh_object("Oeil_Chair_Anneau", verts, faces, col, materials=[mat], smooth=True,
                             parent=parent)


def _build_flesh_tendrils(R, col, mat, parent, rnd):
    """Tentacules de chair s'enfonçant dans la nébuleuse derrière l'œil."""
    objs = []
    n_t = 14
    for i in range(n_t):
        beta = 2.0 * math.pi * i / n_t + rnd.uniform(-0.18, 0.18)
        th0 = math.radians(rnd.uniform(112.0, 132.0))
        d = Vector((math.sin(th0) * math.cos(beta), -math.cos(th0), math.sin(th0) * math.sin(beta)))
        start = d * (R * 1.06)
        # direction : vers l'extérieur + l'arrière (+Y), avec enroulement
        out = Vector((math.cos(beta), 0.0, math.sin(beta)))
        pts = []
        n = 18
        length = R * rnd.uniform(1.6, 3.6)
        swirl = rnd.uniform(-1.0, 1.0)
        for k in range(n + 1):
            t = k / n
            ang = swirl * t * 1.8
            ob_dir = Vector((out.x * math.cos(ang) - out.z * math.sin(ang), 0.0,
                             out.x * math.sin(ang) + out.z * math.cos(ang)))
            p = start + out * (R * 0.35 * t) + Vector((0, 1, 0)) * (length * 0.55 * t) \
                + ob_dir * (length * 0.55 * t) \
                + Vector((0, 0, 1)) * (math.sin(t * 5.0 + i) * R * 0.10 * t)
            pts.append(p)
        radii = [R * (0.085 * (1 - k / n) ** 0.7 + 0.012) for k in range(n + 1)]
        ob = U.add_tube(f"Oeil_Chair_Tentacule_{i:02d}", pts, radii, 8, col, material=mat,
                        parent=parent)
        objs.append(ob)
    return objs


# ---------------------------------------------------------------------------
#  ENTRÉE DU SYSTÈME
# ---------------------------------------------------------------------------
def build_eye(col_rig, col_details):
    rnd = random.Random(P.seed + 901)
    R = P.oeil_rayon
    rig = U.new_empty("OEIL_RIG", P.oeil_centre, col_rig, display='CUBE', size=120.0)

    # ---- matériaux -----------------------------------------------------------
    mat_sclere = _mat_sclere()
    mat_iris, v_lueur = _mat_iris()
    mat_pupille = _mat_pupille()
    mat_cornee = _mat_cornee()
    mat_chair = _mat_chair()

    # ---- globe (sclère) -------------------------------------------------------
    globe = U.add_uv_sphere("Oeil_Globe", R, 128, 64, col_details, material=mat_sclere,
                            parent=rig)
    globe.parent = rig

    # ---- iris -----------------------------------------------------------------
    R_iris = R * 0.62
    iris = _cap_mesh("Oeil_Iris", R, R_iris, 200, 46,
                     lambda rr, th: -math.sqrt(max(R * R - rr * rr, 0.0)) - 0.002 * R,
                     col_details, mat_iris, rig,
                     relief_fn=lambda rr, th: _iris_relief(rr, th, R))

    # ---- pupille (shape key Dilatation) ---------------------------------------
    R_pup = R * 0.185
    pupille = _cap_mesh("Oeil_Pupille", R, R_pup, 96, 12,
                        lambda rr, th: -math.sqrt(max(R * R - rr * rr, 0.0)) - 0.012 * R,
                        col_details, mat_pupille, rig)
    pupille.shape_key_add(name="Basis")
    sk = pupille.shape_key_add(name="Dilatation")
    for i, v in enumerate(pupille.data.vertices):
        r_old = math.sqrt(v.co.x ** 2 + v.co.z ** 2)
        r_new = r_old * 1.6
        ang = math.atan2(v.co.z, v.co.x)
        sk.data[i].co = (r_new * math.cos(ang),
                         -math.sqrt(max(R * R - r_new * r_new, 0.0)) - 0.012 * R,
                         r_new * math.sin(ang))
    sk.value = 0.0

    # ---- cornée transparente --------------------------------------------------
    Rc = R * 1.035
    cornee = _cap_mesh("Oeil_Cornee", Rc, R * 0.675, 128, 26,
                       lambda rr, th: -math.sqrt(max(Rc * Rc - rr * rr, 0.0)),
                       col_details, mat_cornee, rig)

    # ---- limbe charnu (anneau iris/sclère) ------------------------------------
    n_th, n_rr = 128, 8
    verts, faces = [], []
    for i in range(n_th):
        th = 2.0 * math.pi * i / n_th
        for j in range(n_rr + 1):
            rr = U.lerp(R * 0.625, R * 0.735, j / n_rr)
            bump = 0.018 * R * math.sin(math.pi * j / n_rr) ** 0.8
            bump += 0.012 * R * U.fbm(math.cos(th) * 4.0, math.sin(th) * 4.0, j * 0.6, 3)
            x, z = rr * math.cos(th), rr * math.sin(th)
            y = -math.sqrt(max(R * R - rr * rr, 0.0)) - bump
            verts.append((x, y, z))
    row = n_rr + 1
    for i in range(n_th):
        i2 = (i + 1) % n_th
        for j in range(n_rr):
            faces.append((i * row + j, i2 * row + j, i2 * row + j + 1, i * row + j + 1))
    limbe = U.new_mesh_object("Oeil_Limbe", verts, faces, col_details, materials=[mat_chair],
                              smooth=True, parent=rig)

    # ---- paupières + orbite + tentacules --------------------------------------
    paup_h = _eyelid_mesh("Oeil_Paupiere_Haute", R, True, col_details, mat_chair, rig)
    paup_b = _eyelid_mesh("Oeil_Paupiere_Basse", R, False, col_details, mat_chair, rig)
    anneau = _build_socket_ring(R, col_details, mat_chair, rig)
    tentacules = _build_flesh_tendrils(R, col_details, mat_chair, rig, rnd)

    handles = {
        'rig': rig, 'globe': globe, 'iris': iris, 'pupille': pupille, 'cornee': cornee,
        'limbe': limbe, 'paup_h': paup_h, 'paup_b': paup_b, 'anneau': anneau,
        'tentacules': tentacules, 'shape_dilatation': sk, 'Iris_Lueur': v_lueur,
        'R': R,
    }
    U.REGISTRY['oeil'] = handles
    return handles

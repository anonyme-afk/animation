# -*- coding: utf-8 -*-
"""
skyworld.py — Ciel procédural « baked » + shader de Monde ultra-léger.

Sur un CPU 4 cœurs, un World shader évaluant plusieurs bruits Perlin par
échantillon coûte ~9 s par rendu de test (×25 en 1080p). Pour rester
cinématographique ET rendable, le ciel (dégradé, deux couches de nuages,
étoiles) est calculé une seule fois hors-ligne avec NumPy en deux cartes
équirectangulaires HDR (jour doré / nuit cosmique), puis réutilisé dans le
Monde via deux nœuds Environment Texture mélangés par `Darkness`.
Les halos solaire et de fissure restent dynamiques (maths simples, sans bruit).
"""

import math
import os

import bpy
import numpy as np

from . import utils as U
from .config import P

ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "assets")
SKY_W, SKY_H = 512, 256


# ---------------------------------------------------------------------------
#  BRUIT VECTORISÉ NUMPY
# ---------------------------------------------------------------------------
def _hash2(ix, iy, seed):
    return np.modf(np.abs(np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453))[0]


def _vnoise(x, y, seed):
    xi = np.floor(x)
    yi = np.floor(y)
    fx = x - xi
    fy = y - yi
    u = fx * fx * (3.0 - 2.0 * fx)
    v = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(xi, yi, seed)
    b = _hash2(xi + 1.0, yi, seed)
    c = _hash2(xi, yi + 1.0, seed)
    d = _hash2(xi + 1.0, yi + 1.0, seed)
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def _fbm(x, y, seed, octaves=5, lac=2.0, gain=0.5):
    total = np.zeros_like(x)
    amp, freq, norm = 1.0, 1.0, 0.0
    for i in range(octaves):
        total += amp * _vnoise(x * freq + 13.1 * i, y * freq - 7.7 * i, seed + i * 17)
        norm += amp
        amp *= gain
        freq *= lac
    return total / norm


def _smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _mix(a, b, t):
    return a * (1.0 - t) + b * t


def _mix3(a, b, t):
    return a * (1.0 - t[..., None]) + b * t[..., None]


# ---------------------------------------------------------------------------
#  GÉNÉRATION DES CARTES ÉQUIRECTANGULAIRES
# ---------------------------------------------------------------------------
def _equirect_grid():
    u = (np.arange(SKY_W, dtype=np.float32) + 0.5) / SKY_W
    v = (np.arange(SKY_H, dtype=np.float32) + 0.5) / SKY_H
    uu, vv = np.meshgrid(u, v)
    # convention équirectangulaire Blender : u = 0.5 + atan2(y, x)/(2π)
    az = (uu - 0.5) * 2.0 * np.pi
    el = (vv - 0.5) * np.pi
    dx = np.cos(el) * np.cos(az)
    dy = np.cos(el) * np.sin(az)
    dz = np.sin(el)
    return uu, vv, dx, dy, dz


def _make_sky(day=True):
    uu, vv, dx, dy, dz = _equirect_grid()
    zc = np.clip(dz, -1.0, 1.0)
    h = np.clip((zc + 0.08) / 0.83, 0.0, 1.0)          # 0 horizon → 1 zénith

    if day:
        # dégradé doré → bleu profond
        stops = [(0.0, (0.62, 0.30, 0.15)), (0.13, (0.46, 0.33, 0.33)),
                 (0.28, (0.20, 0.31, 0.56)), (0.60, (0.045, 0.115, 0.34)),
                 (1.0, (0.010, 0.035, 0.16))]
    else:
        stops = [(0.0, (0.075, 0.030, 0.050)), (0.20, (0.040, 0.028, 0.060)),
                 (0.55, (0.012, 0.016, 0.042)), (1.0, (0.002, 0.004, 0.014))]
    img = np.zeros((SKY_H, SKY_W, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        w = _smooth(p0, p1, h)
        seg = (h >= p0) & (h <= p1 + 1e-6)
        col = _mix3(np.array(c0, dtype=np.float32), np.array(c1, dtype=np.float32), w)
        img[seg] = col[seg]
    # zones sous l'horizon : couleur du sol/horizon assombrie
    below = zc < -0.02
    img[below] = img[below] * 0.55

    # --- couche 1 : cumulus d'orage en projection perspective -------------------
    den = np.maximum(zc + 0.22, 0.05)
    px = dx / den * 0.55
    py = dy / den * 0.85
    n1 = _fbm(px, py, 3.0, octaves=5, lac=2.05, gain=0.55)
    n1b = _fbm(px * 2.6 + 4.0, py * 2.6, 9.0, octaves=3)
    cov = _smooth(0.575, 0.69, n1 * 0.80 + n1b * 0.20)
    hz = _smooth(0.015, 0.20, zc)
    cov = cov * hz
    billow = _smooth(0.35, 0.75, n1b * 0.6 + n1 * 0.4)
    if day:
        dark_c = np.array((0.065, 0.075, 0.13), dtype=np.float32)
        mid_c = np.array((0.30, 0.23, 0.23), dtype=np.float32)
        lit_c = np.array((0.78, 0.58, 0.44), dtype=np.float32)
        ccol = _mix3(_mix3(dark_c, mid_c, _smooth(0.25, 0.60, billow)), lit_c,
                     _smooth(0.60, 0.95, billow))
    else:
        dark_c = np.array((0.008, 0.010, 0.020), dtype=np.float32)
        mid_c = np.array((0.030, 0.036, 0.060), dtype=np.float32)
        lit_c = np.array((0.085, 0.095, 0.14), dtype=np.float32)
        ccol = _mix3(_mix3(dark_c, mid_c, _smooth(0.25, 0.60, billow)), lit_c,
                     _smooth(0.60, 0.95, billow))
    img = _mix3(img, ccol, cov * 0.94)

    # --- couche 2 : cirrus élevés étirés ---------------------------------------
    cx = dx * 1.9
    cy = dy * 3.4
    cz2 = zc * 1.2
    n2 = _fbm(cx + cz2 * 0.6 + 2.0, cy - cz2 * 0.3, 21.0, octaves=4, lac=2.1, gain=0.5)
    cir = _smooth(0.56, 0.74, n2) * _smooth(0.04, 0.40, zc) * 0.30
    if day:
        cir_c = np.array((0.62, 0.55, 0.52), dtype=np.float32)
    else:
        cir_c = np.array((0.14, 0.15, 0.22), dtype=np.float32)
    img = _mix3(img, cir_c, cir)

    # --- étoiles (nuit) ---------------------------------------------------------
    if not day:
        # deux résolutions de « cellules » pour des étoiles de tailles variées
        for scale, thr, gain in ((260.0, 0.9955, 2.2), (520.0, 0.9975, 1.2)):
            gx = (uu * scale * 2.0)
            gy = (vv * scale)
            hcell = _hash2(np.floor(gx), np.floor(gy), 5.0)
            fx = gx - np.floor(gx) - 0.5
            fy = gy - np.floor(gy) - 0.5
            star = np.where(hcell > thr, np.exp(-(fx * fx + fy * fy) * 28.0), 0.0)
            star *= np.clip((zc - 0.02) * 4.0, 0.0, 1.0)
            img[..., 0] += star * gain * 0.9
            img[..., 1] += star * gain * 0.95
            img[..., 2] += star * gain * 1.1
    if not day:
        img = img * 1.5
    return np.clip(img, 0.0, 4.0)


def bake_sky_textures(force=False):
    """Génère (ou recharge) les deux EXR équirectangulaires et les emballe."""
    os.makedirs(ASSET_DIR, exist_ok=True)
    images = {}
    for name, day in (("Ciel_Jour", True), ("Ciel_Nuit", False)):
        path = os.path.join(ASSET_DIR, f"{name}.exr")
        need = force or not os.path.exists(path)
        old = bpy.data.images.get(name)
        if old is not None and not need and old.size[0] == SKY_W and old.packed_file is not None:
            images[name] = old
            continue
        if old is not None:
            bpy.data.images.remove(old)
        if need:
            img = bpy.data.images.new(name, SKY_W, SKY_H, alpha=False, float_buffer=True)
            arr = _make_sky(day)
            rgba = np.ones((SKY_H, SKY_W, 4), dtype=np.float32)
            rgba[..., :3] = arr
            img.pixels.foreach_set(rgba.ravel())
            img.filepath_raw = path
            img.file_format = 'OPEN_EXR'
            img.save()
            bpy.data.images.remove(img)
        # rechargement propre depuis le fichier (valeurs linéaires exactes)
        img = bpy.data.images.load(path, check_existing=False)
        img.name = name
        # NB : sur ce build, le rendu attendu (palette linéaire conçue) est obtenu
        # avec l'espace « sRGB » (vérifié par rendu de test comparatif).
        try:
            img.colorspace_settings.name = 'sRGB'
        except Exception:
            pass
        try:
            img.pack()
        except Exception:
            pass
        images[name] = img
    return images


# ---------------------------------------------------------------------------
#  MONDE ULTRA-LÉGER
# ---------------------------------------------------------------------------
def build_world(scene):
    images = bake_sky_textures()
    world = bpy.data.worlds.new("Monde_Ciel_Observateur")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = U.node(nt, 'ShaderNodeOutputWorld', (1100, 0))
    bg = U.node(nt, 'ShaderNodeBackground', (860, 0))
    nt.links.new(bg.outputs[0], out.inputs['Surface'])

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1300, 0))

    # ---- paramètres animables ------------------------------------------------
    v_dark = U.value_node(nt, "Darkness", 0.0, (-1300, 420))
    v_time = U.value_node(nt, "Temps", 0.0, (-1300, 320))
    v_sunglow = U.value_node(nt, "SunGlow", 1.0, (-1300, 220))
    v_fglow = U.value_node(nt, "FissureGlow", 0.0, (-1300, 120))
    v_strength = U.value_node(nt, "SkyStrength", 1.0, (-1300, 20))

    # ---- cartes de ciel (jour / nuit) ------------------------------------------
    # Vrais HDRI Poly Haven si disponibles (assets/hdri), sinon cartes procédurales.
    from . import hdri
    hdri_day = hdri.load_hdri("jour") if hdri.available() else None
    hdri_night = hdri.load_hdri("nuit") if hdri.available() else None
    env_day = U.node(nt, 'ShaderNodeTexEnvironment', (-900, 180),
                     image=hdri_day or images["Ciel_Jour"])
    env_night = U.node(nt, 'ShaderNodeTexEnvironment', (-900, -140),
                       image=hdri_night or images["Ciel_Nuit"])
    # Rotation de l'HDRI : place le soleil de l'image derrière la caméra, et
    # atténue son intensité pour une ambiance maîtrisée (pas d'éblouissement).
    hdri_rot = U.node(nt, 'ShaderNodeMapping', (-1100, 40), label="HDRI_Mapping")
    hdri_rot.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(P.hdri_rotation_deg))
    nt.links.new(tc.outputs['Generated'], hdri_rot.inputs['Vector'])
    nt.links.new(hdri_rot.outputs[0], env_day.inputs['Vector'])
    nt.links.new(hdri_rot.outputs[0], env_night.inputs['Vector'])
    v_hdri = U.value_node(nt, "HDRI_Force", P.hdri_strength, (-1100, -260))
    hdri_day_c = U.mix_color(nt, 1.0, env_day.outputs['Color'], v_hdri.outputs[0],
                             blend='MULTIPLY', loc=(-720, 180))
    hdri_night_c = U.mix_color(nt, 1.0, env_night.outputs['Color'], v_hdri.outputs[0],
                               blend='MULTIPLY', loc=(-720, -140))
    sky_mix = U.mix_color(nt, v_dark.outputs[0], hdri_day_c.outputs[2], hdri_night_c.outputs[2],
                          loc=(-460, 120))

    # ---- halo solaire dynamique (maths simples, sans bruit) -------------------
    sd = P.soleil_direction
    sl = math.sqrt(sum(c * c for c in sd))
    comb_sun = U.node(nt, 'ShaderNodeCombineXYZ', (-1100, -420))
    comb_sun.inputs[0].default_value = sd[0] / sl
    comb_sun.inputs[1].default_value = sd[1] / sl
    comb_sun.inputs[2].default_value = sd[2] / sl
    dot_sun = U.node(nt, 'ShaderNodeVectorMath', (-900, -420), operation='DOT_PRODUCT')
    nt.links.new(tc.outputs['Generated'], dot_sun.inputs[0])
    nt.links.new(comb_sun.outputs[0], dot_sun.inputs[1])
    dot_c = U.math_node(nt, 'MAXIMUM', dot_sun.outputs['Value'], 0.0, loc=(-720, -420))
    halo_wide = U.math_node(nt, 'POWER', dot_c.outputs[0], 6.0, loc=(-540, -380))
    halo_tight = U.math_node(nt, 'POWER', dot_c.outputs[0], 140.0, loc=(-540, -480))
    halo_disc = U.math_node(nt, 'POWER', dot_c.outputs[0], 2400.0, loc=(-540, -580))
    hg1 = U.math_node(nt, 'MULTIPLY', halo_wide.outputs[0], v_sunglow.outputs[0], loc=(-360, -380))
    hg2 = U.math_node(nt, 'MULTIPLY', halo_tight.outputs[0], v_sunglow.outputs[0], loc=(-360, -480))
    hg3 = U.math_node(nt, 'MULTIPLY', halo_disc.outputs[0], v_sunglow.outputs[0], loc=(-360, -580))
    warm = U.mix_color(nt, v_dark.outputs[0], (1.0, 0.40, 0.14, 1.0), (0.35, 0.08, 0.10, 1.0),
                       loc=(-160, -380))
    halo_w = U.mix_color(nt, 1.0, hg1.outputs[0], warm.outputs[2], blend='MULTIPLY', loc=(40, -380))
    halo_t = U.mix_color(nt, 1.0, hg2.outputs[0], (1.0, 0.62, 0.30, 1.0), blend='MULTIPLY',
                         loc=(40, -560))
    add1 = U.mix_color(nt, 1.0, sky_mix.outputs[2], halo_w.outputs[2], blend='ADD', loc=(-300, 120))
    add2 = U.mix_color(nt, 1.0, add1.outputs[2], halo_t.outputs[2], blend='ADD', loc=(-100, 120))
    disc = U.mix_color(nt, hg3.outputs[0], add2.outputs[2], (1.0, 0.74, 0.44, 1.0), loc=(100, 120))
    # (Mix MIX avec facteur hg3 ajoute le disque solaire par-dessus)

    # ---- lueur de la fissure dans le ciel ---------------------------------------
    fc = P.fissure_centre
    cam = (0.0, -110.0, 25.0)
    fd = (fc[0] - cam[0], fc[1] - cam[1], fc[2] - cam[2])
    fl = math.sqrt(sum(c * c for c in fd))
    comb_f = U.node(nt, 'ShaderNodeCombineXYZ', (-1100, -820))
    comb_f.inputs[0].default_value = fd[0] / fl
    comb_f.inputs[1].default_value = fd[1] / fl
    comb_f.inputs[2].default_value = fd[2] / fl
    dot_f = U.node(nt, 'ShaderNodeVectorMath', (-900, -820), operation='DOT_PRODUCT')
    nt.links.new(tc.outputs['Generated'], dot_f.inputs[0])
    nt.links.new(comb_f.outputs[0], dot_f.inputs[1])
    df_c = U.math_node(nt, 'MAXIMUM', dot_f.outputs['Value'], 0.0, loc=(-720, -820))
    f_pow = U.math_node(nt, 'POWER', df_c.outputs[0], 42.0, loc=(-540, -820))
    f_glow = U.math_node(nt, 'MULTIPLY', f_pow.outputs[0], v_fglow.outputs[0], loc=(-360, -820))
    f_col = U.mix_color(nt, 1.0, f_glow.outputs[0], (0.55, 0.22, 1.0, 1.0), blend='MULTIPLY',
                        loc=(-160, -820))
    sky_final = U.mix_color(nt, 1.0, disc.outputs[2], f_col.outputs[2], blend='ADD', loc=(300, 120))

    nt.links.new(sky_final.outputs[2], bg.inputs['Color'])
    nt.links.new(v_strength.outputs[0], bg.inputs['Strength'])

    handles = {
        'monde': world, 'Darkness': v_dark, 'Storm': None, 'Temps': v_time,
        'SunGlow': v_sunglow, 'FissureGlow': v_fglow, 'Stars': None,
        'SkyStrength': v_strength, 'fond': bg,
    }
    U.REGISTRY['sky'] = handles
    return handles

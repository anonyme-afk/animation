# -*- coding: utf-8 -*-
"""
sky.py — Système de ciel pour « L'Observateur ».

Construit :
  1. Le shader de Monde procédural : dégradé jour → nuit cosmique, halo solaire,
     deux couches de nuages projectifs (cumulus d'orage + cirrus élevés),
     étoiles, lueur de la fissure dans le ciel. Tous les paramètres sont animables.
  2. Les volumes de nuages véritables (Cycles Principled Volume) :
        - Vol_Nuages_Principaux : masse cumulus autour de la fissure, percée d'une
          trouée dynamique (mask d'ouverture) pour révéler l'œil ;
        - Vol_Halo_Fissure : brume énergétique qui diffuse la lumière du plasma ;
        - Vol_Brume_Vallée : nappe de brouillard bas sur la vallée ;
  3. Le voile « Au-delà » : plan nébuleux organique placé derrière l'œil.
"""

import math
import random

import bpy

from . import utils as U
from .config import P, TIMELINE


# ---------------------------------------------------------------------------
#  1. MONDE PROCÉDURAL
# ---------------------------------------------------------------------------
def build_world(scene):
    """Crée le World shader « Ciel_Observateur » et retourne ses nœuds animables."""
    world = bpy.data.worlds.new("Monde_Ciel_Observateur")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = U.node(nt, 'ShaderNodeOutputWorld', (1600, 0))
    bg = U.node(nt, 'ShaderNodeBackground', (1350, 0), label="Fond_Ciel")
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs['Surface'])

    # --- Direction de visée ---------------------------------------------------
    tc = U.node(nt, 'ShaderNodeTexCoord', (-1900, 0))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-1700, 0))
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    vx, vy, vz = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    # --- Paramètres animables ------------------------------------------------
    v_dark = U.value_node(nt, "Darkness", 0.0, (-1900, 520))
    v_storm = U.value_node(nt, "Storm", 0.1, (-1900, 420))
    v_time = U.value_node(nt, "Temps", 0.0, (-1900, 320))
    v_sunglow = U.value_node(nt, "SunGlow", 1.0, (-1900, 220))
    v_fglow = U.value_node(nt, "FissureGlow", 0.0, (-1900, 120))
    v_stars = U.value_node(nt, "Stars", 0.0, (-1900, 20))
    v_strength = U.value_node(nt, "SkyStrength", 1.0, (-1900, -80))

    # --- Dégradé de ciel : jour doré / nuit cosmique ---------------------------
    z_map = U.node(nt, 'ShaderNodeMapRange', (-1450, 420))
    z_map.inputs['From Min'].default_value = -0.08
    z_map.inputs['From Max'].default_value = 0.75
    nt.links.new(vz, z_map.inputs['Value'])

    day_ramp = U.ramp_node(nt, [
        (0.00, (0.98, 0.56, 0.30, 1.0)),
        (0.14, (0.74, 0.56, 0.52, 1.0)),
        (0.30, (0.30, 0.44, 0.70, 1.0)),
        (0.62, (0.075, 0.18, 0.46, 1.0)),
        (1.00, (0.012, 0.045, 0.20, 1.0)),
    ], loc=(-1200, 620), input_socket=z_map.outputs[0])
    night_ramp = U.ramp_node(nt, [
        (0.00, (0.085, 0.030, 0.050, 1.0)),
        (0.20, (0.040, 0.028, 0.060, 1.0)),
        (0.55, (0.012, 0.016, 0.042, 1.0)),
        (1.00, (0.002, 0.004, 0.014, 1.0)),
    ], loc=(-1200, 380), input_socket=z_map.outputs[0])
    sky_mix = U.mix_color(nt, v_dark.outputs[0], day_ramp.outputs[0], night_ramp.outputs[0],
                          loc=(-900, 520))

    # --- Halo solaire (dot(dir, sun_dir)) --------------------------------------
    sd = P.soleil_direction
    sl = math.sqrt(sum(c * c for c in sd))
    sun_dir = (sd[0] / sl, sd[1] / sl, sd[2] / sl)
    comb_sun = U.node(nt, 'ShaderNodeCombineXYZ', (-1450, 120))
    comb_sun.inputs[0].default_value = sun_dir[0]
    comb_sun.inputs[1].default_value = sun_dir[1]
    comb_sun.inputs[2].default_value = sun_dir[2]
    dot_sun = U.node(nt, 'ShaderNodeVectorMath', (-1200, 120), operation='DOT_PRODUCT')
    nt.links.new(tc.outputs['Generated'], dot_sun.inputs[0])
    nt.links.new(comb_sun.outputs[0], dot_sun.inputs[1])
    dot_c = U.math_node(nt, 'MAXIMUM', dot_sun.outputs['Value'], 0.0, loc=(-1020, 120))
    halo_wide = U.math_node(nt, 'POWER', dot_c.outputs[0], 5.0, loc=(-840, 160))
    halo_tight = U.math_node(nt, 'POWER', dot_c.outputs[0], 120.0, loc=(-840, 60))
    halo_disc = U.math_node(nt, 'POWER', dot_c.outputs[0], 2200.0, loc=(-840, -40))
    halo_wide_g = U.math_node(nt, 'MULTIPLY', halo_wide.outputs[0], v_sunglow.outputs[0], loc=(-660, 160))
    halo_tight_g = U.math_node(nt, 'MULTIPLY', halo_tight.outputs[0], v_sunglow.outputs[0], loc=(-660, 60))
    halo_disc_g = U.math_node(nt, 'MULTIPLY', halo_disc.outputs[0], v_sunglow.outputs[0], loc=(-660, -40))
    # jour : halo orangé chaud, assombri quand darkness augmente
    warm = U.mix_color(nt, v_dark.outputs[0], (1.0, 0.42, 0.16, 1.0), (0.35, 0.08, 0.10, 1.0),
                       loc=(-460, 160))
    halo_mix = U.mix_color(nt, 1.0, halo_wide_g.outputs[0], warm.outputs[2], blend='MULTIPLY',
                           loc=(-260, 160))
    sky_sun = U.mix_color(nt, 1.0, sky_mix.outputs[2], halo_mix.outputs[2], blend='ADD',
                          loc=(-60, 420))
    # disque solaire (très concentré)
    disc_add = U.node(nt, 'ShaderNodeMix', (160, 420), data_type='RGBA', blend_type='ADD')
    nt.links.new(halo_disc_g.outputs[0], disc_add.inputs[0])
    nt.links.new(sky_sun.outputs[2], disc_add.inputs[6])
    disc_add.inputs[7].default_value = (1.0, 0.72, 0.42, 1.0)
    cur_sky = disc_add.outputs[2]

    # --- COUCHE 1 : nuages d'orage projectifs (perspective) ---------------------
    # Version optimisée CPU : bruit 3D (au lieu de 4D), détail réduit, dérive
    # obtenue en animant la localisation du Mapping (bien moins coûteux).
    z_off = U.math_node(nt, 'ADD', vz, 0.18, loc=(-1450, -180))
    z_safe = U.math_node(nt, 'MAXIMUM', z_off.outputs[0], 0.06, loc=(-1280, -180))
    u1 = U.math_node(nt, 'DIVIDE', vx, z_safe.outputs[0], loc=(-1100, -140))
    v1 = U.math_node(nt, 'DIVIDE', vy, z_safe.outputs[0], loc=(-1100, -240))
    comb_uv = U.node(nt, 'ShaderNodeCombineXYZ', (-920, -190))
    nt.links.new(u1.outputs[0], comb_uv.inputs[0])
    nt.links.new(v1.outputs[0], comb_uv.inputs[1])
    # dérive du plafond nuageux : location = (Temps * 0.045, Temps * 0.085, 0)
    d1x = U.math_node(nt, 'MULTIPLY', v_time.outputs[0], 0.045, loc=(-1100, -420))
    d1y = U.math_node(nt, 'MULTIPLY', v_time.outputs[0], 0.085, loc=(-1100, -520))
    drift1 = U.node(nt, 'ShaderNodeCombineXYZ', (-920, -460))
    nt.links.new(d1x.outputs[0], drift1.inputs[0])
    nt.links.new(d1y.outputs[0], drift1.inputs[1])
    uv_map = U.mapping_node(nt, comb_uv.outputs[0], scale=(0.55, 0.85, 1.0), loc=(-740, -190))
    nt.links.new(drift1.outputs[0], uv_map.inputs['Location'])
    n1 = U.noise_node(nt, scale=1.0, detail=3.0, roughness=0.56, distortion=0.35, dims='3D',
                      loc=(-520, -190), vector=uv_map.outputs[0])
    # seuil de couverture : descend avec Storm (les nuages envahissent le ciel)
    # n1_shift = n1 - seuil, seuil = 0.56 - 0.18*Storm  (plus il y a d'orage, plus le seuil baisse)
    shift = U.math_node(nt, 'MULTIPLY_ADD', v_storm.outputs[0], 0.18, loc=(-520, -420))
    shift.inputs[2].default_value = -0.56
    n1_shift = U.math_node(nt, 'ADD', n1.outputs['Fac'], shift.outputs[0], loc=(-320, -120))
    cov_map = U.node(nt, 'ShaderNodeMapRange', (-320, -260))
    cov_map.inputs['From Min'].default_value = 0.0
    cov_map.inputs['From Max'].default_value = 0.13
    cov_map.clamp = True
    nt.links.new(n1_shift.outputs[0], cov_map.inputs['Value'])
    # fondu horizon (les nuages s'estompent près de l'horizon)
    hz_map = U.node(nt, 'ShaderNodeMapRange', (-320, -520))
    hz_map.inputs['From Min'].default_value = 0.015
    hz_map.inputs['From Max'].default_value = 0.22
    nt.links.new(vz, hz_map.inputs['Value'])
    cov_final = U.math_node(nt, 'MULTIPLY', cov_map.outputs[0], hz_map.outputs[0], loc=(-100, -300))

    # couleur des nuages : jour (crème chaude) → nuit (bleu-noir)
    cl_day = U.ramp_node(nt, [
        (0.0, (0.10, 0.11, 0.17, 1.0)),
        (0.32, (0.30, 0.27, 0.33, 1.0)),
        (0.52, (0.72, 0.52, 0.42, 1.0)),
        (0.72, (1.0, 0.74, 0.55, 1.0)),
        (1.0, (1.0, 0.88, 0.74, 1.0)),
    ], loc=(-100, -520), input_socket=n1.outputs['Fac'])
    cl_night = U.ramp_node(nt, [
        (0.0, (0.006, 0.008, 0.016, 1.0)),
        (0.5, (0.025, 0.030, 0.052, 1.0)),
        (0.85, (0.065, 0.075, 0.115, 1.0)),
        (1.0, (0.12, 0.13, 0.18, 1.0)),
    ], loc=(-100, -760), input_socket=n1.outputs['Fac'])
    cl_mix = U.mix_color(nt, v_dark.outputs[0], cl_day.outputs[0], cl_night.outputs[0], loc=(140, -600))
    storm_dark = U.math_node(nt, 'MULTIPLY', v_storm.outputs[0], 0.72, loc=(300, -760))
    cl_dark = U.mix_color(nt, storm_dark.outputs[0], cl_mix.outputs[2], (0.018, 0.020, 0.032, 1.0), loc=(500, -600))
    sky_clouds = U.mix_color(nt, cov_final.outputs[0], cur_sky, cl_dark.outputs[2], loc=(680, 420))

    # --- COUCHE 2 : cirrus élevés (fins, étirés) --------------------------------
    d2x = U.math_node(nt, 'MULTIPLY', v_time.outputs[0], 0.02, loc=(-1100, -1000))
    drift2 = U.node(nt, 'ShaderNodeCombineXYZ', (-920, -980))
    nt.links.new(d2x.outputs[0], drift2.inputs[0])
    circ_map = U.mapping_node(nt, tc.outputs['Generated'], scale=(1.9, 3.4, 1.0),
                              loc=(-740, -900))
    nt.links.new(drift2.outputs[0], circ_map.inputs['Location'])
    n2 = U.noise_node(nt, scale=2.2, detail=2.0, roughness=0.52, distortion=0.5, dims='3D',
                      loc=(-520, -900), vector=circ_map.outputs[0])
    cir_ramp = U.ramp_node(nt, [(0.52, (0, 0, 0, 1)), (0.74, (1, 1, 1, 1))], loc=(-320, -900),
                           input_socket=n2.outputs['Fac'])
    cir_hz = U.node(nt, 'ShaderNodeMapRange', (-320, -1120))
    cir_hz.inputs['From Min'].default_value = 0.03
    cir_hz.inputs['From Max'].default_value = 0.45
    nt.links.new(vz, cir_hz.inputs['Value'])
    cir_fac = U.math_node(nt, 'MULTIPLY', cir_ramp.outputs[0], cir_hz.outputs[0], loc=(-100, -980))
    cir_fac2 = U.math_node(nt, 'MULTIPLY', cir_fac.outputs[0], 0.42, loc=(80, -980))
    cir_day = U.mix_color(nt, v_dark.outputs[0], (1.0, 0.86, 0.76, 1.0), (0.16, 0.17, 0.24, 1.0),
                          loc=(260, -980))
    sky_cirrus = U.mix_color(nt, cir_fac2.outputs[0], sky_clouds.outputs[2], cir_day.outputs[2],
                             loc=(860, 420))

    # --- Étoiles (visibles quand le ciel s'assombrit) ---------------------------
    star_map = U.mapping_node(nt, tc.outputs['Generated'], scale=(120.0, 120.0, 120.0),
                              loc=(-740, 900))
    n_star = U.noise_node(nt, scale=1.0, detail=0.0, roughness=0.0, dims='3D',
                          loc=(-520, 900), vector=star_map.outputs[0])
    star_ramp = U.ramp_node(nt, [(0.765, (0, 0, 0, 1)), (0.80, (1, 1, 1, 1))], loc=(-320, 900),
                            input_socket=n_star.outputs['Fac'])
    star_amt = U.math_node(nt, 'MULTIPLY', star_ramp.outputs[0], v_stars.outputs[0], loc=(-100, 900))
    sky_stars = U.mix_color(nt, 1.0, sky_cirrus.outputs[2], star_amt.outputs[0], blend='ADD',
                            loc=(1040, 420))

    # --- Lueur de la fissure dans le ciel (autour de sa direction) --------------
    fc = P.fissure_centre
    cam = (0.0, -110.0, 25.0)
    fd = (fc[0] - cam[0], fc[1] - cam[1], fc[2] - cam[2])
    fl = math.sqrt(sum(c * c for c in fd))
    comb_f = U.node(nt, 'ShaderNodeCombineXYZ', (-1450, -1340))
    comb_f.inputs[0].default_value = fd[0] / fl
    comb_f.inputs[1].default_value = fd[1] / fl
    comb_f.inputs[2].default_value = fd[2] / fl
    dot_f = U.node(nt, 'ShaderNodeVectorMath', (-1200, -1340), operation='DOT_PRODUCT')
    nt.links.new(tc.outputs['Generated'], dot_f.inputs[0])
    nt.links.new(comb_f.outputs[0], dot_f.inputs[1])
    df_c = U.math_node(nt, 'MAXIMUM', dot_f.outputs['Value'], 0.0, loc=(-1020, -1340))
    f_pow = U.math_node(nt, 'POWER', df_c.outputs[0], 38.0, loc=(-840, -1340))
    f_glow = U.math_node(nt, 'MULTIPLY', f_pow.outputs[0], v_fglow.outputs[0], loc=(-660, -1340))
    f_col = U.mix_color(nt, 1.0, f_glow.outputs[0], (0.55, 0.22, 1.0, 1.0), blend='MULTIPLY',
                        loc=(-460, -1340))
    sky_final = U.mix_color(nt, 1.0, sky_stars.outputs[2], f_col.outputs[2], blend='ADD',
                            loc=(1220, 420))

    # --- Sortie ---------------------------------------------------------------
    nt.links.new(sky_final.outputs[2], bg.inputs['Color'])
    nt.links.new(v_strength.outputs[0], bg.inputs['Strength'])

    handles = {
        'monde': world, 'Darkness': v_dark, 'Storm': v_storm, 'Temps': v_time,
        'SunGlow': v_sunglow, 'FissureGlow': v_fglow, 'Stars': v_stars,
        'SkyStrength': v_strength, 'fond': bg,
    }
    U.REGISTRY['sky'] = handles
    return handles


# ---------------------------------------------------------------------------
#  2. VOLUMES DE NUAGES (Cycles)
# ---------------------------------------------------------------------------
def _cloud_domain(name, centre, taille, col):
    """Cube unité (±0.5) mis à l'échelle : coordonnées Objet = position normalisée."""
    sx, sy, sz = taille
    verts = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5),
             (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
    faces = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    obj = U.new_mesh_object(name, verts, faces, col, smooth=False)
    obj.location = centre
    obj.scale = taille
    obj.display_type = 'WIRE'
    return obj


def _edge_fade(nt, sep, margin=0.36, loc=(0, 0)):
    """Fondu progressif sur les bords du cube (évite de voir la boîte)."""
    outs = []
    for i, off in enumerate((0, 120, 240)):
        ab = U.math_node(nt, 'ABSOLUTE', sep.outputs[i], loc=(loc[0], loc[1] - off))
        mr = U.node(nt, 'ShaderNodeMapRange', (loc[0] + 180, loc[1] - off))
        mr.interpolation_type = 'SMOOTHSTEP'
        mr.inputs['From Min'].default_value = margin
        mr.inputs['From Max'].default_value = 0.5
        mr.inputs['To Min'].default_value = 1.0
        mr.inputs['To Max'].default_value = 0.0
        nt.links.new(ab.outputs[0], mr.inputs['Value'])
        outs.append(mr.outputs[0])
    m1 = U.math_node(nt, 'MULTIPLY', outs[0], outs[1], loc=(loc[0] + 380, loc[1] - 60))
    m2 = U.math_node(nt, 'MULTIPLY', m1.outputs[0], outs[2], loc=(loc[0] + 560, loc[1] - 120))
    return m2.outputs[0]


def _make_volume_material(name, color, anisotropy):
    mat = U.new_material(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (900, 0))
    pv = U.node(nt, 'ShaderNodeVolumePrincipled', (600, 0))
    pv.inputs['Color'].default_value = (*color, 1.0)
    pv.inputs['Anisotropy'].default_value = anisotropy
    pv.inputs['Density'].default_value = 0.0
    nt.links.new(pv.outputs[0], out.inputs['Volume'])
    return mat, nt, pv


def build_cloud_volumes(col):
    """Construit les volumes : nuages principaux, halo de fissure, brume de vallée."""
    vol_handles = {}

    # ======================= VOL_NUAGES_PRINCIPAUX ============================
    centre = P.volume_nuages_centre
    taille = P.volume_nuages_taille
    obj = _cloud_domain("Vol_Nuages_Principaux", centre, taille, col)
    mat, nt, pv = _make_volume_material("Mat_Vol_Nuages_Principaux", (0.88, 0.90, 0.97), 0.45)
    obj.data.materials.append(mat)

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1600, 0))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-1400, 0))
    nt.links.new(tc.outputs['Object'], sep.inputs[0])

    v_time = U.value_node(nt, "Temps_Nuages", 0.0, (-1600, -420))
    v_dens = U.value_node(nt, "Densite_Nuages", 0.0042, (-1600, -520))
    v_ouv = U.value_node(nt, "Ouverture", 0.0, (-1600, -620))
    v_orage = U.value_node(nt, "Orage_Nuages", 0.1, (-1600, -720))

    # coordonnées locales en mètres
    loc_m = U.node(nt, 'ShaderNodeVectorMath', (-1200, 0), operation='MULTIPLY')
    nt.links.new(tc.outputs['Object'], loc_m.inputs[0])
    loc_m.inputs[1].default_value = taille
    sep_m = U.node(nt, 'ShaderNodeSeparateXYZ', (-1000, 0))
    nt.links.new(loc_m.outputs['Vector'], sep_m.inputs[0])
    mx, my, mz = sep_m.outputs[0], sep_m.outputs[1], sep_m.outputs[2]

    # --- bruit de billows (3D, dérive lente par Mapping — optimisé CPU) ---------
    nscale = (0.00125, 0.00125, 0.00175)
    bn_map = U.mapping_node(nt, tc.outputs['Object'], scale=nscale, loc=(-1200, -260))
    bdx = U.math_node(nt, 'MULTIPLY', v_time.outputs[0], 0.012, loc=(-1400, -700))
    bdrift = U.node(nt, 'ShaderNodeCombineXYZ', (-1200, -680))
    nt.links.new(bdx.outputs[0], bdrift.inputs[0])
    nt.links.new(bdrift.outputs[0], bn_map.inputs['Location'])
    n_billow = U.noise_node(nt, scale=1.0, detail=3.0, roughness=0.58, distortion=0.3,
                            dims='3D', loc=(-980, -260), vector=bn_map.outputs[0])
    billow_ramp = U.ramp_node(nt, [(0.40, (0, 0, 0, 1)), (0.70, (1, 1, 1, 1))], loc=(-760, -260),
                              input_socket=n_billow.outputs['Fac'])

    # --- profil vertical : plus dense vers le bas / le cœur ----------------------
    z_norm = U.node(nt, 'ShaderNodeMapRange', (-1000, -560))
    z_norm.inputs['From Min'].default_value = -490.0
    z_norm.inputs['From Max'].default_value = 490.0
    nt.links.new(mz, z_norm.inputs['Value'])
    vert_prof = U.node(nt, 'ShaderNodeMapRange', (-780, -560))
    vert_prof.interpolation_type = 'SMOOTHSTEP'
    vert_prof.inputs['From Min'].default_value = 0.0
    vert_prof.inputs['From Max'].default_value = 1.0
    vert_prof.inputs['To Min'].default_value = 1.0
    vert_prof.inputs['To Max'].default_value = 0.25
    nt.links.new(z_norm.outputs[0], vert_prof.inputs['Value'])

    # --- fondu des bords du domaine --------------------------------------------
    edge = _edge_fade(nt, sep, margin=0.40, loc=(-1000, 320))

    # --- mask d'ouverture autour de la fissure ---------------------------------
    # u = mx (aligné X), v = mz + (centre_z - fissure_z) ; w = my
    fz = P.fissure_centre[2] - centre[2]
    v_shift = U.math_node(nt, 'ADD', mz, fz, loc=(-760, -880))
    u_div = U.math_node(nt, 'DIVIDE', mx, 1120.0, loc=(-580, -820))
    v_div = U.math_node(nt, 'DIVIDE', v_shift.outputs[0], 400.0, loc=(-580, -920))
    u2 = U.math_node(nt, 'MULTIPLY', u_div.outputs[0], u_div.outputs[0], loc=(-400, -820))
    v2 = U.math_node(nt, 'MULTIPLY', v_div.outputs[0], v_div.outputs[0], loc=(-400, -920))
    g0 = U.math_node(nt, 'ADD', u2.outputs[0], v2.outputs[0], loc=(-220, -870))
    # déchirure irrégulière du masque (bruit 4D)
    jag_vec = U.node(nt, 'ShaderNodeCombineXYZ', (-760, -1100))
    ju = U.math_node(nt, 'DIVIDE', mx, 420.0, loc=(-940, -1080))
    jv = U.math_node(nt, 'DIVIDE', v_shift.outputs[0], 300.0, loc=(-940, -1180))
    nt.links.new(ju.outputs[0], jag_vec.inputs[0])
    nt.links.new(jv.outputs[0], jag_vec.inputs[1])
    jag_n = U.noise_node(nt, scale=1.0, detail=2.0, roughness=0.55, dims='3D', loc=(-580, -1100),
                         vector=jag_vec.outputs[0])
    jag_c = U.math_node(nt, 'SUBTRACT', jag_n.outputs['Fac'], 0.5, loc=(-400, -1100))
    jag_m = U.math_node(nt, 'MULTIPLY', jag_c.outputs[0], 0.9, loc=(-220, -1100))
    g = U.math_node(nt, 'ADD', g0.outputs[0], jag_m.outputs[0], loc=(-40, -900))
    outside = U.node(nt, 'ShaderNodeMapRange', (160, -900))
    outside.interpolation_type = 'SMOOTHSTEP'
    outside.inputs['From Min'].default_value = 0.70
    outside.inputs['From Max'].default_value = 1.18
    outside.inputs['To Min'].default_value = 0.0
    outside.inputs['To Max'].default_value = 1.0
    nt.links.new(g.outputs[0], outside.inputs['Value'])
    # density *= mix(1, outside, Ouverture)
    om1 = U.math_node(nt, 'SUBTRACT', outside.outputs[0], 1.0, loc=(360, -900))
    om2 = U.math_node(nt, 'MULTIPLY', om1.outputs[0], v_ouv.outputs[0], loc=(540, -900))
    om3 = U.math_node(nt, 'ADD', om2.outputs[0], 1.0, loc=(720, -900), clamp=True)
    opening_mix = om3.outputs[0]

    # --- densité finale -----------------------------------------------------------
    d1 = U.math_node(nt, 'MULTIPLY', billow_ramp.outputs[0], vert_prof.outputs[0], loc=(-500, -260))
    d2 = U.math_node(nt, 'MULTIPLY', d1.outputs[0], edge, loc=(-300, -260))
    d3 = U.math_node(nt, 'MULTIPLY', d2.outputs[0], opening_mix, loc=(900, -260))
    d4 = U.math_node(nt, 'MULTIPLY', d3.outputs[0], v_dens.outputs[0], loc=(1080, -260))
    nt.links.new(d4.outputs[0], pv.inputs['Density'])

    vol_handles['Vol_Nuages_Principaux'] = {
        'objet': obj, 'mat': mat, 'Temps': v_time, 'Densite': v_dens, 'Ouverture': v_ouv,
        'Orage': v_orage,
    }

    # ======================= VOL_HALO_FISSURE ==================================
    halo_c = (P.fissure_centre[0], P.fissure_centre[1] - 420.0, P.fissure_centre[2])
    halo_t = (3300.0, 900.0, 1500.0)
    obj_h = _cloud_domain("Vol_Halo_Fissure", halo_c, halo_t, col)
    mat_h, nt_h, pv_h = _make_volume_material("Mat_Vol_Halo_Fissure", (0.70, 0.42, 1.0), 0.35)
    obj_h.data.materials.append(mat_h)
    tc_h = U.node(nt_h, 'ShaderNodeTexCoord', (-1200, 0))
    sep_h = U.node(nt_h, 'ShaderNodeSeparateXYZ', (-1000, 0))
    nt_h.links.new(tc_h.outputs['Object'], sep_h.inputs[0])
    vh_time = U.value_node(nt_h, "Temps_Halo", 0.0, (-1200, -300))
    vh_dens = U.value_node(nt_h, "Densite_Halo", 0.00055, (-1200, -400))
    vh_lueur = U.value_node(nt_h, "Lueur_Halo", 0.0, (-1200, -500))
    hn_map = U.mapping_node(nt_h, tc_h.outputs['Object'], scale=(2.2, 2.2, 2.6), loc=(-980, -160))
    hdx = U.math_node(nt_h, 'MULTIPLY', vh_time.outputs[0], 0.02, loc=(-1000, -420))
    hdrift = U.node(nt_h, 'ShaderNodeCombineXYZ', (-820, -420))
    nt_h.links.new(hdx.outputs[0], hdrift.inputs[0])
    nt_h.links.new(hdrift.outputs[0], hn_map.inputs['Location'])
    hn = U.noise_node(nt_h, scale=1.0, detail=3.0, roughness=0.58, distortion=0.6, dims='3D',
                      loc=(-760, -160), vector=hn_map.outputs[0])
    hr = U.ramp_node(nt_h, [(0.38, (0, 0, 0, 1)), (0.75, (1, 1, 1, 1))], loc=(-540, -160),
                     input_socket=hn.outputs['Fac'])
    hedge = _edge_fade(nt_h, sep_h, margin=0.30, loc=(-980, 220))
    hd1 = U.math_node(nt_h, 'MULTIPLY', hr.outputs[0], hedge, loc=(-300, -160))
    hd2 = U.math_node(nt_h, 'MULTIPLY', hd1.outputs[0], vh_dens.outputs[0], loc=(-120, -160))
    hd3 = U.math_node(nt_h, 'MULTIPLY', hd2.outputs[0], vh_lueur.outputs[0], loc=(60, -160))
    nt_h.links.new(hd3.outputs[0], pv_h.inputs['Density'])
    # légère émission pour que le halo rayonne même sans lumière
    nt_h.links.new(vh_lueur.outputs[0], pv_h.inputs['Emission Strength'])
    pv_h.inputs['Emission Color'].default_value = (0.55, 0.25, 1.0, 1.0)
    # facteur d'échelle : l'émission reste très douce
    em_scale = U.math_node(nt_h, 'MULTIPLY', vh_lueur.outputs[0], 0.55, loc=(60, -420))
    nt_h.links.new(em_scale.outputs[0], pv_h.inputs['Emission Strength'])
    vol_handles['Vol_Halo_Fissure'] = {
        'objet': obj_h, 'mat': mat_h, 'Temps': vh_time, 'Densite': vh_dens, 'Lueur': vh_lueur,
    }

    # ======================= VOL_BRUME_VALLEE ==================================
    fog_c = (0.0, 650.0, -30.0)
    fog_t = (4400.0, 2300.0, 170.0)
    obj_f = _cloud_domain("Vol_Brume_Vallée", fog_c, fog_t, col)
    mat_f, nt_f, pv_f = _make_volume_material("Mat_Vol_Brume_Vallee", (0.62, 0.68, 0.82), 0.30)
    obj_f.data.materials.append(mat_f)
    tc_f = U.node(nt_f, 'ShaderNodeTexCoord', (-1200, 0))
    sep_f = U.node(nt_f, 'ShaderNodeSeparateXYZ', (-1000, 0))
    nt_f.links.new(tc_f.outputs['Object'], sep_f.inputs[0])
    vf_time = U.value_node(nt_f, "Temps_Brume", 0.0, (-1200, -300))
    vf_dens = U.value_node(nt_f, "Densite_Brume", 0.0014, (-1200, -400))
    vf_fog = U.value_node(nt_f, "Brouillard", 0.55, (-1200, -500))
    fn_map = U.mapping_node(nt_f, tc_f.outputs['Object'], scale=(3.0, 2.0, 1.0), loc=(-980, -160))
    fdx = U.math_node(nt_f, 'MULTIPLY', vf_time.outputs[0], 0.015, loc=(-1000, -420))
    fdrift = U.node(nt_f, 'ShaderNodeCombineXYZ', (-820, -420))
    nt_f.links.new(fdx.outputs[0], fdrift.inputs[0])
    nt_f.links.new(fdrift.outputs[0], fn_map.inputs['Location'])
    fn = U.noise_node(nt_f, scale=1.0, detail=3.0, roughness=0.58, distortion=0.4, dims='3D',
                      loc=(-760, -160), vector=fn_map.outputs[0])
    fr = U.ramp_node(nt_f, [(0.32, (0, 0, 0, 1)), (0.72, (1, 1, 1, 1))], loc=(-540, -160),
                     input_socket=fn.outputs['Fac'])
    # profil : brume plaquée au sol (plus dense en bas)
    fz_n = U.node(nt_f, 'ShaderNodeMapRange', (-1000, -620))
    fz_n.inputs['From Min'].default_value = -85.0
    fz_n.inputs['From Max'].default_value = 85.0
    nt_f.links.new(sep_f.outputs[2], fz_n.inputs['Value'])
    fz_p = U.node(nt_f, 'ShaderNodeMapRange', (-780, -620))
    fz_p.interpolation_type = 'SMOOTHSTEP'
    fz_p.inputs['To Min'].default_value = 1.0
    fz_p.inputs['To Max'].default_value = 0.0
    nt_f.links.new(fz_n.outputs[0], fz_p.inputs['Value'])
    fedge = _edge_fade(nt_f, sep_f, margin=0.30, loc=(-980, 220))
    fd1 = U.math_node(nt_f, 'MULTIPLY', fr.outputs[0], fz_p.outputs[0], loc=(-300, -160))
    fd2 = U.math_node(nt_f, 'MULTIPLY', fd1.outputs[0], fedge, loc=(-120, -160))
    fd3 = U.math_node(nt_f, 'MULTIPLY', fd2.outputs[0], vf_dens.outputs[0], loc=(60, -160))
    fd4 = U.math_node(nt_f, 'MULTIPLY', fd3.outputs[0], vf_fog.outputs[0], loc=(240, -160))
    nt_f.links.new(fd4.outputs[0], pv_f.inputs['Density'])
    vol_handles['Vol_Brume_Vallée'] = {
        'objet': obj_f, 'mat': mat_f, 'Temps': vf_time, 'Densite': vf_dens, 'Brouillard': vf_fog,
    }

    U.REGISTRY['volumes'] = vol_handles
    return vol_handles


# ---------------------------------------------------------------------------
#  3. VOILE « AU-DELÀ » (nébuleuse derrière l'œil)
# ---------------------------------------------------------------------------
def build_nebula_veil(col):
    """Plan nébuleux organique derrière l'œil, visible à travers la fissure."""
    cx, cy, cz = P.nebu_centre
    w, h = P.nebu_largeur, P.nebu_hauteur
    nx, nz = 56, 26
    rnd = random.Random(P.seed + 77)

    verts, faces, uvs = [], [], []
    for iz in range(nz + 1):
        tz = iz / nz
        zz = (tz - 0.5) * 2.0
        for ix in range(nx + 1):
            tx = ix / nx
            xx = (tx - 0.5) * 2.0
            # contour ovale irrégulier (bords déchirés)
            ang = math.atan2(zz, xx)
            rr = math.sqrt(xx * xx + zz * zz)
            edge_n = 0.10 * math.sin(ang * 5.0 + 1.3) + 0.06 * math.sin(ang * 11.0 + 0.4)
            rr_n = rr / (1.0 + edge_n)
            scale = 1.0
            if rr > 1.0:
                scale = 1.0 / rr
            px = xx * scale * w * 0.5
            pz = zz * scale * h * 0.5
            # maillage centré sur l'origine : l'objet est placé à P.nebu_centre
            # (permet de l'animer en échelle sans le déplacer)
            verts.append((px, 0.0, pz))
            uvs.append((tx, tz))
    for iz in range(nz):
        for ix in range(nx):
            a = iz * (nx + 1) + ix
            b = a + 1
            c = a + (nx + 1)
            d = c + 1
            faces.append((a, b, d, c))

    mat = U.new_material("Mat_AuDela_Nebuleuse")
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (900, 0))
    em = U.node(nt, 'ShaderNodeEmission', (640, 0))
    nt.links.new(em.outputs[0], out.inputs['Surface'])

    tc = U.node(nt, 'ShaderNodeTexCoord', (-1400, 0))
    sep = U.node(nt, 'ShaderNodeSeparateXYZ', (-1200, 0))
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    v_time = U.value_node(nt, "Temps_Nebuleuse", 0.0, (-1400, -360))
    v_lueur = U.value_node(nt, "Nebuleuse_Lueur", 0.0, (-1400, -460))

    # coordonnées normalisées -1..1
    xn = U.math_node(nt, 'DIVIDE', sep.outputs[0], w * 0.5, loc=(-1000, 100))
    zn = U.math_node(nt, 'DIVIDE', sep.outputs[2], h * 0.5, loc=(-1000, -20))
    # bruit tourbillonnant (4D)
    nvec = U.node(nt, 'ShaderNodeCombineXYZ', (-800, 0))
    xs = U.math_node(nt, 'MULTIPLY', xn.outputs[0], 2.4, loc=(-900, 120))
    zs = U.math_node(nt, 'MULTIPLY', zn.outputs[0], 2.4, loc=(-900, 0))
    nt.links.new(xs.outputs[0], nvec.inputs[0])
    nt.links.new(zs.outputs[0], nvec.inputs[1])
    swirl = U.noise_node(nt, scale=1.0, detail=4.0, roughness=0.60, distortion=1.8, dims='4D',
                         loc=(-600, 0), vector=nvec.outputs[0])
    nt.links.new(v_time.outputs[0], swirl.inputs['W'])
    # seconde couche de filaments
    fil = U.noise_node(nt, scale=3.2, detail=2.0, roughness=0.55, distortion=2.0, dims='4D',
                       loc=(-600, -220), vector=nvec.outputs[0])
    tw = U.math_node(nt, 'MULTIPLY_ADD', v_time.outputs[0], 0.7, loc=(-600, -420))
    tw.inputs[2].default_value = 3.7
    nt.links.new(tw.outputs[0], fil.inputs['W'])

    neb_ramp = U.ramp_node(nt, [
        (0.30, (0.004, 0.002, 0.012, 1.0)),
        (0.48, (0.055, 0.012, 0.12, 1.0)),
        (0.60, (0.30, 0.05, 0.42, 1.0)),
        (0.70, (0.55, 0.18, 0.72, 1.0)),
        (0.82, (0.25, 0.42, 0.95, 1.0)),
        (0.93, (0.85, 0.85, 1.0, 1.0)),
    ], loc=(-360, 80), input_socket=swirl.outputs['Fac'])
    fil_ramp = U.ramp_node(nt, [(0.45, (0, 0, 0, 1)), (0.75, (1, 1, 1, 1))], loc=(-360, -200),
                           input_socket=fil.outputs['Fac'])
    fil_mix = U.mix_color(nt, 1.0, neb_ramp.outputs[0], fil_ramp.outputs[0], blend='MULTIPLY',
                          loc=(-120, 0))
    # étoiles lointaines
    star_map = U.mapping_node(nt, tc.outputs['Object'], scale=(0.09, 0.09, 0.09), loc=(-1000, -640))
    st = U.noise_node(nt, scale=1.0, detail=0.0, roughness=0.0, dims='3D', loc=(-800, -640),
                      vector=star_map.outputs[0])
    st_ramp = U.ramp_node(nt, [(0.775, (0, 0, 0, 1)), (0.81, (1, 1, 1, 1))], loc=(-600, -640),
                          input_socket=st.outputs['Fac'])
    st_mix = U.mix_color(nt, 1.0, fil_mix.outputs[2], st_ramp.outputs[0], blend='ADD',
                         loc=(80, 0))
    # intensité globale
    intens = U.math_node(nt, 'MULTIPLY', st_mix.outputs[2], v_lueur.outputs[0], loc=(300, 0))
    nt.links.new(intens.outputs[0], em.inputs['Strength'])
    em.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)

    obj = U.new_mesh_object("AuDela_Voile_Nebuleuse", verts, faces, col, materials=[mat],
                            smooth=True)
    obj.location = (cx, cy, cz)
    obj.visible_shadow = False
    U.REGISTRY['nebuleuse'] = {'objet': obj, 'mat': mat, 'Temps': v_time, 'Lueur': v_lueur}
    return obj

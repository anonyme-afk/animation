# -*- coding: utf-8 -*-
"""
render.py — Configuration du rendu Cycles et presets adaptés à la machine.

Machine cible : mini-PC Linux 4 cœurs (i3-8100T), 18 Go RAM, sans GPU dédié.
Cycles est donc configuré en CPU avec débruitage OpenImageDenoise.
Trois presets (config.RENDER_PRESETS) :
  * final_still : 1920x1080, 96 éch., volumes complets — pour les images clés ;
  * preview     : 50 %, 24 éch. — vérifications rapides ;
  * animation   : 1920x1080, 14 éch., sans volumes (remplacés par les shaders de
                  ciel + rayons additifs) pour rester rendable en 600 images.
"""

import bpy

from . import utils as U
from .config import P, RENDER_PRESETS


def setup_render(scene, preset="final_still", res_x=None, res_y=None, res_percent=None,
                 samples=None):
    q = RENDER_PRESETS[preset]
    scene.render.engine = 'CYCLES'
    cy = scene.cycles
    cy.device = 'CPU'
    cy.samples = samples if samples is not None else q['samples']
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = q['adaptive']
    cy.adaptive_min_samples = q['samples_min']
    cy.use_denoising = q['denoise']
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    try:
        cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        cy.denoising_prefilter = 'ACCURATE'
    except Exception:
        pass
    cy.max_bounces = q['bounces']
    cy.diffuse_bounces = min(2, q['bounces'])
    cy.glossy_bounces = min(2, q['bounces'])
    cy.transmission_bounces = 4 if q['volumes'] else 2
    cy.volume_bounces = q['volume_bounces']
    try:
        cy.transparent_max_bounces = 12
    except Exception:
        pass
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.sample_clamp_indirect = 6.0
    cy.use_light_tree = False
    cy.volume_step_rate = q['volume_step']
    cy.volume_max_steps = q['volume_max_steps']
    try:
        cy.seed = P.seed
    except Exception:
        pass

    scene.render.resolution_x = res_x or P.res_x
    scene.render.resolution_y = res_y or P.res_y
    scene.render.resolution_percentage = res_percent if res_percent is not None else q['res_percent']
    scene.render.fps = P.fps
    scene.render.fps_base = 1.0
    scene.frame_start = P.frame_start
    scene.frame_end = P.frame_end
    scene.render.use_motion_blur = q['motion_blur']
    scene.render.use_persistent_data = True
    scene.render.threads_mode = 'AUTO'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 30
    scene.render.film_transparent = False

    # En preset animation sur CPU, les nappes additives (surcoût de transparence
    # ~3-5 s/image) sont masquées ; les spots et la fissure suffisent.
    col_rays = bpy.data.collections.get('16_RAYONS_VOLUMETRIQUES')
    if col_rays is not None:
        col_rays.hide_render = (preset == 'animation')

    # volumes désactivables (preset animation) — fonctionne aussi après
    # rechargement du .blend (REGISTRY vide) grâce aux noms d'objets
    show_vol = q['volumes']
    for v in U.REGISTRY.get('volumes', {}).values():
        v['objet'].hide_render = not show_vol
    for name in ('Vol_Nuages_Principaux', 'Vol_Halo_Fissure', 'Vol_Brume_Vallée'):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            ob.hide_render = not show_vol

    scene['preset_actif'] = preset
    return q

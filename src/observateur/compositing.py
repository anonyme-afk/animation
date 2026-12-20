# -*- coding: utf-8 -*-
"""
compositing.py — Compositing Cycles, Glare et colorimétrie cinématographique.

Blender 5.x utilise un « node group » de compositing (scene.compositing_node_group).
Chaîne appliquée :
  Rendu → Bloom (Glare) → traînée anamorphique (Streaks) → distorsion de lentille
  → Color Balance (lift/gamma/gain) → Hue/Sat → Bright/Contrast → Exposition animée
  → vignette → grain de pellicule → Sortie.
Colorimétrie : AgX, look « Medium High Contrast ».
"""

import bpy

from . import utils as U


def _comp_node(ng, ntype, loc, **props):
    n = ng.nodes.new(ntype)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


def build_compositing(scene):
    ng = bpy.data.node_groups.new("Compositing_Observateur", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = _comp_node(ng, 'CompositorNodeRLayers', (-1200, 0))
    try:
        rl.scene = scene
    except Exception:
        pass
    out = _comp_node(ng, 'NodeGroupOutput', (1500, 0))

    # ---- 1. Bloom (halo lumineux autour de la fissure, de l'iris, du soleil) ----
    bloom = _comp_node(ng, 'CompositorNodeGlare', (-900, 0))
    bloom.inputs['Type'].default_value = 'Bloom'
    bloom.inputs['Quality'].default_value = 'High'
    bloom.inputs['Threshold'].default_value = 1.55
    bloom.inputs['Smoothness'].default_value = 0.35
    bloom.inputs['Strength'].default_value = 0.12
    bloom.inputs['Saturation'].default_value = 1.0
    bloom.inputs['Size'].default_value = 0.55
    bloom.inputs['Clamp'].default_value = True
    bloom.inputs['Maximum'].default_value = 60.0
    ng.links.new(rl.outputs['Image'], bloom.inputs['Image'])

    # ---- 2. Traînée anamorphique horizontale subtile -----------------------------
    streaks = _comp_node(ng, 'CompositorNodeGlare', (-620, 0))
    streaks.inputs['Type'].default_value = 'Streaks'
    streaks.inputs['Quality'].default_value = 'Medium'
    streaks.inputs['Threshold'].default_value = 2.8
    streaks.inputs['Smoothness'].default_value = 0.25
    streaks.inputs['Strength'].default_value = 0.08
    streaks.inputs['Streaks'].default_value = 2
    streaks.inputs['Streaks Angle'].default_value = 0.0
    streaks.inputs['Iterations'].default_value = 4
    streaks.inputs['Fade'].default_value = 0.93
    streaks.inputs['Color Modulation'].default_value = 0.15
    streaks.inputs['Clamp'].default_value = True
    streaks.inputs['Maximum'].default_value = 80.0
    ng.links.new(bloom.outputs['Image'], streaks.inputs['Image'])

    # ---- 3. Distorsion de lentille (très légère) --------------------------------
    lens = _comp_node(ng, 'CompositorNodeLensdist', (-340, 0))
    lens.inputs['Distortion'].default_value = -0.010
    lens.inputs['Dispersion'].default_value = 0.012
    lens.inputs['Fit'].default_value = True
    ng.links.new(streaks.outputs['Image'], lens.inputs['Image'])

    # ---- 4. Color Balance cinéma (ombres froides, hautes lumières chaudes) ------
    cb = _comp_node(ng, 'CompositorNodeColorBalance', (-60, 0))
    cb.inputs['Type'].default_value = 'Lift/Gamma/Gain'
    cb.inputs['Factor'].default_value = 1.0
    for s in cb.inputs:
        if s.name == 'Lift' and s.type == 'RGBA':
            s.default_value = (0.985, 0.995, 1.025, 1.0)
        if s.name == 'Gamma' and s.type == 'RGBA':
            s.default_value = (1.0, 0.995, 1.025, 1.0)
        if s.name == 'Gain' and s.type == 'RGBA':
            s.default_value = (1.10, 1.0, 0.88, 1.0)
    ng.links.new(lens.outputs['Image'], cb.inputs['Image'])

    # ---- 5. Hue / Saturation ------------------------------------------------------
    hs = _comp_node(ng, 'CompositorNodeHueSat', (220, 0))
    hs.inputs['Hue'].default_value = 0.5
    hs.inputs['Saturation'].default_value = 1.26
    hs.inputs['Value'].default_value = 1.0
    hs.inputs['Factor'].default_value = 1.0
    ng.links.new(cb.outputs['Image'], hs.inputs['Image'])

    # ---- 6. Contraste ---------------------------------------------------------------
    bc = _comp_node(ng, 'CompositorNodeBrightContrast', (440, 0))
    bc.inputs['Brightness'].default_value = 0.0
    bc.inputs['Contrast'].default_value = 0.045
    ng.links.new(hs.outputs['Image'], bc.inputs['Image'])

    # ---- 7. Exposition animée -------------------------------------------------------
    expo = _comp_node(ng, 'CompositorNodeExposure', (660, 0))
    expo.inputs['Exposure'].default_value = 0.25
    ng.links.new(bc.outputs['Image'], expo.inputs['Image'])

    # ---- 8. Vignette ---------------------------------------------------------------
    ell = _comp_node(ng, 'CompositorNodeEllipseMask', (440, -360))
    ell.inputs['Position'].default_value = (0.5, 0.5)
    ell.inputs['Size'].default_value = (0.90, 0.90)
    ell.inputs['Value'].default_value = 1.0
    blur = _comp_node(ng, 'CompositorNodeBlur', (660, -360))
    blur.inputs['Size'].default_value = (0.16, 0.16)
    try:
        blur.inputs['Type'].default_value = 'Gaussian'
    except Exception:
        pass
    ng.links.new(ell.outputs['Mask'], blur.inputs['Image'])
    vig = _comp_node(ng, 'ShaderNodeMapRange', (880, -360))
    vig.inputs['From Min'].default_value = 0.0
    vig.inputs['From Max'].default_value = 1.0
    vig.inputs['To Min'].default_value = 0.52
    vig.inputs['To Max'].default_value = 1.0
    ng.links.new(blur.outputs['Image'], vig.inputs['Value'])
    mix_vig = _comp_node(ng, 'ShaderNodeMix', (1100, 0), data_type='RGBA', blend_type='MULTIPLY')
    mix_vig.inputs[0].default_value = 1.0
    ng.links.new(expo.outputs['Image'], mix_vig.inputs[6])
    ng.links.new(vig.outputs[0], mix_vig.inputs[7])

    # ---- 9. Grain de pellicule (multiplicatif, très discret) -------------------------
    icoord = _comp_node(ng, 'CompositorNodeImageCoordinates', (660, -640))
    ng.links.new(rl.outputs['Image'], icoord.inputs['Image'])
    stime = _comp_node(ng, 'CompositorNodeSceneTime', (660, -800))
    grain_noise = _comp_node(ng, 'ShaderNodeTexNoise', (880, -640))
    grain_noise.noise_dimensions = '4D'
    grain_noise.inputs['Scale'].default_value = 620.0
    grain_noise.inputs['Detail'].default_value = 0.0
    ng.links.new(icoord.outputs['Normalized'], grain_noise.inputs['Vector'])
    wmul = _comp_node(ng, 'ShaderNodeMath', (880, -820), operation='MULTIPLY')
    wmul.inputs[1].default_value = 1.7
    ng.links.new(stime.outputs['Seconds'], wmul.inputs[0])
    ng.links.new(wmul.outputs[0], grain_noise.inputs['W'])
    grain_map = _comp_node(ng, 'ShaderNodeMapRange', (1100, -640))
    grain_map.inputs['From Min'].default_value = 0.25
    grain_map.inputs['From Max'].default_value = 0.75
    grain_map.inputs['To Min'].default_value = 0.94
    grain_map.inputs['To Max'].default_value = 1.06
    ng.links.new(grain_noise.outputs['Fac'], grain_map.inputs['Value'])
    mix_grain = _comp_node(ng, 'ShaderNodeMix', (1300, 0), data_type='RGBA', blend_type='MULTIPLY')
    mix_grain.inputs[0].default_value = 1.0
    ng.links.new(mix_vig.outputs[2], mix_grain.inputs[6])
    ng.links.new(grain_map.outputs[0], mix_grain.inputs[7])

    ng.links.new(mix_grain.outputs[2], out.inputs[0])

    # ---- affectation & colorimétrie ---------------------------------------------------
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    scene.render.use_sequencer = False
    scene.render.film_transparent = False

    scene.display_settings.display_device = 'sRGB'
    scene.view_settings.view_transform = 'AgX'
    # Selon le contexte (fichier chargé ou vierge), Blender 5.3 expose le look
    # avec ou sans préfixe « AgX - » : on essaie les variantes dans l'ordre.
    for look_name in ('AgX - Medium High Contrast', 'Medium High Contrast',
                      'AgX - High Contrast', 'High Contrast', 'None'):
        try:
            scene.view_settings.look = look_name
            break
        except Exception:
            continue
    scene.view_settings.exposure = 0.2
    scene.view_settings.gamma = 1.0

    U.REGISTRY['compositor'] = {'group': ng, 'expo': expo.inputs['Exposure'], 'bloom': bloom,
                                'streaks': streaks}
    return ng

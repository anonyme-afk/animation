# -*- coding: utf-8 -*-
"""
particules.py — Particules lumineuses et pluie cosmique (Geometry Nodes).

Aucune simulation à baker : les positions sont évaluées à chaque image par
Geometry Nodes à partir du temps de scène (Secondes), ce qui reste léger et
déterministe pour un rendu 600 images.

Systèmes :
  * Particules_Cosmiques : poussières lumineuses dérivant autour de la fissure ;
  * Pluie_Cosmique       : éclats énergétiques tombant de la déchirure vers le sol ;
  * Braises_Feu          : escarbilles chaudes s'élevant du feu de camp.
"""

import bpy

from . import utils as U
from .config import P


def _gn_float_vec(ng, seed, vmin, vmax, loc=(0, 0)):
    n = U.node(ng, 'FunctionNodeRandomValue', loc=loc)
    n.data_type = 'FLOAT_VECTOR'
    ins = n.inputs
    # les sockets actifs pour FLOAT_VECTOR sont les 2e/3e « Min »/« Max »
    mins = [s for s in ins if s.name == 'Min' and s.type == 'VECTOR']
    maxs = [s for s in ins if s.name == 'Max' and s.type == 'VECTOR']
    mins[0].default_value = vmin
    maxs[0].default_value = vmax
    seed_s = [s for s in ins if s.name == 'Seed' and s.enabled]
    if seed_s:
        seed_s[0].default_value = seed
    return n


def _gn_float(ng, seed, vmin, vmax, loc=(0, 0)):
    n = U.node(ng, 'FunctionNodeRandomValue', loc=loc)
    n.data_type = 'FLOAT'
    ins = n.inputs
    mins = [s for s in ins if s.name == 'Min' and s.type == 'VALUE']
    maxs = [s for s in ins if s.name == 'Max' and s.type == 'VALUE']
    mins[0].default_value = vmin
    maxs[0].default_value = vmax
    seed_s = [s for s in ins if s.name == 'Seed' and s.enabled]
    if seed_s:
        seed_s[0].default_value = seed
    return n


def make_particle_system(name, col, mat, count, pmin, pmax, vmin, vmax,
                         noise_scale=0.01, noise_amp=20.0, noise_speed=0.05,
                         size_min=0.5, size_max=1.5, subdiv=2, stretch_z=(1.0, 1.0),
                         drift_down=False):
    """Crée un objet Geometry Nodes de particules instanciées (sphères/éclats)."""
    ng = bpy.data.node_groups.new(f"GN_{name}", 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gin = U.node(ng, 'NodeGroupInput', (-1600, 0))
    gout = U.node(ng, 'NodeGroupOutput', (1000, 0))

    st = U.node(ng, 'GeometryNodeInputSceneTime', (-1600, -260))
    rnd_pos = _gn_float_vec(ng, 3, pmin, pmax, (-1600, 200))
    rnd_vel = _gn_float_vec(ng, 11, vmin, vmax, (-1600, -40))

    pts = U.node(ng, 'GeometryNodePoints', (-1200, 200))
    pts.inputs['Count'].default_value = count
    pts.inputs['Radius'].default_value = 1.0
    ng.links.new(rnd_pos.outputs[0], pts.inputs['Position'])

    # dérive = vitesse * secondes
    drift = U.node(ng, 'ShaderNodeVectorMath', (-1200, -100), operation='SCALE')
    ng.links.new(rnd_vel.outputs[0], drift.inputs[0])
    ng.links.new(st.outputs['Seconds'], drift.inputs['Scale'])

    # turbulence : bruit 4D sur la position initiale
    nz = U.node(ng, 'ShaderNodeTexNoise', (-1200, -340), noise_dimensions='4D')
    nz.inputs['Scale'].default_value = noise_scale
    nz.inputs['Detail'].default_value = 2.0
    nz.inputs['Roughness'].default_value = 0.5
    ng.links.new(rnd_pos.outputs[0], nz.inputs['Vector'])
    ws = U.math_node(ng, 'MULTIPLY', st.outputs['Seconds'], noise_speed, loc=(-1400, -440))
    ng.links.new(ws.outputs[0], nz.inputs['W'])
    nsub = U.node(ng, 'ShaderNodeVectorMath', (-980, -340), operation='SUBTRACT')
    ng.links.new(nz.outputs['Color'], nsub.inputs[0])
    nsub.inputs[1].default_value = (0.5, 0.5, 0.5)
    nscale = U.node(ng, 'ShaderNodeVectorMath', (-800, -340), operation='SCALE')
    ng.links.new(nsub.outputs[0], nscale.inputs[0])
    nscale.inputs['Scale'].default_value = noise_amp

    off = U.node(ng, 'ShaderNodeVectorMath', (-560, -200), operation='ADD')
    ng.links.new(drift.outputs[0], off.inputs[0])
    ng.links.new(nscale.outputs[0], off.inputs[1])

    setpos = U.node(ng, 'GeometryNodeSetPosition', (-360, 200))
    ng.links.new(pts.outputs[0], setpos.inputs['Geometry'])
    ng.links.new(off.outputs[0], setpos.inputs['Offset'])

    # instance : petite sphère ico éventuellement étirée
    ico = U.node(ng, 'GeometryNodeMeshIcoSphere', (-360, -180))
    ico.inputs['Radius'].default_value = 1.0
    ico.inputs['Subdivisions'].default_value = subdiv
    setmat = U.node(ng, 'GeometryNodeSetMaterial', (-140, -180))
    ng.links.new(ico.outputs['Mesh'], setmat.inputs['Geometry'])
    setmat.inputs['Material'].default_value = mat

    rnd_s = _gn_float(ng, 23, size_min, size_max, (-360, -420))
    rnd_sz = _gn_float(ng, 29, stretch_z[0], stretch_z[1], (-360, -560))
    comb = U.node(ng, 'ShaderNodeCombineXYZ', (-140, -420))
    ng.links.new(rnd_s.outputs[0], comb.inputs[0])
    ng.links.new(rnd_s.outputs[0], comb.inputs[1])
    ng.links.new(rnd_sz.outputs[0], comb.inputs[2])

    iop = U.node(ng, 'GeometryNodeInstanceOnPoints', (120, 200))
    ng.links.new(setpos.outputs[0], iop.inputs['Points'])
    ng.links.new(setmat.outputs[0], iop.inputs['Instance'])
    ng.links.new(comb.outputs[0], iop.inputs['Scale'])
    # légère rotation aléatoire
    rnd_rot = _gn_float_vec(ng, 37, (-3.14, -3.14, -3.14), (3.14, 3.14, 3.14), (120, -160))
    ng.links.new(rnd_rot.outputs[0], iop.inputs['Rotation'])
    ng.links.new(iop.outputs[0], gout.inputs[0])

    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    U.link_object(obj, col)
    mod = obj.modifiers.new("Particules_GN", 'NODES')
    mod.node_group = ng
    obj.visible_shadow = False
    return obj


def _emissive_value_material(name, color, strength, value_name):
    mat = U.new_material(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = U.node(nt, 'ShaderNodeOutputMaterial', (400, 0))
    em = U.node(nt, 'ShaderNodeEmission', (160, 0))
    em.inputs['Color'].default_value = (*color, 1.0)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    v = U.value_node(nt, value_name, strength, (-120, 0))
    nt.links.new(v.outputs[0], em.inputs['Strength'])
    U.REGISTRY.setdefault('particules_values', {})[value_name] = v
    return mat, v


def build_particles(col):
    # --- matériaux -------------------------------------------------------------
    mat_cosm, v_cosm = _emissive_value_material("Mat_Particules_Cosmiques", (0.72, 0.42, 1.0),
                                                 0.0, "Particules_Lueur")
    mat_pluie, v_pluie = _emissive_value_material("Mat_Particules_Pluie", (0.55, 0.72, 1.0),
                                                  0.0, "Pluie_Lueur")
    mat_braise, v_braise = _emissive_value_material("Mat_Particules_Braises", (1.0, 0.52, 0.18),
                                                    8.0, "Braises_Lueur")
    mat_cendre, v_cendre = _emissive_value_material("Mat_Particules_Cendres", (1.0, 0.35, 0.12),
                                                    0.0, "Cendres_Lueur")

    # --- poussières cosmiques autour de la fissure ------------------------------
    objs = []
    objs.append(make_particle_system(
        "Particules_Cosmiques", col, mat_cosm, 520,
        pmin=(-1700.0, 2100.0, 420.0), pmax=(1700.0, 3650.0, 1650.0),
        vmin=(-3.0, -2.0, 4.0), vmax=(3.0, 2.0, 16.0),
        noise_scale=0.0012, noise_amp=85.0, noise_speed=0.06,
        size_min=1.0, size_max=3.6, subdiv=1,
    ))
    # --- cendres embrasées qui retombent sur le monde ---------------------------
    objs.append(make_particle_system(
        "Particules_Cendres", col, mat_cendre, 380,
        pmin=(-1500.0, 400.0, 350.0), pmax=(1500.0, 3450.0, 1350.0),
        vmin=(-2.0, -6.0, -9.0), vmax=(2.0, -1.0, -2.0),
        noise_scale=0.002, noise_amp=45.0, noise_speed=0.08,
        size_min=0.9, size_max=2.6, subdiv=1,
    ))
    # --- pluie cosmique : éclats filants tombant de la fissure ------------------
    objs.append(make_particle_system(
        "Pluie_Cosmique", col, mat_pluie, 240,
        pmin=(-1050.0, 3300.0, 760.0), pmax=(1050.0, 3700.0, 1480.0),
        vmin=(-7.0, -20.0, -95.0), vmax=(7.0, -6.0, -42.0),
        noise_scale=0.002, noise_amp=18.0, noise_speed=0.1,
        size_min=0.9, size_max=1.9, subdiv=1, stretch_z=(7.0, 15.0),
    ))
    # --- braises du feu de camp (premier plan) -----------------------------------
    objs.append(make_particle_system(
        "Braises_Feu", col, mat_braise, 150,
        pmin=(-8.5, -66.5, 8.5), pmax=(-3.5, -63.0, 10.5),
        vmin=(-0.15, -0.1, 0.25), vmax=(0.15, 0.1, 0.9),
        noise_scale=0.6, noise_amp=0.35, noise_speed=0.3,
        size_min=0.008, size_max=0.026, subdiv=1,
    ))

    U.REGISTRY['particules'] = {'objets': objs, 'values': {
        'Particules_Lueur': v_cosm, 'Pluie_Lueur': v_pluie, 'Braises_Lueur': v_braise,
        'Cendres_Lueur': v_cendre,
    }}
    return objs

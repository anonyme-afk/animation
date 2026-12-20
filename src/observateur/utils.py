# -*- coding: utf-8 -*-
"""
utils.py — Fonctions utilitaires partagées par tous les systèmes.

* gestion des collections et des objets ;
* création de maillages et de matériaux procéduraux ;
* helpers de nœuds (shader / geometry nodes) ;
* helpers d'animation compatibles avec les « slotted actions » de Blender 5.x ;
* bruit procédural déterministe (fbm) pour le terrain et les formes organiques.
"""

import math
import random

import bpy
from mathutils import Vector, noise as mnoise

# Registre global : chaque système y dépose ses poignées (nœuds animés, objets
# clés, matériaux...) pour que animation.py puisse tout piloter proprement.
REGISTRY = {}


# ---------------------------------------------------------------------------
#  SCÈNE / COLLECTIONS
# ---------------------------------------------------------------------------
def reset_scene():
    """Vide complètement la scène (compatible MCP : pas de reset des préférences)."""
    bpy.ops.wm.read_homefile(use_empty=True)
    REGISTRY.clear()
    return bpy.context.scene


def get_collection(name, parent=None):
    """Récupère ou crée une collection et la rattache à la scène (ou à parent)."""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        if parent is not None:
            parent.children.link(col)
        else:
            bpy.context.scene.collection.children.link(col)
    return col


def link_object(obj, col):
    """Lie un objet à une collection (sans le dupliquer)."""
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def new_empty(name, location, col, display="PLAIN_AXES", size=2.0, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = display
    e.empty_display_size = size
    e.location = location
    link_object(e, col)
    if parent is not None:
        e.parent = parent
    return e


# ---------------------------------------------------------------------------
#  MAILLAGES
# ---------------------------------------------------------------------------
def new_mesh_object(name, verts, faces, col, materials=None, face_mats=None,
                    smooth=True, parent=None):
    """Crée un objet maillage à partir de listes Python (rapide, sans bpy.ops)."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.update(calc_edges=True)
    if materials:
        for m in materials:
            mesh.materials.append(m)
    if face_mats is not None:
        for poly, idx in zip(mesh.polygons, face_mats):
            poly.material_index = idx
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    if col is not None:
        link_object(obj, col)
    if parent is not None:
        obj.parent = parent
    return obj


def add_uv_sphere(name, radius, segments, rings, col, material=None, location=(0, 0, 0),
                  smooth=True, parent=None):
    """Sphère UV construite à la main (pôles propres, normales correctes)."""
    verts = [(0.0, 0.0, radius)]
    for i in range(1, rings):
        phi = math.pi * i / rings
        z = radius * math.cos(phi)
        r = radius * math.sin(phi)
        for j in range(segments):
            th = 2.0 * math.pi * j / segments
            verts.append((r * math.cos(th), r * math.sin(th), z))
    verts.append((0.0, 0.0, -radius))
    faces = []
    # calotte supérieure
    for j in range(segments):
        faces.append((0, 1 + j, 1 + (j + 1) % segments))
    # anneaux intermédiaires
    for i in range(rings - 2):
        a = 1 + i * segments
        b = a + segments
        for j in range(segments):
            j2 = (j + 1) % segments
            faces.append((a + j, b + j, b + j2, a + j2))
    # calotte inférieure
    last = len(verts) - 1
    a = 1 + (rings - 2) * segments
    for j in range(segments):
        faces.append((last, a + (j + 1) % segments, a + j))
    obj = new_mesh_object(name, verts, faces, col, materials=[material] if material else None,
                          smooth=smooth, parent=parent)
    obj.location = location
    return obj


def add_tube(name, points, radii, sides, col, material=None, cap=True, parent=None, smooth=True):
    """Balaye un tube (section circulaire) le long d'une polyligne 3D.

    points : liste de Vector/tuples ; radii : rayon par point (ou scalaire).
    """
    pts = [Vector(p) for p in points]
    n = len(pts)
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * n
    # repère parallèle transporté pour éviter les torsions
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
    verts, faces = [], []
    for i in range(n):
        t = tangents[i]
        nrm = (nrm - t * nrm.dot(t))
        if nrm.length < 1e-6:
            nrm = t.orthogonal()
        nrm.normalize()
        binrm = t.cross(nrm).normalized()
        for j in range(sides):
            a = 2.0 * math.pi * j / sides
            verts.append(tuple(pts[i] + (nrm * math.cos(a) + binrm * math.sin(a)) * radii[i]))
    for i in range(n - 1):
        a = i * sides
        b = (i + 1) * sides
        for j in range(sides):
            j2 = (j + 1) % sides
            faces.append((a + j, a + j2, b + j2, b + j))
    if cap:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple((n - 1) * sides + j for j in range(sides)))
    return new_mesh_object(name, verts, faces, col, materials=[material] if material else None,
                           smooth=smooth, parent=parent)


# ---------------------------------------------------------------------------
#  MATÉRIAUX / NŒUDS
# ---------------------------------------------------------------------------
def new_material(name):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat


def principled_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def output_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')


def node(nt, ntype, loc=(0, 0), label=None, **props):
    n = nt.nodes.new(ntype)
    n.location = loc
    if label:
        n.label = label
    for k, v in props.items():
        setattr(n, k, v)
    return n


def sock(sockets, name, kind=None):
    """Retourne le socket correspondant au nom (et éventuellement au type)."""
    for s in sockets:
        if s.name == name and (kind is None or s.type == kind) and s.enabled:
            return s
    for s in sockets:
        if s.name == name and (kind is None or s.type == kind):
            return s
    raise KeyError(f"Socket introuvable: {name} ({kind}) dans {[s.name for s in sockets]}")


def link_nodes(nt, a, b):
    """Relie deux sockets (ou (node, 'sortie') → (node, 'entrée'))."""
    if isinstance(a, tuple):
        a = sock(a[0].outputs, a[1])
    if isinstance(b, tuple):
        b = sock(b[0].inputs, b[1])
    nt.links.new(a, b)


def set_input(nt, node_or_sock, name, value):
    """Affecte une valeur à une entrée, ou relie si `value` est un socket."""
    if isinstance(node_or_sock, tuple):
        target = sock(node_or_sock[0].inputs, node_or_sock[1])
    elif hasattr(node_or_sock, 'inputs'):
        target = sock(node_or_sock.inputs, name)
    else:
        target = node_or_sock
    if isinstance(value, bpy.types.NodeSocket):
        nt.links.new(value, target)
    elif hasattr(value, 'outputs') and not isinstance(value, (int, float, tuple, list)):
        nt.links.new(value.outputs[0], target)
    else:
        target.default_value = value
    return target


def math_node(nt, op, a=None, b=None, c=None, clamp=False, loc=(0, 0)):
    n = node(nt, 'ShaderNodeMath', loc=loc, operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[i])
        elif hasattr(v, 'outputs'):
            nt.links.new(v.outputs[0], n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n


def ramp_node(nt, stops, interpolation='LINEAR', loc=(0, 0), input_socket=None):
    """ColorRamp : stops = [(position, (r,g,b,a)), ...]."""
    n = node(nt, 'ShaderNodeValToRGB', loc=loc)
    cr = n.color_ramp
    cr.interpolation = interpolation
    while len(cr.elements) > 1:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = stops[0][1]
    for pos, colr in stops[1:]:
        e = cr.elements.new(pos)
        e.color = colr
    if input_socket is not None:
        nt.links.new(input_socket, n.inputs[0])
    return n


def mix_color(nt, fac, a, b, blend='MIX', loc=(0, 0)):
    """Nœud Mix (RGBA) compatible 4.x/5.x."""
    n = node(nt, 'ShaderNodeMix', loc=loc, data_type='RGBA', blend_type=blend)
    ins = n.inputs
    # indices stables du nœud Mix : 0=Factor(float), 6=A(color), 7=B(color)
    if isinstance(fac, bpy.types.NodeSocket):
        nt.links.new(fac, ins[0])
    elif hasattr(fac, 'outputs'):
        nt.links.new(fac.outputs[0], ins[0])
    else:
        ins[0].default_value = fac
    for idx, val in ((6, a), (7, b)):
        if isinstance(val, bpy.types.NodeSocket):
            nt.links.new(val, ins[idx])
        elif isinstance(val, (int, float)):
            ins[idx].default_value = (val, val, val, 1.0)
        else:
            ins[idx].default_value = val
    return n


def value_node(nt, name, value, loc=(0, 0)):
    """Nœud Value nommé (utilisé pour les paramètres animés)."""
    n = node(nt, 'ShaderNodeValue', loc=loc, label=name, name=name)
    n.outputs[0].default_value = value
    return n


def rgb_node(nt, name, color, loc=(0, 0)):
    n = node(nt, 'ShaderNodeRGB', loc=loc, label=name, name=name)
    n.outputs[0].default_value = (*color, 1.0) if len(color) == 3 else color
    return n


def noise_node(nt, scale=1.0, detail=4.0, roughness=0.55, distortion=0.0, dims='3D',
               w=0.0, loc=(0, 0), vector=None):
    n = node(nt, 'ShaderNodeTexNoise', loc=loc, noise_dimensions=dims)
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = roughness
    n.inputs['Distortion'].default_value = distortion
    if dims == '4D':
        n.inputs['W'].default_value = w
    if vector is not None:
        nt.links.new(vector, n.inputs['Vector'])
    return n


def bump_node(nt, height, strength=0.4, distance=1.0, loc=(0, 0), normal=None):
    n = node(nt, 'ShaderNodeBump', loc=loc)
    n.inputs['Strength'].default_value = strength
    n.inputs['Distance'].default_value = distance
    nt.links.new(height, n.inputs['Height'])
    if normal is not None:
        nt.links.new(normal, n.inputs['Normal'])
    return n


def mapping_node(nt, vector, scale=(1, 1, 1), loc=(0, 0), rotation=(0, 0, 0), location=(0, 0, 0)):
    n = node(nt, 'ShaderNodeMapping', loc=loc)
    n.inputs['Scale'].default_value = scale
    n.inputs['Rotation'].default_value = rotation
    n.inputs['Location'].default_value = location
    nt.links.new(vector, n.inputs['Vector'])
    return n


def simple_emission_material(name, color, strength, use_value=False):
    """Matériau purement émissif (avec nœud Value optionnel pour l'animation)."""
    mat = new_material(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputMaterial', (300, 0))
    em = node(nt, 'ShaderNodeEmission', (0, 0))
    em.inputs['Color'].default_value = (*color, 1.0)
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    if use_value:
        v = value_node(nt, 'Intensite', strength, (-260, 0))
        nt.links.new(v.outputs[0], em.inputs['Strength'])
        REGISTRY.setdefault('values', {})[name] = v
    return mat


# ---------------------------------------------------------------------------
#  ANIMATION (compatible Blender 4.4+ / 5.x « slotted actions »)
# ---------------------------------------------------------------------------
def iter_fcurves(id_block):
    """Retourne toutes les F-Curves d'un ID bloc (objet, nodetree, shape keys...)."""
    ad = getattr(id_block, 'animation_data', None)
    if ad is None or ad.action is None:
        return []
    act = ad.action
    curves = []
    if hasattr(act, 'layers') and len(act.layers) > 0:
        slot = ad.action_slot
        for layer in act.layers:
            for strip in layer.strips:
                try:
                    cb = strip.channelbag(slot)
                except Exception:
                    cb = None
                if cb is not None:
                    curves.extend(cb.fcurves)
    elif hasattr(act, 'fcurves'):
        curves.extend(act.fcurves)
    return curves


def set_interpolation(id_block, interp='BEZIER', easing='AUTO', handle='AUTO_CLAMPED',
                      frame=None, data_path_contains=None):
    """Règle l'interpolation des clés (globalement ou pour une image donnée)."""
    for fc in iter_fcurves(id_block):
        if data_path_contains and data_path_contains not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            if frame is not None and abs(kp.co.x - frame) > 0.01:
                continue
            kp.interpolation = interp
            if interp not in ('BEZIER', 'LINEAR', 'CONSTANT'):
                kp.easing = easing
            kp.handle_left_type = handle
            kp.handle_right_type = handle


def key_socket(socket, frame, value, interp='BEZIER'):
    """Insère une clé sur un socket (ex : nœud Value/Color) et règle l'interpolation."""
    socket.default_value = value
    socket.keyframe_insert('default_value', frame=frame)
    idb = socket.id_data
    set_interpolation(idb, interp=interp, frame=frame)


def key_prop(obj, path, frame, value, index=-1, interp='BEZIER'):
    """Insère une clé sur une propriété d'objet (location, rotation_euler, scale...)."""
    if index >= 0:
        getattr(obj, path)[index] = value
    else:
        setattr(obj, path, value)
    obj.keyframe_insert(path, frame=frame, index=index)
    set_interpolation(obj, interp=interp, frame=frame)


def animate_curve(id_block, data_path, keys, index=-1, interp='BEZIER'):
    """Anime une propriété par liste (frame, valeur)."""
    for f, v in keys:
        if index >= 0:
            getattr(id_block, data_path)[index] = v
        else:
            setattr(id_block, data_path, v)
        id_block.keyframe_insert(data_path, frame=f, index=index)
    set_interpolation(id_block, interp=interp)


def key_sequence(socket, keys, interp='BEZIER'):
    for f, v in keys:
        key_socket(socket, f, v, interp=interp)


# ---------------------------------------------------------------------------
#  MATH / BRUIT
# ---------------------------------------------------------------------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    if e0 == e1:
        return 0.0 if x < e0 else 1.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def fbm(x, y, z=0.0, octaves=5, lacunarity=2.0, gain=0.5):
    """Bruit fractal déterministe (Perlin C de mathutils), retourne ~[-1, 1]."""
    amp, freq, total, norm = 1.0, 1.0, 0.0, 0.0
    for _ in range(octaves):
        total += amp * mnoise.noise(Vector((x * freq, y * freq, z * freq)))
        norm += amp
        amp *= gain
        freq *= lacunarity
    return total / norm


def ridged(x, y, z=0.0, octaves=4, lacunarity=2.0, gain=0.5):
    """Bruit « ridged » pour les crêtes montagneuses, retourne [0, 1]."""
    amp, freq, total, norm = 1.0, 1.0, 0.0, 0.0
    for _ in range(octaves):
        n = 1.0 - abs(mnoise.noise(Vector((x * freq, y * freq, z * freq))))
        total += amp * n * n
        norm += amp
        amp *= gain
        freq *= lacunarity
    return total / norm


def rng(seed_offset=0):
    return random.Random(P_SEED + seed_offset)


P_SEED = 1871

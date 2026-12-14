"""Shared building blocks for the GS cartoon characters.

Every character is built from the same base (proportions, face parts,
materials, lighting) so they all share one style. A character file only
sets a few parameters and picks an outfit:

    outfit = "hoodie" | "tshirt" | "shirt"

Coordinates: Z up, the character faces -Y (towards the front camera),
feet on Z = 0, units roughly metres.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LOGO_PATH = os.path.join(REPO, "assets", "gs_logo.png")


# --------------------------------------------------------------------------
# Scene helpers
# --------------------------------------------------------------------------

def reset_scene():
    """Start from an empty scene.

    In background mode we load factory settings. Inside a running Blender
    (GUI) we only delete data, so add-ons and the UI stay as they are.
    """
    if bpy.app.background:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                 bpy.data.lights, bpy.data.cameras, bpy.data.images, bpy.data.worlds,
                 bpy.data.textures):
        for block in list(coll):
            coll.remove(block)
    scene = bpy.context.scene
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for ob in list(scene.collection.objects):
        scene.collection.objects.unlink(ob)


def collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def link(obj, col):
    col.objects.link(obj)
    return obj


def smooth(obj, level=2):
    if obj.type == "MESH":
        obj.data.shade_smooth()
        if level:
            m = obj.modifiers.new("Subsurf", "SUBSURF")
            m.levels = level
            m.render_levels = level
    return obj


def set_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def parent_to(obj, parent):
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------

def mesh_from_bm(name, bm, col):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    return link(obj, col)


def ellipsoid(name, col, center, radii, rot=(0, 0, 0), segs=24, rings=16, mat=None, sub=2):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    obj = mesh_from_bm(name, bm, col)
    obj.location = center
    obj.scale = radii
    obj.rotation_euler = [math.radians(a) for a in rot]
    smooth(obj, sub)
    if mat:
        set_mat(obj, mat)
    return obj


def rounded_box(name, col, center, size, bevel=0.3, rot=(0, 0, 0), mat=None, sub=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.bevel(bm, geom=bm.verts[:] + bm.edges[:], offset=bevel * 0.5,
                    segments=3, affect="EDGES", profile=0.5)
    obj = mesh_from_bm(name, bm, col)
    obj.location = center
    obj.scale = size
    obj.rotation_euler = [math.radians(a) for a in rot]
    smooth(obj, sub)
    if mat:
        set_mat(obj, mat)
    return obj


def loft(name, col, rings, segs=32, power=2.0, mat=None, sub=2, cap=True):
    """Build a closed body from horizontal rings.

    rings: list of (z, rx, ry, cx, cy) bottom to top. `power` > 2 gives a
    squarer (superellipse) cross-section.
    """
    bm = bmesh.new()
    loops = []
    for (z, rx, ry, cx, cy) in rings:
        loop = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            c, s = math.cos(a), math.sin(a)
            e = 2.0 / power
            x = rx * math.copysign(abs(c) ** e, c)
            y = ry * math.copysign(abs(s) ** e, s)
            loop.append(bm.verts.new((cx + x, cy + y, z)))
        loops.append(loop)
    for a, b in zip(loops[:-1], loops[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        for loop, rev in ((loops[0], True), (loops[-1], False)):
            z = loop[0].co.z
            c = Vector((sum(v.co.x for v in loop) / segs, sum(v.co.y for v in loop) / segs, z))
            cv = bm.verts.new(c)
            for i in range(segs):
                j = (i + 1) % segs
                f = (loop[j], loop[i], cv) if rev else (loop[i], loop[j], cv)
                bm.faces.new(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    obj = mesh_from_bm(name, bm, col)
    smooth(obj, sub)
    if mat:
        set_mat(obj, mat)
    return obj


def tube(name, col, points, mat=None, resolution=12, bevel_res=6, caps=True):
    """Smooth tube through points. points: list of ((x, y, z), radius)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = resolution
    cu.bevel_depth = 1.0
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = caps
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, (co, r) in zip(sp.bezier_points, points):
        bp.co = co
        bp.radius = r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, cu)
    link(obj, col)
    if mat:
        cu.materials.append(mat)
    return obj


def capsule(name, col, a, b, r, mat=None, sub=2):
    """Ellipsoid stretched between two points (fingers, toes...)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    obj = ellipsoid(name, col, (a + b) / 2, (r, r, d.length / 2 + r * 0.6), mat=mat, sub=sub, segs=16, rings=10)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return obj


def torus(name, col, center, major, minor, scale=(1, 1, 1), rot=(0, 0, 0), mat=None, sub=1):
    bm = bmesh.new()
    seg_major, seg_minor = 32, 12
    verts = []
    for i in range(seg_major):
        a = 2 * math.pi * i / seg_major
        ring = []
        for j in range(seg_minor):
            b = 2 * math.pi * j / seg_minor
            r = major + minor * math.cos(b)
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), minor * math.sin(b))))
        verts.append(ring)
    for i in range(seg_major):
        for j in range(seg_minor):
            i2, j2 = (i + 1) % seg_major, (j + 1) % seg_minor
            bm.faces.new((verts[i][j], verts[i2][j], verts[i2][j2], verts[i][j2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    obj = mesh_from_bm(name, bm, col)
    obj.location = center
    obj.scale = scale
    obj.rotation_euler = [math.radians(v) for v in rot]
    smooth(obj, sub)
    if mat:
        set_mat(obj, mat)
    return obj


def surface_hit(obj, origin, direction):
    """Ray-cast against one evaluated object; returns world location or None."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    mw = obj.matrix_world
    inv = mw.inverted()
    o = inv @ Vector(origin)
    d = (inv.to_3x3() @ Vector(direction)).normalized()
    ok, loc, nrm, _ = ev.ray_cast(o, d)
    if not ok:
        return None, None
    return mw @ loc, (mw.to_3x3() @ nrm).normalized()


# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------

def _new_mat(name):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    return mat


def _bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _set(node, key, val):
    if key in node.inputs:
        node.inputs[key].default_value = val


def principled(name, color, rough=0.5, sss=0.0, sss_radius=(1.0, 0.35, 0.2), sheen=0.0,
               coat=0.0, spec=0.5):
    mat = _new_mat(name)
    b = _bsdf(mat)
    _set(b, "Base Color", (*color, 1.0))
    _set(b, "Roughness", rough)
    _set(b, "Subsurface Weight", sss)
    _set(b, "Subsurface Radius", sss_radius)
    _set(b, "Subsurface Scale", 0.02)
    _set(b, "Sheen Weight", sheen)
    _set(b, "Sheen Roughness", 0.6)
    _set(b, "Coat Weight", coat)
    _set(b, "Coat Roughness", 0.05)
    _set(b, "Specular IOR Level", spec)
    mat.diffuse_color = (*color, 1.0)  # viewport colour
    return mat


def skin_material(name, color):
    mat = principled(name, color, rough=0.45, sss=0.25, sss_radius=(1.0, 0.4, 0.25), spec=0.4)
    # subtle warm variation so the skin is not flat
    nt = mat.node_tree
    b = _bsdf(mat)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    c = Vector(color)
    ramp.color_ramp.elements[0].color = (*(c * 0.93), 1)
    ramp.color_ramp.elements[1].color = (*(c * 1.04), 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return mat


def add_blush(mat, spots, color, strength=0.6):
    """Rosy areas (cheeks, nose, ears). spots: [(world_point, radius)].
    Works on objects whose mesh is in world space (fused objects)."""
    nt = mat.node_tree
    b = _bsdf(mat)
    base_link = next((l for l in nt.links if l.to_socket == b.inputs["Base Color"]), None)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    acc = None
    for pt, r in spots:
        dist = nt.nodes.new("ShaderNodeVectorMath")
        dist.operation = "DISTANCE"
        dist.inputs[1].default_value = pt
        nt.links.new(tc.outputs["Object"], dist.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHERSTEP"
        mr.inputs["From Min"].default_value = r
        mr.inputs["From Max"].default_value = 0.0
        nt.links.new(dist.outputs["Value"], mr.inputs["Value"])
        if acc is None:
            acc = mr.outputs["Result"]
        else:
            mx = nt.nodes.new("ShaderNodeMath")
            mx.operation = "MAXIMUM"
            nt.links.new(acc, mx.inputs[0])
            nt.links.new(mr.outputs["Result"], mx.inputs[1])
            acc = mx.outputs["Value"]
    k = nt.nodes.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = strength
    nt.links.new(acc, k.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    nt.links.new(k.outputs["Value"], mix.inputs["Factor"])
    if base_link:
        nt.links.new(base_link.from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = b.inputs["Base Color"].default_value
    mix.inputs[7].default_value = (*color, 1.0)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])


def cloth_material(name, color, rough=0.85, sheen=0.4, logo=None):
    """Fabric. logo = dict(empty=Object, color=(r,g,b)) projects the GS logo."""
    mat = principled(name, color, rough=rough, sheen=sheen, spec=0.3)
    nt = mat.node_tree
    b = _bsdf(mat)
    # fabric micro texture
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 220.0
    noise.inputs["Detail"].default_value = 4.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if logo:
        _add_logo(mat, logo["empty"], logo["color"], (*color, 1.0))
    return mat


def _add_logo(mat, empty, logo_color, base_rgba):
    nt = mat.node_tree
    b = _bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.object = empty
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.5, 0.5, 0.0)
    mp.inputs["Scale"].default_value = (0.5, 0.5, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(LOGO_PATH, check_existing=True)
    img.extension = "CLIP"
    nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
    # only the front: local Z of the empty (points towards the camera) > 0
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    front = nt.nodes.new("ShaderNodeMath")
    front.operation = "GREATER_THAN"
    front.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs["Z"], front.inputs[0])
    mask = nt.nodes.new("ShaderNodeMath")
    mask.operation = "MULTIPLY"
    nt.links.new(img.outputs["Alpha"], mask.inputs[0])
    nt.links.new(front.outputs["Value"], mask.inputs[1])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(mask.outputs["Value"], mix.inputs["Factor"])
    # existing base colour (may already be linked)
    mix.inputs[6].default_value = base_rgba
    mix.inputs[7].default_value = (*logo_color, 1.0)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    # print is a bit smoother than the fabric
    rmix = nt.nodes.new("ShaderNodeMath")
    rmix.operation = "MULTIPLY_ADD"
    rmix.inputs[1].default_value = -0.35
    rmix.inputs[2].default_value = b.inputs["Roughness"].default_value
    nt.links.new(mask.outputs["Value"], rmix.inputs[0])
    nt.links.new(rmix.outputs["Value"], b.inputs["Roughness"])


def eye_material(name, iris, iris_dark):
    """Procedural eye on a unit sphere looking down local -Y."""
    mat = principled(name, (0.95, 0.95, 0.95), rough=0.08, coat=1.0, spec=0.6)
    nt = mat.node_tree
    b = _bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    # d = sqrt(x^2 + z^2) + (y > 0)
    vx = nt.nodes.new("ShaderNodeMath"); vx.operation = "MULTIPLY"
    nt.links.new(sep.outputs["X"], vx.inputs[0]); nt.links.new(sep.outputs["X"], vx.inputs[1])
    vz = nt.nodes.new("ShaderNodeMath"); vz.operation = "MULTIPLY"
    nt.links.new(sep.outputs["Z"], vz.inputs[0]); nt.links.new(sep.outputs["Z"], vz.inputs[1])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(vx.outputs[0], add.inputs[0]); nt.links.new(vz.outputs[0], add.inputs[1])
    sq = nt.nodes.new("ShaderNodeMath"); sq.operation = "SQRT"
    nt.links.new(add.outputs[0], sq.inputs[0])
    back = nt.nodes.new("ShaderNodeMath"); back.operation = "GREATER_THAN"
    back.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs["Y"], back.inputs[0])
    d = nt.nodes.new("ShaderNodeMath"); d.operation = "ADD"
    nt.links.new(sq.outputs[0], d.inputs[0]); nt.links.new(back.outputs[0], d.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    stops = [
        (0.00, (0.01, 0.01, 0.01)),
        (0.22, (0.01, 0.01, 0.01)),
        (0.25, tuple(c * 0.6 for c in iris_dark)),
        (0.34, iris),
        (0.46, iris_dark),
        (0.51, (0.08, 0.09, 0.1)),
        (0.54, (0.93, 0.92, 0.9)),
        (1.00, (0.97, 0.96, 0.95)),
    ]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, colr in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*colr, 1)
    nt.links.new(d.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return mat


# --------------------------------------------------------------------------
# Sculpt helpers: many simple shapes fused into one smooth organic mesh
# --------------------------------------------------------------------------

def fuse(name, col, parts, voxel=0.004, smooth_iter=10, smooth_factor=0.6, mat=None):
    """Union `parts` into one watertight mesh (voxel remesh) and soften the
    joins, so the result reads like one sculpted form instead of glued balls.
    The part objects are removed."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for ob in parts:
        ev = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=False, depsgraph=dg)
        me.transform(ob.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    for ob in parts:
        data = ob.data
        bpy.data.objects.remove(ob)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)
    raw = mesh_from_bm(name + "_raw", bm, col)
    rm = raw.modifiers.new("Remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = voxel
    rm.adaptivity = 0.0
    if smooth_iter:
        sm = raw.modifiers.new("Smooth", "SMOOTH")
        sm.factor = smooth_factor
        sm.iterations = smooth_iter
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(raw.evaluated_get(dg), depsgraph=dg)
    me.name = name
    old = raw.data
    bpy.data.objects.remove(raw)
    bpy.data.meshes.remove(old)
    obj = bpy.data.objects.new(name, me)
    link(obj, col)
    me.shade_smooth()
    if mat:
        set_mat(obj, mat)
    return obj


def shell(name, col, center, radius, keep, thickness, rot=(0, 0, 0), scale=(1, 1, 1)):
    """Part of a sphere surface with thickness (eyelids). keep(v) -> bool on unit-sphere coords."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    cut = [v for v in bm.verts if not keep(v.co)]
    bmesh.ops.delete(bm, geom=cut, context="VERTS")
    obj = mesh_from_bm(name, bm, col)
    obj.location = center
    obj.scale = Vector(scale) * radius
    obj.rotation_euler = [math.radians(a) for a in rot]
    sol = obj.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = thickness / radius
    sol.offset = 1.0
    sol.use_even_offset = True
    return obj


def front_hit(objs, x, z, y0=-3.0):
    """Frontmost surface point (smallest y) among objs along a ray from the front."""
    best = None
    for ob in objs:
        loc, nrm = surface_hit(ob, (x, y0, z), (0, 1, 0))
        if loc is not None and (best is None or loc.y < best[0].y):
            best = (loc, nrm)
    return best if best else (None, None)


def wrinkle(obj, strength=0.004, size=0.05, seed_name="Wrinkles"):
    tex = bpy.data.textures.get(seed_name) or bpy.data.textures.new(seed_name, "CLOUDS")
    tex.noise_scale = size
    tex.noise_depth = 2
    d = obj.modifiers.new("Wrinkles", "DISPLACE")
    d.texture = tex
    d.texture_coords = "GLOBAL"
    d.strength = strength
    d.mid_level = 0.5
    return d


# --------------------------------------------------------------------------
# Character parameters
# --------------------------------------------------------------------------

DEFAULTS = dict(
    name="Character",
    height=1.0,            # body length below the neck
    slim=1.0,              # <1 thinner limbs/torso
    head_scale=1.0,
    skin=(0.80, 0.47, 0.37),
    eye_iris=(0.30, 0.17, 0.08),
    eye_iris_dark=(0.12, 0.06, 0.03),
    eye_size=1.0,
    brow_color=(0.10, 0.06, 0.04),
    brow_thickness=1.0,
    hair=None,             # None = bald
    face_length=1.0,       # >1 longer face
    nose_size=1.0,
    ear_size=1.0,
    hand_size=1.0,
    outfit="hoodie",
    pants=(0.10, 0.13, 0.20),
    shoes=(0.85, 0.84, 0.82),
    soles=(0.20, 0.32, 0.55),
)

OUTFITS = {
    # company clothing, shared by every character
    "tshirt": dict(color=(0.025, 0.025, 0.028), logo=(0.95, 0.95, 0.95), logo_size=0.075, logo_x=0.0),
    "hoodie": dict(color=(0.075, 0.077, 0.088), logo=(0.92, 0.92, 0.90), logo_size=0.095, logo_x=0.0),
    "shirt": dict(color=(0.92, 0.92, 0.91), logo=(0.02, 0.02, 0.02), logo_size=0.030, logo_x=0.075),
}


# --------------------------------------------------------------------------
# Character builder
# --------------------------------------------------------------------------

class Character:
    def __init__(self, **params):
        p = dict(DEFAULTS)
        p.update(params)
        self.p = p
        self.root_col = collection(p["name"])
        self.col_body = collection(p["name"] + "_Body", self.root_col)
        self.col_face = collection(p["name"] + "_Face", self.root_col)
        self.col_outfit = collection(p["name"] + "_Outfit_" + p["outfit"], self.root_col)
        self.col_tmp = collection(p["name"] + "_tmp", self.root_col)
        self.root = bpy.data.objects.new(p["name"] + "_Root", None)
        self.root.empty_display_type = "PLAIN_AXES"
        link(self.root, self.root_col)
        self.objects = []
        self._materials()

    # -- materials ---------------------------------------------------------
    def _materials(self):
        p = self.p
        sk = p["skin"]
        self.m_skin = skin_material(p["name"] + "_Skin", sk)
        self.m_skin_warm = skin_material(p["name"] + "_SkinWarm", (min(1, sk[0] * 1.03), sk[1] * 0.85, sk[2] * 0.85))
        self.m_eye = eye_material(p["name"] + "_Eye", p["eye_iris"], p["eye_iris_dark"])
        self.m_brow = principled(p["name"] + "_Brow", p["brow_color"], rough=0.85, sheen=0.6)
        self.m_mouth = principled(p["name"] + "_Mouth", (0.30, 0.09, 0.08), rough=0.5)
        self.m_pants = cloth_material(p["name"] + "_Pants", p["pants"], rough=0.85, sheen=0.3)
        self.m_shoe = principled(p["name"] + "_Shoe", p["shoes"], rough=0.55, sheen=0.2)
        self.m_sole = principled(p["name"] + "_Sole", p["soles"], rough=0.45)
        self.m_lace = principled(p["name"] + "_Lace", (0.95, 0.95, 0.95), rough=0.7)

    def add(self, obj):
        self.objects.append(obj)
        if obj.parent is None:
            obj.parent = self.root
        return obj

    # -- proportions -------------------------------------------------------
    def dims(self):
        p = self.p
        s, h = p["slim"], p["height"]
        d = dict(
            ankle=0.09 * h,
            knee=0.38 * h,
            crotch=0.62 * h,
            waist=0.78 * h,
            shoulder=1.06 * h,
            torso_rx=0.155 * (0.6 + 0.4 * s),
            torso_ry=0.105 * (0.6 + 0.4 * s),
            leg_x=0.068 * (0.7 + 0.3 * s),
            leg_r=0.064 * s,
            arm_r=0.033 * s,
        )
        d["neck_top"] = d["shoulder"] + 0.10
        d["head_c"] = Vector((0, 0, d["neck_top"] + 0.228 * p["head_scale"] * p["face_length"]))
        return d

    def H(self, x, y, z):
        """Head-local offset -> world position."""
        hs = self.p["head_scale"]
        return self.dims()["head_c"] + Vector((x, y, z)) * hs

    # -- build -------------------------------------------------------------
    def build(self):
        self.build_head()
        self.build_face()
        self.build_body()
        self.build_outfit()
        if not self.col_tmp.objects:
            bpy.data.collections.remove(self.col_tmp)
        return self

    def build_head(self):
        p = self.p
        hs = p["head_scale"]
        fl = p["face_length"]
        ns = p["nose_size"]
        es = p["ear_size"]
        t = self.col_tmp
        H = self.H
        parts = []
        E = lambda n, c, r, rot=(0, 0, 0): parts.append(
            ellipsoid(n, t, c, Vector(r) * hs, rot=rot, sub=2, segs=32, rings=20))
        # skull and face masses (round, full lower face like the style reference)
        E("cranium", H(0, 0.018, 0.040), (0.184, 0.188, 0.192))
        E("face", H(0, -0.028, -0.058 * fl), (0.178, 0.164, 0.150 * fl))
        E("jaw", H(0, -0.064, -0.138 * fl), (0.112, 0.092, 0.074))
        for sd in (-1, 1):
            # soft cheek fullness, kept mostly inside the face mass
            E(f"cheek{sd}", H(sd * 0.090, -0.080, -0.060 * fl), (0.078, 0.070, 0.070))
        # nose: bridge + big round tip + wings
        parts.append(capsule("bridge", t, H(0, -0.150, 0.050), H(0, -0.198, -0.020 * fl), 0.022 * hs * ns))
        E("nosetip", H(0, -0.212, -0.040 * fl), (0.046 * ns, 0.044 * ns, 0.048 * ns), rot=(-12, 0, 0))
        for sd in (-1, 1):
            E(f"ala{sd}", H(sd * 0.036 * ns, -0.180, -0.058 * fl), (0.025 * ns, 0.024 * ns, 0.022 * ns))
        # neck
        d = self.dims()
        parts.append(capsule("neck", t, Vector((0, 0.015, d["shoulder"] - 0.05)), H(0, 0.02, -0.11),
                             0.060 * (0.7 + 0.3 * p["slim"])))
        # ears: thin disc + thick rim + lobe, rooted into the head
        for sd in (-1, 1):
            ec = H(sd * 0.198, 0.025, -0.010)
            yaw = sd * 38
            parts.append(ellipsoid(f"earroot{sd}", t, H(sd * 0.160, 0.030, -0.020),
                                   Vector((0.040, 0.040, 0.050)) * hs * es, sub=2))
            disc = ellipsoid(f"ear{sd}", t, ec, Vector((0.014, 0.050, 0.070)) * hs * es, rot=(0, sd * -8, yaw), sub=2)
            parts.append(disc)
            rim = torus(f"earrim{sd}", t, (0, 0, 0), 1.0, 0.20)
            r_ear = disc.rotation_euler.to_matrix().to_4x4()
            rim.matrix_world = (Matrix.Translation(ec + Vector((sd * 0.006, 0, 0)) * hs) @ r_ear
                                @ Matrix.Rotation(math.radians(90), 4, "Y")
                                @ Matrix.Diagonal((0.066 * hs * es, 0.046 * hs * es, 0.075 * hs * es, 1.0)))
            parts.append(rim)
            parts.append(ellipsoid(f"lobe{sd}", t, ec + Vector((0, 0.004, -0.058)) * hs * es,
                                   Vector((0.016, 0.026, 0.024)) * hs * es, rot=(0, 0, yaw), sub=2))
        self._head_parts = parts
        bpy.context.view_layer.update()
        # eye sockets: place eyes relative to the face surface, add lids
        er = 0.060 * hs * p["eye_size"]
        self.er = er
        eye_z = H(0, 0, 0.030).z
        self.eye_centers = {}
        lid_parts = []
        for sd in (-1, 1):
            x = sd * 0.080 * hs
            loc, nrm = front_hit([pp for pp in parts if pp.name.startswith(("cranium", "face", "brow", "cheek"))], x, eye_z)
            cen = Vector((x, loc.y + er * 0.42, eye_z))
            self.eye_centers[sd] = cen
            yaw = sd * -8
            # upper lid covers the top of the eye (relaxed look), lower lid a thin rim
            lid_parts.append(shell(f"lidU{sd}", t, cen, er * 1.04,
                                   lambda v: v.z > p.get("lid_open", 0.66) and v.y < 0.4,
                                   er * 0.20, rot=(-2, 0, yaw)))
            lid_parts.append(shell(f"lidL{sd}", t, cen, er * 1.03,
                                   lambda v: v.z < -0.70 and v.y < 0.3, er * 0.12, rot=(4, 0, yaw)))
        # rosy cheeks, nose and ears on a head-only copy of the skin material
        self.m_head_skin = skin_material(p["name"] + "_HeadSkin", p["skin"])
        blush = (1.0, 0.62, 0.62)
        add_blush(self.m_head_skin, [
            (H(-0.105, -0.13, -0.065), 0.075 * hs), (H(0.105, -0.13, -0.065), 0.075 * hs),
            (H(0, -0.215, -0.040), 0.06 * hs * ns),
            (H(-0.21, 0.02, -0.01), 0.09 * hs * es), (H(0.21, 0.02, -0.01), 0.09 * hs * es),
        ], blush, strength=p.get("blush", 0.7))
        self.head = self.add(fuse(p["name"] + "_Head", self.col_body, parts + lid_parts,
                                  voxel=0.0028 * hs, smooth_iter=20, smooth_factor=0.7, mat=self.m_head_skin))

    def _on_face(self, x, z, inset=0.0):
        loc, nrm = surface_hit(self.head, (x, -3.0, z), (0, 1, 0))
        if loc is None:
            raise RuntimeError(f"face ray missed at {x}, {z}")
        return loc - nrm * inset, nrm

    def build_face(self):
        p = self.p
        hs = p["head_scale"]
        er = self.er
        H = self.H
        bpy.context.view_layer.update()
        for sd in (-1, 1):
            tag = "L" if sd > 0 else "R"
            cen = self.eye_centers[sd]
            eye = ellipsoid(f"{p['name']}_Eye_{tag}", self.col_face, cen, (er, er, er),
                            rot=(0, 0, sd * -6), mat=self.m_eye, sub=2, segs=32, rings=24)
            self.add(eye)
            # thick cartoon eyebrow following the brow ridge
            bt = p["brow_thickness"]
            pts = []
            for k, (tt, dz) in enumerate(((-1.0, -0.010), (-0.45, 0.008), (0.25, 0.014), (1.0, -0.004))):
                x = cen.x + sd * tt * 0.052 * hs
                z = cen.z + er + 0.034 * hs + dz * hs
                loc, nrm = self._on_face(x, z)
                rad = (0.016, 0.015, 0.012, 0.007)[k] * hs * bt
                pts.append(((loc - nrm * rad * 0.35), rad))
            brow = tube(f"{p['name']}_Brow_{tag}", self.col_face, pts, mat=self.m_brow)
            brow.data.bevel_resolution = 6
            brow.scale = (1, 1, 1)
            self.add(brow)
        # mouth: small closed smile tucked under the nose
        fl = p["face_length"]
        mz = H(0, 0, -0.118 * fl).z
        pts = []
        for tt in (-1.12, -1.0, -0.55, 0.0, 0.55, 1.0, 1.12):
            x = tt * 0.056 * hs
            z = mz + 0.012 * hs * tt * tt + 0.010 * hs * max(0.0, abs(tt) - 0.9) / 0.22
            loc, nrm = self._on_face(x, z)
            pts.append((loc - nrm * 0.003 * hs, 0.0055 * hs * max(0.35, 1 - 0.5 * abs(tt))))
        self.add(tube(p["name"] + "_Mouth", self.col_face, pts, mat=self.m_mouth))

    # -- body ----------------------------------------------------------------
    def arm_points(self, side):
        d = self.dims()
        rx = d["torso_rx"]
        sh = Vector((side * (rx - 0.025), 0.0, d["shoulder"] - 0.035))
        el = Vector((side * (rx + 0.030), 0.030, d["shoulder"] - 0.290))
        wr = Vector((side * (rx + 0.045), 0.000, d["shoulder"] - 0.530 * self.p["height"] ** 0.3))
        return sh, el, wr

    def build_body(self):
        p, d = self.p, self.dims()
        for side in (-1, 1):
            self.build_arm(side)
        self.build_legs()
        for side in (-1, 1):
            self.build_shoe(side)

    def build_arm(self, side):
        p, d = self.p, self.dims()
        tag = "L" if side > 0 else "R"
        t = self.col_tmp
        hz = 1.0 * p["hand_size"]
        sh, el, wr = self.arm_points(side)
        parts = [tube("arm", t, [(sh.lerp(el, 0.25), d["arm_r"] * 1.05), (el, d["arm_r"] * 0.95),
                                 (wr, d["arm_r"] * 0.80)])]
        inward = Vector((-side, 0, 0))
        palm_c = wr + Vector((0, -0.004, -0.052)) * hz
        parts.append(ellipsoid("palm", t, palm_c, Vector((0.023, 0.042, 0.050)) * hz, rot=(0, side * 6, 0), sub=2))
        for i, fy in enumerate((-0.026, -0.009, 0.008, 0.024)):
            ln = (0.040, 0.046, 0.043, 0.034)[i] * hz
            r = 0.0118 * hz
            base = palm_c + Vector((0, fy * hz, -0.036 * hz))
            mid = base + Vector((0, -0.002, -ln * 0.55)) + inward * 0.004 * hz
            tip = mid + Vector((0, -0.002, -ln * 0.45)) + inward * 0.014 * hz
            parts.append(capsule("f1", t, base, mid, r))
            parts.append(capsule("f2", t, mid, tip, r * 0.95))
        tb = palm_c + Vector((0, -0.032, 0.000)) * hz + inward * 0.006 * hz
        tm = tb + Vector((0, -0.020, -0.022)) * hz + inward * 0.006 * hz
        tt = tm + Vector((0, -0.006, -0.024)) * hz + inward * 0.010 * hz
        parts.append(capsule("t1", t, tb, tm, 0.0135 * hz))
        parts.append(capsule("t2", t, tm, tt, 0.0125 * hz))
        self.add(fuse(f"{p['name']}_Arm_{tag}", self.col_body, parts, voxel=0.0022, smooth_iter=6,
                      mat=self.m_skin))

    def build_legs(self):
        p, d = self.p, self.dims()
        t = self.col_tmp
        s = p["slim"]
        parts = [loft("hips", t, [
            (d["crotch"] - 0.03, 0.06, 0.06, 0, 0.0),
            (d["crotch"] + 0.03, d["leg_x"] + d["leg_r"] * 0.95, d["torso_ry"] * 0.95, 0, 0.005),
            (d["waist"] - 0.02, d["torso_rx"] * 0.95, d["torso_ry"] * 1.0, 0, 0.0),
            (d["waist"] + 0.10, d["torso_rx"] * 0.92, d["torso_ry"] * 0.95, 0, 0.0),
        ], power=2.4, sub=2)]
        for side in (-1, 1):
            lx = side * d["leg_x"]
            parts.append(tube("leg", t, [
                (Vector((lx, 0.0, d["crotch"] + 0.03)), d["leg_r"] * 1.12),
                (Vector((lx * 1.02, -0.008, d["knee"])), d["leg_r"] * 0.92),
                (Vector((lx * 1.04, 0.0, d["ankle"] + 0.035)), d["leg_r"] * 0.98),
            ]))
        pants = self.add(fuse(p["name"] + "_Pants", self.col_body, parts, voxel=0.003, smooth_iter=8,
                              mat=self.m_pants))
        wrinkle(pants, 0.004, 0.035, p["name"] + "_PantsWrinkles")
        # rolled-up cuffs
        for side in (-1, 1):
            lx = side * d["leg_x"] * 1.04
            self.add(torus(f"{p['name']}_Cuff_{side}", self.col_body, (lx, 0.0, d["ankle"] + 0.040),
                           d["leg_r"] * 1.02, 0.016, scale=(1, 1, 1.3), mat=self.m_pants))

    def build_shoe(self, side):
        p, d = self.p, self.dims()
        tag = "L" if side > 0 else "R"
        t = self.col_tmp
        lx = side * d["leg_x"] * 1.04
        f = 1.0
        parts = [
            ellipsoid("body", t, (lx, -0.030, 0.060), (0.058, 0.135, 0.050), sub=2),
            ellipsoid("toe", t, (lx + side * 0.004, -0.115, 0.050), (0.056, 0.070, 0.040), sub=2),
            ellipsoid("heel", t, (lx, 0.055, 0.070), (0.052, 0.055, 0.060), sub=2),
            ellipsoid("tongue", t, (lx, -0.030, 0.105), (0.044, 0.065, 0.035), rot=(-20, 0, 0), sub=2),
            torus("collar", t, (lx, 0.025, 0.125), 0.046, 0.015, scale=(1, 1.2, 1), rot=(8, 0, 0)),
        ]
        self.add(fuse(f"{p['name']}_Shoe_{tag}", self.col_body, parts, voxel=0.003, smooth_iter=6, mat=self.m_shoe))
        self.add(rounded_box(f"{p['name']}_Sole_{tag}", self.col_body, (lx + side * 0.003, -0.032, 0.020),
                             (0.124, 0.300, 0.040), bevel=0.6, mat=self.m_sole))
        for k in range(3):
            y = -0.085 + k * 0.026
            z = 0.098 + k * 0.012
            self.add(tube(f"{p['name']}_Lace{k}_{tag}", self.col_body,
                          [((lx - 0.030, y, z - 0.004), 0.0055), ((lx, y - 0.006, z + 0.008), 0.0055),
                           ((lx + 0.030, y, z - 0.004), 0.0055)], mat=self.m_lace))

    # -- outfits -----------------------------------------------------------
    def logo_empty(self, size, x=0.0, z=None):
        d = self.dims()
        e = bpy.data.objects.new(self.p["name"] + "_LogoProjector", None)
        e.empty_display_type = "PLAIN_AXES"
        e.location = (x, 0.0, z if z is not None else d["shoulder"] - 0.20)
        e.rotation_euler = (math.radians(90), 0, 0)
        e.scale = (size, size * 0.6, size)
        link(e, self.col_outfit)
        return self.add(e)

    def build_outfit(self):
        getattr(self, "outfit_" + self.p["outfit"])()

    def _torso_parts(self, bottom, sleeve_len=1.0, sleeve_mul=1.0):
        d = self.dims()
        t = self.col_tmp
        rx, ry, sh = d["torso_rx"], d["torso_ry"], d["shoulder"]
        parts = [loft("torso", t, [
            (bottom, rx * 1.00, ry * 1.05, 0, 0.0),
            (bottom + 0.08, rx * 0.97, ry * 1.02, 0, 0.0),
            ((bottom + sh) / 2, rx * 0.98, ry * 1.02, 0, -0.004),
            (sh - 0.10, rx * 1.04, ry * 1.06, 0, -0.008),
            (sh - 0.04, rx * 1.02, ry * 1.00, 0, -0.002),
            (sh, rx * 0.86, ry * 0.86, 0, 0.002),
            (sh + 0.025, rx * 0.55, ry * 0.62, 0, 0.006),
            (sh + 0.035, 0.05, 0.05, 0, 0.006),
        ], power=2.4, sub=2)]
        for side in (-1, 1):
            s0, el, wr = self.arm_points(side)
            start = s0 + Vector((-side * 0.03, 0, -0.01))
            ar = d["arm_r"]
            if sleeve_len >= 0.99:
                end = wr + Vector((0, 0, 0.040))
                pts = [(start, ar * 1.55), (s0.lerp(el, 0.3), ar * 1.60), (el, ar * 1.42), (end, ar * 1.32)]
            else:
                end = s0.lerp(el, sleeve_len)
                pts = [(start, ar * 1.6), (s0.lerp(el, sleeve_len * 0.5), ar * 1.7), (end, ar * 1.62)]
            parts.append(tube("sleeve", t, [(c, r * sleeve_mul) for c, r in pts]))
            self._sleeve_end = getattr(self, "_sleeve_end", {})
            self._sleeve_end[side] = (end, (pts[-2][0] - end).normalized())
        return parts

    def outfit_hoodie(self):
        p = self.p
        o = OUTFITS["hoodie"]
        d = self.dims()
        t = self.col_tmp
        e = self.logo_empty(o["logo_size"], o["logo_x"], d["shoulder"] - 0.17)
        m = cloth_material(p["name"] + "_Hoodie", o["color"], rough=0.92, sheen=0.6,
                           logo=dict(empty=e, color=o["logo"]))
        m_rib = cloth_material(p["name"] + "_HoodieRib", tuple(c * 0.85 for c in o["color"]), rough=0.95)
        parts = self._torso_parts(d["waist"] - 0.07)
        # hood: thick roll around the neck and a soft mass lying on the back
        parts.append(torus("hoodroll", t, (0, 0.012, d["shoulder"] + 0.028), 0.070, 0.030,
                           scale=(1.08, 1.15, 1.0), rot=(-14, 0, 0)))
        parts.append(ellipsoid("hoodback", t, (0, 0.085, d["shoulder"] + 0.015), (0.115, 0.048, 0.105),
                               rot=(12, 0, 0)))
        hoodie = self.add(fuse(p["name"] + "_Hoodie", self.col_outfit, parts, voxel=0.003, smooth_iter=10, mat=m))
        wrinkle(hoodie, 0.005, 0.045, p["name"] + "_HoodieWrinkles")
        # rib band and cuffs
        self.add(torus(p["name"] + "_HoodieBand", self.col_outfit, (0, 0, d["waist"] - 0.065),
                       1.0, 0.20, scale=(d["torso_rx"] * 0.96, d["torso_ry"] * 1.0, 0.11), mat=m_rib))
        for side in (-1, 1):
            end, axis = self._sleeve_end[side]
            cf = torus(f"{p['name']}_Cuff_{side}", self.col_outfit, end, d["arm_r"] * 1.15, 0.014, mat=m_rib)
            cf.rotation_mode = "QUATERNION"
            cf.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(axis)
            self.add(cf)
        # drawstrings with metal tips
        m_tip = principled(p["name"] + "_Aglet", (0.35, 0.33, 0.3), rough=0.3)
        _bsdf(m_tip).inputs["Metallic"].default_value = 1.0
        for side in (-1, 1):
            x = side * 0.036
            top = Vector((x, -0.080, d["shoulder"] + 0.030))
            bot = Vector((x + side * 0.004, -d["torso_ry"] * 1.10, d["shoulder"] - 0.19))
            mid = top.lerp(bot, 0.5) + Vector((0, -0.010, 0))
            self.add(tube(f"{p['name']}_String_{side}", self.col_outfit,
                          [(top, 0.0050), (mid, 0.0050), (bot, 0.0050)], mat=m_rib))
            self.add(capsule(f"{p['name']}_Tip_{side}", self.col_outfit,
                             bot, bot + Vector((0, 0.002, -0.028)), 0.0062, mat=m_tip))

    def outfit_tshirt(self):
        p = self.p
        o = OUTFITS["tshirt"]
        d = self.dims()
        e = self.logo_empty(o["logo_size"], o["logo_x"], d["shoulder"] - 0.13)
        m = cloth_material(p["name"] + "_Tshirt", o["color"], rough=0.85, sheen=0.4,
                           logo=dict(empty=e, color=o["logo"]))
        shirt = self.add(fuse(p["name"] + "_Tshirt", self.col_outfit,
                              self._torso_parts(d["waist"] - 0.06, sleeve_len=0.38), voxel=0.003,
                              smooth_iter=10, mat=m))
        wrinkle(shirt, 0.004, 0.05, p["name"] + "_ShirtWrinkles")
        self.add(torus(p["name"] + "_Neckline", self.col_outfit, (0, 0.004, d["shoulder"] + 0.022),
                       0.058, 0.009, scale=(1.05, 1.12, 1.0), rot=(-10, 0, 0), mat=m))

    def outfit_shirt(self):
        p = self.p
        o = OUTFITS["shirt"]
        d = self.dims()
        t = self.col_tmp
        # small logo on the viewer's right side of the chest
        e = self.logo_empty(o["logo_size"], o["logo_x"], d["shoulder"] - 0.09)
        m = cloth_material(p["name"] + "_Shirt", o["color"], rough=0.7, sheen=0.2,
                           logo=dict(empty=e, color=o["logo"]))
        parts = self._torso_parts(d["waist"] - 0.06, sleeve_len=0.45, sleeve_mul=1.05)
        shirt = self.add(fuse(p["name"] + "_Shirt", self.col_outfit, parts, voxel=0.003, smooth_iter=10, mat=m))
        wrinkle(shirt, 0.004, 0.05, p["name"] + "_ShirtWrinkles")
        # rolled sleeve cuffs
        for side in (-1, 1):
            end, axis = self._sleeve_end[side]
            cf = torus(f"{p['name']}_SleeveRoll_{side}", self.col_outfit, end, d["arm_r"] * 1.6, 0.012, mat=m)
            cf.rotation_mode = "QUATERNION"
            cf.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(axis)
            self.add(cf)
        # collar: stand band + two pointed flaps
        self.add(torus(p["name"] + "_CollarBand", self.col_outfit, (0, 0.006, d["shoulder"] + 0.030),
                       0.060, 0.012, scale=(1.05, 1.12, 1.4), rot=(-12, 0, 0), mat=m))
        for side in (-1, 1):
            self.add(rounded_box(f"{p['name']}_Collar_{side}", self.col_outfit,
                                 (side * 0.040, -0.062, d["shoulder"] + 0.012), (0.055, 0.010, 0.040),
                                 bevel=0.6, rot=(-25, side * 12, side * -40), mat=m))
        m_btn = principled(p["name"] + "_Button", (0.85, 0.85, 0.82), rough=0.3)
        for k in range(4):
            z = d["shoulder"] - 0.03 - k * 0.075
            self.add(ellipsoid(f"{p['name']}_Button{k}", self.col_outfit,
                               (0, -d["torso_ry"] * 1.04 - 0.002, z), (0.007, 0.003, 0.007), mat=m_btn, sub=1))


# --------------------------------------------------------------------------
# Stage: lights, backdrop, cameras, render settings
# --------------------------------------------------------------------------

def setup_stage(bg=(0.13, 0.33, 0.36)):
    scene = bpy.context.scene
    col = collection("Stage")
    # world
    world = bpy.data.worlds.new("World")
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bgn = world.node_tree.nodes.get("Background")
    if bgn is None:
        bgn = world.node_tree.nodes.new("ShaderNodeBackground")
        out = world.node_tree.nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bgn.outputs[0], out.inputs[0])
    bgn.inputs[0].default_value = (*bg, 1)
    bgn.inputs[1].default_value = 0.35

    # curved backdrop (floor + wall in one piece)
    bm = bmesh.new()
    # simple L-profile with a rounded corner: y from -6 to 2.5, then up
    pts = [(-6.0, 0.0)]
    R = 1.2
    for i in range(17):
        a = math.pi / 2 * i / 16
        pts.append((2.5 - R + R * math.sin(a), R - R * math.cos(a)))
    pts.append((2.5, 6.0))
    rows = []
    for x in (-6.0, 6.0):
        rows.append([bm.verts.new((x, y, z)) for (y, z) in pts])
    for i in range(len(pts) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    bd = mesh_from_bm("Backdrop", bm, col)
    bd.data.shade_smooth()
    m_bd = principled("Backdrop", bg, rough=0.9, spec=0.2)
    set_mat(bd, m_bd)

    def area(name, loc, target, energy, size, color=(1, 1, 1)):
        li = bpy.data.lights.new(name, "AREA")
        li.energy = energy
        li.size = size
        li.color = color
        ob = bpy.data.objects.new(name, li)
        ob.location = loc
        direction = Vector(target) - Vector(loc)
        ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link(ob, col)
        return ob

    area("Key", (-1.8, -2.6, 2.4), (0, 0, 1.2), 160, 1.8, (1.0, 0.95, 0.88))
    area("Fill", (2.4, -2.2, 1.4), (0, 0, 1.1), 45, 3.0, (0.85, 0.93, 1.0))
    area("Rim", (1.0, 1.2, 2.4), (0, 0, 1.4), 110, 1.0, (0.95, 0.98, 1.0))
    area("RimL", (-1.2, 1.1, 2.0), (0, 0, 1.3), 70, 1.0, (0.95, 0.98, 1.0))
    return col


def camera(name, loc, target, lens=50, col=None):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    ob = bpy.data.objects.new(name, cam)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    link(ob, col or bpy.context.scene.collection)
    return ob


def render_settings(res=(900, 1600), samples=64):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.35
    for look in ("AgX - Punchy", "AgX - Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            pass
    scene.render.image_settings.file_format = "PNG"


def render_to(cam, path, res=None):
    scene = bpy.context.scene
    scene.camera = cam
    if res:
        scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

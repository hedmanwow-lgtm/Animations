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
                 bpy.data.lights, bpy.data.cameras, bpy.data.images, bpy.data.worlds):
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
# Character parameters
# --------------------------------------------------------------------------

DEFAULTS = dict(
    name="Character",
    height=1.0,            # overall scale of the body below the head
    slim=1.0,              # <1 thinner limbs/torso
    head_scale=1.0,
    skin=(0.80, 0.55, 0.43),
    skin_shadow=(0.70, 0.42, 0.33),
    eye_iris=(0.40, 0.55, 0.65),
    eye_iris_dark=(0.20, 0.30, 0.38),
    brow_color=(0.35, 0.25, 0.18),
    hair=None,             # None = bald
    face_length=1.0,       # >1 longer face
    nose_size=1.0,
    ear_size=1.0,
    outfit="hoodie",
    pants=(0.12, 0.15, 0.22),
    shoes=(0.18, 0.18, 0.2),
    soles=(0.92, 0.92, 0.9),
)

OUTFITS = {
    # company clothing, shared by every character
    "tshirt": dict(color=(0.025, 0.025, 0.028), logo=(0.95, 0.95, 0.95), logo_size=0.085, logo_x=0.0),
    "hoodie": dict(color=(0.075, 0.077, 0.088), logo=(0.92, 0.92, 0.90), logo_size=0.11, logo_x=0.0),
    "shirt": dict(color=(0.92, 0.92, 0.91), logo=(0.02, 0.02, 0.02), logo_size=0.035, logo_x=0.085),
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
        self.root = bpy.data.objects.new(p["name"] + "_Root", None)
        self.root.empty_display_type = "PLAIN_AXES"
        link(self.root, self.root_col)
        self.objects = []
        self._materials()

    # -- materials ---------------------------------------------------------
    def _materials(self):
        p = self.p
        self.m_skin = skin_material(p["name"] + "_Skin", p["skin"])
        sk = p["skin"]
        self.m_skin_warm = skin_material(p["name"] + "_SkinWarm", (min(1, sk[0] * 1.04), sk[1] * 0.86, sk[2] * 0.84))
        self.m_skin_dark = principled(p["name"] + "_SkinShadow", p["skin_shadow"], rough=0.5, sss=0.2)
        self.m_eye = eye_material(p["name"] + "_Eye", p["eye_iris"], p["eye_iris_dark"])
        self.m_brow = principled(p["name"] + "_Brow", p["brow_color"], rough=0.8, sheen=0.5)
        self.m_mouth = principled(p["name"] + "_Mouth", (0.35, 0.12, 0.10), rough=0.4)
        self.m_pants = cloth_material(p["name"] + "_Pants", p["pants"], rough=0.8, sheen=0.2)
        self.m_shoe = principled(p["name"] + "_Shoe", p["shoes"], rough=0.6)
        self.m_sole = principled(p["name"] + "_Sole", p["soles"], rough=0.5)
        self.m_lace = principled(p["name"] + "_Lace", (0.9, 0.9, 0.9), rough=0.7)

    def add(self, obj):
        self.objects.append(obj)
        if obj.parent is None:
            obj.parent = self.root
        return obj

    # -- proportions -------------------------------------------------------
    def dims(self):
        p = self.p
        s = p["slim"]
        h = p["height"]
        d = dict(
            ankle=0.10 * h,
            hip=0.86 * h,
            waist=0.92 * h,
            shoulder=1.30 * h,
            neck_top=1.40 * h,
            shoulder_w=0.165 * (0.85 + 0.15 * s),
            leg_x=0.075 * (0.85 + 0.15 * s),
            leg_r=0.064 * s,
            arm_r=0.037 * s,
            torso_rx=0.17 * s,
            torso_ry=0.105 * s,
        )
        d["head_c"] = Vector((0, 0, d["neck_top"] + 0.20 * p["head_scale"]))
        return d

    # -- build -------------------------------------------------------------
    def build(self):
        self.build_head()
        self.build_face()
        self.build_body()
        self.build_outfit()
        return self

    def build_head(self):
        p, d = self.p, self.dims()
        hs = p["head_scale"]
        fl = p["face_length"]
        c = d["head_c"]
        # profile: (z offset, rx, ry, cy) from chin to crown
        prof = [
            # round, full lower face like the style reference
            (-0.200 * fl, 0.050, 0.050, -0.070),
            (-0.190 * fl, 0.112, 0.092, -0.060),
            (-0.165 * fl, 0.158, 0.132, -0.040),
            (-0.120 * fl, 0.188, 0.160, -0.020),
            (-0.060, 0.200, 0.176, -0.005),
            (0.000, 0.200, 0.182, 0.000),
            (0.060, 0.195, 0.186, 0.004),
            (0.120, 0.183, 0.183, 0.008),
            (0.175, 0.158, 0.163, 0.010),
            (0.215, 0.118, 0.125, 0.012),
            (0.240, 0.068, 0.072, 0.012),
            (0.252, 0.020, 0.020, 0.012),
        ]
        rings = [(c.z + z * hs, rx * hs, ry * hs, 0.0, cy * hs) for (z, rx, ry, cy) in prof]
        self.head = self.add(loft(p["name"] + "_Head", self.col_body, rings, segs=32, mat=self.m_skin))
        # ears
        es = p["ear_size"] * hs
        for side in (-1, 1):
            ex = side * 0.190 * hs
            ear = ellipsoid(f"{p['name']}_Ear_{'L' if side > 0 else 'R'}", self.col_body,
                            (ex + side * 0.030 * es, 0.015, c.z - 0.005 * hs),
                            (0.020 * es, 0.056 * es, 0.080 * es), rot=(0, side * -10, side * 40),
                            mat=self.m_skin_warm)
            self.add(ear)
            # rim (helix) round the outer edge of the ear
            rim = torus(f"{p['name']}_EarRim_{'L' if side > 0 else 'R'}", self.col_body,
                        (0, 0, 0), 1.0, 0.18, mat=self.m_skin_warm)
            r_ear = ear.rotation_euler.to_matrix().to_4x4()
            m = (Matrix.Translation(ear.location + Vector((side * 0.004, 0, 0))) @ r_ear
                 @ Matrix.Rotation(math.radians(90), 4, "Y")
                 @ Matrix.Diagonal((0.074 * es, 0.050 * es, 0.06, 1.0)))
            rim.matrix_world = m
            self.add(rim)
            inner = ellipsoid(f"{p['name']}_EarInner_{'L' if side > 0 else 'R'}", self.col_body,
                              (ex + side * 0.030 * es, 0.0, c.z - 0.010 * hs),
                              (0.012 * es, 0.036 * es, 0.054 * es), rot=(0, side * -10, side * 40),
                              mat=self.m_skin_dark)
            # push inner ear towards the front face of the ear
            inner.location.y -= 0.012 * es
            self.add(inner)
        # neck
        self.add(tube(p["name"] + "_Neck", self.col_body,
                      [((0, 0.0, d["shoulder"] - 0.04), 0.052 * p["slim"] ** 0.5),
                       ((0, 0.005, c.z - 0.12 * hs), 0.050 * p["slim"] ** 0.5)], mat=self.m_skin))

    def _on_face(self, x, z, inset=0.0):
        """Point on the head surface seen from the front, moved inset along -normal."""
        loc, nrm = surface_hit(self.head, (x, -2.0, z), (0, 1, 0))
        if loc is None:
            raise RuntimeError(f"face ray missed at {x}, {z}")
        return loc - nrm * inset, nrm

    def build_face(self):
        p, d = self.p, self.dims()
        hs = p["head_scale"]
        c = d["head_c"]
        bpy.context.view_layer.update()

        # eyes
        er = 0.064 * hs * p.get("eye_size", 1.0)
        eye_z = c.z + 0.030 * hs
        for side in (-1, 1):
            tag = "L" if side > 0 else "R"
            loc, nrm = self._on_face(side * 0.080 * hs, eye_z)
            center = loc + Vector((0, 1, 0)) * er * 0.55
            eye = ellipsoid(f"{p['name']}_Eye_{tag}", self.col_face, center, (er, er, er * 1.08),
                            rot=(0, 0, side * -6), mat=self.m_eye, sub=1)
            self.add(eye)
            # upper eyelid: cap of a slightly bigger sphere
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
            cut = [v for v in bm.verts if v.co.z < 0.30 or v.co.y > 0.55]
            bmesh.ops.delete(bm, geom=cut, context="VERTS")
            lid = mesh_from_bm(f"{p['name']}_Lid_{tag}", bm, self.col_face)
            lid.location = center
            lid.scale = (er * 1.07, er * 1.07, er * 1.12)
            lid.rotation_euler = (math.radians(-8), 0, math.radians(side * -6))
            sol = lid.modifiers.new("Thick", "SOLIDIFY")
            sol.thickness = 0.06
            smooth(lid, 2)
            set_mat(lid, self.m_skin)
            self.add(lid)
            # eyebrow
            bx = side * 0.082 * hs
            pts = []
            for t, dz in ((-1.0, -0.004), (-0.3, 0.010), (0.4, 0.010), (1.0, -0.006)):
                x = bx + side * t * 0.040 * hs
                z = eye_z + 0.078 * hs + dz * hs
                loc2, _ = self._on_face(x, z)
                rr = 0.009 * hs * (1.0 - 0.35 * max(0, side * t * side if side > 0 else -t))
                bt = p.get("brow_thickness", 1.0)
                pts.append(((loc2.x, loc2.y - 0.002, loc2.z), 0.012 * hs * bt))
            pts[0] = (pts[0][0], 0.0135 * hs * p.get("brow_thickness", 1.0))   # inner end thicker
            pts[-1] = (pts[-1][0], 0.007 * hs * p.get("brow_thickness", 1.0))
            if side < 0:
                pass
            brow = tube(f"{p['name']}_Brow_{tag}", self.col_face, pts if side > 0 else pts, mat=self.m_brow)
            brow.data.bevel_resolution = 4
            brow.scale = (1, 1, 1)
            self.add(brow)

        # nose (bulbous)
        ns = p["nose_size"] * hs
        nloc, _ = self._on_face(0.0, c.z - 0.050 * hs)
        # bridge + big round tip, drooping slightly
        self.add(capsule(p["name"] + "_NoseBridge", self.col_face,
                         (0, nloc.y + 0.004, c.z + 0.02 * hs), (0, nloc.y - 0.022 * ns, nloc.z + 0.005),
                         0.020 * ns, mat=self.m_skin))
        self.add(ellipsoid(p["name"] + "_Nose", self.col_face,
                           (0, nloc.y - 0.026 * ns, nloc.z - 0.004 * ns), (0.044 * ns, 0.046 * ns, 0.050 * ns),
                           rot=(-15, 0, 0), mat=self.m_skin_warm))
        for side in (-1, 1):
            self.add(ellipsoid(f"{p['name']}_Nostril_{side}", self.col_face,
                               (side * 0.032 * ns, nloc.y - 0.008 * ns, nloc.z - 0.020 * ns),
                               (0.022 * ns, 0.024 * ns, 0.021 * ns), mat=self.m_skin_warm))

        # mouth: gentle smile
        mz = c.z - 0.128 * hs * p["face_length"]
        pts = []
        for t in (-1.0, -0.5, 0.0, 0.5, 1.0):
            x = t * 0.050 * hs
            z = mz + 0.016 * hs * t * t
            loc3, _ = self._on_face(x, z, inset=0.002)
            pts.append(((loc3.x, loc3.y, loc3.z), 0.0042 * hs * (1 - 0.35 * abs(t))))
        self.add(tube(p["name"] + "_Mouth", self.col_face, pts, mat=self.m_mouth))
        # lower lip hint
        lz = mz - 0.022 * hs
        lp = []
        for t in (-1, 0, 1):
            loc4, _ = self._on_face(t * 0.022 * hs, lz + 0.004 * hs * t * t)
            lp.append(((loc4.x, loc4.y + 0.004, loc4.z), 0.006 * hs * (1 - 0.4 * abs(t))))
        self.add(tube(p["name"] + "_LowerLip", self.col_face, lp, mat=self.m_skin_dark))

    def build_body(self):
        """Arms, hands, legs and shoes (shared by every outfit)."""
        p, d = self.p, self.dims()
        s = p["slim"]
        sw = d["shoulder_w"]
        self.arm_pts = {}
        for side in (-1, 1):
            tag = "L" if side > 0 else "R"
            sh = Vector((side * sw, 0.0, d["shoulder"] - 0.03))
            el = Vector((side * (sw + 0.050), 0.025, d["shoulder"] - 0.28))
            # skin starts below the armpit so it never pokes out of the clothes
            sh_in = sh.lerp(el, 0.3)
            el = Vector((side * (sw + 0.050), 0.025, d["shoulder"] - 0.28))
            wr = Vector((side * (sw + 0.065), -0.005, d["shoulder"] - 0.52))
            self.arm_pts[side] = (sh, el, wr)
            self.add(tube(f"{p['name']}_Arm_{tag}", self.col_body,
                          [(sh_in, d["arm_r"] * 0.9), (el, d["arm_r"] * 0.95), (wr, d["arm_r"] * 0.8)],
                          mat=self.m_skin))
            self.build_hand(side, wr)
        # legs (in trousers)
        for side in (-1, 1):
            tag = "L" if side > 0 else "R"
            lx = side * d["leg_x"]
            self.add(tube(f"{p['name']}_Leg_{tag}", self.col_body,
                          [((lx, 0.0, d["hip"]), d["leg_r"] * 1.15),
                           ((lx, -0.006, d["hip"] * 0.55), d["leg_r"] * 0.95),
                           ((lx, 0.0, d["ankle"] + 0.03), d["leg_r"] * 0.95)],
                          mat=self.m_pants))
            # turned-up hem
            self.add(torus(f"{p['name']}_Hem_{tag}", self.col_body, (lx, 0.0, d["ankle"] + 0.045),
                           d["leg_r"] * 0.95, 0.012, mat=self.m_pants))
            self.build_shoe(side, lx, d)
        # hips / seat
        self.add(loft(p["name"] + "_Hips", self.col_body, [
            (d["hip"] - 0.10, 0.05, 0.05, 0, 0),
            (d["hip"] - 0.06, d["leg_x"] + d["leg_r"] * 0.9, d["torso_ry"] * 0.85, 0, 0.005),
            (d["hip"] + 0.02, d["torso_rx"] * 0.92, d["torso_ry"] * 0.95, 0, 0.005),
            (d["waist"] + 0.05, d["torso_rx"] * 0.9, d["torso_ry"] * 0.9, 0, 0),
        ], power=2.4, mat=self.m_pants))

    def build_hand(self, side, wr):
        p = self.p
        tag = "L" if side > 0 else "R"
        hs = p.get("hand_size", 1.3)
        palm_c = wr + Vector((side * 0.004, -0.004, -0.050)) * hs
        self.add(ellipsoid(f"{p['name']}_Palm_{tag}", self.col_body, palm_c,
                           (0.022 * hs, 0.040 * hs, 0.046 * hs), rot=(0, side * 6, 0), mat=self.m_skin))
        # four fingers, slightly curled inwards
        for i, fy in enumerate((-0.021, -0.007, 0.007, 0.020)):
            ln = (0.044, 0.050, 0.047, 0.038)[i]
            base = palm_c + Vector((side * 0.002, fy, -0.034)) * hs
            tip = base + Vector((side * -0.012, -0.004, -ln)) * hs
            self.add(capsule(f"{p['name']}_Finger{i}_{tag}", self.col_body, base, tip, 0.0125 * hs, mat=self.m_skin))
        # thumb, in front
        tb = palm_c + Vector((side * -0.010, -0.034, -0.004)) * hs
        tt = tb + Vector((side * -0.014, -0.014, -0.036)) * hs
        self.add(capsule(f"{p['name']}_Thumb_{tag}", self.col_body, tb, tt, 0.0115 * hs, mat=self.m_skin))

    def build_shoe(self, side, lx, d):
        p = self.p
        tag = "L" if side > 0 else "R"
        z0 = 0.0
        first = len(self.objects)
        self.add(rounded_box(f"{p['name']}_Sole_{tag}", self.col_body, (lx + side * 0.006, -0.035, z0 + 0.018),
                             (0.105, 0.27, 0.036), bevel=0.5, rot=(0, 0, side * -4), mat=self.m_sole))
        self.add(loft(f"{p['name']}_Shoe_{tag}", self.col_body, [
            (z0 + 0.03, 0.050, 0.130, lx + side * 0.006, -0.035),
            (z0 + 0.070, 0.050, 0.120, lx + side * 0.004, -0.025),
            (z0 + 0.105, 0.044, 0.070, lx, 0.010),
            (z0 + 0.135, 0.040, 0.045, lx, 0.020),
        ], power=2.2, mat=self.m_shoe))
        # toe cap
        self.add(ellipsoid(f"{p['name']}_Toe_{tag}", self.col_body, (lx + side * 0.006, -0.105, z0 + 0.055),
                           (0.050, 0.065, 0.040), mat=self.m_shoe))
        # laces
        for k in range(3):
            y = -0.075 + k * 0.025
            z = z0 + 0.095 + k * 0.013
            self.add(tube(f"{p['name']}_Lace{k}_{tag}", self.col_body,
                          [((lx - 0.026, y, z), 0.005), ((lx, y - 0.004, z + 0.006), 0.005),
                           ((lx + 0.026, y, z), 0.005)], mat=self.m_lace))
        # chunky cartoon shoes: scale the whole shoe around the foot
        f = p.get("shoe_size", 1.25)
        pivot = Vector((lx, 0.0, 0.0))
        for ob in self.objects[first:]:
            ob.location = pivot + (Vector(ob.location) - pivot) * f
            ob.scale = Vector(ob.scale) * f

    # -- outfits -----------------------------------------------------------
    def logo_empty(self, size, x=0.0, z=None):
        d = self.dims()
        e = bpy.data.objects.new(self.p["name"] + "_LogoProjector", None)
        e.empty_display_type = "IMAGE" if False else "PLAIN_AXES"
        # logo image is 5:3; local X spans [-1,1] -> width 2*size
        e.location = (x, 0.0, z if z is not None else d["shoulder"] - 0.22)
        e.rotation_euler = (math.radians(90), 0, 0)
        e.scale = (size, size * 0.6, size)
        link(e, self.col_outfit)
        return self.add(e)

    def build_outfit(self):
        kind = self.p["outfit"]
        getattr(self, "outfit_" + kind)()

    def _torso(self, mat, top_extra=0.0, bottom=None, power=2.6):
        d = self.dims()
        rx, ry = d["torso_rx"], d["torso_ry"]
        sh = d["shoulder"]
        bottom = d["hip"] - 0.03 if bottom is None else bottom
        rings = [
            (bottom, rx * 0.98, ry * 1.02, 0, 0.0),
            (bottom + 0.06, rx * 0.96, ry * 1.0, 0, 0.0),
            ((bottom + sh) / 2, rx * 0.95, ry * 0.98, 0, 0.0),
            (sh - 0.12, rx * 1.02, ry * 1.04, 0, -0.004),
            (sh - 0.06, rx * 1.05, ry * 1.0, 0, 0.0),
            (sh - 0.02 + top_extra, rx * 0.97, ry * 0.92, 0, 0.002),
            (sh + 0.01 + top_extra, rx * 0.78, ry * 0.78, 0, 0.004),
            (sh + 0.035 + top_extra, rx * 0.45, ry * 0.55, 0, 0.006),
            (sh + 0.045 + top_extra, 0.05, 0.05, 0, 0.006),
        ]
        return self.add(loft(self.p["name"] + "_Torso", self.col_outfit, rings, power=power, mat=mat))

    def _sleeves(self, mat, length=1.0, cuff=True, r_mul=1.0):
        """length: 1 = to the wrist, ~0.35 = short sleeve."""
        d = self.dims()
        for side in (-1, 1):
            tag = "L" if side > 0 else "R"
            sh, el, wr = self.arm_pts[side]
            # start inside the torso so the shoulder reads as one rounded form
            start = sh + Vector((-side * 0.045, 0, -0.035))
            if length >= 0.99:
                pts = [(start, d["arm_r"] * 1.55 * r_mul), (sh + Vector((side * 0.01, 0, -0.06)), d["arm_r"] * 1.6 * r_mul),
                       (el, d["arm_r"] * 1.45 * r_mul),
                       (wr + Vector((0, 0, 0.035)), d["arm_r"] * 1.35 * r_mul)]
                end = wr + Vector((0, 0, 0.035))
            else:
                end = sh.lerp(el, min(1.0, length / 0.5))
                pts = [(start, d["arm_r"] * 1.6 * r_mul), (sh + Vector((side * 0.01, 0, -0.05)), d["arm_r"] * 1.75 * r_mul),
                       (end, d["arm_r"] * 1.6 * r_mul)]
            self.add(tube(f"{self.p['name']}_Sleeve_{tag}", self.col_outfit, pts, mat=mat))
            if cuff:
                axis = (el - wr).normalized() if length >= 0.99 else (end - sh).normalized()
                cf = torus(f"{self.p['name']}_Cuff_{tag}", self.col_outfit, end,
                           d["arm_r"] * (1.05 if length >= 0.99 else 1.45) * r_mul, 0.012, mat=mat)
                cf.rotation_mode = "QUATERNION"
                cf.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(axis)
                self.add(cf)

    def outfit_hoodie(self):
        o = OUTFITS["hoodie"]
        d = self.dims()
        e = self.logo_empty(o["logo_size"], o["logo_x"], d["shoulder"] - 0.20)
        m = cloth_material(self.p["name"] + "_Hoodie", o["color"], rough=0.9, sheen=0.5,
                           logo=dict(empty=e, color=o["logo"]))
        m_plain = cloth_material(self.p["name"] + "_HoodieRib", tuple(c * 0.9 for c in o["color"]), rough=0.95)
        self._torso(m, bottom=d["hip"] - 0.06)
        self._sleeves(m)
        # waist band
        self.add(torus(self.p["name"] + "_HoodieBand", self.col_outfit, (0, 0, d["hip"] - 0.045),
                       1.0, 0.18, scale=(d["torso_rx"] * 0.86, d["torso_ry"] * 0.9, 0.11), mat=m_plain))
        # hood bunched around the neck + mass at the back
        self.add(torus(self.p["name"] + "_HoodCollar", self.col_outfit, (0, 0.012, d["shoulder"] + 0.04),
                       0.078, 0.034, scale=(1.05, 1.15, 1.0), rot=(-12, 0, 0), mat=m))
        self.add(ellipsoid(self.p["name"] + "_HoodBack", self.col_outfit, (0, 0.085, d["shoulder"] + 0.05),
                           (0.12, 0.055, 0.10), rot=(15, 0, 0), mat=m))
        # drawstrings with metal tips
        m_tip = principled(self.p["name"] + "_Aglet", (0.35, 0.33, 0.3), rough=0.3)
        m_tip.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0
        for side in (-1, 1):
            x = side * 0.042
            top = Vector((x, -0.085, d["shoulder"] + 0.03))
            bot = Vector((x + side * 0.004, -0.112, d["shoulder"] - 0.20))
            mid = top.lerp(bot, 0.5) + Vector((0, -0.012, 0))
            self.add(tube(f"{self.p['name']}_String_{side}", self.col_outfit,
                          [(top, 0.0055), (mid, 0.0055), (bot, 0.0055)], mat=m_plain))
            self.add(capsule(f"{self.p['name']}_Tip_{side}", self.col_outfit,
                             bot, bot + Vector((0, 0.002, -0.03)), 0.0065, mat=m_tip))

    def outfit_tshirt(self):
        o = OUTFITS["tshirt"]
        d = self.dims()
        e = self.logo_empty(o["logo_size"], o["logo_x"], d["shoulder"] - 0.15)
        m = cloth_material(self.p["name"] + "_Tshirt", o["color"], rough=0.8, sheen=0.4,
                           logo=dict(empty=e, color=o["logo"]))
        self._torso(m)
        self._sleeves(m, length=0.32)
        self.add(torus(self.p["name"] + "_Neckline", self.col_outfit, (0, 0.006, d["shoulder"] + 0.025),
                       0.062, 0.010, scale=(1.05, 1.1, 1.0), rot=(-10, 0, 0), mat=m))

    def outfit_shirt(self):
        o = OUTFITS["shirt"]
        d = self.dims()
        # small logo on the viewer's right = character's left (-X faces camera left)
        e = self.logo_empty(o["logo_size"], o["logo_x"], d["shoulder"] - 0.10)
        m = cloth_material(self.p["name"] + "_Shirt", o["color"], rough=0.7, sheen=0.2,
                           logo=dict(empty=e, color=o["logo"]))
        self._torso(m, power=2.4)
        self._sleeves(m, length=0.36)
        # collar
        for side in (-1, 1):
            self.add(rounded_box(f"{self.p['name']}_Collar_{side}", self.col_outfit,
                                 (side * 0.040, -0.045, d["shoulder"] + 0.035), (0.06, 0.012, 0.045),
                                 bevel=0.6, rot=(-25, side * 10, side * -35), mat=m))
        # buttons
        m_btn = principled(self.p["name"] + "_Button", (0.85, 0.85, 0.82), rough=0.3)
        for k in range(4):
            z = d["shoulder"] - 0.03 - k * 0.09
            self.add(ellipsoid(f"{self.p['name']}_Button{k}", self.col_outfit, (0, -d["torso_ry"] - 0.004, z),
                               (0.008, 0.003, 0.008), mat=m_btn, sub=1))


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

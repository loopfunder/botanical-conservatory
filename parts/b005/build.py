"""b005 - White Moth Orchid Glass Terrarium (CC0-1.0).

An octagonal leaded-brass Wardian case on four turned cast-iron legs. Phalaenopsis
amabilis grows on driftwood inside; the aisle door stands open and one spray leans out.

Run from the repository root:
  blender -b --factory-startup --python-exit-code 1 -P parts/b005/build.py [-- --out DIR]

Blender metres, Z up, floor at Z = 0. The door faces Blender -Y (glTF +Z).
Every surface map is synthesised below; no outside file is read.
"""
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector as V
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "blender"))
TAU = 2 * math.pi
RNG = np.random.default_rng(505)
TMP = Path(tempfile.mkdtemp())
UP = V((0, 0, 1))


def rnd(a, b):
    return float(RNG.uniform(a, b))


# --------------------------------------------------------------------- textures
def field(n, freq, seed, power=1.6, stretch=1.0):
    """Tileable noise in 0..1: random phases under a band-limited spectrum."""
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.fftfreq(n)[None, :] * n
    f = np.hypot(fx, fy * stretch)
    amp = np.where(f > 0, 1.0 / (1.0 + (f / freq) ** 2) ** power, 0.0)
    spec = np.fft.fft2(np.random.default_rng(seed).standard_normal((n, n))) * amp
    h = np.real(np.fft.ifft2(spec))
    rank = (h - h.mean()) / (h.std() + 1e-9)
    return np.clip(0.5 + rank * 0.2, 0, 1)


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def lay(base, colour, mask):
    m = np.clip(mask, 0, 1)[..., None]
    return base * (1 - m) + rgb(colour) * m


def flat(n, colour):
    return np.broadcast_to(rgb(colour), (n, n, 3)).copy()


def bump(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    q = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return q / np.linalg.norm(q, axis=-1, keepdims=True) * 0.5 + 0.5


def grid(n):
    a = (np.arange(n) + 0.5) / n
    return np.meshgrid(a, a)


def iron_maps(n=256):
    a, b, c = field(n, 5, 1), field(n, 30, 2), field(n, 3, 3)
    rust = step(c + 0.9 * (b - 0.5), 0.66, 0.95)
    col = lay(lay(flat(n, "24282b"), "3b4041", a * 0.6 + b * 0.4), "4a3426", rust * 0.6)
    return col, 0.44 + 0.2 * b + 0.25 * rust, 0.55 - 0.45 * rust, bump(b * 0.6 + rust * 0.5, 2.2)


def brass_maps(n=256):
    a, b, c = field(n, 3, 11), field(n, 40, 12), field(n, 6, 13)
    brown = 0.75 * step(a + 0.5 * (b - 0.5), 0.3, 0.95)
    verd = step(c + 0.7 * (b - 0.5), 0.74, 0.98)
    col = lay(lay(flat(n, "98794a"), "6b4e2a", brown * 0.75), "4c7061", verd * 0.75)
    return col, 0.27 + 0.22 * brown + 0.35 * verd + 0.08 * b, 0.95 - 0.8 * verd, bump(b * 0.4 + verd * 0.4, 1.6)


def moss_maps(n=512):
    clump, tuft, dry = field(n, 9, 21), field(n, 70, 22, 1.2), field(n, 4, 23)
    h = clump * 0.6 + tuft * 0.7
    col = lay(lay(flat(n, "10200a"), "3d5418", step(h, 0.4, 0.95)), "77803a", step(tuft, 0.62, 0.95) * 0.7)
    col = lay(col, "4a3a22", step(dry, 0.6, 0.8) * 0.65)
    return col, 0.86 + 0.1 * tuft, np.zeros((n, n)), bump(h, 5.0)


def wood_maps(n=512):
    """V runs along the grain."""
    warp = field(n, 4, 31)
    fibre = field(n, 60, 32, 1.3, stretch=9)
    crack = step(field(n, 22, 33, 1.5, stretch=7) + 0.15 * (warp - 0.5), 0.63, 0.78)
    damp, green = field(n, 3, 34), field(n, 7, 35)
    col = lay(lay(flat(n, "7d6d59"), "a0917a", fibre), "54402d", step(damp, 0.45, 0.7) * 0.8)
    col = lay(lay(col, "1d140d", crack * 0.9), "46562a", step(green, 0.6, 0.75) * 0.6)
    return col, 0.72 + 0.16 * fibre, np.zeros((n, n)), bump(fibre * 0.5 - crack * 1.1 + warp * 0.3, 3.4)


def leaf_maps(n=512):
    u, v = grid(n)
    d = np.abs(u - 0.5) * 2
    mott, fine = field(n, 6, 41), field(n, 40, 42, 1.3, stretch=5)
    rib = np.exp(-(d / 0.05) ** 2)
    col = lay(lay(flat(n, "1f3d1c"), "456b30", mott * 0.9), "14290f", step(d, 0.1, 0.55) * 0.35 * mott)
    col = lay(lay(col, "7d8f4a", rib * 0.55), "4d2430", step(d, 0.93, 1.0) * 0.5)
    col = lay(col, "6d7d38", step(0.12 - v, 0.0, 0.12) * 0.7)
    return col, 0.34 + 0.14 * mott, np.zeros((n, n)), bump(-rib * 1.5 + fine * 0.25, 2.5)


def bloom_maps(n=512):
    """Left half: a tepal, claw at V=0. Right half: the lip, callus at V=0."""
    u, v = grid(n)
    w = field(n, 8, 51)
    p = (u / 0.5) * 2 - 1
    fan = np.abs(np.sin((p / (0.3 + 0.75 * np.sin(np.pi * np.clip(v, 0.02, 0.98)))) * 12 + 1.5 * (w - 0.5)))
    vein = (1 - fan) ** 3 * step(v, 0.03, 0.25) * (1 - step(v, 0.7, 0.97))
    tep = lay(flat(n, "dcdad0"), "c3c6b2", vein * 0.42 + 0.3 * (w - 0.3))
    tep = lay(tep, "9fae72", (1 - step(v, 0.0, 0.2)) * 0.85)
    q = ((u - 0.5) / 0.5) * 2 - 1
    fleck = step(field(n, 34, 52), 0.56, 0.68)
    lip = lay(flat(n, "dad6c6"), "c98f1d", 1 - step(v + 0.12 * (w - 0.5), 0.3, 0.62))
    lip = lay(lip, "c98f1d", step(np.abs(q), 0.6, 0.95) * 0.7)
    lip = lay(lip, "7c1a1c", fleck * (1 - step(v, 0.3, 0.6)) * 0.9)
    right = (u >= 0.5)[..., None]
    return np.where(right, lip, tep), 0.5 + 0.1 * w, np.zeros((n, n)), bump(vein * 0.6 + w * 0.5, 2.0)


def root_maps(n=256):
    a, b = field(n, 9, 61), field(n, 50, 62)
    col = lay(lay(flat(n, "7c8462"), "4a5e32", a), "9d9a85", step(b, 0.55, 0.85) * 0.6)
    return col, 0.6 + 0.2 * b, np.zeros((n, n)), None


def clay_maps(n=256):
    a, b, c = field(n, 5, 71), field(n, 45, 72), field(n, 4, 73)
    col = lay(lay(flat(n, "8d4c34"), "6e3826", a), "a59a84", step(c, 0.6, 0.8) * 0.5)
    return lay(col, "3d4a24", step(a, 0.68, 0.85) * 0.6), 0.78 + 0.12 * b, np.zeros((n, n)), None


def save_map(name, a, colour):
    n, ch = a.shape[0], a.shape[2]
    px = np.ones((n, n, 4), np.float32)
    px[..., :ch] = np.clip(a, 0, 1)
    src = bpy.data.images.new(name + "_px", n, n, alpha=(ch == 4))
    src.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    src.pixels.foreach_set(px.ravel())
    ext = "png" if ch == 4 else "jpg"
    path = TMP / f"{name}.{ext}"
    src.file_format = "PNG" if ch == 4 else "JPEG"
    src.save(filepath=str(path), quality=100 if ch == 4 else 82)
    img = bpy.data.images.load(str(path))
    img.name = name
    img.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    bpy.data.images.remove(src)
    return img


def material(name, maps, relief=0.6, coat=None):
    col, rough, metal, nrm = maps
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    bsdf = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")

    def tex(tag, arr, colour):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = save_map(f"{name}_{tag}", arr, colour)
        return t

    t = tex("albedo", col, True)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if col.shape[2] == 4:
        nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if np.ndim(rough):
        t = tex("orm", np.stack([np.ones_like(rough), rough, metal], -1), False)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
    if nrm is not None:
        t = tex("normal", nrm, False)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = relief
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.22
    return m


def glass_maps(n=256):
    """Old crown glass: thin in the middle, limescale and algae gathering at the cames."""
    u, v = grid(n)
    w = field(n, 5, 81)
    edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    grime = (1 - step(edge + 0.05 * (w - 0.5), 0.0, 0.09)) * 0.6 + (1 - step(v + 0.2 * (w - 0.5), 0.0, 0.16)) * 0.5
    col = lay(flat(n, "4a5f55"), "56633f", np.clip(grime, 0, 1))
    alpha = np.clip(0.155 + 0.3 * grime, 0.155, 0.5)
    return np.concatenate([col, alpha[..., None]], -1), 0.2, 0.0, None


# --------------------------------------------------------------------- geometry
class Part:
    def __init__(self, name, mat):
        self.name, self.mat = name, mat
        self.v, self.f, self.uv, self.s = [], [], [], []

    def add(self, pts, faces, uvs, smooth=True):
        k = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.f += [tuple(k + i for i in f) for f in faces]
        self.uv += uvs
        self.s += [smooth] * len(faces)

    def sheet(self, rows, uv, smooth=True, wrap=False):
        """Skin a grid of points; uv(i, j) gives the texture corner."""
        n = len(rows[0])
        faces, uvs = [], []
        for i in range(len(rows) - 1):
            for j in range(n if wrap else n - 1):
                l = (j + 1) % n
                faces.append((i * n + j, (i + 1) * n + j, (i + 1) * n + l, i * n + l))
                uvs.append([uv(i, j), uv(i + 1, j), uv(i + 1, j + 1), uv(i, j + 1)])
        self.add([p for r in rows for p in r], faces, uvs, smooth)

    def cap(self, ring, centre, scale, flip, smooth=False):
        n = len(ring)
        fs = [(n, (j + 1) % n, j) if flip else (n, j, (j + 1) % n) for j in range(n)]
        pts = list(ring) + [centre]
        a = (ring[0] - centre).normalized()
        nrm = (ring[0] - centre).cross(ring[1] - centre).normalized()
        b = nrm.cross(a)
        self.add(pts, fs, [[((pts[i] - centre).dot(a) * scale, (pts[i] - centre).dot(b) * scale) for i in f] for f in fs], smooth)

    def tube(self, path, radii, seg=6, scale=3.0, caps=True, smooth=True, ridges=None, turns=1):
        path = [V(p) for p in path]
        if not hasattr(radii, "__len__"):
            radii = [radii] * len(path)
        T = [(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized() for i in range(len(path))]
        N = T[0].orthogonal().normalized()
        rows, dist = [], [0.0]
        for i, c in enumerate(path):
            N = (N - T[i] * N.dot(T[i])).normalized()
            B = T[i].cross(N)
            row = []
            for j in range(seg):
                a = TAU * (j + 0.5) / seg
                r = radii[i] * (ridges(i, a) if ridges else 1)
                row.append(c + (N * math.cos(a) + B * math.sin(a)) * r)
            rows.append(row)
            if i:
                dist.append(dist[-1] + (c - path[i - 1]).length * scale)
        self.sheet(rows, lambda i, j: (j / seg * turns, dist[i]), smooth, wrap=True)
        if caps:
            self.cap(rows[0], path[0], scale, True)
            self.cap(rows[-1], path[-1], scale, False)
        return rows

    def lathe(self, prof, at, seg=12, axis=UP, scale=3.0, smooth=True, turns=1):
        """prof: (radius, height). A radius of zero closes the end with a fan."""
        axis = V(axis).normalized()
        a = axis.orthogonal().normalized()
        b = axis.cross(a)
        at = V(at)
        ring = lambda r, h: [at + axis * h + (a * math.cos(TAU * j / seg) + b * math.sin(TAU * j / seg)) * r for j in range(seg)]
        body = [q for q in prof if q[0] > 0]
        d = [0.0]
        for p, q in zip(body, body[1:]):
            d.append(d[-1] + math.dist(p, q) * scale)
        rows = [ring(*q) for q in body]
        self.sheet(rows, lambda i, j: (j / seg * turns, d[i]), smooth, wrap=True)
        for end, row, flip in ((prof[0], rows[0], True), (prof[-1], rows[-1], False)):
            if end[0] == 0:
                self.cap(row, at + axis * end[1], scale, flip, smooth)

    def octagon(self, prof, scale=2.0):
        """Mitred octagonal moulding from (circumradius, height) pairs, crisp arrises."""
        d = 0.0
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            e = d + math.dist((r0, z0), (r1, z1)) * scale
            for k in range(8):
                p = [corner(k - 1, r0, z0), corner(k - 1, r1, z1), corner(k, r1, z1), corner(k, r0, z0)]
                w0, w1 = r0 * 0.765 * scale, r1 * 0.765 * scale
                self.add(p, [(0, 1, 2, 3)], [[(k * 0.37 - w0 / 2, d), (k * 0.37 - w1 / 2, e), (k * 0.37 + w1 / 2, e), (k * 0.37 + w0 / 2, d)]], False)
            d = e

    def build(self, orient=False):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        lay_ = me.uv_layers.new(name="UVMap")
        lay_.data.foreach_set("uv", [c for f in self.uv for p in f for c in p])
        me.polygons.foreach_set("use_smooth", self.s)
        me.materials.append(self.mat)
        if orient:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.calc_loop_triangles()
        print(f"  {self.name:26s} {len(me.loop_triangles):6d} tris")
        return ob


def bez(a, b, c, d, n):
    a, b, c, d = map(V, (a, b, c, d))
    return [a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3 for t in (i / (n - 1) for i in range(n))]


# Case dimensions: circumradii and heights
R, Z0, Z1 = 1.15, 1.07, 2.10          # glazing line, sill, eaves
R2, Z2 = 0.80, 2.56                   # break of the roof
R3, Z3 = 0.19, 2.86                   # collar under the finial
C8 = math.cos(math.pi / 8)
DOOR = 6                              # facet facing -Y


def corner(k, r, z):
    a = math.radians(22.5 + 45 * k)
    return V((r * math.cos(a), r * math.sin(a), z))


def wall(k, s, z, r=R):
    return corner(k - 1, r, z).lerp(corner(k, r, z), s)


def ironwork(m):
    p = Part("CastIron_Stand", m)
    leg = [(0, 0), (.05, 0), (.068, .02), (.07, .045), (.05, .075), (.032, .09), (.045, .105), (.045, .125), (.03, .14),
           (.034, .2), (.05, .235), (.05, .30), (.036, .325), (.028, .36), (.044, .47), (.054, .56), (.047, .625), (.03, .665),
           (.052, .685), (.052, .705), (.034, .72), (.06, .755), (.06, .82), (0, .82)]
    feet = []
    for i in range(4):
        a = math.radians(45 + 90 * i)
        d, t = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
        c = d * 0.94
        feet.append(c)
        p.lathe(leg, c, 12)
        for sgn in (-1, 1):       # C-scroll brackets springing from the leg to the apron
            side = t * sgn
            pts = [c + side * 0.03 + UP * 0.60, c + side * 0.09 + UP * 0.66, c + side * 0.17 + UP * 0.755, c + side * 0.25 + UP * 0.80]
            pts += [c + side * (0.265 + 0.05 * (1 - k / 6) * math.sin(1.0 * k)) + UP * (0.75 + 0.05 * (1 - k / 6) * math.cos(1.0 * k)) for k in range(1, 6)]
            p.tube(pts, [.013, .013, .012, .012, .011, .010, .009, .009, .011], 5)
    for i, z in ((0, .270), (1, .266)):
        p.tube([feet[i] + UP * z, feet[i + 2] + UP * z], .019, 6)
    p.lathe([(0, .252), (.44, .252), (.46, .262), (.47, .30), (.455, .315), (.445, .295), (0, .288)], (0, 0, 0), 24, turns=6)
    p.lathe([(.05, .20), (.03, .175), (.018, .16), (0, .14)], (0, 0, .052), 8)
    p.octagon([(1.00, .80), (1.06, .795), (1.075, .82), (1.11, .845), (1.11, .95), (1.135, .962), (1.175, 1.0), (1.19, 1.005), (1.19, 1.035), (1.13, 1.045), (1.05, 1.045), (1.05, 1.00)])
    under = [corner(k, 1.00, .80) for k in range(8)]
    p.cap(under, V((0, 0, .80)), 2.0, True)
    return p.build(True)


def finery(m):
    """Brass frame, sill, roof ribs, cresting, finial and the open door."""
    p = Part("Brass_Glazing_Frame", m)
    p.octagon([(1.10, 1.04), (1.172, 1.043), (1.172, 1.062), (1.155, 1.078), (1.125, 1.078), (1.10, 1.06)])
    p.octagon([(1.118, 2.085), (1.165, 2.075), (1.175, 2.09), (1.20, 2.105), (1.20, 2.125), (1.165, 2.138), (1.125, 2.13), (1.118, 2.085)])
    p.octagon([(.775, 2.555), (.80, 2.535), (.822, 2.552), (.812, 2.578), (.785, 2.585), (.775, 2.555)])
    for k in range(8):
        p.tube([corner(k, R, 1.06), corner(k, R, 2.10)], .021, 6, caps=False)
        for z in (1.075, 2.045):
            p.lathe([(.022, 0), (.032, .008), (.032, .022), (.022, .03)], corner(k, R, z), 6)
        p.tube([corner(k, 1.150, 2.12), corner(k, R2, Z2)], .017, 5, caps=False)
        p.tube([corner(k, R2, Z2), corner(k, R3, Z3)], .014, 5, caps=False)
        for s in (.17, .5, .83):         # cresting along the eaves
            h = .085 if s == .5 else .055
            q = wall(k, s, 2.128, 1.172)
            p.lathe([(.011, 0), (.006, h * .3), (.017, h * .58), (0, h)], q, 4)
        n = wall(k, .5, 0).normalized()   # apron rosette
        p.lathe([(.048, -.004), (.048, .008), (.03, .012), (.024, .024), (0, .03)], wall(k, .5, .897, 1.11), 8, n)
    p.lathe([(.205, 0), (.225, .012), (.215, .035), (.12, .06), (.07, .10), (.05, .15), (.075, .175), (.075, .19), (.035, .21), (.028, .235),
             (.06, .27), (.068, .305), (.045, .345), (.016, .385), (0, .44)], (0, 0, Z3 - .025), 12)
    # door, hung on the left jamb and folded back past square
    a = math.radians(-118)
    d = V((math.cos(a), math.sin(a), 0))
    hinge = corner(DOOR - 1, R + .044, 0)
    L = .835
    D = lambda s, z: hinge + d * (s * L) + UP * z
    lo, hi = 1.10, 2.055
    for s in (0, 1):
        p.tube([D(s, lo - .012), D(s, hi + .012)], .016, 6)
    for z in (lo, hi):
        p.tube([D(0, z), D(1, z)], .0145, 6, caps=False)
    for z in (1.25, 1.88):
        p.lathe([(0, -.045), (.02, -.04), (.02, .04), (0, .045)], hinge * (1 - .022 / hinge.length) + UP * z, 6)
    side = d.cross(UP).normalized()
    for sg in (-1, 1):
        p.lathe([(.009, 0), (.009, .02), (.022, .03), (.022, .042), (0, .05)], D(1, 1.55) + side * sg * .01, 6, side * sg)
    p.build(True)

    lead = Part("Lead_Cames", m)
    rib = lambda a, b, r=.0075: lead.tube([a, b], r, 4, caps=False)
    panel = [((0, 1.80), (1, 1.80)), ((0, 1.80), (.5, 2.075)), ((.5, 2.075), (1, 1.80)), ((.5, 1.80), (.25, 1.9375)), ((.5, 1.80), (.75, 1.9375))]
    for k in range(8):
        for (s0, z0), (s1, z1) in panel:
            if k == DOOR:
                f = lambda z: hi if z > 2.07 else z
                rib(D(s0, f(z0)), D(s1, f(z1)))
            else:
                rib(wall(k, s0, z0), wall(k, s1, z1))
        rib(wall(k, .5, 2.12, 1.150), wall(k, .5, Z2, R2), .0085)
    lead.build(True)
    return D, lo, hi


def glazing(m, D, lo, hi):
    p = Part("Crown_Glass", m)
    sq = [[(0, 0), (1, 0), (1, 1), (0, 1)]]
    for k in range(8):
        q = [D(0, lo), D(1, lo), D(1, hi), D(0, hi)] if k == DOOR else [wall(k, 0, Z0), wall(k, 1, Z0), wall(k, 1, Z1), wall(k, 0, Z1)]
        p.add(q, [(0, 1, 2, 3)], sq, False)
        p.add([wall(k, 0, 2.12), wall(k, 1, 2.12), wall(k, 1, Z2, R2), wall(k, 0, Z2, R2)], [(0, 1, 2, 3)], [[(0, 0), (1, 0), (.85, 1), (.15, 1)]], False)
        p.add([wall(k, 0, Z2, R2), wall(k, 1, Z2, R2), wall(k, 1, Z3, R3), wall(k, 0, Z3, R3)], [(0, 1, 2, 3)], [[(0, 0), (1, 0), (.62, 1), (.38, 1)]], False)
    return p.build()


def swell(x, y):
    return .5 * math.sin(5.1 * x + 1.3) * math.sin(4.3 * y + .4) + .3 * math.sin(11 * x - 7 * y) + .2 * math.sin(17 * y + 9 * x + 2)


def ground(x, y):
    r = math.hypot(x, y) / 1.05
    return 1.035 + .10 * max(0, 1 - r ** 2.4) + .03 * swell(x, y) * (1 - r ** 4)


def mossbed(m):
    p = Part("Moss_And_Humus", m)
    seg, rings = 32, 9
    rows = []
    for i in range(rings + 1):
        f = max(.03, i / rings)
        row = []
        for j in range(seg):
            a = TAU * j / seg
            k = round((a - 0) / (math.pi / 4))
            edge = 1.075 * C8 / math.cos(a - k * math.pi / 4)
            x, y = edge * f * math.cos(a), edge * f * math.sin(a)
            row.append(V((x, y, ground(x, y) if i < rings else 1.025)))
        rows.append(row)
    pts = rows
    flat_uv = lambda i, j: (pts[i][j % seg].x * 1.7, pts[i][j % seg].y * 1.7)
    p.sheet(rows, flat_uv, True, wrap=True)
    p.cap(rows[0], V((0, 0, ground(0, 0))), 1.7, False, True)
    for _ in range(17):                       # cushions
        a, r = rnd(0, TAU), rnd(.35, .9)
        dome(p, V((r * math.cos(a), r * math.sin(a), 0)), rnd(.06, .13))
    return p


def dome(p, c, r):
    ph = rnd(0, 9)
    z = ground(c.x, c.y)
    rows = []
    for e in (-.25, .3, .75, 1.15):
        rows.append([V((c.x + r * math.cos(e) * math.cos(a) * (1 + .16 * math.sin(3 * a + ph)), c.y + r * math.cos(e) * math.sin(a) * (1 + .16 * math.sin(2 * a + ph)),
                        z + r * .62 * math.sin(e) * (1 + .1 * math.sin(4 * a + ph)))) for a in (TAU * j / 8 for j in range(8))])
    p.sheet(rows, lambda i, j: (ph + j / 8 * r * 9, i * r * 1.1), True, wrap=True)
    p.cap(rows[-1], V((c.x, c.y, z + r * .64)), 1.7, False, True)


WOOD = {}


def driftwood(m, moss):
    p = Part("Driftwood", m)

    def limb(name, a, b, c, d, r0, r1, n, seg, lobes=3, phase=0.0):
        path = bez(a, b, c, d, n)
        for i, q in enumerate(path[1:-1], 1):
            k = .22 * (r0 + (r1 - r0) * i / n)
            t = 9 * i / n
            q += V((math.sin(t * 1.1 + phase), math.cos(t * .9 + phase * 2), .5 * math.sin(t * 1.4))) * k * min(1, i / 3)
        rad = [(r0 + (r1 - r0) * (i / (n - 1)) ** .85) * (1 + .11 * math.sin(13 * i / n + phase)) for i in range(n)]
        ridge = lambda i, t: 1 + .17 * math.sin(lobes * t + 4 * i / n + phase) + .06 * math.sin((lobes + 2) * t - 5 * i / n)
        p.tube(path, rad, seg, 1.6, ridges=ridge, turns=max(1, round(r0 * 9)))
        WOOD[name] = (path, rad)
        # moss pelt over the upper side
        rows, last = [], 2 + int((n - 4) * .62)
        for i in range(1, last + 1):
            T = (path[i + 1] - path[i - 1]).normalized()
            S = T.cross(UP)
            S = S.normalized() if S.length > .15 else V((1, 0, 0))
            N = S.cross(T).normalized()
            w = .55 + .45 * math.sin(7 * i / n + phase)
            sink = .74 if i in (1, last) else 1
            rows.append([path[i] + (N * math.cos(w * s) + S * math.sin(w * s)) * rad[i] * sink * (1.2 - .5 * s * s + .05 * math.sin(i * 2.1 + 3 * s)) for s in (-1, -.55, 0, .55, 1)])
        moss.sheet(rows, lambda i, j: (j * .09, i * .16), True)

    limb("trunk", (-.50, .30, .98), (-.46, .16, 1.50), (.02, .02, 1.44), (.16, .20, 2.12), .19, .075, 22, 13)
    limb("left", (-.36, .16, 1.33), (-.50, .05, 1.52), (-.66, -.02, 1.55), (-.60, -.14, 1.90), .10, .042, 13, 9, 2, 1.7)
    limb("right", (.02, .09, 1.55), (.20, -.02, 1.60), (.40, .10, 1.50), (.60, .02, 1.72), .092, .040, 13, 9, 2, 3.1)
    limb("log", (-.70, -.36, 1.09), (-.25, -.62, 1.15), (.20, -.40, 1.12), (.70, -.50, 1.14), .112, .07, 15, 10, 3, 4.4)
    limb("snag", (-.02, -.46, 1.14), (.05, -.50, 1.22), (.13, -.52, 1.26), (.12, -.60, 1.36), .05, .018, 6, 7, 2, .6)
    limb("back", (.10, .52, 1.06), (.22, .50, 1.28), (.05, .56, 1.42), (.12, .60, 1.62), .08, .035, 11, 9, 3, 2.2)
    ob = p.build(True)
    return BVHTree.FromPolygons([V(v) for v in p.v], p.f)


def fern(p, c, size):
    base = V((c[0], c[1], ground(*c) - .01))
    start = rnd(0, TAU)
    for k in range(6):
        a = start + TAU * k / 6 + rnd(-.25, .25)
        d = V((math.cos(a), math.sin(a), 0))
        L = size * rnd(.8, 1.15)
        path = bez(base, base + d * L * .15 + UP * L * .6, base + d * L * .6 + UP * L * .8, base + d * L + UP * L * rnd(.2, .45), 9)
        S = d.cross(UP).normalized()
        pts, fs, uv = [], [], []
        for i, q in enumerate(path):
            pts += [q - S * .003, q + S * .003]
            if i:
                o = 2 * i
                fs.append((o - 2, o - 1, o + 1, o))
                uv.append([(.47, i / 9), (.53, i / 9), (.53, i / 9 + .1), (.47, i / 9 + .1)])
        for i in range(1, 9):
            T = (path[i] - path[i - 1]).normalized()
            w = L * .30 * math.sin(math.pi * (.16 + .8 * i / 9)) ** .9
            for sg, o in ((-1, 0), (1, 1)):
                b0, b1 = 2 * (i - 1) + o, 2 * i + o
                n = len(pts)
                pts.append(path[i] + S * sg * w + T * w * .38 - UP * w * .22)
                fs.append((b0, b1, n) if sg < 0 else (b1, b0, n))
                uv.append([(.3, .4), (.34, .5), (.12, .62)])
        p.add(pts, fs, uv, True)


def tepal(p, C, a, b, f, L, W, rows, cols, back, cup, wave, u0=.02):
    """One sepal or petal: a = axis, b = across, f = facing."""
    out = []
    for t in rows:
        prof = max(0.0, 1 - abs((t - .56) / .47) ** 2.5) ** .55
        w = W * max(prof, .13 if t < .2 else .10)
        row = []
        for s in cols:
            h = cup * math.sin(math.pi * t) * (abs(s) ** 1.6 - .35) - .13 * t ** 2.4 + .035 * t * math.sin(5 * s + wave) - back * (.03 + .06 * t)
            row.append(C + a * (L * (t - .012)) + b * (w * s) + f * (L * h))
        out.append(row)
    p.sheet(out, lambda i, j: (u0 + .46 * (cols[j] * .5 + .5), .01 + .98 * rows[i]), True)


def flower(p, C, F, S, roll):
    F = F.normalized()
    r = UP.cross(F).normalized()
    u = F.cross(r)
    r, u = r * math.cos(roll) + u * math.sin(roll), u * math.cos(roll) - r * math.sin(roll)
    ax = lambda deg: (r * math.cos(math.radians(deg)) + u * math.sin(math.radians(deg)), u * math.cos(math.radians(deg)) - r * math.sin(math.radians(deg)))
    j = lambda: rnd(-4, 4)
    for deg in (90, 218, 322):
        a, b = ax(deg + j())
        tepal(p, C, a, b, F, S * .93, S * .30, (0, .22, .52, .84, 1), (-1, 0, 1), 1, .10, rnd(0, 6))
    for deg in (12, 168):
        a, b = ax(deg + j())
        tepal(p, C, a, b, F, S * 1.05, S * .56, (0, .13, .34, .6, .82, .945, 1), (-1, -.45, .15, .6, 1) if deg < 90 else (-1, -.6, -.15, .45, 1), 0, .14, rnd(0, 6))
    lipuv = lambda i, k, n, m: (.53 + .44 * k / m, .02 + .96 * i / n)
    mid = [(0, .05, .0), (.18, .10, .10), (.36, .19, .22), (.50, .10, .34), (.60, .035, .36)]     # anchor-shaped mid lobe
    rows = [[C + F * S * (.05 + z) - u * S * (.03 + y) + r * S * w * s + F * S * .05 * abs(s) for s in (-1, 0, 1)] for y, w, z in mid]
    p.sheet(rows, lambda i, k: lipuv(i, k, 4, 2), True)
    for sg in (-1, 1):
        q = [[C + F * S * (.04 + .30 * t + .05 * s) + r * sg * S * (.05 + .20 * math.sin(2.2 * t)) + u * S * (-.10 + .26 * t * s) for s in (-.4, 1)] for t in (0, .4, .75, 1)]
        p.sheet(q, lambda i, k: lipuv(i * .8, k, 4, 1), True)
        tip = rows[-1][1]
        p.tube([tip - F * S * .02, tip + r * sg * S * .07 + F * S * .05 - u * S * .02, tip + r * sg * S * .12 + F * S * .04 + u * S * .07], [S * .016, S * .012, S * .006], 3, 1, caps=False)
    col = [C - F * S * .03, C + F * S * .16 + u * S * .015, C + F * S * .27 - u * S * .02]
    n0 = len(p.uv)
    p.tube(col, [S * .055, S * .062, S * .05], 6, 1, caps=True)
    for i in range(n0, len(p.uv)):
        p.uv[i] = [(.25 + .02 * (k % 2), .45 + .02 * (k // 2)) for k in range(len(p.uv[i]))]


def inside(q, pad):
    """True while a point clears the glass by pad (door opening excepted)."""
    for k in range(8):
        n = V((math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)))
        d = n.x * q.x + n.y * q.y
        lim = R * C8 if q.z < Z1 else (R + (R2 - R) * (q.z - 2.12) / (Z2 - 2.12)) * C8 if q.z < Z2 else (R2 + (R3 - R2) * (q.z - Z2) / (Z3 - Z2)) * C8
        if d > lim - pad and not (k == DOOR and abs(q.x) < .44 - pad and Z0 + pad < q.z < 2.06 - pad):
            return False
    return True


def orchid(parts, bvh, at, lean, spike, blooms, leaves=5, size=.40, S=.142):
    leafp, stemp, bloomp = parts
    at = V(at)
    hit, nrm, _, _ = bvh.find_nearest(at)
    base = hit + nrm * .004
    lean = V(lean).normalized()
    crown = base + lean * .05
    stemp.tube([base - nrm * .02, base + lean * .02, crown + lean * .02], [.024, .026, .017], 6, 6)
    flat_ = V((lean.x, lean.y, 0))
    d = UP.cross(flat_).normalized() if flat_.length > .1 else V((1, 0, 0))
    for i in range(leaves):                      # two-ranked fan of strap leaves
        sg = 1 if i % 2 else -1
        dirn = (d * sg + flat_ * rnd(.25, .75) + V((rnd(-.2, .2), rnd(-.2, .2), 0))).normalized()
        L = size * (1.05 - .11 * i) * rnd(.9, 1.1)
        p0 = crown + lean * (.006 * i - .01)
        for _ in range(8):
            path = bez(p0, p0 + dirn * L * .3 + UP * L * (.24 + .05 * i), p0 + dirn * L * .72 + UP * L * .22, p0 + dirn * L - UP * L * (.12 - .06 * i), 7)
            if all(inside(q, .05) for q in path):
                break
            L *= .86
        rows = []
        for k, q in enumerate(path):
            t = k / 6
            T = (path[min(k + 1, 6)] - path[max(k - 1, 0)]).normalized()
            s_ = UP.cross(T).normalized()
            n_ = T.cross(s_)
            w = L * .20 * max(.16 if k < 3 else .06, (1 - abs((t - .58) / .5) ** 2.3 if abs(t - .58) < .5 else 0)) ** .6
            rows.append([q + s_ * w * s + n_ * w * (.42 * abs(s) ** 1.3 - .12 * s * s) for s in (-1, -.5, 0, .5, 1)])
        leafp.sheet(rows, lambda i, j: (j / 4, i / 6), True)
    for i in range(5):                           # velamen roots gripping the bark
        q, dr = base + lean * .01, (d * rnd(-1, 1) + V((rnd(-.5, .5), rnd(-.5, .5), rnd(-.9, .1)))).normalized()
        pts = [q]
        for k in range(6):
            dr = (dr + V((rnd(-.4, .4), rnd(-.4, .4), rnd(-.55, .15)))).normalized()
            h, n, _, dist = bvh.find_nearest(pts[-1] + dr * .045)
            pts.append(h + n * .005 if dist < .06 else pts[-1] + dr * .035)
        stemp.tube(pts, [.0085, .008, .0075, .007, .0065, .006, .0035], 4, 6, caps=False)
    path = bez(crown, *spike, 16)
    stemp.tube(path, [.0105 - .0003 * i for i in range(16)], 5, 6)
    n = blooms + 3
    placed = 0
    for i in range(n):
        t = .47 + .52 * (i / (n - 1))
        x = t * 15
        k = min(int(x), 14)
        q = path[k].lerp(path[k + 1], x - k)
        T = (path[k + 1] - path[k]).normalized()
        side = T.cross(UP)
        side = (side if side.length > .1 else d).normalized() * (1 if i % 2 else -1)
        out = V((q.x, q.y, 0))
        out = out.normalized() if out.length > .08 else V((lean.x, lean.y, 0)).normalized()
        F = (out + side * .55 + UP * rnd(-.16, .04)).normalized()
        if i < blooms:
            s = S * (1.04 - .035 * i) * rnd(.96, 1.04)
            for back in (.055, .02, -.02):
                C = q + side * .075 + F * back - UP * .012
                if inside(C, s * .78):
                    break
            else:
                C = q + side * .03 - out * .03 - UP * .03
            stemp.tube([q, q.lerp(C, .5) + UP * .014 - F * .008, C - F * s * .02], [.0045, .0042, .0055], 4, 6, caps=False)
            flower(bloomp, C, F, s, rnd(-.16, .16))
            placed += 1
        else:
            b = .021 - .004 * (i - blooms)
            C = q + side * b * 1.6 - UP * b * .6
            stemp.tube([q, C], .0045, 4, 6, caps=False)
            n0 = len(bloomp.uv)
            bloomp.lathe([(0, -b * .9), (b * .55, -b * .6), (b * .8, 0), (b * .5, b * .8), (0, b * 1.25)], C, 6, (side * .8 + T * .6 - UP * .1))
            for g in range(n0, len(bloomp.uv)):   # buds keep the green tint of the claw
                bloomp.uv[g] = [(.10 + .3 * (c % 2), .04 + .07 * (c // 2)) for c in range(len(bloomp.uv[g]))]
    return placed


def pots(clay, moss, leafp):
    for (x, y), r, h in (((-.20, -.10), .125, .22), ((.14, -.20), .095, .165), ((.12, .17), .11, .19)):
        z = .289
        clay.lathe([(0, 0), (r * .66, 0), (r * .92, h * .74), (r * 1.06, h * .75), (r * 1.08, h * .98), (r * .98, h), (r * .90, h * .84)], (x, y, z), 14, turns=2)
        c = V((x, y, z + h * .86))
        ring = [c + V((r * .935 * math.cos(TAU * j / 10), r * .935 * math.sin(TAU * j / 10), 0)) for j in range(10)]
        moss.cap(ring, c + UP * .03, 1.7, False, True)
        for i in range(4):                       # keikis potted on
            a = rnd(0, .6) + TAU * i / 4
            d = V((math.cos(a), math.sin(a), 0))
            L = r * rnd(1.3, 1.7)
            path = bez(c + UP * .015, c + d * L * .3 + UP * L * .55, c + d * L * .8 + UP * L * .5, c + d * L * 1.05 + UP * L * .22, 6)
            rows = []
            for k, q in enumerate(path):
                T = (path[min(k + 1, 5)] - path[max(k - 1, 0)]).normalized()
                s_ = UP.cross(T).normalized()
                w = L * .2 * (.4, .75, 1, .97, .7, .1)[k]
                rows.append([q + s_ * w * s + T.cross(s_) * w * .4 * abs(s) for s in (-1, 0, 1)])
            leafp.sheet(rows, lambda i, j: (j / 2, i / 5), True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    iron = material("Weathered_Cast_Iron", iron_maps(), .5)
    brass = material("Aged_Brass", brass_maps(), .4)
    glass = material("Crown_Glass", glass_maps())
    moss_m = material("Cushion_Moss", moss_maps(), .9)
    wood_m = material("Silvered_Driftwood", wood_maps(), .9)
    leaf_m = material("Orchid_Leaf", leaf_maps(), .4, coat=.25)
    bloom_m = material("Phalaenopsis_Tepals", bloom_maps(), .3)
    root_m = material("Velamen_Roots", root_maps())
    clay_m = material("Terracotta", clay_maps())

    ironwork(iron)
    D, lo, hi = finery(brass)
    glazing(glass, D, lo, hi)
    moss = mossbed(moss_m)
    bvh = driftwood(wood_m, moss)
    leafp, stemp, bloomp = Part("Orchid_Leaves_And_Ferns", leaf_m), Part("Spikes_And_Roots", root_m), Part("Moth_Orchid_Blooms", bloom_m)
    P = (leafp, stemp, bloomp)
    n = 0
    n += orchid(P, bvh, (.17, .14, 2.06), (.3, -.5, .6), ((.26, .0, 2.50), (.52, -.34, 2.52), (.60, -.52, 1.80)), 7)
    n += orchid(P, bvh, (-.62, -.12, 1.72), (-.3, -.6, .6), ((-.58, -.20, 2.36), (-.42, -.48, 2.42), (-.22, -.72, 1.74)), 6)
    n += orchid(P, bvh, (.52, .04, 1.62), (.6, .15, .7), ((.56, .16, 2.25), (.64, .42, 2.28), (.52, .66, 1.62)), 5, size=.35)
    n += orchid(P, bvh, (.16, -.52, 1.27), (.15, -.6, .7), ((.20, -.70, 1.88), (.10, -1.08, 2.08), (.06, -1.52, 1.52)), 6, S=.150)
    n += orchid(P, bvh, (-.42, .20, 1.50), (-.5, .5, .6), ((-.48, .35, 2.25), (-.60, .52, 2.30), (-.40, .74, 1.60)), 5)
    n += orchid(P, bvh, (.12, .58, 1.50), (.2, .6, .6), ((.16, .60, 2.10), (.02, .66, 2.30), (-.02, .78, 1.72)), 4, leaves=4, size=.34)
    for c, s in (((.62, -.30), .23), ((-.68, .02), .22), ((-.28, -.74), .19), ((.55, .52), .24), ((-.30, .70), .21)):
        fern(leafp, c, s)
    clay = Part("Terracotta_Pots", clay_m)
    pots(clay, moss, leafp)
    clay.build(True)
    moss.build()
    for q in P:
        q.build(q is stemp)
    print("blooms", n)
    if "--blend" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=argv[argv.index("--blend") + 1])

    from export_part import export_bundle
    export_bundle(
        "b005", "White Moth Orchid Glass Terrarium",
        f"Octagonal leaded-brass Wardian case on turned cast-iron legs. {n} Phalaenopsis amabilis blooms arch from mossy driftwood; the aisle door stands open and one spray leans out.",
        "CC0-1.0", out)


main()

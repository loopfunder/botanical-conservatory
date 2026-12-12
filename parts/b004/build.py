"""Procedural Blender builder for b004: Nepenthes Hanging Pitcher Arbour (CC0-1.0).

Run headless from the repository root:
  blender -b --factory-startup --python-exit-code 1 -P parts/b004/build.py -- --out parts/b004/part.gltf

Coordinate convention:
  Blender (+Z up): (bx, by, bz) -> glTF (+Y up): (bx, bz, -by).
  The arbour arches face Blender -Y (glTF +Z), toward the central aisle.
  Everything rests on Blender Z = 0.0 m inside X/Y [-3, 3] m.

All surface maps (albedo, roughness/metal, normal) are generated here as tileable
images from periodic value noise and packed into the file as JPEG.
"""
import base64
import json
import math
import pathlib
import struct
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

TEX = 256
RNG = np.random.default_rng(4004)


# ---------------------------------------------------------------------------
# Tileable texture synthesis
# ---------------------------------------------------------------------------

def _smooth(t):
    return t * t * (3.0 - 2.0 * t)


def pnoise(n, cells_x, cells_y=None, seed=0):
    """Periodic value noise on an n x n grid (rows = v, cols = u)."""
    cells_y = cells_y or cells_x
    g = np.random.default_rng(seed).random((cells_y, cells_x))
    x = np.arange(n) * cells_x / n
    y = np.arange(n) * cells_y / n
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    tx = _smooth(x - x0)
    ty = _smooth(y - y0)
    x1 = (x0 + 1) % cells_x
    y1 = (y0 + 1) % cells_y
    rows = g[y0] * (1 - ty)[:, None] + g[y1] * ty[:, None]
    return rows[:, x0] * (1 - tx)[None, :] + rows[:, x1] * tx[None, :]


def fbm(n, cells, octaves=4, seed=0, cells_y=None):
    cy = cells_y or cells
    out = np.zeros((n, n))
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        out += amp * pnoise(n, cells * 2 ** o, cy * 2 ** o, seed + 17 * o)
        norm += amp
        amp *= 0.5
    return out / norm


def normal_from_height(h, strength):
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nz = np.ones_like(h)
    ln = np.sqrt(dx * dx + dy * dy + nz * nz)
    return np.stack([0.5 - 0.5 * dx / ln, 0.5 - 0.5 * dy / ln, 0.5 + 0.5 * nz / ln], axis=-1)


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def mix(a, b, t):
    t = np.clip(t, 0.0, 1.0)[..., None]
    return a * (1 - t) + b * t


def ramp(x, lo, hi):
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0)


def tex_iron(n):
    pit = fbm(n, 6, 5, 11)
    rust = ramp(fbm(n, 3, 5, 12), 0.56, 0.72)
    flake = ramp(pnoise(n, 40, seed=13), 0.7, 0.95) * rust
    alb = mix(np.broadcast_to(hexrgb("#262624"), (n, n, 3)), hexrgb("#3a3733"), fbm(n, 12, 3, 14))
    alb = mix(alb, hexrgb("#5e341c"), rust * 0.85)
    alb = mix(alb, hexrgb("#7a4422"), flake * 0.6)
    rough = 0.42 + 0.12 * pit + 0.35 * rust
    metal = 0.78 - 0.65 * rust
    h = pit * 0.6 + rust * 0.5 + flake * 0.4
    return alb, rough, metal, normal_from_height(h, 5.0)


def tex_copper(n):
    base = fbm(n, 8, 4, 21)
    verd = ramp(fbm(n, 4, 5, 22), 0.6, 0.75)
    strand = 0.5 + 0.5 * np.sin(np.arange(n)[None, :] * 2 * math.pi * 6 / n + 3.0 * base)
    alb = mix(np.broadcast_to(hexrgb("#7c4528"), (n, n, 3)), hexrgb("#a5643d"), base * 0.8 + strand * 0.2)
    alb = mix(alb, hexrgb("#3f6656"), verd * 0.9)
    rough = 0.24 + 0.08 * base + 0.5 * verd
    metal = 0.95 - 0.85 * verd
    h = strand * 0.4 + verd * 0.6 + base * 0.3
    return alb, rough, metal, normal_from_height(h, 4.0)


def tex_slate(n):
    cleft = fbm(n, 2, 5, 31, cells_y=10)
    grain = fbm(n, 16, 3, 32)
    wet = ramp(fbm(n, 3, 4, 33), 0.48, 0.66)
    lichen = ramp(fbm(n, 5, 4, 34), 0.7, 0.8)
    alb = mix(np.broadcast_to(hexrgb("#2c3135"), (n, n, 3)), hexrgb("#41474a"), cleft * 0.9 + grain * 0.2)
    alb = mix(alb, hexrgb("#1a1e21"), wet * 0.8)
    alb = mix(alb, hexrgb("#5f6a3a"), lichen * 0.5)
    rough = 0.74 + 0.1 * grain - 0.5 * wet
    metal = np.zeros((n, n))
    h = cleft * 1.0 + grain * 0.25
    return alb, rough, metal, normal_from_height(h, 9.0)


def tex_limestone(n):
    body = fbm(n, 4, 5, 41)
    pores = ramp(pnoise(n, 64, seed=42), 0.82, 0.98)
    grime = ramp(fbm(n, 3, 4, 43), 0.5, 0.75)
    alb = mix(np.broadcast_to(hexrgb("#968b77"), (n, n, 3)), hexrgb("#7d7363"), body)
    alb = mix(alb, hexrgb("#5f5a4a"), grime * 0.7)
    alb = mix(alb, hexrgb("#4e4a3e"), pores * 0.6)
    alb = mix(alb, hexrgb("#4f5f2c"), ramp(grime, 0.8, 1.0) * 0.5)
    rough = 0.82 + 0.1 * body
    metal = np.zeros((n, n))
    h = body * 0.8 - pores * 0.5
    return alb, rough, metal, normal_from_height(h, 6.0)


def tex_moss(n):
    clump = fbm(n, 8, 5, 51)
    fine = pnoise(n, 96, seed=52)
    dry = ramp(fbm(n, 3, 3, 53), 0.6, 0.8)
    alb = mix(np.broadcast_to(hexrgb("#071c05"), (n, n, 3)), hexrgb("#344408"), clump * 1.2 - 0.1)
    alb = mix(alb, hexrgb("#635e10"), fine * clump * 0.5)
    alb = mix(alb, hexrgb("#5a4a2a"), dry * 0.6)
    rough = 0.9 + 0.08 * fine
    metal = np.zeros((n, n))
    h = clump + fine * 0.5
    return alb, rough, metal, normal_from_height(h, 10.0)


def tex_leaf(n):
    u = (np.arange(n) + 0.5) / n
    v = (np.arange(n) + 0.5) / n
    U, V = np.meshgrid(u, v)
    d = np.abs(U - 0.5)
    rib = np.exp(-(d / 0.035) ** 2)
    veins = (0.5 + 0.5 * np.cos((V * 26 - d * 9) * 2 * math.pi)) ** 8 * ramp(d, 0.03, 0.08)
    blot = fbm(n, 6, 4, 61)
    alb = mix(np.broadcast_to(hexrgb("#051f0c"), (n, n, 3)), hexrgb("#245618"), blot)
    alb = mix(alb, hexrgb("#589b30"), veins * 0.35)
    alb = mix(alb, hexrgb("#b2a746"), rib * 0.9)
    alb = mix(alb, hexrgb("#4f1c0d"), ramp(d, 0.42, 0.5) * 0.6)
    rough = 0.42 + 0.12 * blot
    metal = np.zeros((n, n))
    h = -rib * 1.2 + veins * 0.25 + blot * 0.1
    return alb, rough, metal, normal_from_height(h, 6.0)


def tex_pitcher(n):
    """Pitcher atlas: u = around the pitcher, v = along the lathe profile (0 base -> 1 interior)."""
    u = (np.arange(n) + 0.5) / n
    v = (np.arange(n) + 0.5) / n
    U, V = np.meshgrid(u, v)
    mottle = fbm(n, 9, 4, 71, cells_y=6)
    spots = ramp(fbm(n, 18, 3, 72, cells_y=12), 0.44, 0.58)
    density = 0.52 + 0.55 * ramp(V, 0.0, 0.75)
    crimson = np.clip(spots * density + ramp(mottle, 0.45, 0.68) * 0.7, 0, 1)
    alb = mix(np.broadcast_to(hexrgb("#c69730"), (n, n, 3)), hexrgb("#61630b"), mottle)
    alb = mix(alb, hexrgb("#850313"), crimson * .87+.13)
    # peristome band with radial ridges
    band = ramp(V, 0.8, 0.82) * (1 - ramp(V, 0.955, 0.97))
    ridges = 0.5 + 0.5 * np.cos(U * 2 * math.pi * 48)
    per = mix(np.broadcast_to(hexrgb("#df4526"), (n, n, 3)), hexrgb("#5e030c"), ridges * .89)
    alb = mix(alb, per, band)
    inner = ramp(V, 0.965, 0.985)
    alb = mix(alb, hexrgb("#3a2414"), inner * 0.8)
    rough = 0.36 + 0.12 * mottle - 0.18 * band
    metal = np.zeros((n, n))
    h = mottle * 0.3 + spots * 0.15 + band * ridges * 1.4
    return alb, rough, metal, normal_from_height(h, 6.0)


def _pack(name, rgb, srgb):
    n = rgb.shape[0]
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    img = bpy.data.images.new(name, width=n, height=n, alpha=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def make_material(name, texfn, normal_strength=0.9, size=TEX):
    alb, rough, metal, nrm = texfn(size)
    orm = np.stack([np.ones_like(rough), np.clip(rough, 0.04, 1.0), np.clip(metal, 0.0, 1.0)], axis=-1)
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "use_nodes"):
        try:
            mat.use_nodes = True
        except Exception:
            pass
    mat.use_backface_culling = texfn not in (tex_leaf,tex_pitcher)
    nt = mat.node_tree
    bsdf = next((nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED"), None)
    out = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    if not out.inputs["Surface"].is_linked:
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    # The peristome is glossy even where the mottled body starts to dry.
    if texfn in (tex_leaf, tex_pitcher):
        bsdf.inputs['Coat Weight'].default_value = .304 if texfn is tex_pitcher else .115
        bsdf.inputs['Coat Roughness'].default_value = .182 if texfn is tex_pitcher else .31
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = _pack(f"{name}_albedo", alb, True)
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = _pack(f"{name}_orm", orm, False)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = _pack(f"{name}_normal", nrm, False)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal_strength * (.16 if texfn in (tex_iron,tex_copper,tex_leaf,tex_pitcher) else .31)
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ---------------------------------------------------------------------------
# Geometry helpers (bmesh with per-loop UVs)
# ---------------------------------------------------------------------------

class Part:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, verts, uvs, smooth=True):
        f = self.bm.faces.new(verts)
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv].uv = uv
        f.smooth = smooth
        return f


def frames_along(pts, up_hint=None):
    """Parallel-transport frames (T, N, B) along a polyline."""
    n = len(pts)
    tans = []
    for i in range(n):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        tans.append((b - a).normalized())
    hint = up_hint or Vector((0, 0, 1))
    if abs(tans[0].dot(hint)) > 0.95:
        hint = Vector((1, 0, 0))
    N = tans[0].cross(hint).normalized()
    frames = []
    for i in range(n):
        T = tans[i]
        N = (N - T * N.dot(T))
        if N.length < 1e-8:
            N = T.orthogonal()
        N.normalize()
        B = T.cross(N).normalized()
        frames.append((T, N, B))
    return frames


def tube(p, pts, radii, segs=8, v_scale=2.0, caps=True, smooth=True, u_tiles=1.0, phase=0.0):
    if not hasattr(radii, "__len__"):
        radii = [radii] * len(pts)
    fr = frames_along(pts)
    rings = []
    for i, c in enumerate(pts):
        T, N, B = fr[i]
        ring = []
        for j in range(segs):
            a = 2 * math.pi * j / segs + phase
            ring.append(p.bm.verts.new(c + radii[i] * (math.cos(a) * N + math.sin(a) * B)))
        rings.append(ring)
    vs = [0.0]
    for i in range(1, len(pts)):
        vs.append(vs[-1] + (pts[i] - pts[i - 1]).length * v_scale)
    for i in range(len(pts) - 1):
        for j in range(segs):
            j1 = (j + 1) % segs
            u0 = j / segs * u_tiles
            u1 = (j + 1) / segs * u_tiles
            p.face([rings[i][j], rings[i][j1], rings[i + 1][j1], rings[i + 1][j]],
                   [(u0, vs[i]), (u1, vs[i]), (u1, vs[i + 1]), (u0, vs[i + 1])], smooth)
    if caps:
        for idx, flip in ((0, True), (len(pts) - 1, False)):
            c = p.bm.verts.new(pts[idx])
            ring = rings[idx]
            for j in range(segs):
                j1 = (j + 1) % segs
                a0 = 2 * math.pi * j / segs
                a1 = 2 * math.pi * (j + 1) / segs
                uvs = [(0.5, 0.5), (0.5 + 0.4 * math.cos(a1), 0.5 + 0.4 * math.sin(a1)),
                       (0.5 + 0.4 * math.cos(a0), 0.5 + 0.4 * math.sin(a0))]
                if flip:
                    p.face([c, ring[j1], ring[j]], uvs, smooth)
                else:
                    p.face([c, ring[j], ring[j1]], [uvs[0], uvs[2], uvs[1]], smooth)


def lathe(p, profile, segs, mtx, smooth=True, u_tiles=1.0):
    """profile: list of (r, z, v); r == 0 makes a pole. mtx maps local -> world."""
    rows = []
    for (r, z, v) in profile:
        if r <= 1e-6:
            rows.append([p.bm.verts.new(mtx @ Vector((0, 0, z)))])
        else:
            rows.append([p.bm.verts.new(mtx @ Vector((r * math.cos(2 * math.pi * j / segs),
                                                       r * math.sin(2 * math.pi * j / segs), z)))
                         for j in range(segs)])
    for i in range(len(rows) - 1):
        A, B = rows[i], rows[i + 1]
        va, vb = profile[i][2], profile[i + 1][2]
        for j in range(segs):
            j1 = (j + 1) % segs
            u0, u1 = j / segs * u_tiles, (j + 1) / segs * u_tiles
            if len(A) == 1 and len(B) == 1:
                continue
            if len(A) == 1:
                p.face([A[0], B[j], B[j1]], [((u0 + u1) / 2, va), (u0, vb), (u1, vb)], smooth)
            elif len(B) == 1:
                p.face([A[j], A[j1], B[0]], [(u0, va), (u1, va), ((u0 + u1) / 2, vb)], smooth)
            else:
                p.face([A[j], A[j1], B[j1], B[j]], [(u0, va), (u1, va), (u1, vb), (u0, vb)], smooth)


def torus(p, center, normal, R, r, seg_u=24, seg_v=6, u_tiles=4.0):
    nrm = Vector(normal).normalized()
    a1 = nrm.orthogonal().normalized()
    a2 = nrm.cross(a1).normalized()
    grid = []
    for i in range(seg_u):
        th = 2 * math.pi * i / seg_u
        d = math.cos(th) * a1 + math.sin(th) * a2
        row = []
        for j in range(seg_v):
            ph = 2 * math.pi * j / seg_v
            row.append(p.bm.verts.new(center + d * (R + r * math.cos(ph)) + nrm * (r * math.sin(ph))))
        grid.append(row)
    for i in range(seg_u):
        i1 = (i + 1) % seg_u
        for j in range(seg_v):
            j1 = (j + 1) % seg_v
            u0, u1 = i / seg_u * u_tiles, (i + 1) / seg_u * u_tiles
            v0, v1 = j / seg_v, (j + 1) / seg_v
            p.face([grid[i][j], grid[i1][j], grid[i1][j1], grid[i][j1]],
                   [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def bevel_box(p, center, size, bevel=0.015, rot=None, uv_scale=0.6, smooth=False):
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    for v in tmp.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5)
    m = (rot or Matrix.Identity(3)).to_4x4()
    m.translation = Vector(center)
    _merge(p, tmp, m, uv_scale, smooth)
    tmp.free()


def _merge(p, tmp, m, uv_scale, smooth):
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    remap = {v: p.bm.verts.new(m @ v.co) for v in tmp.verts}
    for f in tmp.faces:
        n = (m.to_3x3() @ f.normal).normalized()
        uvs = []
        for l in f.loops:
            co = m @ l.vert.co
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if az >= ax and az >= ay:
                uvs.append((co.x * uv_scale, co.y * uv_scale))
            elif ax >= ay:
                uvs.append((co.y * uv_scale, co.z * uv_scale))
            else:
                uvs.append((co.x * uv_scale, co.z * uv_scale))
        p.face([remap[l.vert] for l in f.loops], uvs, smooth)


def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        a = (1 - t) ** 3
        b = 3 * (1 - t) ** 2 * t
        c = 3 * (1 - t) * t ** 2
        d = t ** 3
        out.append(p0 * a + p1 * b + p2 * c + p3 * d)
    return out


def leaf(p, spine, widths, thick=0.006, cup=0.33):
    """Two-sided leaf, creased about a central rib and swept at the margins."""
    fr = frames_along(spine, up_hint=Vector((0, 0, 1)))
    cols = (-1.,-.44,0.,.44,1.) if len(spine)>=7 else (-1.,0.,1.)
    prev = None
    last = len(spine)-1
    for i,c in enumerate(spine):
        v = i/last
        tangent = fr[i][0]
        side = tangent.cross(Vector((0,0,1)))
        if side.length < .0001:
            side = fr[i][1]
        side.normalize()
        top = side.cross(tangent).normalized()
        width = widths[i]
        row = []
        for x in cols:
            arch = cup * abs(x)**.711 - .196*x*x*x*x
            twist = x*.264*math.sin(4.15*v+12*c.x+4*c.y)
            row.append(p.bm.verts.new(c + width*(side*x+top*(arch+twist)+tangent*(.101*x*x))))
        if prev:
            for k in range(len(row)-1):
                u0,u1 = .5+.5*cols[k], .5+.5*cols[k+1]
                p.face([prev[k],prev[k+1],row[k+1],row[k]],[(u0,(i-1)/last),(u1,(i-1)/last),(u1,v),(u0,v)])
        prev = row


def displace_part(p, amp, freq, seed, along_normal=True, mask=None):
    rng = np.random.default_rng(seed)
    ph = rng.random(3) * 10
    p.bm.normal_update()
    for v in p.bm.verts:
        if mask is not None and not mask(v.co):
            continue
        x, y, z = v.co
        d = (math.sin(x * freq + ph[0]) * math.sin(y * freq * 1.3 + ph[1]) +
             0.5 * math.sin(z * freq * 2.1 + ph[2] + x * 0.7)) * amp
        v.co += v.normal * d if along_normal else Vector((0, 0, d))


def finish(p, name, mat, recalc=True):
    if recalc:
        bmesh.ops.recalc_face_normals(p.bm, faces=p.bm.faces)
    me = bpy.data.meshes.new(name)
    p.bm.to_mesh(me)
    p.bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------------------
# Scene layout (Blender metres, Z up)
# ---------------------------------------------------------------------------

FRAME_Y = (-0.95, 0.95)
SPRING_Z = 2.2
R_OUT = 2.15
R_IN = 1.86
R_MID = 0.5 * (R_OUT + R_IN)
RING_R = 0.5 * (R_OUT - R_IN)
FOOT_TOP = 0.32


def arch_point(R, th, y):
    return Vector((R * math.cos(th), y, SPRING_Z + R * math.sin(th)))


def build_ironwork(mats):
    iron = Part()
    for y in FRAME_Y:
        for R, rad in ((R_OUT, 0.032), (R_IN, 0.026)):
            # continuous post-arch-post member
            pts = [Vector((R, y, FOOT_TOP + 0.08)), Vector((R, y, SPRING_Z * 0.5)), Vector((R, y, SPRING_Z - 0.05))]
            pts += [arch_point(R, math.pi * i / 22, y) for i in range(23)]
            pts += [Vector((-R, y, SPRING_Z - 0.05)), Vector((-R, y, SPRING_Z * 0.5)), Vector((-R, y, FOOT_TOP + 0.08))]
            tube(iron, pts, rad, segs=6, v_scale=1.5)
        # ring lattice between the arcs
        for i in range(7):
            th = math.pi * i / 6
            c = arch_point(R_MID, th, y)
            torus(iron, c, Vector((0, 1, 0)), RING_R, 0.015, seg_u=12, seg_v=4)
        for sx in (-1, 1):
            for zc in (0.95, 1.6):
                torus(iron, Vector((sx * R_MID, y, zc)), Vector((0, 1, 0)), RING_R, 0.015, seg_u=12, seg_v=4)
            # cast bases and capitals around both posts
            for R in (R_OUT, R_IN):
                m = Matrix.Translation(Vector((sx * R, y, FOOT_TOP - 0.03)))
                lathe(iron, [(0.0, 0.0, 0.0), (0.075, 0.0, 0.1), (0.072, 0.06, 0.2), (0.045, 0.14, 0.4),
                             (0.05, 0.2, 0.55), (0.0, 0.24, 0.7)], 8, m)
                m = Matrix.Translation(Vector((sx * R, y, SPRING_Z - 0.16)))
                lathe(iron, [(0.0, 0.0, 0.0), (0.05, 0.04, 0.2), (0.04, 0.1, 0.3),
                             (0.058, 0.16, 0.5), (0.0, 0.19, 0.6)], 8, m)
        # apex finial
        m = Matrix.Translation(arch_point(R_OUT, math.pi / 2, y) + Vector((0, 0, -0.01)))
        lathe(iron, [(0.0, 0.0, 0.0), (0.045, 0.02, 0.1), (0.05, 0.06, 0.2), (0.022, 0.1, 0.3), (0.02, 0.16, 0.4),
                     (0.045, 0.2, 0.5), (0.05, 0.24, 0.55), (0.03, 0.29, 0.6), (0.012, 0.33, 0.65),
                     (0.0, 0.42, 0.75)], 10, m)
        # spandrel C-scrolls between arch and inner post tops
        for sx in (-1, 1):
            spiral = []
            for k in range(15):
                t = k / 14
                ang = math.pi * 0.15 + t * math.pi * 1.6
                rr = 0.2 * (1 - 0.7 * t)
                spiral.append(Vector((sx * (R_IN - 0.24 + rr * math.cos(ang) * 0.9), y,
                                      SPRING_Z + 0.44 + rr * math.sin(ang))))
            spiral.insert(0, Vector((sx * (R_IN - 0.04), y, SPRING_Z + 0.5)))
            tube(iron, spiral, 0.016, segs=4, v_scale=3.0)
    # cross bars tying the two frames
    cross_angles = [0, 45, 90, 135, 180]
    for deg in cross_angles:
        th = math.radians(deg)
        a = arch_point(R_OUT, th, FRAME_Y[0] - 0.04)
        b = arch_point(R_OUT, th, FRAME_Y[1] + 0.04)
        if deg in (0, 180):
            a.z -= 0.25
            b.z -= 0.25
        tube(iron, [a, a.lerp(b, 0.5), b], 0.022, segs=6, v_scale=1.5)
        for yy in (a.y, b.y):
            c = Vector((a.x, yy, a.z))
            lathe(iron, [(0.0, -0.035, 0.0), (0.03, -0.02, 0.3), (0.03, 0.02, 0.6), (0.0, 0.035, 1.0)], 6,
                  Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    # low tie rails between front and back posts
    return finish(iron, "WroughtIron_Arbour", mats["iron"])


def build_footings(mats):
    stone = Part()
    for sx in (-1, 1):
        for y in FRAME_Y:
            bevel_box(stone, (sx * R_MID, y, FOOT_TOP * 0.5), (0.56, 0.34, FOOT_TOP), bevel=0.02)
            bevel_box(stone, (sx * R_MID, y, FOOT_TOP + 0.012), (0.48, 0.27, 0.05), bevel=0.012)
    for x in (-1.45, 0.0, 1.45):
        bevel_box(stone, (x, 0.0, 0.08), (0.36, 0.86, 0.16), bevel=0.018)
    return finish(stone, "Limestone_Footings", mats["limestone"])


TROUGH = dict(x=1.95, y=0.52, z0=0.13, h=0.42, wall=0.055)


def build_trough(mats):
    p = Part()
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    sx, sy, sz = 2 * TROUGH["x"], 2 * TROUGH["y"], TROUGH["h"]
    for v in tmp.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz + sz * 0.5 + TROUGH["z0"]))
    bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=0.018, segments=2, affect="EDGES", profile=0.5)
    tmp.faces.ensure_lookup_table()
    top = max(tmp.faces, key=lambda f: (f.normal.z, f.calc_area()))
    bmesh.ops.inset_region(tmp, faces=[top], thickness=TROUGH["wall"], depth=0.0)
    ext = bmesh.ops.extrude_face_region(tmp, geom=[top])
    nv = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(tmp, verts=nv, vec=Vector((0, 0, -(TROUGH["h"] - 0.07))))
    # bmesh.ops.extrude_face_region keeps the source face; remove it so the trough is open
    bmesh.ops.delete(tmp, geom=[top], context="FACES_ONLY")
    _merge(p, tmp, Matrix.Identity(4), 0.7, False)
    tmp.free()
    # slate lip drip spouts on the front face
    for x in (-1.3, 0.0, 1.3):
        bevel_box(p, (x, -TROUGH["y"] - 0.035, TROUGH["z0"] + TROUGH["h"] - 0.05), (0.16, 0.09, 0.03), bevel=0.008)
    return finish(p, "Slate_DripTrough", mats["slate"])


def build_trough_moss(mats):
    p = Part()
    nx, ny = 24, 7
    x0, x1 = -TROUGH["x"] + TROUGH["wall"] - 0.012, TROUGH["x"] - TROUGH["wall"] + 0.012
    y0, y1 = -TROUGH["y"] + TROUGH["wall"] - 0.012, TROUGH["y"] - TROUGH["wall"] + 0.012
    zb = TROUGH["z0"] + TROUGH["h"] - 0.08
    noise = fbm(64, 4, 4, 91)
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            y = y0 + (y1 - y0) * j / ny
            edge = min(i, nx - i, j, ny - j)
            h = 0.0 if edge == 0 else 0.035 * noise[(j * 5) % 64, (i * 3) % 64] + 0.012 * min(edge, 3)
            row.append(p.bm.verts.new(Vector((x, y, zb + h))))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            p.face([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]],
                   [(i / nx * 6, j / ny * 1.6), ((i + 1) / nx * 6, j / ny * 1.6),
                    ((i + 1) / nx * 6, (j + 1) / ny * 1.6), (i / nx * 6, (j + 1) / ny * 1.6)])
    return finish(p, "Moss_TroughBed", mats["moss"], recalc=False)


BASKETS = [  # (x, rim z, hang crossbar angle)
    (0.0, 2.42, 90),
    (-R_OUT * math.cos(math.radians(45)), 2.06, 135),
    (R_OUT * math.cos(math.radians(45)), 2.06, 45),
]
RB = 0.4


def build_baskets(mats):
    cu = Part()
    liner = Part()
    for bi, (bx, zc, deg) in enumerate(BASKETS):
        C = Vector((bx, 0.0, zc))
        # wire ribs
        for k in range(8):
            ph = 2 * math.pi * k / 8
            pts = []
            for s in range(7):
                t = math.pi / 2 - (math.pi / 2 - 0.3) * s / 6
                pts.append(C + Vector((RB * math.sin(t) * math.cos(ph), RB * math.sin(t) * math.sin(ph),
                                       -RB * math.cos(t))))
            pts[0] = pts[0] + Vector((0, 0, 0.01))
            tube(cu, pts, 0.008, segs=4, v_scale=4.0, caps=True)
        for t, rr, su, sv in ((math.pi / 2, 0.012, 20, 4), (1.05, 0.006, 16, 4), (0.62, 0.006, 14, 4)):
            torus(cu, C + Vector((0, 0, -RB * math.cos(t))), Vector((0, 0, 1)), RB * math.sin(t), rr,
                  seg_u=su, seg_v=sv)
        # hanger wires up to a hook ring on the crossbar
        th = math.radians(deg)
        hook_c = arch_point(R_OUT, th, 0.0) + Vector((0, 0, -0.048))
        torus(cu, hook_c, Vector((0, 1, 0)), 0.032, 0.009, seg_u=8, seg_v=4)
        knot = hook_c + Vector((0, 0, -0.028))
        for k in range(3):
            ph = 2 * math.pi * k / 3 + 0.5
            rim = C + Vector((RB * math.cos(ph), RB * math.sin(ph), 0.0))
            tube(cu, [rim + (knot - rim) * (i / 2) for i in range(3)], 0.0075, segs=4, v_scale=4.0)
        # coir and sphagnum liner with a moss crown
        prof = [(0.0, -RB + 0.002, 0.0)]
        for s in range(1, 8):
            t = (math.pi / 2) * s / 8
            r = RB - 0.002
            prof.append((r * math.sin(t), -r * math.cos(t), s / 12))
        prof += [(RB - 0.002, 0.0, 0.7), (RB * 0.9, 0.035, 0.78), (RB * 0.6, 0.07, 0.86), (RB * 0.3, 0.085, 0.94),
                 (0.0, 0.09, 1.0)]
        sub = Part()
        lathe(sub, prof, 12, Matrix.Translation(C))
        displace_part(sub, 0.004, 31.0, 100 + bi)
        bmesh.ops.recalc_face_normals(sub.bm, faces=sub.bm.faces)
        _merge_part(liner, sub)
    return finish(cu, "Copper_WireBaskets", mats["copper"]), finish(liner, "Moss_BasketLiners", mats["moss"])


def _merge_part(dst, src):
    remap = {v: dst.bm.verts.new(v.co) for v in src.bm.verts}
    for f in src.bm.faces:
        dst.face([remap[l.vert] for l in f.loops], [tuple(l[src.uv].uv) for l in f.loops], f.smooth)
    src.bm.free()


def pitcher(p, base, height, rmax, yaw, tilt, lid_open=0.95):
    H, R = height, rmax
    prof = [(0.0, 0.0, 0.0), (0.7 * R, 0.06 * H, 0.1), (R, 0.2 * H, 0.23),
            (0.9 * R, 0.34 * H, 0.34), (0.66 * R, 0.5 * H, 0.47),
            (0.7 * R, 0.68 * H, 0.61), (0.8 * R, 0.92 * H, 0.8),
            (0.93 * R, 0.975 * H, 0.86), (0.97 * R, 1.0 * H, 0.9), (0.9 * R, 1.018 * H, 0.93),
            (0.76 * R, 0.995 * H, 0.958), (0.62 * R, 0.8 * H, 0.985),
            (0.0, 0.66 * H, 1.0)]
    m = Matrix.Translation(base) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    lathe(p, prof, 10, m)
    for direction in (-1,1):
        previous = None
        for j,(r,z,v) in enumerate(prof[1:8]):
            a = 1.571 + direction*(.384+.091*v)
            d = Vector((math.cos(a),math.sin(a),0))
            axis = Vector((0,0,z))
            w = (.042+.229*math.sin(j*.51))*R
            row = [p.bm.verts.new(m @ (axis + d*(r-.097*R))),
                   p.bm.verts.new(m @ (axis + d*(r+w) + Vector((.069*direction*R,0,.016*H))))]
            if previous:
                p.face([previous[0],row[0],row[1],previous[1]],
                       [(.411,v-.09),(.411,v),(.463,v),(.463,v-.09)])
            previous = row
    # lid, hinged at the back of the peristome
    lr = .77 * R
    hinge = Vector((0.0, 0.892 * R, .992 * H))
    d = Vector((0.0, -math.cos(lid_open), math.sin(lid_open)))
    centre = hinge + d * (lr * 0.86)
    nrm = Vector((1, 0, 0)).cross(d).normalized()
    if nrm.z < 0:
        nrm = -nrm
    rot = Matrix((Vector((1, 0, 0)), d, nrm)).transposed().to_4x4()
    lid_m = m @ Matrix.Translation(centre) @ rot @ Matrix.Diagonal((1.0, 1.1, 1.0, 1.0))
    lathe(p, [(0.0, 0.006, 0.42), (lr * 0.6, 0.0045, 0.5), (lr, 0.0, 0.6), (lr * 0.6, -0.0035, 0.7),
              (0.0, -0.004, 0.78)], 8, lid_m)
    return m @ Vector((0, 0, 0.012 * H / 0.2))


def build_plants(mats):
    leaves = Part()
    pit = Part()
    stems = Part()
    rng = np.random.default_rng(404)
    for bi, (bx, zc, _deg) in enumerate(BASKETS):
        C = Vector((bx, 0.0, zc))
        n_leaves = 8
        for k in range(n_leaves):
            ph = 2 * math.pi * (k + rng.uniform(-0.25, 0.25)) / n_leaves + bi * 0.7
            out = Vector((math.cos(ph), math.sin(ph), 0.0))
            if abs(bx) > 0.1 and out.x * math.copysign(1, bx) > 0.75:
                out = Vector((math.copysign(0.6, bx), math.copysign(0.8, out.y if abs(out.y) > 1e-3 else 1.0), 0.0))
                out.normalize()
            reach = rng.uniform(.577,.707)
            lift = rng.uniform(.146,.262)
            s0 = C + out * .062 + Vector((0, 0, .031))
            s1 = C + out * (0.12 + reach * 0.35) + Vector((0, 0, 0.07 + lift))
            s2 = C + out * (0.12 + reach * 0.8) + Vector((0, 0, lift * 0.6))
            s3 = C + out * (0.12 + reach) + Vector((0, 0, -rng.uniform(0.14, 0.26)))
            spine = bezier(s0, s1, s2, s3, 7)
            n = len(spine)
            widths = []
            for i in range(n):
                t = i / (n - 1)
                widths.append(0.011 + .113 * math.sin(math.pi * min(1.0, t * 1.05)) ** 0.8 + (0.0 if t < 0.95 else -0.004))
            widths[-1] = 0.004
            leaf(leaves, spine, widths, thick=0.007)
            tip = spine[-2].lerp(spine[-1], 0.6)
            if k in (2, 6):
                # young tendril curling at the tip, no pitcher yet
                pts = [tip]
                for i in range(1, 7):
                    a = i * 0.9
                    pts.append(tip + out * (0.02 * i) + Vector((0, 0, -0.03 * i)) +
                               Vector((math.cos(a), math.sin(a), 0)) * 0.014 * i / 6)
                tube(stems, pts, [0.0065 - .004 * i / 6 for i in range(7)], segs=4, v_scale=5.0)
                continue
            drop = rng.uniform(0.306, 0.535)
            H = rng.uniform(.344,.418)
            Rm = H * rng.uniform(.219,.265)
            base = tip + out * rng.uniform(.084,.127) + Vector((0, 0, -drop - H * 0.5))
            yaw = math.atan2(out.y, out.x) - math.pi / 2 + rng.uniform(-0.3, 0.3)
            attach = pitcher(pit, base, H, Rm, yaw, rng.uniform(-0.12, 0.12), lid_open=rng.uniform(0.7, 1.1))
            # The tendril hangs behind the lip, curves around the bulb and
            # joins the trap at the base, leaving the mouth open.
            side = Vector((-out.y,out.x,0.)) * (-1 if k%2 else 1)
            low = base - out * .13 + side * (Rm*1.712) + Vector((0,0,-.066))
            tpts = bezier(tip, tip + side * (Rm*1.424) + Vector((0,0,-drop*.44)), low + Vector((0, 0, -0.03)),
                          attach, 8)
            tube(stems, tpts, [0.0083 - 0.002 * i / 7 for i in range(8)], segs=4, v_scale=5.0)
        # short central rosette shoots
        for k in range(8):
            ph = math.pi * k*.25 + bi
            out = Vector((math.cos(ph), math.sin(ph), 0.0))
            s0 = C + Vector((0,0,.027))
            height = .362+.128*(k%3)+.044*math.sin(bi+k)
            span = .499-.099*(k%3)
            spine = bezier(s0, s0 + Vector((0, 0, 0.16)) + out * 0.03, s0 + Vector((0, 0, height*1.04)) + out * span*.47,
                           s0 + Vector((0, 0, height-.216/(k%3+1))) + out * span, 8)
            widths = [0.009 + .083 * math.sin(math.pi * i / 7) for i in range(8)]
            widths[-1] = 0.003
            leaf(leaves, spine, widths, thick=0.006)
    # ground rosettes rooted in the trough moss, with squat lower pitchers resting on the bed
    bed_z = TROUGH["z0"] + TROUGH["h"] - 0.08
    for ri, (rx, ry, rot0) in enumerate(((-0.95, 0.06, 0.3), (0.9, -0.05, 1.4))):
        Cg = Vector((rx, ry, bed_z + 0.015))
        for k in range(5):
            ph = rot0 + 2 * math.pi * k / 5 + rng.uniform(-0.2, 0.2)
            out = Vector((math.cos(ph), math.sin(ph), 0.0))
            if abs(ry + out.y * 0.36) > TROUGH["y"] - 0.1:
                out = Vector((out.x, out.y * 0.45, 0.0)).normalized()
            reach = rng.uniform(.294,.403)
            spine = bezier(Cg, Cg + out * 0.06 + Vector((0, 0, 0.16)), Cg + out * (reach * 0.75) + Vector((0, 0, 0.14)),
                           Cg + out * reach + Vector((0, 0, 0.05)), 7)
            widths = [0.009 + .073 * math.sin(math.pi * i / 6) ** 0.8 for i in range(7)]
            widths[-1] = 0.004
            leaf(leaves, spine, widths, thick=0.006)
            if k in (0, 3):
                tip = spine[-2].lerp(spine[-1], 0.6)
                H = rng.uniform(.218,.285)
                base = tip + out * 0.1 + Vector((0, 0, 0.0))
                base.z = bed_z + 0.03
                yaw = math.atan2(out.y, out.x) - math.pi / 2
                attach = pitcher(pit, base, H, H * 0.27, yaw, rng.uniform(-0.08, 0.08), lid_open=0.9)
                tpts = bezier(tip, tip + out * 0.04 + Vector((0, 0, 0.02)), base - out * 0.05 + Vector((0, 0, -0.01)),
                              attach, 8)
                tube(stems, tpts, [0.0066 - .0014 * i / 7 for i in range(8)], segs=4, v_scale=5.0)
    for i in range(13):
        rx = -1.61+(i//2)*.542 + .04*math.sin(i)
        ry = (-.174 if i%2 else .183) + .044*math.sin(i*2)
        crown = Vector((rx,ry,bed_z-.028))
        for j in range(8):
            phase = i*.554+j*2.4
            radial = Vector((math.cos(phase),math.sin(phase),0.))
            height = .203+.125*math.sin(phase+1.)**2+.098*(j%2)
            length = .112+.101*math.cos(i+3.*j)**2+.067*(j%2)
            spine = []
            for k in range(6):
                t = k/5
                spine.append(crown+radial*(length*t)+Vector((0,0,height*t*(2.18-1.37*t))))
            leaf(leaves,spine,[.01,.033,.069,.068,.052,.002],cup=.544)
    return (finish(leaves, "Nepenthes_Leaves", mats["leaf"]), finish(pit, "Nepenthes_Pitchers", mats["pitcher"]),
            finish(stems, "Nepenthes_Tendrils", mats["leaf"]))


from math import pi, sin, cos, sqrt, floor, atan2, hypot
from mathutils import Vector as V, Matrix

TAU = 2*pi
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
GEO = {}
GROUP = ''
SCALE = 1.0


def group(label):
    global GROUP
    GROUP = label


def emit(m, vertices, faces, tex=None, smooth=False):
    # Keep cohesive components together while preserving UV corners and creases.
    pts, polys, charts, mats, soft = GEO.setdefault(GROUP, ([],[],[],[],[]))
    start = len(pts)
    p = [V(u) for u in vertices]
    pts.extend(tuple(v*SCALE) for v in p)
    for k,f in enumerate(faces):
        polys.append(tuple(start+i for i in f))
        mats.append(m)
        soft.append(smooth[k] if isinstance(smooth,list) else smooth)
        if tex is not None and tex[k] is not None:
            charts.extend(tex[k])
        else:
            n = (p[f[1]]-p[f[0]]).cross(p[f[2]]-p[f[0]])
            ax = max(range(3),key=lambda i:abs(n[i]))
            u,v = [(1,2),(0,2),(0,1)][ax]
            charts.extend((p[i][u]*2.5,p[i][v]*2.5) for i in f)


def assemble():
    for label,(pts,polys,charts,keys,soft) in GEO.items():
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(pts,[],polys)
        ids = {}
        for k in keys:
            if k not in ids:
                ids[k] = len(ids)
                mesh.materials.append(k)
        layer = mesh.uv_layers.new(name='Grain')
        layer.data.foreach_set('uv',[a for pair in charts for a in pair])
        mesh.polygons.foreach_set('material_index',[ids[k] for k in keys])
        mesh.polygons.foreach_set('use_smooth',soft)
        mesh.update()
        obj = bpy.data.objects.new(label,mesh)
        bpy.context.scene.collection.objects.link(obj)


def basis(normal):
    w = V(normal).normalized()
    u = (Y if abs(w.y)<.9 else Z).cross(w).normalized()
    return u, w.cross(u), w


def loft(m, rows, end=True, smooth=True, repeats=None, vscale=2.5, closed=False, planar=None):
    """Skin rows of circular sections. Caps are planar and side UVs follow the surface."""
    n = len(rows[0])
    pts = [V(c) for ring in rows for c in ring]
    perimeter = [0]
    for j in range(n):
        perimeter.append(perimeter[-1]+(pts[j]-pts[(j+1)%n]).length)
    rep = max(1,round(perimeter[-1]*vscale)) if repeats is None else repeats
    u = [x*rep/perimeter[-1] for x in perimeter]
    faces, uv, shading = [],[],[]
    v = 0
    for k in range(len(rows)-1+int(closed)):
        a, b = k*n, ((k+1)%len(rows))*n
        h = v+(pts[b]-pts[a]).length*vscale
        for j in range(n):
            l = (j+1)%n
            f = (a+j,a+l,b+l,b+j)
            faces.append(f)
            uv.append([planar(pts[i]) for i in f] if planar else
                      [(u[j],v),(u[j+1],v),(u[j+1],h),(u[j],h)])
            shading.append(smooth[k] if isinstance(smooth,list) else smooth)
        v = h
    if end and not closed:
        for f in (tuple(reversed(range(n))),tuple(range(len(pts)-n,len(pts)))):
            faces.append(f)
            uv.append([planar(pts[i]) for i in f] if planar else None)
            shading.append(False)
    emit(m,pts,faces,uv,shading)


def turn(m, center, profile, n=32, axis=Z, closed=False, smooth=True, planar=None, phase=0):
    u,v,w = basis(axis)
    c = V(center)
    dirs = [u*cos(TAU*j/n+phase)+v*sin(TAU*j/n+phase) for j in range(n)]
    rows = [[c+h*w+r*d for d in dirs] for r,h in profile]
    loft(m,rows,closed=closed,smooth=smooth,planar=planar)


def axle(m, a, b, r, n=16, bevel=0):
    a, b = V(a), V(b)
    L = (b-a).length
    q = min(bevel,L*.33,r*.42)
    profile = [(r-q,0),(r,q),(r,L-q),(r-q,L)] if q else [(r,0),(r,L)]
    turn(m,a,profile,n,b-a,smooth=(n>8))


def drum(m, c, radius, length, n=32, axis=Z, bevel=0):
    off = V(axis).normalized()*(length*.5)
    axle(m,V(c)-off,V(c)+off,radius,n,bevel)


def box(m,c,size,ch=0,rot=None):
    a,b,h = (x*.5 for x in size)
    c = V(c)
    rows = []
    cut = min(ch,a*.48,b*.48,h*.48)
    for z,q in ([(-h,cut),(-h+cut,0),(h-cut,0),(h,cut)] if cut else [(-h,0),(h,0)]):
        xx,yy = a-q,b-q
        row=[]
        for sx,sy in ((1,1),(-1,1),(-1,-1),(1,-1)):
            if cut:
                r = cut - q*.7
                ends = ((xx,yy-r),(xx-r,yy))
                if sx*sy<0: ends = ends[::-1]
            else:
                ends = ((xx,yy),)
            for x,y in ends:
                pt = V((sx*x,sy*y,z))
                row.append(c+(rot@pt if rot else pt))
        rows.append(row)
    loft(m,rows,smooth=False)


def lettering(x,y,word,size,spacing=1):
    # Five-column engraved lettering. Origin at centre, +Y upward.
    alphabet = {'0':(14,17,19,21,25,17,14),'1':(4,12,4,4,4,4,14),
                '2':(14,17,1,2,4,8,31),'3':(30,1,1,14,1,1,30),
                '4':(2,6,10,18,31,2,2),'5':(31,16,16,30,1,1,30),
                '6':(14,16,16,30,17,17,14),'7':(31,1,2,4,4,8,8),
                '8':(14,17,17,14,17,17,14),'9':(14,17,17,15,1,1,14),
                'A':(14,17,17,31,17,17,17),'B':(30,17,17,30,17,17,30),
                'C':(15,16,16,16,16,16,15),'D':(30,17,17,17,17,17,30),
                'E':(31,16,16,30,16,16,31),'F':(31,16,16,30,16,16,16),
                'G':(15,16,16,23,17,17,15),'H':(17,17,17,31,17,17,17),
                'I':(31,4,4,4,4,4,31),'J':(7,2,2,2,2,18,12),
                'K':(17,18,20,24,20,18,17),'L':(16,16,16,16,16,16,31),
                'M':(17,27,21,21,17,17,17),'N':(17,17,25,21,19,17,17),
                'O':(14,17,17,17,17,17,14),'P':(30,17,17,30,16,16,16),
                'Q':(14,17,17,17,21,18,13),'R':(30,17,17,30,20,18,17),
                'S':(15,16,16,14,1,1,30),'T':(31,4,4,4,4,4,4),
                'U':(17,17,17,17,17,17,14),'V':(17,17,17,17,17,10,4),
                'W':(17,17,17,21,21,21,10),'X':(17,17,10,4,10,17,17),
                'Y':(17,17,10,4,4,4,4),'Z':(31,1,2,4,8,16,31),
                '.':(0,0,0,0,0,0,4),' ':(0,0,0,0,0,0,0)}
    i=floor(x/size+((5+spacing)*len(word)-spacing)*.5)
    j=floor(3.5-y/size)
    if not (0<=i<(5+spacing)*len(word) and 0<=j<7):
        return False
    k=i%(5+spacing)
    return k<5 and (alphabet[word[i//(5+spacing)]][j] & (16>>k))


def nameplate(m,centre,sx,sy,angle,words):
    # The dark inlay has a physical edge and remains legible at inspection
    # distance even on a renderer without texture filtering.
    basis=Matrix.Rotation(angle,3,'X')
    p=V(centre)
    size=min(.884*sx/(len(words)*6),sy*.064)
    for j in range(-3,4):
        n=len(words)*6
        start=None
        for i in range(-n,n+2,2):
            active=lettering(i*.5+.25,j,words,1.)
            if start is None and active:
                start=i
            if start is not None and not active:
                w=.5*(i-start)
                loc=p+basis@V((.25*(start+i)*size,j*size,-.0008))
                box(m,loc,(w*size,size*.998,.004),0,basis)
                start=None



def build():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    mats = {
        "iron": make_material("Weathered_Wrought_Iron", tex_iron, 0.8),
        "copper": make_material("Aged_Copper_Wire", tex_copper, 0.6),
        "slate": make_material("Wet_Welsh_Slate", tex_slate, 1.0),
        "limestone": make_material("Mossy_Limestone", tex_limestone, 0.9),
        "moss": make_material("Sphagnum_Moss", tex_moss, 1.0),
        "leaf": make_material("Nepenthes_Leaf", tex_leaf, 0.7, size=512),
        "pitcher": make_material("Nepenthes_Pitcher", tex_pitcher, 0.8, size=512),
    }
    objs = [build_ironwork(mats), build_footings(mats), build_trough(mats), build_trough_moss(mats)]
    objs += list(build_baskets(mats))
    objs += list(build_plants(mats))

    GEO.clear()
    group('Slate - botanical plate and retaining pins')
    box(mats['copper'], (0,-.53,.324),(1.258,.033,.228),.008)
    nameplate(mats['iron'], (0,-.547,.324),1.205,.278,pi/2,'NEPENTHES')
    for sign in (-1,1):
        drum(mats['iron'],(.576*sign,-.547,.324),.023,.015,9,-Y,.003)
    assemble()
    objs.append(bpy.data.objects['Slate - botanical plate and retaining pins'])
    tris = 0
    for ob in objs:
        ob.data.calc_loop_triangles()
        tris += len(ob.data.loop_triangles)
    print(f"BUILD b004: {len(objs)} objects, {tris} triangles")
    return objs


ALLOWED_EXT = {"KHR_materials_clearcoat", "KHR_texture_transform", "KHR_materials_emissive_strength"}


def export(out_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "b004.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(tmp), export_format="GLB", export_image_format="JPEG", export_jpeg_quality=80,
            export_yup=True, export_apply=True, export_cameras=False, export_lights=False,
            export_animations=False, export_skins=False, export_morph=False,
        )
        glb = tmp.read_bytes()
    jl = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl = struct.unpack_from("<I", glb, bo)[0]
    blob = glb[bo + 8:bo + 8 + bl]
    n = doc["buffers"][0]["byteLength"]
    doc["buffers"][0] = {"byteLength": n,
                         "uri": "data:application/octet-stream;base64," + base64.b64encode(blob[:n]).decode("ascii")}
    for m in doc.get("materials", []):
        ext = m.get("extensions", {})
        for k in list(ext):
            if k not in ALLOWED_EXT:
                del ext[k]
        if not ext:
            m.pop("extensions", None)
    for key in ("extensionsUsed", "extensionsRequired"):
        if key in doc:
            doc[key] = [e for e in doc[key] if e in ALLOWED_EXT]
            if not doc[key]:
                del doc[key]
    pathlib.Path(out_path).write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"EXPORTED {out_path}: {pathlib.Path(out_path).stat().st_size} bytes")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = None
    for i, a in enumerate(args):
        if a == "--out" and i + 1 < len(args):
            out = args[i + 1]
    build()
    if out:
        export(out)
    blend = None
    for i, a in enumerate(args):
        if a == "--blend" and i + 1 < len(args):
            blend = args[i + 1]
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=blend)

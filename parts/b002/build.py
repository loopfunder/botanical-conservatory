"""Procedural Blender builder for b002: Giant Bird-of-Paradise Pavilion (CC0-1.0)."""
import math
import bpy
import bmesh
from mathutils import Matrix, Vector


# Coordinate convention:
#   Blender (+Z up): (bx, by, bz) -> glTF (+Y up): (bx, bz, -by).
#   Front faces glTF +Z (Blender -Y).

TEX_SIZE = 256


def _hash2(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0x7FFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def _vnoise(x, y, period, seed):
    fx = x * period
    fy = y * period
    ix = int(math.floor(fx))
    iy = int(math.floor(fy))
    tx = fx - ix
    ty = fy - iy
    tx = tx * tx * (3.0 - 2.0 * tx)
    ty = ty * ty * (3.0 - 2.0 * ty)
    x0 = ix % period
    x1 = (ix + 1) % period
    y0 = iy % period
    y1 = (iy + 1) % period
    a = _hash2(x0, y0, seed)
    b = _hash2(x1, y0, seed)
    c = _hash2(x0, y1, seed)
    d = _hash2(x1, y1, seed)
    return (a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty


def _fbm(u, v, base_freq, octaves, seed):
    val = 0.0
    amp = 0.5
    freq = base_freq
    norm = 0.0
    for o in range(octaves):
        val += amp * _vnoise(u, v, freq, seed + o * 31)
        norm += amp
        amp *= 0.5
        freq *= 2
    return val / norm


def _clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def _make_pbr_material(name, base_rgb, rough, metal, seed, pattern="grain", coat=0.0, coat_rough=0.2):
    size = TEX_SIZE
    n_pix = size * size
    alb = [1.0] * (n_pix * 4)
    orm = [1.0] * (n_pix * 4)
    nrm = [1.0] * (n_pix * 4)
    heights = [0.0] * n_pix

    br, bg, bb = base_rgb
    sr = _clamp(br ** (1.0 / 2.2))
    sg = _clamp(bg ** (1.0 / 2.2))
    sb = _clamp(bb ** (1.0 / 2.2))

    for py in range(size):
        v = py / size
        row = py * size
        for px in range(size):
            u = px / size
            idx = row + px
            f1 = _fbm(u, v, 8, 3, seed)
            f2 = _fbm(u, v, 24, 2, seed + 97)

            if pattern == "blossom":
                # UV zones: u<0.35 burnt-orange sepals, 0.35..0.70 cobalt-violet petals, >=0.70 plum spathe
                if u < 0.35:
                    cr, cg, cb = 0.94, 0.44, 0.12
                elif u < 0.70:
                    cr, cg, cb = 0.18, 0.34, 0.92
                else:
                    cr, cg, cb = 0.48, 0.16, 0.22
                h = 0.6 * f1 + 0.4 * f2
                shade = 0.85 + 0.30 * h
                r_var = _clamp(rough + 0.08 * (f2 - 0.5))
                m_var = metal
                p4 = idx * 4
                alb[p4] = _clamp(cr * shade)
                alb[p4 + 1] = _clamp(cg * shade)
                alb[p4 + 2] = _clamp(cb * shade)
                alb[p4 + 3] = 1.0
            elif pattern == "travertine":
                vein = _fbm(u * 0.5, v * 2.5, 10, 3, seed)
                course = abs((v * 5.0) - round(v * 5.0))
                seam = 1.0 if course < 0.03 else 0.0
                h = (0.55 * vein + 0.45 * f2) * (1.0 - 0.5 * seam)
                shade = 0.84 + 0.32 * h - 0.18 * seam
                r_var = _clamp(rough + 0.09 * (f2 - 0.5))
                m_var = metal
            elif pattern == "terracotta":
                speck = _fbm(u, v, 28, 2, seed + 17)
                ring = 0.5 + 0.5 * math.sin(v * 34.0 + f1 * 2.5)
                h = 0.5 * ring + 0.5 * speck
                shade = 0.80 + 0.38 * h
                r_var = _clamp(rough + 0.08 * (0.5 - speck))
                m_var = metal
            elif pattern == "leaf":
                midrib = math.exp(-abs((u - 0.5) * 16.0)) * 0.4
                veins = 0.5 + 0.5 * math.sin((abs(u - 0.5) * 24.0 + v * 10.0) * 1.5)
                h = 0.45 * f1 + 0.35 * veins + midrib
                shade = 0.80 + 0.36 * f1 + 0.14 * midrib
                r_var = _clamp(rough + 0.10 * (f2 - 0.5) - 0.06 * midrib)
                m_var = metal
            elif pattern == "brass":
                brush = _vnoise(u * 0.3, v * 4.0, 24, seed)
                patina = _fbm(u, v, 6, 3, seed + 53)
                h = 0.4 * brush + 0.6 * patina
                shade = 0.85 + 0.30 * patina - 0.10 * (1.0 - brush)
                r_var = _clamp(rough + 0.14 * (1.0 - patina))
                m_var = _clamp(metal - 0.12 * (1.0 - patina))
            elif pattern == "iron":
                h = _fbm(u, v, 16, 3, seed)
                shade = 0.80 + 0.40 * h
                r_var = _clamp(rough + 0.14 * (0.5 - h))
                m_var = _clamp(metal - 0.08 * (1.0 - h))
            else:
                h = 0.65 * f1 + 0.35 * f2
                shade = 0.78 + 0.44 * h
                r_var = _clamp(rough + 0.08 * (f2 - 0.5))
                m_var = metal

            heights[idx] = h
            p4 = idx * 4
            if pattern != "blossom":
                alb[p4] = _clamp(sr * shade)
                alb[p4 + 1] = _clamp(sg * shade)
                alb[p4 + 2] = _clamp(sb * shade)
                alb[p4 + 3] = 1.0

            orm[p4] = _clamp(0.75 + 0.25 * h)
            orm[p4 + 1] = r_var
            orm[p4 + 2] = m_var
            orm[p4 + 3] = 1.0

    bump = 2.0 if pattern in ("travertine", "terracotta", "leaf") else 1.2
    for py in range(size):
        ym = (py - 1) % size
        yp = (py + 1) % size
        row = py * size
        for px in range(size):
            xm = (px - 1) % size
            xp = (px + 1) % size
            dx = (heights[row + xp] - heights[row + xm]) * bump
            dy = (heights[yp * size + px] - heights[ym * size + px]) * bump
            nx, ny, nz = -dx, -dy, 1.0
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            p4 = (row + px) * 4
            nrm[p4] = _clamp(0.5 + 0.5 * (nx / ln))
            nrm[p4 + 1] = _clamp(0.5 + 0.5 * (ny / ln))
            nrm[p4 + 2] = _clamp(0.5 + 0.5 * (nz / ln))
            nrm[p4 + 3] = 1.0

    def _pack_img(suffix, data, srgb):
        img = bpy.data.images.new(f"{name}_{suffix}", width=size, height=size, alpha=False)
        img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        img.pixels.foreach_set(data)
        img.pack()
        return img

    mat = bpy.data.materials.new(name)
    mat.use_backface_culling = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = _pack_img("albedo", alb, True)
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = _pack_img("orm", orm, False)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = _pack_img("normal", nrm, False)
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.8
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _apply_box_uv(bm, scale=0.45):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if az >= ax and az >= ay:
                l[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                l[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                l[uv_layer].uv = (co.x * scale, co.z * scale)


def _finalize_object(name, bm, mat, uv_scale=0.45, custom_uv=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not custom_uv:
        _apply_box_uv(bm, uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _add_box(bm, cx, cy, cz, sx, sy, sz, rot_mat=None):
    m = Matrix.Translation((cx, cy, cz))
    if rot_mat is not None:
        m = m @ rot_mat
    m = m @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def _add_prism_extrude(bm, pts_xy, z0, z1):
    bot = [bm.verts.new((x, y, z0)) for (x, y) in pts_xy]
    top = [bm.verts.new((x, y, z1)) for (x, y) in pts_xy]
    n = len(pts_xy)
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))


def _add_tube(bm, points, radii, segs=8, cap_ends=True):
    rings = []
    n_pts = len(points)
    prev_up = Vector((0.0, 0.0, 1.0))
    for i, p in enumerate(points):
        if i == 0:
            tang = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            tang = (points[-1] - points[-2]).normalized()
        else:
            tang = (points[i + 1] - points[i - 1]).normalized()
        if abs(tang.dot(prev_up)) > 0.96:
            prev_up = Vector((1.0, 0.0, 0.0))
        side = tang.cross(prev_up).normalized()
        up = side.cross(tang).normalized()
        prev_up = up
        r = radii[i]
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(p + (side * math.cos(ang) + up * math.sin(ang)) * r))
        rings.append(ring)

    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _add_lathe_at(bm, ox, oy, profile_rz, segs=12):
    rings = []
    for r, z in profile_rz:
        if r <= 1e-5:
            rings.append([bm.verts.new((ox, oy, z))])
        else:
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                ring.append(bm.verts.new((ox + r * math.cos(a), oy + r * math.sin(a), z)))
            rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            v0 = r0[0]
            for s in range(segs):
                bm.faces.new((v0, r1[s], r1[(s + 1) % segs]))
        elif len(r0) > 1 and len(r1) == 1:
            v1 = r1[0]
            for s in range(segs):
                bm.faces.new((r0[s], v1, r0[(s + 1) % segs]))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))


def _add_paddle_leaf(bm, base_pt, dir_xy, pitch_up, length, width, seed_idx):
    """Sculpt a closed manifold Strelitzia paddle leaf with V-fold midrib and wind-splits."""
    n_seg = 10
    d3 = Vector((dir_xy.x * math.cos(pitch_up), dir_xy.y * math.cos(pitch_up), math.sin(pitch_up))).normalized()
    side = Vector((-dir_xy.y, dir_xy.x, 0.0)).normalized()
    up = side.cross(d3).normalized()

    top_rows = []
    bot_rows = []
    ht = 0.011
    for i in range(n_seg):
        t = i / (n_seg - 1)
        arch = length * t
        droop = -0.34 * length * (t ** 2.1)
        wave = 0.03 * math.sin(t * 7.5 + seed_idx)
        center = base_pt + d3 * arch + Vector((0.0, 0.0, droop)) + side * wave
        w_env = math.sin(max(0.06, min(0.99, t)) ** 0.72 * math.pi)
        # Natural botanical wind-split notches on two stations
        if i in (3, 6) and (seed_idx + i) % 2 == 0:
            w_env *= 0.62
        hw = max(0.024, width * 0.5 * w_env)
        # 5 cross-section points across leaf width: -hw, -hw*0.45, 0 (midrib), +hw*0.45, +hw
        xs = [-hw, -hw * 0.45, 0.0, hw * 0.45, hw]
        zs = [0.04 * hw, 0.01 * hw, -0.04 * hw, 0.01 * hw, 0.04 * hw]
        t_row = []
        b_row = []
        for x_off, z_off in zip(xs, zs):
            p = center + side * x_off + up * z_off
            t_row.append(bm.verts.new(p + up * ht))
            b_row.append(bm.verts.new(p - up * ht))
        top_rows.append(t_row)
        bot_rows.append(b_row)

    for i in range(n_seg - 1):
        for j in range(4):
            bm.faces.new((top_rows[i][j], top_rows[i][j + 1], top_rows[i + 1][j + 1], top_rows[i + 1][j]))
            bm.faces.new((bot_rows[i][j + 1], bot_rows[i][j], bot_rows[i + 1][j], bot_rows[i + 1][j + 1]))
        bm.faces.new((top_rows[i][0], top_rows[i + 1][0], bot_rows[i + 1][0], bot_rows[i][0]))
        bm.faces.new((top_rows[i + 1][-1], top_rows[i][-1], bot_rows[i][-1], bot_rows[i + 1][-1]))
    for j in range(4):
        bm.faces.new((bot_rows[0][j], bot_rows[0][j + 1], top_rows[0][j + 1], top_rows[0][j]))
        bm.faces.new((top_rows[-1][j], top_rows[-1][j + 1], bot_rows[-1][j + 1], bot_rows[-1][j]))


def _add_uv_cone(bm, uv_layer, p0, p1, r0, r1, u_val, v_val, segs=6):
    tang = (p1 - p0).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    s1 = tang.cross(ref).normalized()
    s2 = s1.cross(tang).normalized()
    ring0 = []
    ring1 = []
    for s in range(segs):
        a = 2.0 * math.pi * s / segs
        d = s1 * math.cos(a) + s2 * math.sin(a)
        ring0.append(bm.verts.new(p0 + d * r0))
        ring1.append(bm.verts.new(p1 + d * r1))
    faces = []
    for s in range(segs):
        sn = (s + 1) % segs
        faces.append(bm.faces.new((ring0[s], ring0[sn], ring1[sn], ring1[s])))
    faces.append(bm.faces.new(list(reversed(ring0))))
    faces.append(bm.faces.new(ring1))
    for f in faces:
        for l in f.loops:
            l[uv_layer].uv = (u_val, v_val)


def build():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)

    m_brass = _make_pbr_material("Aged_Brass", (0.302, 0.169, 0.036), 0.29, 0.91, 201, "brass", coat=0.25, coat_rough=0.18)
    m_moss = _make_pbr_material("Humus_Moss_Bed", (0.015, 0.037, 0.006), 0.94, 0.00, 202, "grain")
    m_blossom = _make_pbr_material("Strelitzia_Blossom", (0.256, 0.047, 0.084), 0.41, 0.00, 203, "blossom", coat=0.22, coat_rough=0.25)
    m_leaf = _make_pbr_material("Strelitzia_Leaf", (0.013, 0.090, 0.011), 0.54, 0.00, 204, "leaf", coat=0.14, coat_rough=0.35)
    m_stalk = _make_pbr_material("Strelitzia_Stalk", (0.056, 0.076, 0.022), 0.58, 0.00, 205, "grain")
    m_terra = _make_pbr_material("Terracotta_Kiln", (0.183, 0.038, 0.015), 0.83, 0.02, 206, "terracotta")
    m_trav = _make_pbr_material("Travertine_Honed", (0.263, 0.199, 0.123), 0.71, 0.02, 207, "travertine")
    m_iron = _make_pbr_material("Wrought_Iron", (0.014, 0.022, 0.018), 0.37, 0.86, 208, "iron")

    # 1. Travertine_Octagonal_Bed (Z = 0 .. 0.5925, glTF Z_front <= 2.65)
    bm = bmesh.new()
    oct_pts = [(2.32 * math.cos(math.radians(22.5 + k * 45.0)), 2.32 * math.sin(math.radians(22.5 + k * 45.0))) for k in range(8)]
    _add_prism_extrude(bm, oct_pts, 0.0, 0.28)
    for k in range(8):
        a0 = math.radians(22.5 + k * 45.0)
        a1 = math.radians(22.5 + (k + 1) * 45.0)
        p0 = Vector((2.10 * math.cos(a0), 2.10 * math.sin(a0), 0.0))
        p1 = Vector((2.10 * math.cos(a1), 2.10 * math.sin(a1), 0.0))
        mid = (p0 + p1) * 0.5
        ang = math.atan2(p1.y - p0.y, p1.x - p0.x)
        if mid.y < -1.80:
            _add_box(bm, mid.x, mid.y, 0.22, (p1 - p0).length, 0.26, 0.34, Matrix.Rotation(ang, 4, 'Z'))
        else:
            _add_box(bm, mid.x, mid.y, 0.40, (p1 - p0).length, 0.28, 0.26, Matrix.Rotation(ang, 4, 'Z'))
            _add_box(bm, mid.x, mid.y, 0.54, (p1 - p0).length + 0.04, 0.34, 0.06, Matrix.Rotation(ang, 4, 'Z'))
    for k in range(8):
        ang = math.radians(k * 45.0)
        px = 2.24 * math.cos(ang)
        py = 2.24 * math.sin(ang)
        if k % 2 == 0:
            px = math.copysign(2.2478, px) if abs(px) > 0.5 else 0.0
            py = math.copysign(2.2478, py) if abs(py) > 0.5 else 0.0
        _add_box(bm, px, py, 0.27, 0.34, 0.34, 0.54, Matrix.Rotation(ang, 4, 'Z'))
        _add_box(bm, px, py, 0.5625, 0.36, 0.36, 0.06, Matrix.Rotation(ang, 4, 'Z'))
    # Stepped front entry stairs reaching Blender Y = -2.65 (glTF Z = +2.65)
    _add_box(bm, 0.0, -2.41, 0.07, 1.54, 0.48, 0.14)
    _add_box(bm, 0.0, -2.27, 0.18, 1.46, 0.36, 0.14)
    _add_box(bm, 0.0, -2.13, 0.28, 1.38, 0.28, 0.14)
    _finalize_object("Travertine_Octagonal_Bed", bm, m_trav, 0.5)

    # 2. Humus_Soil_Bed (lower perimeter bed Z=0.24..0.52 + raised soil mound inside terracotta urn Z=1.10..1.395)
    bm = bmesh.new()
    low_pts = [(2.02 * math.cos(2.0 * math.pi * i / 16), 2.02 * math.sin(2.0 * math.pi * i / 16)) for i in range(16)]
    _add_prism_extrude(bm, low_pts, 0.24, 0.48)
    # Raised soil bed inside the urn (kept strictly inside terracotta inner wall radius 1.00..1.22)
    urn_soil = [(0.98 * math.cos(2.0 * math.pi * i / 16), 0.98 * math.sin(2.0 * math.pi * i / 16)) for i in range(16)]
    _add_prism_extrude(bm, urn_soil, 0.42, 1.20)
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in ret["verts"]:
        v.co = Vector((v.co.x * 1.18, v.co.y * 1.18, 1.19 + v.co.z * 0.205))
    # Small mossy river stones resting on lower soil ring
    for pi in range(8):
        a = math.radians(pi * 45.0 + 18.0)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        for v in ret["verts"]:
            v.co = Vector((1.58 * math.cos(a) + v.co.x * 0.20, 1.58 * math.sin(a) + v.co.y * 0.16, 0.48 + v.co.z * 0.11))
    _finalize_object("Humus_Soil_Bed", bm, m_moss, 0.6)

    # 3. Terracotta_Fluted_Planter (flared 16-sided fluted urn, Z = 0.24 .. 1.34, r_max = 1.512)
    bm = bmesh.new()
    segs = 16
    # Closed solid urn wall profile (outer bottom -> outer rim -> inner wall -> inner floor)
    urn_prof = [
        (0.0, 0.24),
        (1.06, 0.24),
        (1.16, 0.56),
        (1.30, 0.90),
        (1.42, 1.18),
        (1.512, 1.25),
        (1.512, 1.34),
        (1.34, 1.34),
        (1.26, 1.18),
        (1.12, 0.85),
        (0.0, 0.85),
    ]
    _add_lathe_at(bm, 0.0, 0.0, urn_prof, segs=segs)
    # 16 vertical decorative terracotta flutes around outer body
    for fi in range(segs):
        a = 2.0 * math.pi * fi / segs
        d = Vector((math.cos(a), math.sin(a), 0.0))
        _add_tube(bm, [d * 1.07 + Vector((0, 0, 0.30)), d * 1.38 + Vector((0, 0, 1.18))], [0.055, 0.065], segs=6)
    _finalize_object("Terracotta_Fluted_Planter", bm, m_terra, 0.55)

    # 4. Strelitzia_Woody_Stalks (4 clumping canes + 16 arching leaf petioles + 6 flower peduncles)
    bm = bmesh.new()
    canes = [
        Vector((0.0, 0.0, 1.01)),
        Vector((-0.24, 0.18, 1.01)),
        Vector((0.26, -0.14, 1.01)),
        Vector((-0.14, -0.24, 1.01)),
    ]
    for ci, cbase in enumerate(canes):
        top_pt = cbase + Vector((0.08 * math.cos(ci * 1.7), 0.08 * math.sin(ci * 1.7), 1.35 + 0.25 * (ci % 2)))
        mid_pt = (cbase + top_pt) * 0.5 + Vector((0.03 * (-1) ** ci, 0.02, 0.0))
        _add_tube(bm, [cbase, mid_pt, top_pt], [0.135, 0.115, 0.085], segs=10)

    leaf_specs = []
    for li in range(16):
        ang = 2.0 * math.pi * li / 16.0 + 0.18 * (li % 3 - 1)
        d_xy = Vector((math.cos(ang), math.sin(ang), 0.0))
        cane_pt = canes[li % 4] + Vector((0.0, 0.0, 0.65 + 0.10 * (li % 5)))
        reach = 0.85 + 0.42 * (li % 3) * 0.5
        elev = 0.85 + 0.55 * ((li % 4) / 3.0)
        tip = cane_pt + d_xy * reach + Vector((0.0, 0.0, elev))
        mid = cane_pt + d_xy * (reach * 0.48) + Vector((0.0, 0.0, elev * 0.62))
        _add_tube(bm, [cane_pt, mid, tip], [0.045, 0.032, 0.022], segs=6)
        leaf_specs.append((tip - d_xy * 0.04, d_xy, 0.35 - 0.18 * (li % 3), 1.15 + 0.32 * (li % 3) * 0.5, 0.44 + 0.08 * (li % 2), li))

    # 6 flower peduncles rising into the upper crown (Z = 2.9 .. 3.55)
    blossom_specs = []
    for bi in range(6):
        ang = 2.0 * math.pi * bi / 6.0 + 0.35
        d_xy = Vector((math.cos(ang), math.sin(ang), 0.0))
        cane_pt = canes[bi % 4] + Vector((0.0, 0.0, 1.05))
        tip = cane_pt + d_xy * (0.85 + 0.25 * (bi % 2)) + Vector((0.0, 0.0, 1.10 + 0.22 * (bi % 3)))
        mid = cane_pt.lerp(tip, 0.5) + Vector((0.0, 0.0, 0.15))
        _add_tube(bm, [cane_pt, mid, tip], [0.032, 0.024, 0.018], segs=6)
        blossom_specs.append((tip, d_xy, bi))
    _finalize_object("Strelitzia_Woody_Stalks", bm, m_stalk, 0.8)

    # 5. Strelitzia_Paddle_Leaves (16 broad paddle leaves with midribs and wind-splits)
    bm = bmesh.new()
    for base_pt, d_xy, pitch, length, width, idx in leaf_specs:
        _add_paddle_leaf(bm, base_pt, d_xy, pitch, length, width, idx)
    _finalize_object("Strelitzia_Paddle_Leaves", bm, m_leaf, 0.9)

    # 6. Strelitzia_Crane_Blossoms (6 sculpted boat-bract + orange sepals + cobalt petals)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    for b_pt, d_xy, bi in blossom_specs:
        side = Vector((-d_xy.y, d_xy.x, 0.0)).normalized()
        # Horizontal boat-shaped spathe bract (u = 0.85)
        spathe_tip = b_pt + d_xy * 0.40 + Vector((0.0, 0.0, 0.06))
        _add_uv_cone(bm, uv_layer, b_pt - d_xy * 0.04, spathe_tip, 0.042, 0.008, 0.85, 0.5, segs=6)
        # 3 upright burnt-orange sepals (u = 0.18)
        for si in range(3):
            s_base = b_pt + d_xy * (0.10 + 0.06 * si) + Vector((0.0, 0.0, 0.02))
            s_tip = s_base + d_xy * (0.08 * si - 0.02) + side * (0.04 * (si - 1)) + Vector((0.0, 0.0, 0.34 - 0.04 * si))
            _add_uv_cone(bm, uv_layer, s_base, s_tip, 0.026, 0.004, 0.18, 0.5, segs=5)
        # 2 cobalt-violet inner petals (u = 0.52)
        for pi in (-1, 1):
            p_base = b_pt + d_xy * 0.16 + Vector((0.0, 0.0, 0.03))
            p_tip = p_base + d_xy * 0.16 + side * (0.03 * pi) + Vector((0.0, 0.0, 0.22))
            _add_uv_cone(bm, uv_layer, p_base, p_tip, 0.022, 0.004, 0.52, 0.5, segs=5)
    _finalize_object("Strelitzia_Crane_Blossoms", bm, m_blossom, custom_uv=True)

    # 7. WroughtIron_Trellis_Pavilion (perimeter rails, 4 tall ladder columns, diamond-lattice frieze, dome ribs, lectern)
    bm = bmesh.new()
    post_coords = []
    for k in range(8):
        ang = math.radians(22.5 + k * 45.0)
        px, py = 2.02 * math.cos(ang), 2.02 * math.sin(ang)
        post_coords.append((px, py))
        _add_lathe_at(bm, px, py, [(0.055, 0.50), (0.035, 0.60), (0.030, 1.00), (0.042, 1.04), (0.02, 1.06)], segs=8)

    for k in range(8):
        p0 = Vector((post_coords[k][0], post_coords[k][1], 0.0))
        p1 = Vector((post_coords[(k + 1) % 8][0], post_coords[(k + 1) % 8][1], 0.0))
        if (p0.y + p1.y) * 0.5 < -1.80:
            continue
        for rz in (0.64, 0.99):
            _add_tube(bm, [Vector((p0.x, p0.y, rz)), Vector((p1.x, p1.y, rz))], [0.017, 0.017], segs=6)
        for b_i in range(1, 4):
            bp = p0.lerp(p1, b_i / 4.0)
            _add_tube(bm, [Vector((bp.x, bp.y, 0.50)), Vector((bp.x, bp.y, 1.00))], [0.011, 0.011], segs=6)

    r_col = 2.04
    for k in range(4):
        ang = math.radians(k * 90.0)
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        tan_v = Vector((-d.y, d.x, 0.0))
        cx, cy = d.x * r_col, d.y * r_col
        _add_lathe_at(bm, cx, cy, [(0.105, 0.0), (0.105, 0.52), (0.085, 0.65), (0.052, 0.86), (0.042, 0.90)], segs=10)
        for s_off in (-0.085, 0.085):
            _add_tube(bm, [Vector((cx + tan_v.x * s_off, cy + tan_v.y * s_off, 0.52)),
                           Vector((cx + tan_v.x * s_off, cy + tan_v.y * s_off, 4.48))], [0.025, 0.023], segs=6)
        for rz in (1.05, 1.55, 2.05, 2.55, 3.05, 3.55, 3.75, 4.46):
            _add_tube(bm, [Vector((cx - tan_v.x * 0.09, cy - tan_v.y * 0.09, rz)),
                           Vector((cx + tan_v.x * 0.09, cy + tan_v.y * 0.09, rz))], [0.015, 0.015], segs=6)
        # Dome rib from Z=4.46 to apex Z=5.62
        rib_pts = []
        rib_rads = []
        for s_i in range(11):
            t = s_i / 10.0
            rad_xy = r_col * math.cos(t * math.pi * 0.5)
            rz = 4.46 + (5.60 - 4.46) * math.sin(t * math.pi * 0.5)
            rib_pts.append(Vector((d.x * rad_xy, d.y * rad_xy, rz)))
            rib_rads.append(0.032 - 0.006 * t)
        _add_tube(bm, rib_pts, rib_rads, segs=6)

    # Cylindrical diamond-lattice crown frieze (Z = 3.74 .. 4.46)
    z_f0, z_f1 = 3.74, 4.46
    for zr in (z_f0, z_f1):
        pts = [Vector((r_col * math.cos(2.0 * math.pi * i / 32), r_col * math.sin(2.0 * math.pi * i / 32), zr)) for i in range(33)]
        _add_tube(bm, pts, [0.026] * 33, segs=6, cap_ends=False)
    n_x = 16
    for xi in range(n_x):
        a0 = 2.0 * math.pi * xi / n_x
        a1 = 2.0 * math.pi * (xi + 1) / n_x
        p0_lo = Vector((r_col * math.cos(a0), r_col * math.sin(a0), z_f0))
        p1_lo = Vector((r_col * math.cos(a1), r_col * math.sin(a1), z_f0))
        p0_hi = Vector((r_col * math.cos(a0), r_col * math.sin(a0), z_f1))
        p1_hi = Vector((r_col * math.cos(a1), r_col * math.sin(a1), z_f1))
        pm_a = (p0_lo + p1_hi) * 0.5
        pm_a = Vector((pm_a.x, pm_a.y, 0.0)).normalized() * r_col + Vector((0, 0, pm_a.z))
        _add_tube(bm, [p0_lo, pm_a, p1_hi], [0.015, 0.015, 0.015], segs=5)
        _add_tube(bm, [p1_lo, pm_a, p0_hi], [0.015, 0.015, 0.015], segs=5)

    # Top dome collar & front-left lectern post
    _add_lathe_at(bm, 0.0, 0.0, [(0.0, 5.45), (0.14, 5.50), (0.16, 5.62), (0.09, 5.678), (0.0, 5.678)], segs=12)
    _add_tube(bm, [Vector((-0.86, -2.38, 0.0)), Vector((-0.86, -2.38, 0.86))], [0.030, 0.025], segs=8)
    _add_box(bm, -0.86, -2.38, 0.04, 0.16, 0.16, 0.08)
    _finalize_object("WroughtIron_Trellis_Pavilion", bm, m_iron, 0.8)

    # 8. Bronze_Bracing_And_Plaque (urn hoops+straps, rail finials, cupola spire Z=6.21, front plaque)
    bm = bmesh.new()
    # Two horizontal bronze tension hoops + 8 vertical straps clasping terracotta urn
    for zh, rh in ((0.62, 1.19), (1.06, 1.375)):
        pts = [Vector((rh * math.cos(2.0 * math.pi * i / 32), rh * math.sin(2.0 * math.pi * i / 32), zh)) for i in range(33)]
        _add_tube(bm, pts, [0.022] * 33, segs=6, cap_ends=False)
    for k in range(8):
        a = 2.0 * math.pi * k / 8.0 + 0.19
        d = Vector((math.cos(a), math.sin(a), 0.0))
        _add_tube(bm, [d * 1.17 + Vector((0, 0, 0.606)), d * 1.40 + Vector((0, 0, 1.16))], [0.020, 0.020], segs=6)

    for px, py in post_coords:
        _add_lathe_at(bm, px, py, [(0.0, 1.03), (0.042, 1.05), (0.045, 1.10), (0.026, 1.16), (0.0, 1.20)], segs=8)

    # Tall turned bronze cupola spire finial (Z = 5.64 .. 6.21)
    _add_lathe_at(bm, 0.0, 0.0, [
        (0.0, 5.64), (0.10, 5.67), (0.085, 5.78), (0.11, 5.88), (0.055, 6.02), (0.022, 6.14), (0.0, 6.21)
    ], segs=14)

    # Front-left angled brass botanical plaque
    _add_box(bm, -0.86, -2.38, 0.87, 0.44, 0.32, 0.035, Matrix.Rotation(math.radians(32.0), 4, 'X'))
    _finalize_object("Bronze_Bracing_And_Plaque", bm, m_brass, 1.0)


if __name__ == "__main__":
    import base64
    import json
    import pathlib
    import struct
    import sys
    import tempfile

    out_path = None
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for i, a in enumerate(args):
        if a == "--out" and i + 1 < len(args):
            out_path = args[i + 1]
    if not out_path:
        raise SystemExit("Usage: blender -b -P build.py -- --out <path.gltf>")

    build()
    with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as tf:
        tmp_glb = tf.name
    try:
        bpy.ops.export_scene.gltf(
            filepath=tmp_glb,
            export_format="GLB",
            export_image_format="JPEG",
            export_image_quality=82,
            export_yup=True,
            export_apply=True,
        )
        glb = pathlib.Path(tmp_glb).read_bytes()
    finally:
        p = pathlib.Path(tmp_glb)
        if p.exists():
            p.unlink()

    json_len = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_len = struct.unpack_from("<I", glb, bin_off)[0]
    bin_chunk = glb[bin_off + 8:bin_off + 8 + bin_len]
    exact_len = doc["buffers"][0]["byteLength"]
    doc["buffers"][0] = {
        "byteLength": exact_len,
        "uri": "data:application/octet-stream;base64," + base64.b64encode(bin_chunk[:exact_len]).decode("ascii"),
    }
    pathlib.Path(out_path).write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")

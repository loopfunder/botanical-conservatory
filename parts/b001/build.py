"""Procedural Blender builder for b001: Victorian Staghorn Fern Alcove (CC0-1.0)."""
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


def _srgb_to_linear_approx(c):
    return c ** 2.2


def _make_pbr_material(name, base_rgb, rough, metal, seed, pattern="grain", coat=0.0, coat_rough=0.2):
    size = 208 if pattern in ("ashlar","grain","iron") else TEX_SIZE
    n_pix = size * size
    alb = [1.0] * (n_pix * 4)
    orm = [1.0] * (n_pix * 4)
    nrm = [1.0] * (n_pix * 4)
    heights = [0.0] * n_pix

    br, bg, bb = base_rgb
    # Target encoded values in sRGB image to yield desired average albedo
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

            if pattern == "ashlar":
                course = int(v * 6.0)
                seam_y = abs((v * 6.0) - round(v * 6.0))
                u_shift = (u * 3.0 + (0.5 if course % 2 else 0.0))
                seam_x = abs(u_shift - round(u_shift))
                mortar = .437 if (seam_y < 0.024 or seam_x < 0.017) else 0.0
                h = (0.6 * f1 + 0.4 * f2) * (1.0 - 0.65 * mortar)
                shade = 0.85 + 0.30 * h - 0.25 * mortar
                r_var = _clamp(rough + 0.08 * (f2 - 0.5) + 0.08 * mortar)
                m_var = metal
            elif pattern == "bark":
                streak = _fbm(u * 2.0, v * 0.5, 12, 3, seed)
                ridge = 0.5 + 0.5 * math.sin(u * 38.0 + streak * 5.0)
                h = 0.55 * ridge + 0.45 * f2
                shade = 0.72 + 0.55 * h
                r_var = _clamp(rough + 0.06 * (0.5 - ridge))
                m_var = metal
            elif pattern == "frond":
                vein = math.exp(-abs((u - 0.5) * 14.0)) * 0.45
                ribs = 0.5 + 0.5 * math.sin((v * 18.0 + abs(u - 0.5) * 10.0))
                h = 0.5 * f1 + 0.3 * ribs + vein
                shade=.707+.443*f1+.659*vein+.09*ribs
                r_var = _clamp(rough + 0.08 * (f2 - 0.5) - 0.08 * vein)
                m_var = metal
            elif pattern == "brass":
                brush = _vnoise(u * 0.3, v * 4.0, 24, seed)
                patina = _fbm(u, v, 6, 3, seed + 53)
                h = 0.4 * brush + 0.6 * patina
                shade = 0.85 + 0.30 * patina - 0.10 * (1.0 - brush)
                r_var = _clamp(rough + 0.14 * (1.0 - patina))
                m_var = _clamp(metal - 0.12 * (1.0 - patina))
            elif pattern == "iron":
                hammer = _fbm(u, v, 16, 3, seed)
                h = hammer
                shade = 0.80 + 0.40 * hammer
                r_var = _clamp(rough + 0.15 * (0.5 - hammer))
                m_var = _clamp(metal - 0.08 * (1.0 - hammer))
            else:
                h = 0.65 * f1 + 0.35 * f2
                shade = 0.78 + 0.44 * h
                r_var = _clamp(rough + 0.08 * (f2 - 0.5))
                m_var = metal

            heights[idx] = h
            p4 = idx * 4
            alb[p4] = _clamp(sr * shade)
            alb[p4 + 1] = _clamp(sg * shade)
            alb[p4 + 2] = _clamp(sb * shade)
            alb[p4 + 3] = 1.0

            ao = _clamp(0.75 + 0.25 * h)
            orm[p4] = ao
            orm[p4 + 1] = r_var
            orm[p4 + 2] = m_var
            orm[p4 + 3] = 1.0

    # Derive tangent-space normal map from height field
    bump_strength = 2.4 if pattern in ("ashlar", "bark", "frond") else 1.2
    for py in range(size):
        ym = (py - 1) % size
        yp = (py + 1) % size
        row = py * size
        for px in range(size):
            xm = (px - 1) % size
            xp = (px + 1) % size
            dx = (heights[row + xp] - heights[row + xm]) * bump_strength
            dy = (heights[yp * size + px] - heights[ym * size + px]) * bump_strength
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
    nrm_node.inputs["Strength"].default_value = .315 if pattern in ("bark","grain","wood") else .119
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


def _finalize_object(name, bm, mat, uv_scale=0.45):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if name in ('Humus_Moss_Bed','Mossy_River_Boulders','Cedar_Oak_Mounting_Pillar'):
        for f in bm.faces:f.smooth=True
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


def _add_tube(bm, points, radii, segs=10, cap_ends=True):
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
            offset = (side * math.cos(ang) + up * math.sin(ang)) * r
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _add_lathe(bm, profile_rz, segs=12):
    rings = []
    for r, z in profile_rz:
        if r <= 1e-5:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            v0 = r0[0]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((v0, r1[s], r1[sn]))
        elif len(r0) > 1 and len(r1) == 1:
            v1 = r1[0]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], v1, r0[sn]))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))


def _add_thick_ribbon(bm, spine_pts, half_widths, thickness=0.018):
    """Build a closed, manifold thickened botanical frond ribbon from spine points."""
    n = len(spine_pts)
    top_l, top_r, bot_l, bot_r = [], [], [], []
    for i, p in enumerate(spine_pts):
        if i == 0:
            t = (spine_pts[1] - spine_pts[0]).normalized()
        elif i == n - 1:
            t = (spine_pts[-1] - spine_pts[-2]).normalized()
        else:
            t = (spine_pts[i + 1] - spine_pts[i - 1]).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = t.cross(ref).normalized()
        norm = side.cross(t).normalized()
        hw = half_widths[i]
        ht = thickness * 0.5
        top_l.append(bm.verts.new(p - side * hw + norm * ht))
        top_r.append(bm.verts.new(p + side * hw + norm * ht))
        bot_l.append(bm.verts.new(p - side * hw - norm * ht))
        bot_r.append(bm.verts.new(p + side * hw - norm * ht))

    for i in range(n - 1):
        bm.faces.new((top_l[i], top_r[i], top_r[i + 1], top_l[i + 1]))
        bm.faces.new((bot_r[i], bot_l[i], bot_l[i + 1], bot_r[i + 1]))
        bm.faces.new((top_l[i], top_l[i + 1], bot_l[i + 1], bot_l[i]))
        bm.faces.new((top_r[i + 1], top_r[i], bot_r[i], bot_r[i + 1]))
    bm.faces.new((bot_l[0], bot_r[0], top_r[0], top_l[0]))
    bm.faces.new((top_l[-1], top_r[-1], bot_r[-1], bot_l[-1]))


from math import pi, sin, cos, sqrt, floor, atan2, hypot
from mathutils import Vector as V, Matrix

TAU = 2*pi
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
GEO = {}
GROUP = ''
SCALE = 1.0


def seed(i, j=0):
    n = (i*198491317 ^ j*6542989 ^ 0x85157af5) & 0xffffffff
    n = ((n ^ (n >> 16))*0x7feb352d) & 0xffffffff
    n = ((n ^ (n >> 15))*0x846ca68b) & 0xffffffff
    return ((n ^ (n >> 16)) & 65535)/65535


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


def oval(m, c, radii, n=12, k=6, rot=None):
    x,y,z = radii
    c = V(c)
    u,v,w = (rot@X,rot@Y,rot@Z) if rot else (X,Y,Z)
    dirs = [u*(x*cos(TAU*j/n))+v*(y*sin(TAU*j/n)) for j in range(n)]
    rows = []
    for i in range(k):
        a = pi*((i+.5)/k-.5)
        rows.append([c+w*(z*sin(a))+d*cos(a) for d in dirs])
    loft(m,rows)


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


def radial(a):
    return X*cos(a)+Y*sin(a)


def weave(m,rows,uv,reverse=False):
    # Parametric doubly curved surfaces for petals and leaflets.
    pts = [p for row in rows for p in row]
    st = [q for row in uv for q in row]
    n = len(rows[0])
    faces = []
    for i in range(len(rows)-1):
        for j in range(n-1):
            k = i*n+j
            f = (k,k+n,k+n+1,k+1)
            faces.append(f[::-1] if reverse else f)
    emit(m,pts,faces,[[st[k] for k in f] for f in faces],True)


def place(name,at,angle=0,scale=1):
    p = bpy.data.objects.get(name)
    p.location = at
    p.rotation_euler = (0,0,angle)
    p.scale = (scale,scale,scale)


def linked(name,grouping):
    x = bpy.data.objects.get(name)
    for i,(p,a,s) in enumerate(grouping):
        if i==0:
            key = name
        else:
            key = name+' '+str(i+1)
            copy = bpy.data.objects.new(key,x.data)
            bpy.context.scene.collection.objects.link(copy)
        place(key,p,a,s)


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
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)

    # Materials matching b001 PBR palette
    m_brass = _make_pbr_material("Aged_Brass", (0.301, 0.169, 0.036), 0.29, 0.90, 101, "brass", coat=0.25, coat_rough=0.18)
    m_cedar = _make_pbr_material("Charred_Cedar_Bark", (0.024, 0.017, 0.008), 0.91, 0.01, 102, "bark")
    m_moss = _make_pbr_material("Humus_Moss_Bed", (.022,.049,.011), 0.94, 0.00, 103, "grain")
    m_lime = _make_pbr_material("Limestone_Ashlar", (0.188, 0.161, 0.112), 0.83, 0.02, 104, "ashlar")
    m_gran = _make_pbr_material("Granite_Weathered", (0.064, 0.064, 0.057), 0.81, 0.03, 105, "grain")
    m_frond = _make_pbr_material("Staghorn_Frond", (.021,.117,.038), 0.82, 0.00, 106, "frond")
    m_shield = _make_pbr_material("Shield_Frond", (.162,.139,.047), 0.84, 0.00, 107, "frond")
    m_iron = _make_pbr_material("Wrought_Iron", (0.014, 0.022, 0.018), 0.37, 0.85, 108, "iron")

    # 1. Limestone_Planting_Curb (Blender Z = 0.0 .. 0.615, Y_front = -2.62 -> glTF Z = +2.62)
    bm = bmesh.new()
    oct_pts = []
    r_base = 2.24
    for k in range(8):
        ang = math.radians(22.5 + k * 45.0)
        oct_pts.append((r_base * math.cos(ang), r_base * math.sin(ang)))
    _add_prism_extrude(bm, oct_pts, 0.0, 0.32)
    # Perimeter curb ring (8 segments, leaving front gap around Y < 0 at edge k=5..6)
    for k in range(8):
        a0 = math.radians(22.5 + k * 45.0)
        a1 = math.radians(22.5 + (k + 1) * 45.0)
        p0 = Vector((2.04 * math.cos(a0), 2.04 * math.sin(a0), 0.0))
        p1 = Vector((2.04 * math.cos(a1), 2.04 * math.sin(a1), 0.0))
        mid = (p0 + p1) * 0.5
        if mid.y < -1.75:
            # Low threshold curb behind stairs
            _add_box(bm, mid.x, mid.y, 0.24, (p1 - p0).length, 0.28, 0.36, Matrix.Rotation(math.atan2(p1.y - p0.y, p1.x - p0.x), 4, 'Z'))
        else:
            _add_box(bm, mid.x, mid.y, 0.42, (p1 - p0).length, 0.30, 0.28, Matrix.Rotation(math.atan2(p1.y - p0.y, p1.x - p0.x), 4, 'Z'))
            _add_box(bm, mid.x, mid.y, 0.56, (p1 - p0).length + 0.04, 0.36, 0.07, Matrix.Rotation(math.atan2(p1.y - p0.y, p1.x - p0.x), 4, 'Z'))
    # 8 corner buttress piers reaching X/Y = +-2.3624
    for k in range(8):
        ang = math.radians(k * 45.0)
        px = 2.18 * math.cos(ang)
        py = 2.18 * math.sin(ang)
        # Ensure exact +-2.3624 outer envelope at cardinal piers
        if k % 2 == 0:
            px = math.copysign(2.1824, px) if abs(px) > 0.5 else 0.0
            py = math.copysign(2.1824, py) if abs(py) > 0.5 else 0.0
        _add_box(bm, px, py, 0.28, 0.34, 0.34, 0.56, Matrix.Rotation(ang, 4, 'Z'))
        _add_box(bm, px, py, 0.585, 0.36, 0.36, 0.06, Matrix.Rotation(ang, 4, 'Z'))
    # Front 3 stepped entry stairs extending to Blender Y = -2.62 (glTF Z = +2.62)
    _add_box(bm, 0.0, -2.38, 0.07, 1.56, 0.48, 0.14)
    _add_box(bm, 0.0, -2.24, 0.18, 1.48, 0.36, 0.14)
    _add_box(bm, 0.0, -2.10, 0.29, 1.40, 0.28, 0.14)
    _finalize_object("Limestone_Planting_Curb", bm, m_lime, 0.5)

    # 2. Humus_Moss_Bed (r = 1.96, Z = 0.28 .. 0.815)
    bm = bmesh.new()
    rings_n = 7
    segs_n = 24
    bed_rings = []
    top_center = bm.verts.new((0.0, 0.0, 0.815))
    bot_center = bm.verts.new((0.0, 0.0, 0.28))
    for r_i in range(1, rings_n + 1):
        frac = r_i / rings_n
        rad = 1.96 * frac
        z_top = 0.815 - 0.335 * (frac ** 1.7)
        ring = []
        for s in range(segs_n):
            a = 2.0 * math.pi * s / segs_n
            wobble = 0.025 * math.sin(a * 5.0 + frac * 3.0) * (1.0 - frac)
            ring.append(bm.verts.new((rad * math.cos(a), rad * math.sin(a), z_top + wobble)))
        bed_rings.append(ring)
    for s in range(segs_n):
        sn = (s + 1) % segs_n
        bm.faces.new((top_center, bed_rings[0][s], bed_rings[0][sn]))
    for r_i in range(len(bed_rings) - 1):
        r0, r1 = bed_rings[r_i], bed_rings[r_i + 1]
        for s in range(segs_n):
            sn = (s + 1) % segs_n
            bm.faces.new((r0[s], r1[s], r1[sn], r0[sn]))
    outer_bot = [bm.verts.new((1.96 * math.cos(2.0 * math.pi * s / segs_n), 1.96 * math.sin(2.0 * math.pi * s / segs_n), 0.28)) for s in range(segs_n)]
    for s in range(segs_n):
        sn = (s + 1) % segs_n
        bm.faces.new((bed_rings[-1][s], outer_bot[s], outer_bot[sn], bed_rings[-1][sn]))
        bm.faces.new((bot_center, outer_bot[sn], outer_bot[s]))
    _finalize_object("Humus_Moss_Bed", bm, m_moss, 0.6)

    # 3. Mossy_River_Boulders (8 boulders embedded into moss bed)
    bm = bmesh.new()
    boulder_specs = [
        (1.05, 0.42, 0.56, 0.42, 0.34, 0.26, 0.2),
        (-1.10, 0.35, 0.55, 0.44, 0.36, 0.28, 1.1),
        (0.55, -1.05, 0.54, 0.38, 0.32, 0.25, 2.3),
        (-0.58, -1.08, 0.53, 0.40, 0.34, 0.24, 0.7),
        (0.25, 1.12, 0.57, 0.45, 0.36, 0.30, 1.8),
        (-0.82, 1.05, 0.56, 0.36, 0.32, 0.25, 2.9),
        (1.18, -0.52, 0.52, 0.35, 0.30, 0.23, 0.4),
        (-0.10, -0.78, 0.66, 0.38, 0.34, 0.31, 1.5),
    ]
    for bi, (bx, by, bz, sx, sy, sz, rotz) in enumerate(boulder_specs):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        rot = Matrix.Rotation(rotz, 3, 'Z')
        for v in ret["verts"]:
            n_bump = 0.85 + 0.25 * math.sin(v.co.x * 3.1 + bi) * math.cos(v.co.y * 2.7 - bi)
            p = rot @ Vector((v.co.x * sx * n_bump, v.co.y * sy * n_bump, v.co.z * sz * n_bump))
            v.co = Vector((bx, by, bz)) + p
    _finalize_object("Mossy_River_Boulders", bm, m_gran, 0.8)

    # 4. Cedar_Oak_Mounting_Pillar (central gnarled trunk + angled cedar slabs, Z = 0.19 .. 3.72)
    bm = bmesh.new()
    trunk_paths = [
        (
            [Vector((0.0, 0.0, 0.19)), Vector((0.05, 0.08, 0.95)), Vector((-0.08, 0.14, 1.85)),
             Vector((0.06, 0.04, 2.75)), Vector((-0.04, 0.02, 3.45)), Vector((.018,0,3.525))],
            [0.36, 0.30, 0.26, 0.21, 0.147, .142],
        ),
        (
            [Vector((0.08, 0.04, 0.35)), Vector((0.32, 0.18, 1.15)), Vector((0.52, 0.24, 1.95)),
             Vector((0.66, 0.18, 2.68)), Vector((0.74, 0.10, 3.12))],
            [0.24, 0.20, 0.16, 0.12, 0.07],
        ),
        (
            [Vector((-0.10, -0.06, 0.35)), Vector((-0.34, -0.22, 1.05)), Vector((-0.58, -0.32, 1.88)),
             Vector((-0.78, -0.34, 2.72)), Vector((-0.86, -0.25, 3.22))],
            [0.24, 0.19, 0.15, 0.11, 0.06],
        ),
        (
            [Vector((0.02, -0.10, 0.45)), Vector((0.12, -0.40, 1.25)), Vector((0.18, -0.56, 2.05)),
             Vector((0.20, -0.52, 2.65))],
            [0.20, 0.16, 0.12, 0.07],
        ),
    ]
    for pts, rads in trunk_paths:
        _add_tube(bm, pts, rads, segs=12, cap_ends=True)

    # Rustic charred cedar mounting slabs attached to the trunk arms
    slab_specs = [
        (0.04, -0.36, 2.05, 0.56, 0.16, 0.46, 0.22, 0.0, 0.15),
        (-0.48, -0.26, 2.65, 0.50, 0.15, 0.44, 0.18, 0.2, 0.75),
        (0.46, 0.16, 2.45, 0.48, 0.15, 0.44, 0.20, -0.2, -0.85),
        (-0.18, 0.38, 2.95, 0.44, 0.14, 0.40, 0.15, 0.1, 2.60),
        (-0.70, -0.18, 3.08, 0.42, 0.14, 0.36, 0.25, 0.1, 0.90),
    ]
    for sx, sy, sz, w, th, h, rx, ry, rz in slab_specs:
        rot = Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X')
        _add_box(bm, sx, sy, sz, w, th, h, rot)
    _finalize_object("Cedar_Oak_Mounting_Pillar", bm, m_cedar, 0.7)

    # Colony anchor centers (overlapping the cedar trunk/slabs!)
    colonies = [
        (Vector((0.04, -0.44, 2.08)), Vector((0.0, -1.0, 0.0)), 1.05),
        (Vector((-0.56, -0.34, 2.68)), Vector((-0.78, -0.62, 0.0)), 0.95),
        (Vector((0.54, 0.22, 2.48)), Vector((.975,.214,0)), 0.95),
        (Vector((-0.22, 0.46, 2.98)), Vector((-0.35, 0.94, 0.0)), 0.85),
        (Vector((-0.78, -0.22, 3.12)), Vector((-0.90, -0.42, 0.1)), 0.82),
        (Vector((0.28, -0.36, 1.32)), Vector((0.55, -0.83, 0.0)), 0.85),
    ]

    # 7. WroughtIron_Gothic_Alcove (perimeter rails, 4 Gothic corner arches, cupola, lectern post)
    bm = bmesh.new()
    # 8 perimeter railing posts (skipping front stair opening at k=6..7 edge, keeping posts at all 8 piers)
    for k in range(8):
        ang = math.radians(k * 45.0)
        px = 2.00 * math.cos(ang)
        py = 2.00 * math.sin(ang)
        _add_lathe(bm, [(0.06, 0.56), (0.04, 0.65), (0.035, 1.04), (0.048, 1.09), (0.02, 1.11)], segs=10)
        # Shift last lathe? Better pass offset! Let's build at origin? Wait: _add_lathe builds at (0,0,z)!
    # Clear and rebuild properly with offset support!
    bm.free()

    bm = bmesh.new()

    def _add_lathe_at(ox, oy, profile_rz, segs=10):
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

    # 8 perimeter railing posts + 7 rails (open at front Y < -1.75)
    post_coords = []
    for k in range(8):
        ang = math.radians(22.5 + k * 45.0)
        px = 2.00 * math.cos(ang)
        py = 2.00 * math.sin(ang)
        post_coords.append((px, py))
        _add_lathe_at(px, py, [(0.055, 0.52), (0.036, 0.62), (0.032, 1.04), (0.044, 1.08), (0.02, 1.10)], segs=8)

    for k in range(8):
        p0 = Vector((post_coords[k][0], post_coords[k][1], 0.0))
        p1 = Vector((post_coords[(k + 1) % 8][0], post_coords[(k + 1) % 8][1], 0.0))
        mid = (p0 + p1) * 0.5
        if mid.y < -1.75:
            continue
        for rz in (0.68, 1.03):
            _add_tube(bm, [Vector((p0.x, p0.y, rz)), Vector((p1.x, p1.y, rz))], [0.018, 0.018], segs=6)
        # Vertical picket balusters
        for b_i in range(1, 4):
            bf = b_i / 4.0
            bp = p0.lerp(p1, bf)
            _add_tube(bm, [Vector((bp.x, bp.y, 0.54)), Vector((bp.x, bp.y, 1.04))], [0.012, 0.012], segs=6)

    # 4 tall Gothic iron columns + double-post ladder + arched dome ribs (at 0, 90, 180, 270 deg)
    r_col = 2.02
    for k in range(4):
        ang = math.radians(k * 90.0)
        dir_v = Vector((math.cos(ang), math.sin(ang), 0.0))
        tan_v = Vector((-dir_v.y, dir_v.x, 0.0))
        cx, cy = dir_v.x * r_col, dir_v.y * r_col
        # Cast-iron fluted plinth boot resting on stone curb (Z = 0.0 .. 0.85)
        _add_lathe_at(cx, cy, [(0.11, 0.0), (0.11, 0.55), (0.09, 0.66), (0.055, 0.86), (0.045, 0.90)], segs=10)
        # Twin vertical stile posts with ladder rungs up to eaves Z = 2.38
        for side_s in (-0.09, 0.09):
            px, py = cx + tan_v.x * side_s, cy + tan_v.y * side_s
            _add_tube(bm, [Vector((px, py, 0.55)), Vector((px, py, 2.38))], [0.026, 0.024], segs=8)
        for rz in (0.95, 1.32, 1.68, 2.04, 2.36):
            p_l = Vector((cx - tan_v.x * 0.10, cy - tan_v.y * 0.10, rz))
            p_r = Vector((cx + tan_v.x * 0.10, cy + tan_v.y * 0.10, rz))
            _add_tube(bm, [p_l, p_r], [0.016, 0.016], segs=6)
        # Curved Gothic pointed arch rib from (r_col, 2.34) to cupola apex (0, 0, 4.42)
        rib_pts = []
        rib_rads = []
        for s_i in range(13):
            t = s_i / 12.0
            rad_xy = r_col * ((1.0 - t) ** 0.82)
            rz = 2.34 + (4.42 - 2.34) * math.sin(t * math.pi * 0.5) ** 0.78
            rib_pts.append(Vector((dir_v.x * rad_xy, dir_v.y * rad_xy, rz)))
            rib_rads.append(0.036 - 0.008 * t)
        _add_tube(bm, rib_pts, rib_rads, segs=8)

    # Horizontal wrought-iron eaves ring (Z = 2.36) + upper purlin ring (Z = 3.22, matching rib rad=1.655) + swag arches
    for r_ring, z_ring, rad_tube in ((2.02, 2.36, 0.028), (1.655, 3.22, 0.024)):
        pts = [Vector((r_ring * math.cos(2.0 * math.pi * i / 32), r_ring * math.sin(2.0 * math.pi * i / 32), z_ring)) for i in range(33)]
        _add_tube(bm, pts, [rad_tube] * 33, segs=6, cap_ends=False)
    for k in range(4):
        a0 = math.radians(k * 90.0)
        a1 = math.radians((k + 1) * 90.0)
        swag = []
        for s_i in range(9):
            t = s_i / 8.0
            a = a0 + (a1 - a0) * t
            swag.append(Vector((2.01 * math.cos(a), 2.01 * math.sin(a), 2.36 + 0.30 * math.sin(t * math.pi))))
        _add_tube(bm, swag, [0.018] * 9, segs=6)

    # Central cast-iron ogee dome collar at apex (Z = 4.18 .. 4.68)
    _add_lathe_at(0.0, 0.0, [
        (0.0, 4.18), (0.14, 4.22), (0.20, 4.35), (0.18, 4.50), (0.10, 4.62), (0.06, 4.68), (0.0, 4.68)
    ], segs=14)

    # Front-left iron plaque lectern stand (Blender X = -0.82, Y = -2.35 -> glTF Z = +2.35)
    _add_tube(bm, [Vector((-0.82, -2.35, 0.0)), Vector((-0.82, -2.35, 0.84))], [0.032, 0.026], segs=8)
    _add_box(bm, -0.82, -2.35, 0.04, 0.16, 0.16, 0.08)
    _finalize_object("WroughtIron_Gothic_Alcove", bm, m_iron, 0.8)

    # 8. Brass_Misting_And_Plaque (brass finials, apex spire Z=5.02, overhead mist ring, front plaque)
    bm = bmesh.new()

    def _add_brass_lathe(ox, oy, profile_rz, segs=12):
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

    # Acorn finials on the 8 railing posts
    for px, py in post_coords:
        _add_brass_lathe(px, py, [(0.0, 1.07), (0.042, 1.09), (0.046, 1.14), (0.028, 1.20), (0.0, 1.24)], segs=8)

    # Central turned brass apex spire finial (Z = 4.64 .. 5.02)
    _add_brass_lathe(0.0, 0.0, [
        (0.0, 4.64), (0.075, 4.66), (0.06, 4.74), (0.082, 4.82), (0.045, 4.92), (0.015, 5.00), (0.0, 5.02)
    ], segs=14)

    # Overhead brass misting ring (r = 1.16, Z = 3.66) + 4 radial feed arms connecting directly to ribs!
    r_mist = 1.16
    z_mist = 3.66
    mist_pts = [Vector((r_mist * math.cos(2.0 * math.pi * i / 32), r_mist * math.sin(2.0 * math.pi * i / 32), z_mist)) for i in range(33)]
    _add_tube(bm, mist_pts, [0.020] * 33, segs=8, cap_ends=False)
    for k in range(4):
        ang = math.radians(k * 90.0)
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        _add_tube(bm, [d * (r_mist - 0.02) + Vector((0, 0, z_mist)), d * 1.12 + Vector((0, 0, 3.66))], [0.016, 0.016], segs=6)
        # Connect to rib at Z = 3.66 where rib radius is ~1.12
        _add_tube(bm, [d * (r_mist - 0.03) + Vector((0, 0, z_mist)), d * 1.38 + Vector((0, 0, 3.68))], [0.015, 0.015], segs=6)
    for k in range(8):
        ang = math.radians(k * 45.0)
        nx, ny = r_mist * math.cos(ang), r_mist * math.sin(ang)
        _add_brass_lathe(nx, ny, [(0.022, z_mist + 0.01), (0.022, z_mist - 0.03), (0.008, z_mist - 0.07), (0.0, z_mist - 0.08)], segs=6)

    # Engraved brass botanical plaque at front-left lectern (glTF Z <= 2.49)
    plaque_rot = Matrix.Rotation(math.radians(32.0), 4, 'X')
    _add_box(bm, -0.82, -2.35, 0.85, 0.44, 0.32, 0.035, plaque_rot)
    _finalize_object("Brass_Misting_And_Plaque", bm, m_brass, 1.0)



    GEO.clear()
    # Curve each fork twice, with a continuous midrib and alternating curls.
    colonies.append((V((.046,-.066,3.375)),V((.492,-.868,0)),.85))
    m_frond.use_backface_culling=False
    m_shield.use_backface_culling=False
    def antler(p,a,horizontal,up,drop,halfwidth,steps,terminal,twist):
        d=radial(a)
        s=Z.cross(d)
        rows=[]
        uv=[]
        for j in range(steps+1):
            t=j/steps
            v=t*(1.242-.242*t)
            anchor=p+d*(horizontal*v)+s*(twist*.067*t*t)+Z*(up*sin(pi*.591*t)-drop*t*t)
            w=halfwidth*(.94+.195*sin(pi*t)-(.87 if terminal else .15)*t*t)
            row=[]
            chart=[]
            for k in range(-2,3) if steps==7 else (-2,0,2):
                x=k*.5
                offset=w*abs(x)*(.22+.066*sin(t*11))
                edge=twist*x*w*t*(.36+.29*sin(5*t))
                row.append(anchor+s*(x*w)+(Z*(1-.63*t)+d*t)*(offset+edge))
                chart.append((.5+.49*x,t))
            rows.append(row)
            uv.append(chart)
        weave(m_frond,rows,uv)
        return rows[-1][len(rows[-1])//2]
    for form in range(3):
        group('Platycerium - hanging crown '+str(form+1))
        oval(m_shield,(-.025,0,0),(.163,.299,.24),14,8)
        # Sterile basal shield with a clasping lower cup and wavy top margins.
        for layer in range(2):
            rows=[]
            coords=[]
            for j in range(5):
                t=j/4
                row=[]
                uv=[]
                for k in range(17):
                    a=(k/16-.5)*pi*1.1
                    x=(.086+.127*t+.025*layer)*cos(a)
                    y=(.178+.217*t)*sin(a)
                    z=-.148+.395*t+.112*layer*t+.038*cos(a*8+form)*t**3
                    row.append(V((x,y,z)))
                    uv.append((k/16,t))
                rows.append(row)
                coords.append(uv)
            weave(m_shield,rows,coords,True)
        for j in range(8):
            theta=(j-3.5)*.334+.106*seed(j,form)
            size=.838+.316*seed(j,form*71)
            rise=.174+.431*seed(13*j,form)
            drop=.325+.216*seed(j,19+form)
            if j%4==1:drop*=.36
            base=V((.05,.133*sin(theta),.042*(j%2)))
            fork=antler(base,theta,.586*size,rise,drop,.092*size,7,False,cos(j))
            for sign in (-1,1):
                q=theta+.338*sign
                p=antler(fork,q,.288*size,.082,.285*size,.066*size,5,False,.71*sign)
                for k in (-1,1):
                    antler(p,q+.45*k,.185*size,.076,(.292+.061*k)*size,.042*size,4,True,.72*k)
    group('Skirt - low glossy sword ferns')
    for j in range(9):
        a=TAU*j/9
        length=.236+.226*seed(j,27)
        antler(V((0,0,0)),a,length,.167+.157*seed(j,22),.157,.061,5,True,cos(j))
    group('Bed - broken moss cushions')
    for j in range(18):
        a=j*2.4
        r=1.04+.692*seed(j,17)
        h=.814-.335*(r/1.96)**1.7
        oval(m_moss,r*radial(a)+Z*(h-.039),(.17,.109,.073+.086*seed(j,3)),7,4)
    group('Plinth - inlaid lectern and mist heads')
    nameplate(m_iron,V((-.82,-2.35,.85))+plaque_rot.to_3x3()@(Z*.0175),.44,.32,math.radians(32),'STAGHORN')
    for j in range(8):
        p=r_mist*radial(j*TAU/8)+Z*z_mist
        drum(m_brass,p-Z*.049,.04,.044,6)
        drum(m_iron,p-Z*.076,.014,.025,8)


    assemble()
    for form in range(3):
        linked('Platycerium - hanging crown '+str(form+1),[(p,atan2(d.y,d.x),size) for j,(p,d,size) in enumerate(colonies) if j%3==form])
    rosettes=[]
    for k in range(13):
        a=k*TAU/13+.19
        r=1.13+.326*seed(k)
        h=.808-.335*(r/1.96)**1.7
        rosettes.append((r*radial(a)+Z*(h-.062),a,.65+.403*seed(k,18)))
    linked('Skirt - low glossy sword ferns',rosettes)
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
            export_jpeg_quality=82,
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

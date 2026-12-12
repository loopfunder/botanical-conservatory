"""Procedural Blender builder for b003: Ancient Japanese Black Pine Bonsai Basin (CC0-1.0)."""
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

            if pattern == "needles":
                tuft = _fbm(u, v, 20, 3, seed + 13)
                needle = 0.5 + 0.5 * math.sin(u * 60.0 + tuft * 8.0) * math.cos(v * 60.0 - tuft * 6.0)
                h = 0.45 * tuft + 0.55 * needle
                shade = 0.65 + 0.65 * h
                r_var = _clamp(rough + 0.08 * (0.5 - tuft))
                m_var = metal
            elif pattern == "bark":
                plate = _fbm(u * 1.5, v * 0.6, 14, 3, seed)
                fissure = 0.5 + 0.5 * math.sin(u * 30.0 + plate * 6.0)
                h = 0.5 * plate + 0.5 * fissure
                shade = 0.72 + 0.52 * h
                r_var = _clamp(rough + 0.07 * (0.5 - fissure))
                m_var = metal
            elif pattern == "wood":
                grain = _fbm(u * 0.4, v * 3.0, 12, 3, seed)
                ring = 0.5 + 0.5 * math.sin(v * 26.0 + grain * 5.0)
                h = 0.45 * ring + 0.55 * grain
                shade = 0.78 + 0.42 * h
                r_var = _clamp(rough + 0.10 * (0.5 - ring))
                m_var = metal
            elif pattern == "glaze":
                mottle = _fbm(u, v, 6, 3, seed + 19)
                speck = _fbm(u, v, 28, 2, seed + 41)
                h = 0.6 * mottle + 0.4 * speck
                shade = 0.80 + 0.38 * h
                r_var = _clamp(rough + 0.12 * (0.5 - mottle))
                m_var = metal
            elif pattern == "gravel":
                pebble = _fbm(u, v, 32, 2, seed + 7)
                groove = 0.5 + 0.5 * math.sin(v * 44.0)
                h = 0.4 * groove + 0.6 * pebble
                shade = 0.80 + 0.38 * h
                r_var = _clamp(rough + 0.06 * (0.5 - pebble))
                m_var = metal
            elif pattern == "brass":
                brush = _vnoise(u * 0.3, v * 4.0, 24, seed)
                patina = _fbm(u, v, 6, 3, seed + 53)
                h = 0.4 * brush + 0.6 * patina
                shade = 0.85 + 0.30 * patina - 0.10 * (1.0 - brush)
                r_var = _clamp(rough + 0.14 * (1.0 - patina))
                m_var = _clamp(metal - 0.12 * (1.0 - patina))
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

            orm[p4] = _clamp(0.75 + 0.25 * h)
            orm[p4 + 1] = r_var
            orm[p4 + 2] = m_var
            orm[p4 + 3] = 1.0

    bump = 2.2 if pattern in ("bark", "needles", "gravel") else 1.2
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
    if name in ('Black_Pine_Trunk_Branches','Bonsai_Moss_And_Soil','Raked_Gravel_Tray'):
        for face in bm.faces:face.smooth=True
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


def _add_lathe_at(bm, ox, oy, profile_rz, segs=10):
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


def cable(m, line, radius, n=8):
    p = [V(c) for c in line]
    radii = radius if isinstance(radius,list) else [radius]*len(p)
    rows = []
    for i, (a,r) in enumerate(zip(p,radii)):
        d = (p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
        u = (u-d*u.dot(d)).normalized() if i else basis(d)[0]
        v = d.cross(u)
        rows.append([a+r*(cos(TAU*j/n)*u+sin(TAU*j/n)*v) for j in range(n)])
    loft(m,rows)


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

    m_needles = _make_pbr_material("Black_Pine_Needles", (.008,.077,.019), 0.85, 0.00, 301, "needles")
    m_bark = _make_pbr_material("Black_Pine_Bark", (.049,.023,.012), 0.85, 0.015, 302, "bark")
    m_moss = _make_pbr_material("Humus_Moss_Bed", (.035,.077,.009), 0.94, 0.00, 303, "grain")
    m_brass = _make_pbr_material("Aged_Brass", (0.306, 0.171, 0.037), 0.29, 0.91, 304, "brass", coat=0.25, coat_rough=0.18)
    m_cedar = _make_pbr_material("Dark_Cedar_Timber", (0.037, 0.017, 0.007), 0.60, 0.02, 305, "wood")
    m_glaze = _make_pbr_material("Glazed_Stoneware", (.009,.022,.063), 0.281, .035, 306, "glaze", coat=0.65, coat_rough=0.16)
    m_gran = _make_pbr_material("Granite_Weathered", (0.064, 0.064, 0.056), 0.81, 0.03, 307, "grain")
    m_gravel = _make_pbr_material("Raked_Gravel", (0.175, 0.160, 0.129), 0.89, 0.01, 308, "gravel")

    # 1. Granite_Viewing_Plinth (X=[-2.46, 2.46], Y_bl=[-2.55, 2.23] -> glTF Z=[-2.23, 2.55], Z=[0, 0.92])
    bm = bmesh.new()
    # Base granite tray + perimeter low curb walls
    _add_box(bm, 0.0, 0.0, 0.09, 4.92, 4.46, 0.18)
    _add_box(bm, 0.0, 2.12, 0.20, 4.92, 0.22, 0.12)
    _add_box(bm, 0.0, -2.12, 0.20, 4.92, 0.22, 0.12)
    _add_box(bm, -2.35, 0.0, 0.20, 0.22, 4.46, 0.12)
    _add_box(bm, 2.35, 0.0, 0.20, 0.22, 4.46, 0.12)
    # Front step reaching Blender Y = -2.55 (glTF Z = +2.55)
    _add_box(bm, -0.30, -2.39, 0.07, 1.80, 0.32, 0.14)
    # Stepped central display pedestal (offset slightly -X, +Blender Y => -Z glTF)
    _add_box(bm, -0.22, 0.20, 0.26, 2.38, 1.86, 0.16)
    _add_box(bm, -0.22, 0.20, 0.56, 2.04, 1.54, 0.50)
    _add_box(bm, -0.22, 0.20, 0.85, 2.32, 1.78, 0.14)
    _finalize_object("Granite_Viewing_Plinth", bm, m_gran, 0.5)

    # 2. Dark_Cedar_Joinery (X=[-2.51, 2.51], Y_bl=[-2.27, 2.27], Z=[0.0, 0.6375])
    bm = bmesh.new()
    corners = [(-2.44, -2.20), (2.44, -2.20), (2.44, 2.20), (-2.44, 2.20)]
    for cx, cy in corners:
        _add_box(bm, cx, cy, 0.31875, 0.14, 0.14, 0.6375)
    # Intermediate posts along back and sides
    for px, py in ((0.0, 2.20), (-2.44, 0.0), (2.44, 0.0), (-1.22, -2.20), (1.22, -2.20),(.686,-2.20)):
        _add_box(bm, px, py, 0.31, 0.11, 0.11, 0.62)
    # Double horizontal timber rails (front open between X=-1.22 and +0.62 for step)
    for rz in (0.34, 0.56):
        _add_box(bm, 0.0, 2.20, rz, 4.92, 0.07, 0.07)
        _add_box(bm, -2.44, 0.0, rz, 0.07, 4.44, 0.07)
        _add_box(bm, 2.44, 0.0, rz, 0.07, 4.44, 0.07)
        _add_box(bm, -1.83, -2.20, rz, 1.24, 0.07, 0.07)
        _add_box(bm, 1.56, -2.20, rz, 1.78, 0.07, 0.07)
    _finalize_object("Dark_Cedar_Joinery", bm, m_cedar, 0.7)

    # 4. Plaque_Lectern_Stand (X=[-1.01, -0.55], Y_bl=[-2.4675, -2.18], Z=[0.0, 0.9141])
    bm = bmesh.new()
    _add_box(bm, -0.78, -2.32, 0.408, 0.09, 0.09, 0.816)
    _add_box(bm, -0.78, -2.32, 0.04, 0.18, 0.18, 0.08)
    _add_box(bm, -0.78, -2.32, 0.84, 0.46, 0.30, 0.04, Matrix.Rotation(math.radians(32.0), 4, 'X'))
    _finalize_object("Plaque_Lectern_Stand", bm, m_cedar, 0.8)

    # 3. Brass_Plaque_And_Brackets (corner post brass collars + plaque face)
    bm = bmesh.new()
    for cx, cy in corners:
        _add_box(bm, cx, cy, 0.16, 0.16, 0.16, 0.05)
        _add_box(bm, cx, cy, 0.625, 0.16, 0.16, 0.04)
    _add_box(bm, -0.78, -2.32, 0.865, 0.42, 0.27, 0.025, Matrix.Rotation(math.radians(32.0), 4, 'X'))
    _finalize_object("Brass_Plaque_And_Brackets", bm, m_brass, 1.0)

    # 5. Raked_Gravel_Tray (X=[-2.16, 2.16], Y_bl=[-1.94, 1.94], Z=[0.14, 0.2408])
    bm = bmesh.new()
    nx, ny = 36, 32
    top_grid = []
    bot_grid = []
    for j in range(ny + 1):
        fy = j / ny
        y = -1.94 + 3.88 * fy
        t_row = []
        b_row = []
        for i in range(nx + 1):
            fx = i / nx
            x = -2.16 + 4.32 * fx
            # Sinusoidal raked zen ridges (with curved wave around pedestal)
            dist_ped = math.hypot(x + 0.22, y - 0.20)
            ridge = .013*math.sin(y*14.33+1.98*math.exp(-((dist_ped-1.35)**2)*4.))
            z_top = 0.216 + ridge
            t_row.append(bm.verts.new((x, y, z_top)))
            b_row.append(bm.verts.new((x,y,.14)) if j in (0,ny) or i in (0,nx) else None)
        top_grid.append(t_row)
        bot_grid.append(b_row)

    for j in range(ny):
        for i in range(nx):
            bm.faces.new((top_grid[j][i], top_grid[j][i + 1], top_grid[j + 1][i + 1], top_grid[j + 1][i]))

    for i in range(nx):
        bm.faces.new((bot_grid[0][i], bot_grid[0][i + 1], top_grid[0][i + 1], top_grid[0][i]))
        bm.faces.new((top_grid[-1][i], top_grid[-1][i + 1], bot_grid[-1][i + 1], bot_grid[-1][i]))
    for j in range(ny):
        bm.faces.new((top_grid[j][0], top_grid[j + 1][0], bot_grid[j + 1][0], bot_grid[j][0]))
        bm.faces.new((bot_grid[j][nx], bot_grid[j + 1][nx], top_grid[j + 1][nx], top_grid[j][nx]))
    # One planar underside replaces the gridded bottom below the stone apron.
    bottom=bot_grid[0]+[r[-1] for r in bot_grid[1:]]+list(reversed(bot_grid[-1][:-1]))+[r[0] for r in reversed(bot_grid[1:-1])]
    bm.faces.new(tuple(reversed(bottom)))
    _finalize_object("Raked_Gravel_Tray", bm, m_gravel, 0.8)

    # 6. Stone_Lantern_And_Boulders (lantern at X=0.92, Y_bl=-1.14, Z=0.14..1.89 + 2 boulders)
    bm = bmesh.new()
    lx, ly = 0.92, -1.14
    # Hexagonal flared base, shaft, platform, roof + lotus finial
    _add_lathe_at(bm, lx, ly, [
        (0.0, 0.14), (0.34, 0.14), (0.30, 0.24), (0.18, 0.34),
        (0.14, 0.38), (0.13, 0.86), (0.28, 0.94), (0.28, 1.02), (0.0, 1.02)
    ], segs=6)
    # 4 firebox pillars bridging platform (Z=0.98) to pagoda roof (Z=1.36)
    for k in range(4):
        a = math.radians(45.0 + k * 90.0)
        px, py = lx + 0.16 * math.cos(a), ly + 0.16 * math.sin(a)
        _add_box(bm, px, py, 1.17, 0.06, 0.06, 0.38)
    # 6-sided curved pagoda roof + finial (Z = 1.32 .. 1.89)
    _add_lathe_at(bm, lx, ly, [
        (0.,1.32),(.24,1.32),(.405,1.36),(.489,1.401),(.443,1.42),(.331,1.445),
        (0.18, 1.60), (0.10, 1.68), (0.12, 1.75), (0.04, 1.84), (0.0, 1.89)
    ], segs=6)
    # Two faceted mossy garden boulders flanking left and right in the gravel tray
    for bi, (bx, by, bz, sx, sy, sz) in enumerate(((-1.62, -0.45, 0.26, 0.44, 0.38, 0.24), (1.56, 0.35, 0.26, 0.40, 0.35, 0.23))):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in ret["verts"]:
            bump = 0.84 + 0.26 * math.sin(v.co.x * 3.4 + bi) * math.cos(v.co.y * 2.9 - bi)
            v.co = Vector((bx + v.co.x * sx * bump, by + v.co.y * sy * bump, bz + v.co.z * sz * bump))
    _finalize_object("Stone_Lantern_And_Boulders", bm, m_gran, 0.7)

    # 7. Glazed_Stoneware_Basin (X=[-1.36, 0.84], Y_bl=[-0.64, 1.04], Z=[0.8975, 1.37])
    bm = bmesh.new()
    bcx, bcy = -0.26, 0.20
    # 4 corner feet resting on granite pedestal top (Z = 0.8975 .. 0.99)
    for fx in (-1.16, 0.64):
        for fy in (-0.46, 0.86):
            _add_box(bm, fx, fy, 0.945, 0.22, 0.20, 0.095)
    # Outer basin walls + bottom slab + recessed interior + flared lip rim (non-overlapping corners)
    _add_box(bm, bcx, bcy, 1.03, 2.02, 1.50, 0.10)
    _add_box(bm, bcx, bcy - 0.73, 1.17, 2.16, 0.14, 0.30)
    _add_box(bm, bcx, bcy + 0.73, 1.17, 2.16, 0.14, 0.30)
    _add_box(bm, bcx - 1.01, bcy, 1.17, 0.14, 1.32, 0.30)
    _add_box(bm, bcx + 1.01, bcy, 1.17, 0.14, 1.32, 0.30)
    # Flared upper rim reaching X=[-1.36, 0.84], Y=[-0.64, 1.04], Z=1.37
    _add_box(bm, bcx, bcy - 0.77, 1.335, 2.20, 0.14, 0.07)
    _add_box(bm, bcx, bcy + 0.77, 1.335, 2.20, 0.14, 0.07)
    _add_box(bm, bcx - 1.03, bcy, 1.335, 0.14, 1.40, 0.07)
    _add_box(bm, bcx + 1.03, bcy, 1.335, 0.14, 1.40, 0.07)
    _finalize_object("Glazed_Stoneware_Basin", bm, m_glaze, 0.6)

    # 8. Bonsai_Moss_And_Soil (moss cushions by boulders + mounded root hill in pot Z=1.08..1.63)
    bm = bmesh.new()
    # Moss cushions hugging the two gravel boulders
    for mx, my, mz, sx, sy, sz in ((-1.35, -0.58, 0.22, 0.38, 0.32, 0.10), (1.35, 0.15, 0.22, 0.36, 0.30, 0.10)):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in ret["verts"]:
            v.co = Vector((mx + v.co.x * sx, my + v.co.y * sy, mz + v.co.z * sz))
    # Rich mounded mossy hill inside the bonsai pot
    ret = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in ret["verts"]:
        bump = 0.92 + 0.12 * math.sin(v.co.x * 4.2 + v.co.y * 3.1)
        v.co = Vector((bcx + v.co.x * .947 * bump, bcy + v.co.y * .694 * bump, 1.227 + max(-.18, v.co.z * .358 * bump)))
    _finalize_object("Bonsai_Moss_And_Soil", bm, m_moss, 0.8)

    # 9. Black_Pine_Trunk_Branches (gnarled nebari roots + S-curved trunk + 10 branch arms)
    bm = bmesh.new()
    # Flared nebari surface roots anchored into the moss hill
    for ri in range(6):
        a = 2.0 * math.pi * ri / 6.0 + 0.3
        d = Vector((math.cos(a), math.sin(a), 0.0))
        _add_tube(bm, [
            Vector((bcx - 0.10, bcy, 1.56)),
            Vector((bcx - 0.10 + d.x * 0.28, bcy + d.y * 0.24, 1.46)),
            Vector((bcx - 0.10 + d.x * 0.52, bcy + d.y * 0.44, 1.26)),
        ], [0.16, 0.11, 0.05], segs=8)

    # Windswept S-curved main trunk (Z = 1.22 .. 3.55)
    trunk_pts = [
        Vector((bcx - 0.10, bcy, 1.22)),
        Vector((bcx - 0.04, bcy + 0.04, 1.68)),
        Vector((bcx + 0.26, bcy - 0.08, 2.15)),
        Vector((bcx + 0.18, bcy + 0.06, 2.65)),
        Vector((bcx - 0.08, bcy + 0.02, 3.12)),
        Vector((bcx - 0.02, bcy - 0.04, 3.54)),
    ]
    trunk_rads = [0.26, 0.21, 0.165, 0.13, 0.095, 0.055]
    path=[]
    widths=[]
    for k in range(5):
        p,q=trunk_pts[k],trunk_pts[k+1]
        u=(q-trunk_pts[max(k-1,0)])*.5
        v=(trunk_pts[min(k+2,5)]-p)*.5
        for j in range(4):
            t=j/4
            path.append(p+(q-p)*t*t*(3-2*t)+t*(1-t)*((1-t)*u-t*v))
            widths.append((trunk_rads[k]*(1-t)+trunk_rads[k+1]*t)*(1+.06*math.sin(11*t+k)))
    _add_tube(bm,path+[trunk_pts[-1]],widths+[trunk_rads[-1]],segs=12)

    # 10 sweeping asymmetric branches ending inside cloud needle pad centers
    pad_specs = [
        # (trunk_anchor, pad_center, pad_rx, pad_ry, pad_rz)
        (trunk_pts[1], Vector((0.68, -0.35, 2.16)), 0.68, 0.52, 0.24),
        (trunk_pts[2], Vector((-0.98, 0.12, 2.48)), 0.72, 0.56, 0.25),
        (trunk_pts[2], Vector((0.95, 0.28, 2.58)), 0.74, 0.58, 0.26),
        (trunk_pts[3], Vector((-0.82, -0.45, 2.86)), 0.66, 0.52, 0.24),
        (trunk_pts[3], Vector((0.72, -0.42, 2.94)), 0.64, 0.48, 0.22),
        (trunk_pts[3], Vector((-0.35, 0.68, 2.92)), 0.62, 0.52, 0.23),
        (trunk_pts[4], Vector((-0.92, 0.15, 3.30)), 0.62, 0.48, 0.22),
        (trunk_pts[4], Vector((0.62, 0.18, 3.34)), 0.58, 0.46, 0.22),
        (trunk_pts[5], Vector((-0.18, -0.05, 3.64)), 0.76, 0.58, 0.25),
        (trunk_pts[1], Vector((0.18, -0.45, 2.08)), 0.56, 0.45, 0.22),
    ]
    for anchor, p_center, _, _, _ in pad_specs:
        mid = anchor.lerp(p_center, 0.5) + Vector((0.0, 0.0, -0.08))
        tip = p_center + Vector((0.0, 0.0, -0.02))
        _add_tube(bm, [anchor, mid, tip], [0.095, 0.068, 0.042], segs=8)
    _finalize_object("Black_Pine_Trunk_Branches", bm, m_bark, 0.9)


    GEO.clear()
    # Follow the ten old armature points. Three prototypes keep all shoots
    # editable at the bud level while retaining irregular cloud outlines.
    m_needles.use_backface_culling=False
    m_moss.use_backface_culling=False
    for form in range(3):
        group('Pine - layered spray '+str(form+1))
        for j in range(8):
            a=j*TAU/8+.37*seed(j,form)
            w=V((cos(a),.791*sin(a),0))
            crotch=.227*w+Z*.021
            tip=w*(.418+.141*seed(21*j,form))+Z*(.064*seed(j,form)-.028)
            cable(m_bark,[-Z*.02,crotch,tip],[.038,.023,.009],5)
            for k in range(3):
                bud=crotch.lerp(tip,k*.5)
                if k==0:bud=V((0,0,-.02)).lerp(crotch,.655)
                for q in range(27):
                    theta=2.39996*q+.71*j
                    d=radial(theta)
                    height=.047+.158*seed(q+j*50,k*47+form)
                    signed=height if q%6 else -.27*height
                    end=bud+d*(.118+.086*seed(q,j))+Z*signed
                    side=.017*Z.cross(d)
                    bent=bud.lerp(end,.385)+Z*.021
                    color=m_moss if q%13==0 else m_needles
                    emit(color,[bud,bent+side,end,bent-side],[(0,1,2,3)],smooth=True)
    group('Pine - exposed fluted root flare')
    for j in range(8):
        a=.866*j
        p=V((bcx-.069,bcy,1.646))
        w=V((cos(a),.703*sin(a),0))
        cable(m_bark,[p,p+.193*w-.044*Z,p+.356*w-.095*Z,p+.565*w-.142*Z,p+.611*w-.273*Z],[.091,.081,.063,.041,.017],6)
    for j in range(5):
        line=[p+r*radial(TAU*j/5+.476*i) for i,(r,p) in enumerate(zip(trunk_rads,trunk_pts))]
        cable(m_bark,line,[.047,.044,.034,.026,.019,.01],5)
    group('Temple lantern - pierced doors and lacquer finial')
    for j in range(4):
        a=TAU*j/4
        v=radial(a)
        t=Z.cross(v)
        for i in (-1,0,1):
            box(m_cedar,V((lx,ly,1.178))+v*.124+t*i*.049,(.018,.015,.338),0,Matrix.Rotation(a,3,'Z'))
        for h in (1.066,1.288):
            box(m_cedar,V((lx,ly,h))+v*.123,(.025,.244,.024),0,Matrix.Rotation(a,3,'Z'))
    drum(m_brass,(lx,ly,1.057),.097,.083,12)
    drum(m_brass,(lx,ly,1.709),.097,.043,12)
    group('Basin - gilt key and emerald cushions')
    box(m_brass,(bcx,bcy-.806,1.28),(2.103,.016,.014))
    for side in (-1,1):
        box(m_brass,(bcx+1.086*side,bcy,1.28),(.016,1.51,.014))
    for j in range(12):
        a=2.4*j
        p=V((bcx+.754*cos(a),bcy+.533*sin(a),1.324))
        oval(m_moss,p,(.17,.115,.109+.061*seed(j)),8,4)
    group('Pedestal - recessed black granite panels')
    for i in range(3):
        x=-.887+.666*i
        box(m_gran,(x,-.587,.56),(.573,.053,.276),.014)
        box(m_cedar,(x,-.618,.56),(.384,.019,.116),.008)
        box(m_gran,(x,-.63,.56),(.356,.014,.087),.005)
    for sign in (-1,1):
        for i in range(2):
            box(m_gran,(-.22+sign*1.023,-.173+.745*i,.56),(.046,.608,.276),.01)
    for i in range(4):
        p=V((-.947+i*.48,-.595,.782))
        box(m_cedar,p,(.171,.072,.074),.01)
    group('Lectern - inlaid identification')
    nameplate(m_cedar,V((-.78,-2.32,.865))+Matrix.Rotation(math.radians(32),3,'X')@(Z*.0125),.42,.27,math.radians(32),'BLACK PINE')


    assemble()
    for form in range(3):
        instances=[]
        for j,(_,centre,rx,ry,rz) in enumerate(pad_specs):
            if j%3==form:instances.append((centre,seed(j,3)*.917-.41,rx/.695))
        linked('Pine - layered spray '+str(form+1),instances)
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

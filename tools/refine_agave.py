"""Refine a copy of the b009 rockery in Blender 5.3, using its original embedded glTF.

Desert Agave & Basalt Rockery by ~kestrel-workshop, Glasshouse: The Botanical Conservatory, CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/)
Source https://github.com/loopfunder/botanical-conservatory/pull/12

Modified by ~loopfunder-team. See docs/ROCKERY.md for the edit list,
input revision and offline rebuild commands. The source file is never modified.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

import bpy

INPUT_SHA256 = '3da1781938a2755ca0ef811ef2c3f40e4e19b04f43329b0b6963657683462c34'

from math import pi, sin, cos, sqrt, floor, atan2, hypot
from mathutils import Vector as V, Matrix

TAU = 2*pi
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
GEO = {}
GROUP = ''
SCALE = 1.0


def sat(a):
    return min(1.0, max(0.0, a))


def seed(i, j=0):
    n = (i*198491317 ^ j*6542989 ^ 0x85157af5) & 0xffffffff
    n = ((n ^ (n >> 16))*0x7feb352d) & 0xffffffff
    n = ((n ^ (n >> 15))*0x846ca68b) & 0xffffffff
    return ((n ^ (n >> 16)) & 65535)/65535


def cloud(u, v, nx, ny):
    # Seamless value noise, including the central differences on the map border.
    x, y = u*nx, v*ny
    ix, iy = floor(x), floor(y)
    a, b = x-ix, y-iy
    a, b = a*a*(3-2*a), b*b*(3-2*b)
    i, j, k, l = ix%nx, (ix+1)%nx, iy%ny, (iy+1)%ny
    return ((1-b)*((1-a)*seed(i,k)+a*seed(j,k)) +
            b*((1-a)*seed(i,l)+a*seed(j,l)))-.5


def finish(name, rgb, r, metal=0, sz=128, coat=0, strength=.32, paint=None):
    """Bake periodic diffuse, packed roughness/metal and tangent-space relief maps."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    shader = nt.nodes.get('Principled BSDF')
    if coat:
        shader.inputs['Coat Weight'].default_value = coat
        shader.inputs['Coat Roughness'].default_value = .18
    alb, orm, normals, levels = [], [], [], []
    for j in range(sz):
        v = (j+.5)/sz
        for i in range(sz):
            u = (i+.5)/sz
            n = seed(i,j)-.5
            a = cloud(u,v,5,5)
            b = cloud(u,v,21,21)
            c = cloud(u,v,63,63)
            if paint:
                color, rough, h = paint(u,v,a,b,c,n)
            else:
                t = .14*a+.11*b+.072*c+.06*n
                h = .06*a+.03*b+.07*c+.047*n
                rough = r - t*.19 + .072*b + .037*n
                color = [channel*(1+t) for channel in rgb]
            alb.extend((sat(color[0]),sat(color[1]),sat(color[2]),1.))
            orm.extend((1.,sat(rough),metal,1.))
            levels.append(h)
    for j in range(sz):
        for i in range(sz):
            a = levels[j*sz+(i-1)%sz]-levels[j*sz+(i+1)%sz]
            b = levels[((j-1)%sz)*sz+i]-levels[((j+1)%sz)*sz+i]
            d = .5/sqrt(1+a*a+b*b)
            normals.extend((.5+a*d,.5+b*d,.5+d,1.))
    def sampler(tag, data, y):
        im = bpy.data.images.new(name.replace(' ','-')+'-'+tag,width=sz,height=sz,alpha=False)
        if tag != 'Color':
            im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(data)
        node = nt.nodes.new('ShaderNodeTexImage')
        node.location = (-860,y)
        node.image = im
        return node.outputs['Color']
    link = nt.links.new
    link(sampler('Color',alb,420),shader.inputs['Base Color'])
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    sep.location = (-515,0)
    link(sampler('Surface',orm,20),sep.inputs['Color'])
    link(sep.outputs['Green'],shader.inputs['Roughness'])
    link(sep.outputs['Blue'],shader.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.location = (-515,-340)
    nm.inputs['Strength'].default_value = strength
    link(sampler('Normal',normals,-400),nm.inputs['Color'])
    link(nm.outputs['Normal'],shader.inputs['Normal'])
    return mat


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


def tint(p,q,t):
    a = sat(t)
    return tuple(x+a*(y-x) for x,y in zip(p,q))


def mix(rgb,f):
    return tuple(x*f for x in rgb)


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


def extent(ob):
    corners = [ob.matrix_world @ V(c) for c in ob.bound_box]
    low = V(tuple(min(c[i] for c in corners) for i in range(3)))
    high = V(tuple(max(c[i] for c in corners) for i in range(3)))
    return (low + high) / 2, high - low


def powder(u, v, a, b, c, n):
    """Striped glaucous bloom fading to an ochre margin at the tip."""
    edge = abs(2*u-1)
    veins = sin(TAU*26*u + .51*sin(TAU*v) + .1*b)
    base = tint((.016,.055,.049),(.166,.391,.371),v*.834+edge*.291)
    color = mix(base,1+.214*a+.093*b+.061*veins+.052*n)
    color = tint(color,(.449,.445,.196),sat((edge-.918)*16)*.765)
    color = tint(color,(.101,.036,.008),sat((v-.862)*17.))
    return color, .477+.067*c+.088*b, .082*veins+.062*c+.053*n


def nectar(u,v,a,b,c,n):
    base = tint((.611,.053,.002),(.994,.459,.028),v+.088*a)
    return mix(base,1.+.119*a+.113*b+.056*c),.42+.067*a,.157*c+.043*n


def areoles(u, v, a, b, c, n):
    ridges = .5+.5*cos(TAU*14*u)
    tone = .32+.41*ridges+.23*cos(TAU*v)+.096*a
    color = tint((.013,.039,.009),(.22,.303,.051),tone)
    return mix(color,1.+.095*b+.123*n),.533+.116*a,.106*a+.079*c+.114*n


def gravel(u, v, a, b, c, n):
    tone = .27*a+.31*b+.37*c+.263*n
    color = mix((.443,.312,.176),1+tone)
    return color,.791+tone*.128,.26*c+.273*n


def tooth(mat, p, q, radius):
    """Faceted thorn with a triangular foot set into its parent surface."""
    u,v,w = basis(q-p)
    corners = [p+radius*(u*cos(i*TAU/3)+v*sin(i*TAU/3)) for i in range(3)]
    emit(mat,corners+[q],[(0,2,1),(0,1,3),(1,2,3),(2,0,3)],smooth=True)


def edge_teeth(ob, leaf, thorn):
    """Recover the authored blade stations without changing the leaf outlines.

    Every rosette contains 29 swept blades. The source splits vertices at UV
    seams. Consecutive distinct positions along a blade are eight four-point
    transverse sections, a closing section, then the terminal spine.
    """
    ob.data.materials[0] = leaf
    verts = [tuple(v.co) for v in ob.data.vertices]
    stations = list(dict.fromkeys(verts))
    if len(stations) != 29*36:
        raise ValueError('Unexpected leaf topology')
    uv = {}
    for blade in range(29):
        segment = stations[blade*36:(blade+1)*36]
        root, tip = V(segment[0]), V(segment[-1])
        length = (tip-root).length
        for i,key in enumerate(segment):
            if i<32:
                uv[key] = ((.014,.491,.986,.509)[i%4],.026+.105*(i//4))
            else:
                uv[key] = ((.511,.856) if i<35 else (.506,.981))
        for step in (2,4,5):
            a,b = (V(segment[4*step+j]) for j in (0,2))
            for point,opposite in ((a,b),(b,a)):
                side = (point-opposite).normalized()
                lengthwise = (tip-root).normalized()
                end = point + (.026*side+.021*lengthwise+.017*Z)*length
                tooth(thorn,point-.004*side,end,.0096*length)
    layer = ob.data.uv_layers.active
    for loop in ob.data.loops:
        layer.data[loop.index].uv = uv[verts[loop.vertex_index]]


def barrel(index, skin, wool, spine):
    """Fit new tapering ribs to the old footprint. Needles follow each crest."""
    old = bpy.data.objects[f'golden_barrel_{index}']
    cap = bpy.data.objects[f'barrel_wool_crown_{index}']
    middle, size = extent(old)
    foot = middle - Z*size.z*.5
    scale = size.x*.503
    height = size.z*(1.316+.202*sin(index*2.91))
    bpy.data.objects.remove(old,do_unlink=True)
    group(f'Golden barrel {index+1} - fluted body')
    rings = []
    profile = ((-.24,.681),(.035,.924),(.268,1.),(.548,.956),(.763,.778),(.916,.482),(.985,.202))
    for k,(h,r) in enumerate(profile):
        ring = []
        for i in range(28):
            a = TAU*i/28+.097*index+.057*h
            d = radial(a)
            p = foot+Z*(height*h)+d*(r*scale*(1 if i%2==0 else .819))
            ring.append(p)
            if i%2==0 and k==6:
                end = p+scale*((.146+.101*seed(i,index))*d+(.101+.17*seed(index,i))*Z)
                tooth(spine,p-.004*Z,end,scale*.026)
            if i%2==0 and k in (2,3,4,5):
                lift = .096+.741*h
                axis = (d+lift*Z).normalized()
                for sign in (-1,0,1):
                    if sign and i%6==2 and sign==(-1 if k%2 else 1):
                        continue
                    s = scale*(.129+.136*seed(i+index,k+sign))
                    end = p+s*(axis+(.51+.344*seed(i,k))*sign*Z.cross(d)+.441*abs(sign)*Z)
                    tooth(spine,p-axis*(scale*.019),end,scale*.023)
        rings.append(ring)
    loft(skin,rings,repeats=1,vscale=2.33)
    cap.location += foot+Z*height-extent(cap)[0]
    cap.data.materials[0] = wool


def floret(base, azimuth, span, reach, factor, pedicel, petal, pollen):
    """Branchlet, flaring corolla and three short, projecting stamens."""
    d = radial(azimuth)
    head = base+factor*(d*span+reach*Z)
    stalk = (head-base).normalized()
    a,b,_ = basis(stalk)
    axis = (a,b,-a,-b)
    start = [base+.016*factor*i for i in axis]
    end = [head+stalk*.011+.009*factor*i for i in axis]
    loft(pedicel,[start,end],end=False,
         planar=lambda p: (.401+.037*p.x,.191+.887*(p-base).length))
    u,v,w = basis(.407*stalk+.721*Z)
    row = []
    middle = []
    lips = []
    width = .045*factor
    for i in range(6):
        arm = u*cos(i*TAU/6)+v*sin(i*TAU/6)
        row.append(head+width*.112*arm-.002*w)
        middle.append(head+width*(.481*arm+.867*w))
        lips.append(head+width*((.846+.364*(i%2))*arm+w*(1.16+.39*(i%2))))
    loft(petal,[row,middle,lips],end=False,
         planar=lambda p: (.5+.39*u.dot(p-head)/width,.06+.49*w.dot(p-head)/width))
    for i in (0,2,4):
        p = lips[i]
        tooth(pollen,p-.0002*w,p+width*(1.034*w+.272*(p-head).normalized()),.0041*factor)


def flower_head(index, centre, scale, green, blossom, yellow):
    """A shallow corymb expanding outward around one original branch tip."""
    group(f'Agave - flowering panicle {index+1}')
    for i in range(12):
        az = index*.812+i*2.4
        extent = .062+.215*sqrt(i/11)
        level = .247-.095*i/11+.048*seed(i,index)
        floret(centre,az,extent,level,scale*(.917+.214*seed(index,i)),green,blossom,yellow)


def chippings(mound, stone, sand):
    # Cast onto the actual triangulated slope. Facets intersect the ground
    # whether on the outer ring or nestled up against the original boulders.
    group('Talus - weathered basalt chips and scattered pumice')
    for i in range(150):
        a = i*2.4
        r = .175+2.485*sqrt(seed(i,359))
        hit,point,normal,_ = mound.ray_cast(r*radial(a)+2*Z,-Z)
        if not hit:
            continue
        size = .027+.079*seed(i,254)**2
        rim = [point+size*(.937+.242*seed(i,j))*radial(a+j*TAU/5) for j in range(5)]
        pts = rim+[point+size*(.57*Z+.24*X),point-.51*size*Z]
        fs = [(j,(j+1)%5,5) for j in range(5)] + [((j+1)%5,j,6) for j in range(5)]
        emit(stone if i%3 else sand,pts,fs)


def midrib(ob, leaf):
    ob.data.materials[0] = leaf
    # Keep the shaft in the blue-green section of the wax atlas.
    for x in ob.data.uv_layers.active.data:
        x.uv = (.381+.095*cos(x.uv.x*TAU),.28+.116*sin(x.uv.y*pi))


def bracts(start, height, wax):
    """Lower peduncle sheaths, curling away as the stem elongates."""
    group('Agave - peduncle sheaths')
    for i in range(19):
        t = (i+2)/24
        pos = start+Z*(t*height)
        d = radial(2.4*i)
        side = Z.cross(d)
        length = (.825-.468*t)*(.896+.142*seed(i,217))
        rows = []
        uv = []
        for k in range(6):
            u = k/5
            radius = length*(.041+(.426-.184*t)*u**1.28)
            p = pos+d*radius+Z*length*(u-.305*u*u)
            width = length*(.006+.137*(1-u)**.776)
            rows.append([p+side*width*s-abs(s)*d*width*.531 for s in (-1,0,1)])
            uv.append([(.5+.484*s,.067+.89*u) for s in (-1,0,1)])
        weave(wax,rows,uv)


def pups(mound, wax):
    """A few young offsets clustered around the established plants."""
    group('Agave - juvenile offsets')
    for i,(x,y,scale) in enumerate(((-1.88,-1.308,.336),(-1.71,-1.529,.185),
                                     (.169,-1.169,.298),(.392,-1.11,.194),
                                     (.017,1.932,.396),(-1.319,.299,.278),(-1.49,.197,.178),(.939,-1.619,.216))):
        hit,point,_,_ = mound.ray_cast(V((x,y,1.)), -Z)
        if not hit:
            continue
        for j in range(11):
            d = radial(j*2.4+i)
            side = Z.cross(d)
            pitch = .278+1.05*j/11
            rows,uv = [],[]
            for k in range(5):
                u = k*.25
                width = (.01+.192*sin(u*pi)**.82+.108*(1-u))*scale
                p = point-.021*Z+scale*(d*u*cos(pitch)+Z*(sin(pitch)*u+.117*sin(u*pi)))
                rows.append([p+side*width*s+abs(s)*Z*width*.371 for s in (-1,0,1)])
                uv.append([(.5+.484*s,.051+.889*u) for s in (-1,0,1)])
            weave(wax,rows,uv)


def refine():
    GEO.clear()
    obj = bpy.data.objects
    leaf = finish('Agave - glaucous wax',(.125,.266,.287),.57,sz=256,coat=.133,strength=.173,paint=powder)
    bloom = finish('Apricot sepals',(.86,.281,.016),.469,coat=.142,paint=nectar)
    yellow = finish('Saffron anthers',(.856,.609,.165),.727)
    brass = finish('Weathered brass',(.538,.262,.088),.395,.832)
    iron = finish('Blackened cast iron',(.068,.052,.042),.425,.712)
    sand = finish('Ochre fines',(.443,.312,.176),.8,sz=256,strength=.424,paint=gravel)
    cactus = finish('Golden barrel - waxy ribs',(.216,.332,.04),.58,coat=.123,paint=areoles)
    stone = obj['basalt_boulder_0'].data.materials[0]
    for node in stone.node_tree.nodes:
        if node.type=='NORMAL_MAP':
            node.inputs['Strength'].default_value = .461
    midrib(obj['agave_flower_stalk'],leaf)
    group('Agave - marginal teeth')
    for i in range(3):
        obj[f'agave_heart_{i}'].data.materials[0] = leaf
        edge_teeth(obj[f'agave_rosette_{i}'],leaf,bloom)
    for i in range(5):
        barrel(i,cactus,yellow,yellow)
    for i in range(7):
        cluster = obj[f'bloom_cluster_{i}']
        centre,size = extent(cluster)
        midrib(obj[f'panicle_branch_{i}'],leaf)
        bpy.data.objects.remove(cluster,do_unlink=True)
        flower_head(i,centre,size.x*5.44,leaf,bloom,yellow)
    base,size = extent(obj['agave_flower_stalk'])
    bracts(base-Z*size.z*.5,size.z,leaf)
    flower_head(7,base+Z*size.z*.497,.649,leaf,bloom,yellow)
    mound = obj['gravel_mound']
    mound.data.materials[0] = sand
    chippings(mound,stone,sand)
    pups(mound,leaf)
    group('Curb - cast collars and exposed bolts')
    obj['iron_curb'].data.materials[0] = iron
    for i in range(8):
        post = obj[f'curb_post_{i}']
        post.data.materials[0] = iron
        p,d = extent(post)
        drum(iron,p+Z*(d.z*.5+.017),.054,.052,6)
        drum(brass,p+Z*(d.z*.5+.003),.072,.018,8)
    assemble()


def export(path):
    """Repack Blender's single binary payload as embedded glTF."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)/'rockery.glb'
        bpy.ops.export_scene.gltf(
            filepath=str(tmp), export_format='GLB', export_image_format='JPEG', export_jpeg_quality=89,
            export_yup=True, export_apply=True, export_cameras=False, export_lights=False,
            export_animations=False, export_skins=False, export_morph=False,
        )
        payload = tmp.read_bytes()
    json_size = struct.unpack_from('<I',payload,12)[0]
    doc = json.loads(payload[20:20+json_size].decode('utf-8'))
    record = doc['buffers'][0]
    offset = 28+json_size
    data = payload[offset:offset+record['byteLength']]
    record['uri'] = 'data:application/octet-stream;base64,'+base64.b64encode(data).decode('ascii')
    doc['asset']['copyright'] = ('Desert Agave & Basalt Rockery by ~kestrel-workshop, '
                                'Glasshouse: The Botanical Conservatory, CC-BY-4.0 '
                                '(https://creativecommons.org/licenses/by/4.0/). '
                                'Modified by ~loopfunder-team. Source https://github.com/loopfunder/botanical-conservatory/pull/12')
    path.write_text(json.dumps(doc,separators=(',',':'))+'\n',encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    src, dst = args.input.resolve(), args.out.resolve()
    if not bpy.app.background or (dst.exists() and src.samefile(dst)) or dst.suffix != '.gltf':
        parser.error('Use background Blender and a separate .gltf output')
    if hashlib.sha256(src.read_bytes()).hexdigest() != INPUT_SHA256:
        parser.error('Input does not match the credited original. See docs/ROCKERY.md')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
    refine()
    export(dst)


if __name__=='__main__':
    main()

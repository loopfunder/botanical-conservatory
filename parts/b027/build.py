"""Meridian Yard  ·  CC0-1.0
Ribbed Carnegiea and Stenocereus on terraces of weathered sandstone. All
sculpture and mineral, thorn and epidermis maps are built in this file.
"""

import bpy
from math import pi, sin, cos, sqrt, floor, atan2, hypot
from mathutils import Vector as V, Matrix

TAU = 2*pi
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
MATS, GEO = {}, {}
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


def finish(name, rgb, r, metal=0, kind='cast', sz=128, coat=0, strength=.32, paint=None):
    """Bake periodic diffuse, packed roughness/metal and tangent-space relief maps."""
    mat = bpy.data.materials.new(name)
    MATS[name] = mat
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
                if kind == 'wood':
                    # Quarter sawn grain with wandering medullary streaks and open pores.
                    w = v + .052*a + .01*sin(2*TAU*u) + .004*b
                    rings = sin(23*TAU*w + 2.1*sin(6*TAU*w))
                    pore = max(0, cloud(u,w,15,102)*3-.61)
                    t = .33*a+.12*b+.13*rings+.19*cloud(u,w,5,96)-.56*pore+.10*n
                    h = .05*rings+.035*n-.19*pore
                elif kind == 'turned':
                    t = .12*a+.06*b+.058*n+.046*sin(TAU*(v*58+.03*b))
                    h = .06*sin(TAU*(v*58+.03*b))+.042*n
                elif kind == 'ore':
                    # Interlocking mineral grain and pitted seams.
                    pit = max(0,-.44-c-.25*b-.17*n)
                    t = .4*a+.34*b+.28*c+.18*n-1.8*pit
                    h = .22*a+.24*b+.15*c+.14*n-.8*pit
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
    return name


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
                mesh.materials.append(MATS[k])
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


def halo(m,c,r,t,n=32,axis=Z,seg=6):
    turn(m,c,[(r+t*cos(TAU*i/seg),t*sin(TAU*i/seg)) for i in range(seg)],n,axis,True)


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


def beam(m,a,b,width,depth=None,ch=0):
    p,q = V(a),V(b)
    u,v,w = basis(q-p)
    box(m,(p+q)*.5,(width,depth or width,(q-p).length),ch,Matrix((u,v,w)).transposed())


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


def sandstone(u,v,a,b,c,n):
    q=v+.08*a+.025*b
    vein=cloud(u,q,3,29)
    silt=sin(TAU*(q*76+.117*b+.103*c))
    stripe=sat(11*(cloud(u,q,8,48)+.058*silt-.313))
    color=tint((.648,.336,.168),(.947,.781,.539),.512+.77*a+.462*b+.342*vein)
    t=1+.082*c+.087*n+.05*silt-.157*stripe
    return mix(color,t),.718+.132*b+.083*n,.17*c+.219*vein+.078*n-.122*stripe


def stones(u,v,a,b,c,n):
    # A periodic scatter of gravel cells, each with bevelled edges.
    s,t = 23*u+.279*b,23*v+.213*c
    x,y = floor(s),floor(t)
    d1,d2,k=4,4,0
    for i in range(x-1,x+2):
        for j in range(y-1,y+2):
            p,q=i%23,j%23
            d=hypot(s-i-seed(p,q),t-j-seed(p,q+51))
            if d<d1:
                d1,d2,k=d,d1,seed(p,q+97)
            elif d<d2:
                d2=d
    edge=sat((d2-d1)*6.41)
    col=tint((.412,.241,.091),(.863,.721,.533),k*.913+.18*a)
    return mix(col,.663+.368*edge+.143*n+.183*c),.758+.147*n,.248*edge-.313*d1+.119*n


def epidermis(organ):
    # A rib is one chart wide. The five areoles have felted crowns
    # and a fine radial star of needle shadows around the centre.
    def shade(u,v,a,b,c,n):
        x = u-.5
        rib = cos(TAU*x)
        y = (v*5)%1-.5
        t = atan2(y,x)
        r = hypot(x,y)
        low,high = ((.061,.208,.178),(.391,.643,.409)) if organ else ((.064,.238,.162),(.433,.629,.276))
        rgb=tint(low,high,.412+.327*rib+.354*a+.19*b+.127*c)
        star=sat((cos(13*t+2*b)-.78)*5)*sat((.33+.117*b-r)*11)
        wool=sat(32*(.113+.032*c-r))
        core=sat(43*(.059+.018*n-r))
        rgb=tint(rgb,(.767,.659,.358),star*.846)
        rgb=tint(rgb,(.911,.778,.455),wool)
        rgb=tint(rgb,(.327,.172,.057),core)
        return mix(rgb,1+.085*n),.493+.108*n+.081*b,.13*c+.03*n+.14*star+.493*wool-.11*core
    return shade


def clay(u,v,a,b,c,n):
    # Slip decoration on a broken, wheel-thrown jar.
    t=v+.005*b
    col=(.732,.323,.169)
    cream=(.917,.824,.622)
    blue=(.082,.307,.309)
    if .567<t<.873: col=cream
    if .595<t<.844: col=blue
    if abs(t-.724)<.088-.355*abs((u*16)%1-.5): col=cream
    if abs(t-.53)<.011 or abs(t-.886)<.015: col=blue
    col=tint(col,(.762,.547,.358),sat(3.44*(a+.59*b+.27*n-.201)))
    return mix(col,1+.169*b+.101*c+.097*n),.641+.106*n+.164*b,.154*c+.058*n+.029*sin(TAU*v*74)


def wax(u,v,a,b,c,n):
    # Saguaro flowers open from ochre and green outer tepals.
    col=tint((.565,.423,.093),(.991,.882,.472),v*4)
    col=tint(col,(1.,.994,.902),3.74*(v-.231))
    if .071<u<.118:
        col=tint((.468,.054,.048),(.823,.118,.066),.462+a+b)
    return mix(col,.978+.056*c+.057*n),.483+.071*n,.045*c+.091*n


def solar(u,v,a,b,c,n):
    oxid=sat(4*(a+.168*b+.183*n-.194))
    col=tint((.773,.521,.218),(.224,.417,.368),oxid)
    return mix(col,.92+.19*n+.202*b),.367+.27*oxid+.06*n,.085*c+.077*n+.18*oxid


def trimrect(x,y,w,d,bevel,step):
    a,b=w/2-step,d/2-step
    r=bevel-.59*step
    return [V((x+u,y+v,0)) for u,v in [(-a+r,-b),(a-r,-b),(a,-b+r),(a,b-r),
                (a-r,b),(-a+r,b),(-a,b-r),(-a,-b+r)]]


def terrace(rock,sandstonechips,x,y,w,d,bevel,base,i):
    group('Terrace '+str(i+1)+' - staggered stone')
    def plan(t):
        return trimrect(x,y,w,d,bevel,t)
    # Two courses of mitred ashlar. Each course overlaps the joints below.
    for j in range(2):
        z=base+j*.219-(.023 if i>0 and j==0 else 0)
        a,b=plan(.014 if j==0 else 0),plan(.209)
        for k in range(8):
            q=(k+1)%8
            n=max(1,round((a[k]-a[q]).length/.68)+j*(k%2==0))
            for s in range(n):
                u,v=(s+.006)/n,(s+.994)/n
                pts=[a[k].lerp(a[q],u),a[k].lerp(a[q],v),b[k].lerp(b[q],v),b[k].lerp(b[q],u)]
                c=(pts[0]+pts[1]+pts[2]+pts[3])*.25
                h=.226+.008*seed(i*15+k,j*12+s)+(.023 if i>0 and j==0 else 0)
                def coursepoint(p,dz,recess):
                    t=(p-c).normalized()
                    return p+Z*(z+dz)-t*recess
                rows=[[coursepoint(p,dz,r) for p in pts] for dz,r in
                      ((0,.019),(.023,0),(h-.022,0),(h,.022))]
                loft(rock,rows,smooth=False,repeats=2,vscale=1.72)
    group('Terrace '+str(i+1)+' - gravel mulch')
    loft(sandstonechips,[[p+Z*max(0,base-.024) for p in plan(.197)],[p+Z*(base+.392) for p in plan(.197)]],
         smooth=False,planar=lambda p:(p.x*1.231,p.y*1.231))


def splitrock(m,at,r,h,index):
    p=V(at)
    a=seed(index,76)*TAU
    ring=[]
    n=6+index%3
    for i in range(n):
        q=radial(a+TAU*i/n)
        ring.append(V((q.x,.712*q.y,0))*r*(.81+.314*seed(index,i)))
    rows=[]
    for z,f in ((-.13,.696),(.267,1),(.714,.814),(1,.578)):
        row=[]
        for j,q in enumerate(ring):
            v=z*h
            if z>.5: v+=h*(.22*seed(index,j)-.09)
            row.append(p+Matrix.Rotation(a,3,'Z')@q*f+X*(.17*h*z)+Z*v)
        rows.append(row)
    loft(m,rows,smooth=False)


def outcrops(m):
    group('Outcrop - mineral slabs')
    for i,(x,y,z,r,h) in enumerate([
           (-1.45,1.19,1.204,.319,.645),(-1.109,1.025,1.204,.209,.361),
           (-.731,1.06,1.204,.26,.244),(-.35,1.153,1.204,.192,.334),
           (1.66,-.119,.798,.282,.394),(1.31,-.204,.798,.267,.263),(1.024,-.112,.798,.226,.166),
           (-1.813,-.254,.798,.263,.251),(-1.46,-.203,.798,.169,.161),
           (.913,-1.467,.392,.328,.287),(.649,-1.239,.392,.219,.197),
           (.858,-1.151,.392,.2,.328),(-1.97,-1.187,.392,.228,.233),(-1.872,-1.508,.392,.246,.128)]):
        splitrock(m,(x,y,z),r,h,i)
    group('Outcrop - loose chips')
    for j,(z,y,xmax) in enumerate(((.392,-1.414,2.12),(.798,-.082,1.92),(1.204,1.092,1.55))):
        for k in range(64):
            a=xmax*(2*seed(k,j+63)-1)
            b=y+.613*(seed(j+831,k)-.5)
            s=.023+.091*seed(j+1,k)**3
            oval(m,(a,b,z+s*.142),(s,.74*s,.48*s),6,2,Matrix.Rotation(k*.587,3,'Z'))


def thorns(m,o,d,q,f):
    # A narrow central spine with a pair of shorter radial spines.
    u=Z.cross(d).normalized()
    pts,faces,uv=[],[],[]
    for j in (-1,0,1):
        start=o-.003*d
        tip=o+f*(d*(.041-.016*abs(j))+q*(.02*j-.009)+.017*j*u)
        k=len(pts)
        pts.extend([start+.003*u,start-.002*u+.004*q,start-.002*u-.004*q,tip])
        for i in range(3):
            faces.append((k+i,k+(i+1)%3,k+3))
            uv.append([(.12,.065),(.89,.067),(.51,.54)])
    emit(m,pts,faces,uv,True)


def column(m,ivory,path,radii,ribs,spacing,phase,thornstride):
    # Transport a ribbed section along the stem. Chart v follows arc length,
    # so areoles remain evenly spaced around the bends of the arms.
    n=ribs*3
    pts,uv,faces=[],[],[]
    coords=[]
    distance=0
    for i,(p,r) in enumerate(zip(path,radii)):
        if i:
            distance+=(p-path[i-1]).length
        w=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
        x=(x-w*x.dot(w)).normalized() if i else basis(w)[0]
        y=w.cross(x)
        dirs=[]
        for j in range(n):
            a=j*TAU/n+phase+.023*sin(2*distance+j*TAU/n)
            depth=(1 if j%3==0 else .841)+.016*sin(a*5+i*.23)+.011*cos(a*3+i*.356)
            dirs.append(x*cos(a)+y*sin(a))
            pts.append(p+dirs[-1]*(r*depth))
        coords.append(distance/spacing)
        if i:
            first=(i-1)*n
            for j in range(n):
                a,b=first+j,first+(j+1)%n
                faces.append((a,b,b+n,a+n))
                u=.5+j/3
                v,t=coords[i-1],coords[i]
                uv.append([(u,v),(u+1/3,v),(u+1/3,t),(u,t)])
                if not j%3 and j//3%thornstride==0 and i<len(path)-2:
                    for k in range(floor(5*v),floor(5*t)+1):
                        a0=(k+.5)/5
                        if v<=a0<t and (k+j//3)%3==0:
                            root=pts[a].lerp(pts[a+n],(a0-v)/(t-v))
                            thorns(ivory,root,dirs[j],w,.771+.407*seed(j,k))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range(len(pts)-n,len(pts))))
    for end in (0,1):
        uv.append([(.51+.341*cos(TAU*j/n),.5+.392*sin(TAU*j/n)) for j in range(n)])
    emit(m,pts,faces,uv,True)


def saguaro(m,spines):
    group('Carnegiea - main stem')
    foot=V((-.628,-.045,.731))
    profile=[(.216,0),(.253,.164),(.26,.569),(.29,1.197),(.312,1.795),
         (.294,2.304),(.283,2.932),(.262,3.543),(.249,4.056),(.232,4.398),
         (.211,4.513),(.164,4.597),(.083,4.646),(.019,4.659)]
    path=[foot+Z*h+X*(.048*sin(h*1.4))+.035*Y*cos(h*1.613) for r,h in profile]
    column(m,spines,path,[r for r,h in profile],17,.492,.083,2)
    crown=[path[-1]]
    # The four arms emerge at separate heights and face different bearings.
    for i,(z,a,span,length,r) in enumerate([(1.411,3.227,.961,1.708,.199),
             (1.951,.053,1.161,1.472,.193),(1.683,-1.755,.824,.768,.153),
             (2.598,1.284,.831,1.014,.158)]):
        group('Carnegiea - arm '+str(i+1))
        d=radial(a)
        o=foot+z*Z
        bends=[(.135,0,.876),(.263,.054,.954),(.469,.068,.948),
               (.671,.111,.964),(.833,.177,.987),(.939,.29,1),(.989,.463,.964),
               (1.,.538+.23*length,.977),(1.023,.538+.62*length,.951),
               (1.04,.538+.891*length,.922),(1.04,.562+length,.862),
               (1.048,.627+length,.657),(1.052,.658+length,.315),(1.053,.664+length,.095)]
        line=[o+d*dist*span+Z*h+Z.cross(d)*(.068*sin(h*2.084)) for dist,h,t in bends]
        column(m,spines,line,[r*t for x,h,t in bends],12,.426,i*.215,3)
        crown.append(line[-1])
    return crown


def pipe(m,spines,i):
    group('Stenocereus - shoot '+str(i+1))
    height=(2.516,2.019,1.423)[i]
    radius=(.139,.129,.113)[i]
    curve=(.177,.447,.649)[i]
    stations=[(0,.683),(.124,.838),(.33,.934),(.54,.984),(.741,1),
              (.893,.968),(.952,.853),(.981,.649),(.996,.287),(1,.082)]
    path=[V((curve*sin(t*1.458),.061*sin(4.919*t),height*t)) for t,r in stations]
    column(m,spines,path,[r*radius for t,r in stations],11,.459,.039*i,5)


def blossom(flower,green):
    group('Carnegiea - open flower')
    turn(green,(0,0,0),[(.019,-.031),(.042,.044),(.049,.067),(.039,.083)],10)
    for k in range(2):
        for i in range(8):
            a=TAU*(i+.53*k)/8
            d=radial(a)
            side=Z.cross(d)
            rows,uv=[],[]
            for t in (0,.427,.809,1):
                w=.037*(.084+sin(pi*t)**.576)
                z=.038+t*(.062+.042*k)+.026*sin(pi*t)
                r=.021+(.094-.032*k)*t+.003*sin(6*t)
                q=Z*z+d*r
                rows.append([q+u*w*side+abs(u)*w*.264*Z for u in (-1,0,1)])
                uv.append([(.553+.385*u,.05+.864*t) for u in (-1,0,1)])
            weave(flower,rows,uv)
    turn(flower,(0,0,0),[(.021,.046),(.044,.097),(.026,.115)],10,
         planar=lambda p:(p.x*8+.5,.19+p.z*.35))
    for i in range(10):
        d=radial(i*TAU/10)
        cable(flower,[.021*d+.08*Z,.034*d+.126*Z],[.003,.006],4)


def fruit(ivory,dark,p):
    group('Carnegiea - ripe fruit')
    for j in range(4):
        q=p+.068*radial(j*TAU/4)-.018*Z
        r=.029+.01*seed(j,85)
        turn(ivory,q,[(.012,-.018),(r,.015),(r,.059),(.017,.091)],9,
             planar=lambda v:(.093,.286+v.z*.12))
        oval(dark,q+Z*.092,(.015,.015,.011),7,3)


def rosette(green):
    group('Ground cover - wax rosette')
    for i in range(24):
        t=i/24
        a=i*2.39996
        d=radial(a)
        r=.284-.241*t
        h=.119+.23*t
        rows,uv=[],[]
        for u in (0,.17,.569,.857,1):
            c=d*(.018+r*u)+Z*(h*(u+.157*sin(pi*u))-.021)
            width=.076*(.14+sin(pi*u)**.614)*(1-.733*t)
            rows.append([c+Z.cross(d)*v*width+Z*(abs(v)*width*.437) for v in (-1,0,1)])
            uv.append([(.261+.115*v,.27+.45*u) for v in (-1,0,1)])
        weave(green,rows,uv)


def shard(m,c,angle,tilt,depth,phase):
    # One thrown vessel and several detached pieces of the same slip band.
    shape=[(.111,-.272),(.131,-.251),(.172,-.163),(.228,-.061),(.249,.034),
           (.237,.109),(.192,.168),(.114,.212),(.116,.242),(.137,.258),(.136,.282)]
    rot=Matrix.Rotation(angle,3,'Z')@Matrix.Rotation(tilt,3,'Y')
    n=23 if depth==0 else 6
    start=0 if not depth else 4
    pts,st=[],[]
    for layer in (0,1):
        for j in range(n):
            a=phase+j*TAU/28
            for i,(r,h) in enumerate(shape[start:]):
                t=h+.015*(seed(i,j)-.5)
                if j in (0,n-1):
                    t+=.048*seed(i,99)
                if depth and i==0:
                    t+=.027*seed(i,j)
                w=r-layer*.019
                q=w*radial(a)+Z*t
                pts.append(V(c)+rot@q)
                st.append((a/TAU,(h+.277)/.566))
    rows=len(shape)-start
    count=n*rows
    faces=[]
    for j in range(n):
        for i in range(rows):
            x=j*rows+i
            if j<n-1 and i<rows-1:
                faces.append((x,x+rows,x+rows+1,x+1))
                faces.append((x+count+1,x+count+rows+1,x+count+rows,x+count))
            if j in (0,n-1) and i<rows-1:
                f=(x,x+1,x+count+1,x+count)
                faces.append(f if not j else f[::-1])
            if i in (0,rows-1) and j<n-1:
                f=(x,x+count,x+rows+count,x+rows)
                faces.append(f if not i else f[::-1])
    emit(m,pts,faces,[[st[i] for i in f] for f in faces],True)


def meridian(iron,bronze):
    group('Sun gauge - baluster and yoke')
    c=V((1.782,-1.356,0))
    turn(iron,c,[(.199,.371),(.206,.412),(.213,.441),(.139,.482),(.116,.53),
                 (.103,.562),(.071,.594),(.043,1.127),(.081,1.189),(.082,1.231),
                 (.056,1.269),(.05,1.324)],14)
    for z,r in ((.51,.136),(.583,.091),(1.237,.083)):
        drum(bronze,c+z*Z,r,.024,18,Z,.004)
    p=c+Z*1.631
    halo(iron,p,.337,.027,36,Y)
    halo(bronze,p,.339,.017,34,X)
    q=(.667*Y+.757*Z).normalized()
    turn(bronze,p,[(.318,-.043),(.34,-.043),(.342,.044),(.32,.043)],40,q,closed=True)
    # Tick length grows at the hour marks. A graduated equatorial band
    # crosses the central polar spindle.
    b=q.cross(X)
    for i in range(36):
        a=TAU*i/36
        d=X*cos(a)+b*sin(a)
        z=.035 if i%3 else .069
        beam(iron,p+.343*d-.036*q,p+.343*d+(z-.036)*q,.009,.008)
    axle(iron,p-.415*q,p+.415*q,.014,12)
    for side in (-1,1):
        drum(bronze,p+side*.408*q,.036,.077,14,q,.012)
        drum(bronze,p+side*.336*X,.038,.062,14,X,.009)
    oval(bronze,p,(.061,.061,.061),12,6)
    turn(iron,p,[(.044,.31),(.052,.343),(.026,.389),(.013,.427)],12)
    oval(bronze,p+.428*Z,(.042,.042,.056),10,5)


def build():
    MATS.clear()
    GEO.clear()
    cliff=finish('Ferric sandstone',None,.731,sz=256,paint=sandstone,strength=.594)
    gravel=finish('Crushed ochre',None,.738,sz=256,paint=stones,strength=.614)
    trunk=finish('Saguaro rind',None,.49,sz=256,paint=epidermis(False))
    pipes=finish('Blue column',None,.477,sz=256,paint=epidermis(True))
    cream=finish('Ivory and pollen',None,.453,sz=128,paint=wax)
    pot=finish('Broken slipware',None,.64,sz=192,paint=clay)
    metal=finish('Browned iron',(.179,.156,.135),.422,.661,'ore',128,.171)
    brass=finish('Dial bronze',None,.381,.743,sz=192,coat=.148,paint=solar)
    terrace(cliff,gravel,0,0,5.291,4.456,.364,0,0)
    terrace(cliff,gravel,0,.588,4.693,2.794,.334,.406,1)
    terrace(cliff,gravel,0,1.137,4.12,1.221,.268,.812,2)
    outcrops(cliff)
    crowns=saguaro(trunk,cream)
    for i in range(3):
        pipe(pipes,cream,i)
    blossom(cream,trunk)
    fruit(cream,metal,crowns[3])
    rosette(pipes)
    group('Ceramics - jar and missing bands')
    shard(pot,(-.132,-1.425,.598),-1.091,1.318,0,3.917)
    shard(pot,(-.696,-1.521,.645),-.311,1.951,1,-.532)
    shard(pot,(.354,-1.413,.621),1.59,2.125,1,.163)
    meridian(metal,brass)
    assemble()
    blooms=[]
    for idx,n in ((0,5),(1,2),(2,3),(4,1)):
        for j in range(n):
            a=TAU*j/n+idx
            r=.117 if idx==0 else .076
            blooms.append((crowns[idx]+r*radial(a)-.031*Z,a,.713+.167*seed(j,idx)))
    linked('Carnegiea - open flower',blooms)
    linked('Ground cover - wax rosette',[
        ((.616,-.153,.798),.462,.934),((.363,-.325,.798),1.27,.57),
        ((-.025,.988,1.204),.55,.838),((1.924,-.348,.798),.98,.47),
        ((-.97,-1.078,.392),.81,.59),((-1.192,-.289,.798),.23,.794)])
    shoots=[[],[],[]]
    for x,y,z,s,n in ((1.098,1.115,1.163,1.,8),(-1.468,-1.356,.351,.627,6)):
        shoots[0].append(((x,y,z),1.62,s))
        for j in range(n):
            a=TAU*j/n+.19
            size=s*(.803+.295*seed(j,929))
            q=V((x,y,z))+radial(a)*(.17*s)
            shoots[1+j%2].append((q,a,size))
    for i,items in enumerate(shoots):
        linked('Stenocereus - shoot '+str(i+1),items)

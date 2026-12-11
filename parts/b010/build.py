"""Lion Court · CC0-1.0
Build in Blender 5.3 from an empty scene. Dimensions in metres. All pigments,
porosity maps and normal maps are calculated here. No third-party assets.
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


def lime(u,v,a,b,c,n):
    # Horizontal flow bands crossed by solution cavities.
    q = v+.05*a+.017*sin(TAU*u)+.009*b
    vein = cloud(u,q,7,65)
    pit = sat(6*(cloud(u,q,41,107)+.2*c+.2*n-.347))
    warm = sat(.38-a*.54+b*.22+vein*.21)
    stone = tint((.87,.818,.692),(.71,.56,.393),warm)
    return (mix(stone,1+.11*b+.14*vein+.086*n-.36*pit),
            .63+.14*c+.09*n+.12*pit, .115*c+.09*n+.18*vein-.64*pit)


def patina(u,v,a,b,c,n):
    oxide = sat(3*(a+b*.6+c*.27+n*.3+.053))
    color = tint((.514,.32,.15),(.155,.39,.321),oxide)
    return mix(color,.86+.31*b+.23*n),.366+.25*oxide+.14*n,.24*oxide+.076*n


def lamina(u,v,a,b,c,n):
    # Radial primary veins ending in a narrow margin. Secondary veins fork.
    x,y = 2*u-1,2*v-1
    r,t = hypot(x,y),atan2(y,x)
    sector = 18*t/TAU+.053*b+.05*sin(3*t+8*r)
    wave = abs(sector-round(sector))
    midrib = sat(1-22*wave*max(.3,r))
    fork = sat(1-14*abs(((sector+1.33*r)*2+.5)%1-.5))*r
    cross = sat(1-8*abs((r*18-wave*1.27+.5+b*.26)%1-.5))
    dry = sat(12*(r+.05*c+.017*n-.93))
    tissue = tint((.045,.218,.128),(.285,.526,.16),
                  .43+.79*a+.26*b+.218*sin(3*t)-.177*cos(TAU*sector))
    color = tint(tissue,(.609,.696,.234),.595*midrib+.272*fork+.101*cross+.86*dry+.21*(1-r))
    color = tint(color,(.722,.775,.33),sat((.125-r)*27))
    return mix(color,1+.05*n+.1*c),.49+.075*n-.16*midrib,.15*midrib+.03*fork+.07*c


def blush(u,v,a,b,c,n):
    # Each petal occupies one chart from saffron heel to carmine tip.
    edge = abs(2*u-1)
    pink = sat((v+.24*edge-.61+.092*a)*1.52)
    veins = .5+.5*sin(TAU*(17*u+.13*a+.2*(1-v)*edge))
    pink += (.058*veins+.08*b)*v
    color = tint((1.,.909,.855),(.865,.132,.289),pink)
    color = tint(color,(1.,.661,.169),sat(1-v*3.6))
    return mix(color,.991+.048*c+.027*n),.464+.057*b,.018*veins+.034*n


def karp(u,v,a,b,c,n):
    # The tail is at u=0. Four colourways share a scale and gill map.
    i = int(v*4)
    s = v*4-i
    flank = abs(s-.5)
    white, red, black = (.973,.898,.727),(.994,.271,.056),(.102,.089,.08)
    t = 3.3*u+.131*sin(26*s)+.172*b
    field = sat(16*(sin(TAU*t)*.244+a*.45-flank+.196))
    if i==0:
        color = tint(white,red,field)
    elif i==1:
        color = tint((1.,.526,.033),(1.,.869,.27),.52+b)
    elif i==2:
        color = tint(white,red,field)
        color = tint(color,black,sat((a+.45*b-.158)*17))
    else:
        color = tint(white,red,sat(40*(.123-hypot(u-.808,s-.5))))
    scale = cos(TAU*(26*u+.24*cos(9*TAU*s)))*cos(TAU*9*s)
    return mix(color,.98+scale*.055+.087*n),.279+.036*b,.067*scale+.032*n


def current(u,v,a,b,c,n):
    ripple = sin(32*TAU*v+1.3*a+b)
    return mix((.151,.446,.409),1+.16*b+.22*a+.112*c),.094+.045*b,.116*b+.037*c+.021*ripple


def stonework(m,br,g):
    # The tank has a single continuous section from dry foot to wet lining.
    sec = [(2.45,0),(2.47,.042),(2.47,.096),(2.428,.138),(2.397,.14),
           (2.397,.166),(2.428,.187),(2.428,.22),(2.36,.258),(2.36,.639),
           (2.423,.671),(2.423,.71),(2.397,.73),(2.49,.745),(2.528,.773),
           (2.53,.829),(2.548,.838),(2.548,.89),(2.519,.917),(2.17,.917),
           (2.144,.889),(2.144,.84),(2.165,.823),(2.165,.364),(2.12,.311)]
    turn(m,(0,0,0),[(r/cos(pi/8),z) for r,z in sec],8,phase=pi/8,smooth=False)
    turn(br,(0,0,0),[(r/cos(pi/8),z) for r,z in ((2.411,.156),(2.411,.171),(2.398,.171),(2.393,.159))],
         8,phase=pi/8,smooth=False,closed=True)
    # Bronze fillets inlaid into the coping.
    for radius in (2.204,2.47):
        turn(br,(0,0,0),[(r/cos(pi/8),z) for r,z in ((radius+.006,.914),(radius+.006,.919),
             (radius-.006,.919),(radius-.006,.914))],8,phase=pi/8,smooth=False,closed=True)
    # Each relief spans one bay and is set proud of the chamfered frame.
    group('Frieze - waterleaf carving')
    def cut(m,x,y,z,w,d,h,angle):
        u = V((cos(angle),0,-sin(angle)))
        v = V((sin(angle),0,cos(angle)))
        o = V((x,y,z))
        ring = [o+h*v,o+.3*h*v-w*u,o-.26*h*v-.78*w*u,o-h*v,
                o-.26*h*v+.78*w*u,o+.3*h*v+w*u]
        pts = ring+[o-d*Y+.4*h*v,o-d*Y-.35*h*v]
        emit(m,pts,[(0,1,6),(1,2,7,6),(2,3,7),(3,4,7),(4,5,6,7),(5,0,6)])
    for x in (-.866,.866):
        box(m,(x,-.011,.452),(.089,.052,.385))
        drum(br,(x,-.04,.452),.025,.014,10,-Y)
    for z in (.293,.61):
        box(m,(0,-.012,z),(1.715,.042,.035))
    drum(m,(0,-.017,.452),.146,.077,16,-Y,.01)
    halo(br,(0,-.058,.452),.109,.009,16,-Y,5)
    drum(g,(0,-.061,.452),.031,.026,12,-Y,.005)
    for i in range(8):
        a = TAU*i/8
        cut(br,.066*sin(a),-.054,.452+.066*cos(a),.019,.024,.041,a)
    for sn in (-1,1):
        for j in range(4):
            x = sn*(.234+j*.164)
            for side in (1,-1):
                angle = sn*side*(.73+j*.096)
                cut(m,x,.004,.452+side*.048,.041,.065,.116-.006*j,angle)
            cut(br,x+.065*sn,.004,.452,.019,.045,.024,0)


def monument(m,br,g):
    group('Stele - pediment and pilasters')
    box(m,(0,2.356,1.324),(1.662,.46,1.234),.044)
    drum(m,(0,2.356,1.907),.833,.448,40,-Y,.031)
    box(m,(0,2.337,1.047),(1.874,.536,.298),.026)
    box(m,(0,2.327,1.206),(1.914,.543,.081),.014)
    for k in (-1,1):
        x = k*.733
        turn(m,(x,2.088,0),[(.133,1.197),(.14,1.268),(.102,1.323),(.084,1.352),
             (.084,1.916),(.105,1.951),(.127,1.958),(.14,2.039)],12)
        for z in (1.357,1.912):
            drum(br,(x,2.088,z),.091,.021,16)
        box(m,(x,2.081,2.051),(.312,.278,.052),.011)
    # Split archivolt and projecting drip ledge.
    for face in (2.119,2.587):
        for radius,width in ((.792,.041),(.727,.016)):
            line=[(radius*cos(pi*j/24),face,1.94+radius*sin(pi*j/24)) for j in range(25)]
            cable(m,line,width,8)
        box(m,(0,face,2.68),(.179,.144,.184),.016)
    drum(m,(0,2.115,1.903),.642,.091,40,-Y,.026)
    halo(br,(0,2.058,1.903),.585,.022,44,-Y)
    for side in (-1,1):
        box(m,(side*.732,2.589,1.55),(.086,.061,.89),.016)
    for y in (2.047,2.661):
        drum(br,(0,y,2.673),.046,.028,10,Y)
        drum(g,(0,y+(.016 if y>2.4 else -.016),2.673),.027,.014,10,Y)
    # A second sunburst relief on the back keeps the return view carved.
    drum(m,(0,2.589,1.914),.529,.064,28,Y,.013)
    halo(br,(0,2.624,1.914),.429,.018,24,Y)
    for i in range(12):
        a = TAU*i/12
        oval(m,(.252*sin(a),2.631,1.914+.252*cos(a)),(.053,.068,.152),8,4,Matrix.Rotation(a,3,'Y'))
    drum(br,(0,2.625,1.914),.112,.096,16,Y,.018)
    drum(g,(0,2.697,1.914),.062,.072,12,Y,.016)


def lion(br,g,d):
    group('Spillway - bronze lion mask')
    # Build from the recessed tympanum out. Local depth is towards the viewer.
    def p(x,y,z):
        return V((x,2.072-y,1.906+z))
    def form(m,xyz,size,angle=0,N=12,K=6):
        oval(m,p(*xyz),size,N,K,Matrix.Rotation(angle,3,'Y'))
    form(br,(0,.043,0),(.486,.143,.498),N=24,K=7)
    # Locks of mane twist in two tiers and run into pointed tips.
    for tier,count in ((0,20),(1,13)):
        for i in range(count):
            a = TAU*i/count+tier*.1
            r = .528-.09*tier+.061*seed(i,79)
            t = 1 if sin(a)>0 else -1
            line=[]
            for u in (0,.43,.72,1):
                b = a+.14*t*sin(5*u)+u*.056
                dist = .236+u*(r-.236)
                line.append(p(sin(b)*dist,.122+.088*tier+.064*sin(u*pi)-.029*u,cos(b)*dist))
            cable(br,line,[.053,.089-.011*tier,.053,.009],7)
    form(br,(0,.197,.025),(.333,.225,.324),N=22,K=10)
    form(br,(0,.292,-.082),(.249,.171,.234),N=16,K=7)
    for side in (-1,1):
        form(br,(side*.277,.207,.251),(.109,.069,.125),side*.5)
        form(br,(side*.277,.259,.251),(.068,.043,.082),side*.5)
        form(br,(side*.198,.327,-.022),(.117,.084,.143),side*.66)
        # The lacrimal ridge and lid cradle a burnished eye.
        form(br,(side*.153,.351,.016),(.129,.055,.117),side*.48)
        form(d,(side*.131,.397,.065),(.076,.023,.034),-side*.22)
        form(g,(side*.136,.413,.065),(.028,.015,.023),N=12,K=5)
        form(d,(side*.126,.426,.065),(.012,.009,.019),N=9,K=5)
        cable(br,[p(side*.067,.405,.061),p(side*.125,.407,.036),
                  p(side*.175,.398,.042),p(side*.204,.37,.074)],[.012,.013,.013,.024],7)
        cable(br,[p(side*.033,.403,.103),p(side*.092,.418,.144),
                  p(side*.166,.389,.171),p(side*.213,.369,.158),
                  p(side*.262,.321,.099)],[.04,.057,.061,.052,.013],10)
        # Drooping locks fill the hollow underneath the jowls.
        for j in range(3):
            x=.147+j*.069
            cable(br,[p(side*x,.236,-.105),p(side*(x+.042),.294,-.174),
                      p(side*(x+.033),.283,-.318+j*.045),p(side*(x-.008),.249,-.425+j*.053)],
                  [.049,.063,.042,.006],8)
        form(br,(side*.097,.437,-.126),(.132,.104,.115),side*.38)
        for i in range(3):
            form(g,(side*(.062+.036*i),.535-.003*abs(i-1),-.135+.011*i),(.008,.012,.008),N=6,K=3)
    form(br,(0,.406,.002),(.076,.083,.169),N=12,K=7)
    form(br,(0,.496,-.066),(.102,.064,.052),N=16,K=7)
    for side in (-1,1):
        form(d,(side*.041,.548,-.067),(.024,.017,.014),side*.4,N=8,K=4)
    form(br,(0,.282,-.274),(.164,.108,.113))
    turn(br,p(0,.299,-.245),[(.093,0),(.106,.039),(.081,.129),(.089,.177),(.064,.19),(.057,.128)],20,-Y)
    halo(g,p(0,.471,-.245),.083,.011,22,-Y)
    drum(d,p(0,.46,-.245),.057,.012,16,-Y)


def stream(water):
    group('Water - meniscus and radial ripple train')
    # A plane subdivided about the point of impact for actual surface waves.
    c = V((0,1.047,.794))
    corners = [2.168/cos(pi/8)*radial(TAU*i/8+pi/8)+Z*.794 for i in range(8)]
    edge = [a+(b-a)*(j/7) for a,b in zip(corners,corners[1:]+corners[:1]) for j in range(7)]
    rows=[]
    for r,h in [(.023,.017),(.073,-.006),(.11,.014),(.158,-.004),(.209,.009),
                (.264,-.003),(.321,.004),(.397,-.002),(.453,.004),(.551,0),(.634,.002),(.752,0)]:
        rows.append([c+(p-c).normalized()*r+Z*h for p in edge])
    rows.append(edge)
    plane = lambda p:(p.x*.75,p.y*.75)
    loft(water,rows[::-1],end=False,smooth=True,planar=plane)
    emit(water,rows[0],[tuple(range(len(edge)))],[[plane(p) for p in rows[0]]])
    group('Water - stream at lip')
    line = []
    for i in range(18):
        t = i/17
        line.append((.004*sin(25*t),1.635-.589*t,1.661-.874*t*t))
    cable(water,line,[.052-.031*(i/17)+.004*sin(i*1.7) for i in range(18)],11)
    for j in range(8):
        t = TAU*j/8
        q = radial(t)*(.066+.087*seed(j,96))
        rise = Z*(.041+.083*seed(j,16))
        cable(water,[c,c+q*.27+rise*.72,c+q*.52+rise,c+q*.86+rise*.66,c+q-Z*.009],
              [.028,.015,.009,.006,.012],5)


def gravel(d):
    # A radial sector of irregular river stones. The heavy bed is darkest by the wall.
    group('Bed - slate lining')
    turn(d,(0,0,0),[(2.135/cos(pi/8),.301),(2.126/cos(pi/8),.319)],8,phase=pi/8,smooth=False)
    group('Bed - river cobbles')
    for i in range(7):
        y = .172+i*.299
        for j in range(i+1):
            x = (j-.5*i)*.247
            a,b = seed(i,j),seed(i,j+19)
            oval(d,(x+.061*a,y+.088*b,.320+.026*a),
                 (.128+.036*a,.169+.028*b,.056+.076*a),7,3,Matrix.Rotation(4*b,3,'Z'))


def koi(fish,d,idx):
    # An articulated spindle with spine, gill cheeks, caudal lobes and fan fins.
    group('Carp '+str(idx+1))
    sweep = (-1)**idx*(.127+.023*idx)
    def p(x,y=0,z=0):
        return V((x,y+sweep*max(0,-x*2.6)**2,z))
    pts,faces,st = [],[],[]
    sections = [(-.27,.013,.025),(-.201,.026,.032),(-.14,.051,.062),
                (-.075,.066,.081),(.02,.076,.087),(.115,.065,.073),
                (.177,.058,.062),(.233,.032,.035),(.244,.012,.014)]
    n = 12
    for x,w,h in sections:
        for j in range(n+1):
            t = TAU*j/n
            pts.append(p(x,w*sin(t),-h*cos(t)))
            st.append((x*1.83+.513,(idx+.06+.88*j/n)/4))
    for i in range(len(sections)-1):
        for j in range(n):
            k=i*(n+1)+j
            faces.append((k,k+1,k+n+2,k+n+1))
    faces.extend((tuple(reversed(range(n))),tuple(range(len(pts)-n-1,len(pts)-1))))
    emit(fish,pts,faces,[[st[j] for j in f] for f in faces],True)
    for sign in (-1,1):
        oval(d,p(.179,sign*.044,.036),(.012,.009,.01),8,4)
        rows = [[p(.061-.069*u-.128*t,sign*(.037+t*(.118-.043*u)),.006-.029*t+.016*sin(pi*u))
                 for u in (0,.33,.7,1)] for t in (0,.55,1)]
        uv = [[(.05+.157*t,(idx+.085+j*.017)/4) for j in range(4)] for t in (0,.47,1)]
        weave(fish,rows,uv,sign==1)
        rows = [[p(-.254-.112*t*(1+.3*u),u*.018,sign*(.011+(.009+.059*t)*u-.006*t))
                 for u in (-.56,.09,.64,1)] for t in (0,.51,1)]
        weave(fish,rows,uv)
    # The dorsal cuts through the water surface.
    ridge=[p(-.165,0,.037),p(.076,0,.073),p(.023,0,.12),p(-.077,0,.094)]
    emit(fish,ridge,[(0,1,2,3)],[[(u,(idx+.19)/4) for u in (.22,.678,.63,.48)]])


def blade(leaf,idx):
    # Unbroken, peltate leaves with a radial fold at each vein.
    group('Nelumbo - pad '+str(idx+1))
    n = 36
    ring = []
    uv = []
    for r in (.095,.36,.754,1):
        row,coords=[],[]
        for j in range(n+1):
            a = TAU*j/n
            lobe = .038*sin(5*a+idx)+.032*cos(3*a-idx)
            ripple = (.098+.058*idx)*sin(3*a+idx)+.056*cos(7*a)
            h = (.086+.032*idx)*r+ripple*r**3+.038*r*(j%2)
            row.append(radial(a)*r*(1+lobe)+Z*h)
            coords.append((.5+.49*r*cos(a),.5+.49*r*sin(a)))
        ring.append(row)
        uv.append(coords)
    weave(leaf,ring,uv)
    emit(leaf,ring[0][:-1],[tuple(range(n))],[uv[0][:-1]],True)


def flower(petal,heart,green,idx):
    group('Nelumbo - corolla '+str(idx+1))
    # Offset whorls. Inner petals stand upright while the outer guard petals open.
    sizes = ((8,7,6),(7,6,5),(6,5))[idx]
    for k,count in enumerate(sizes):
        for j in range(count):
            a = TAU*(j+.47*k)/count
            D = radial(a)
            S = Z.cross(D)
            length = .946-k*.103+.078*seed(j,k)
            spread = (.993,.705,.169)[idx]-k*(.246 if idx!=2 else .075)
            arch = (.23,.257,.146)[idx]
            height = .225+.314*k+.298*idx+.078*seed(j,12+k)
            rows,uv=[],[]
            for t in (0,.244,.55,.862,1):
                rad = .053+length*(spread*t+.108*sin(pi*t))
                w = (.374-.061*idx)*(.085+sin(pi*t)**.62)*length
                z = -.017+t*height+arch*t*t+.058*sin(t*TAU+j)*t
                row,st=[],[]
                for u in (-1,-.326,.326,1):
                    pt = (D*(rad-.069*u*u*sin(t*pi))+S*(u*w+.052*t*sin(j))
                          +Z*(z+.087*u*u*sin(t*pi)))
                    row.append(pt)
                    st.append((.5+.462*u,.031+.938*t))
                rows.append(row)
                uv.append(st)
            weave(petal,rows,uv)
    if idx<2:
        turn(heart,(0,0,0),[(.078,.018),(.105,.156),(.17,.224),(.153,.271)],12)
        for j in range(19):
            q = radial(TAU*j/19)
            cable(heart,[q*.109+Z*.064,q*.234+Z*(.152+.094*seed(j,32))],[.011,.026],5)
        for j in range(7):
            oval(green,radial(TAU*j/7)*.087+Z*.27,(.021,.021,.01),6,3)
    else:
        turn(green,(0,0,0),[(.058,-.09),(.198,.215),(.222,.451),(.172,.41)],11)


def build():
    MATS.clear()
    GEO.clear()
    limewall = finish('Silver travertine',None,.61,sz=256,paint=lime,strength=.46)
    br = finish('Bronze with oxide',None,.416,.63,sz=192,paint=patina)
    g = finish('Gilt and saffron',(.988,.652,.134),.34,.52,'turned',96,.12)
    gravelmat = finish('Wet basalt',(.187,.217,.213),.439,.06,'ore',160)
    leaf = finish('Lotus cuticle',None,.51,sz=384,paint=lamina)
    pink = finish('Alba petals',None,.42,sz=192,paint=blush)
    fish = finish('Scale pigments',None,.32,sz=256,coat=.31,paint=karp)
    water = finish('Ripples',None,.126,.11,sz=192,paint=current)
    MATS[water].node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value=.339
    MATS[water].surface_render_method='BLENDED'
    group('Tank - octagonal well and coping')
    stonework(limewall,br,g)
    monument(limewall,br,g)
    lion(br,g,gravelmat)
    stream(water)
    gravel(gravelmat)
    copies={}
    copies['Bed - river cobbles']=[((0,0,0),TAU*j/8,1) for j in range(8)]
    copies['Frieze - waterleaf carving']=[(-2.36*radial(a+pi/2),a,1) for a in [TAU*j/8 for j in range(8)]]
    for i in range(4):
        koi(fish,gravelmat,i)
    for i in range(3):
        blade(leaf,i)
        flower(pink,g,leaf,i)
        copies['Nelumbo - pad '+str(i+1)]=[]
        copies['Nelumbo - corolla '+str(i+1)]=[]
    for x,y,a,s,i in [(-.076,-.27,1.091,1.473,0),(.515,.309,2.644,1.194,1),(-.585,.26,-1.23,1.28,2),
                     (-.312,-1.162,-.395,1.011,3),(.588,-1.241,1.983,1.055,0)]:
        copies.setdefault('Carp '+str(i+1),[]).append(((x,y,.795-.101*s),a,s))
    group('Spent petals')
    for j,(x,y) in enumerate([(-.615,-.645),(-.552,-.701),(.787,-.066),(-.401,1.164),
                               (-.342,1.037),(-.516,.896),(.742,.668)]):
        a = 7.71*j
        rows,uv=[],[]
        for t in (0,.343,.712,1):
            rows.append([V((x,y,.79))+.098*radial(a)*t+.034*radial(a+pi/2)*u*(.09+sin(t*pi))+
                         Z*(.014*t*t+.008*abs(u)) for u in (-1,0,1)])
            uv.append([(.48+.433*u,.265+.697*t) for u in (-1,0,1)])
        weave(pink,rows,uv)
    group('Nelumbo - petioles')
    for j,(x,y,r,h) in enumerate([
        (-1.677,.911,.265,.795),(-1.152,1.414,.405,1.019),(-.613,1.634,.334,.864),
        (-1.012,.823,.407,.798),(-1.702,.274,.372,.894),(-1.146,.125,.419,.813),
        (-1.771,-.535,.313,.799),(-1.236,-.571,.424,.91),(-1.305,-1.259,.304,.872),
        (-.795,-1.561,.437,.796),(-.308,-1.8,.281,.882),
        (.721,1.56,.411,.961),(1.371,1.215,.38,.801),(1.049,.751,.392,.879),
        (1.673,.453,.416,.936),(1.528,-.219,.469,.796),(1.702,-.801,.278,.832),
        (1.102,-.867,.46,.907),(1.03,-1.513,.327,.796)]):
        copies['Nelumbo - pad '+str(j%3+1)].append(((x,y,h),.884*j,r))
        cable(leaf,[(x+.151,y+.07,.298),(x-.01,y+.03,.636),(x,y,h+r*(.013+.003*(j%3)))],[.019,.013,.016],6)
    for j,(x,y,h,s,i) in enumerate([
            (-1.33,.659,1.283,.258,0),(-1.414,-.395,1.094,.205,1),(-.941,-1.404,1.099,.188,0),
            (-.858,1.33,1.504,.153,2),(-1.64,.675,1.314,.136,2),
            (1.271,1.12,1.246,.231,1),(1.39,-.36,1.176,.24,0),(1.023,-.688,1.434,.149,2)]):
        copies['Nelumbo - corolla '+str(i+1)].append(((x,y,h),.923*j,s))
        cable(leaf,[(x+.124,y+.09,.305),(x+.086,y-.04,.816),(x-.03,y-.02,h-.182),(x,y,h+.019)],
              [.024,.018,.014,.021],7)
    assemble()
    for name,items in copies.items():
        linked(name,items)

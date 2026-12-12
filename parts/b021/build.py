"""The Jade Walk  ·  CC0-1.0
A barrel-vaulted arbour and specimen vine in bay-local metres. All rust,
wood grain, mosaic, moss, flower and leaf maps are calculated at build time.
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


def iron(u,v,a,b,c,n):
    rust = sat(5*(a+b*.58+n*.24-.425))
    col = tint((.085,.211,.177),(.536,.252,.113),rust)
    return mix(col,1+.236*a+.268*b+.181*c+.211*n),.343+.19*rust+.112*n,.14*c+.072*n-.297*rust


def lichen(u,v,a,b,c,n):
    pit = sat(5*(a*.37+c+b*.23+.25*n-.425))
    edge = .67*a+.67*b+.46*c+.238*n
    moss = sat(5*(edge-.229))
    rock = tint((.591,.471,.328),(.841,.783,.635),.74+.59*a+.41*b-.267*c)
    color = tint(rock,(.201,.284,.091),moss)
    return mix(color,1+.087*n-.236*pit),.706+.103*b+.131*n,.19*c-.51*pit+.183*moss+.142*n


def undergrowth(u,v,a,b,c,n):
    rgb = tint((.14,.112,.036),(.453,.53,.181),.58+.732*a+.296*b+.43*c+.258*n)
    return rgb,.843+.147*n,.231*n+.267*c+.127*b


def tile(u,v,a,b,c,n):
    # Encaustic floor. A rosette of green leaves lies within a cream quatrefoil.
    x,y = u-.5,v-.5
    r = hypot(x,y)
    t = atan2(y,x)
    cream = (.809,.75,.608)
    teal = (.136,.294,.275)
    umber = (.326,.226,.177)
    ochre = (.828,.555,.213)
    col = cream
    if r<.381+.081*cos(4*t):
        col = teal
    if r<.343+.08*cos(4*t):
        col = cream
    if r<.213+.097*cos(8*t):
        col = teal
    if r<.139+.091*cos(8*t):
        col = ochre
    if r<.093: col=umber
    if r<.051: col=cream
    d = abs(x)+abs(y)
    if d>.622: col=teal
    if d>.696: col=cream
    if d>.839: col=ochre
    if d>.909: col=umber
    join = sat(132*(max(abs(x),abs(y))-.484+.002*b))
    col = tint(tint(col,(.479,.363,.262),.216),(.21,.18,.142),join)
    return mix(col,1+.112*a+.082*b+.063*n),.483+.106*c+.142*join,.041*c+.042*n-.29*join


def rind(u,v,a,b,c,n):
    x = u+.031*sin(TAU*v)+.042*a+.011*b
    strip = cloud(x,v,33,4)
    groove = sat(8*(cloud(x,v,68,8)+.12*n-.266))
    t = sat(.57+.83*strip+.58*a+.36*b+.162*n-.27*groove)
    col = tint((.154,.091,.043),(.497,.357,.183),t)
    return col,.619+.17*n+.158*c,.246*strip+.137*b+.071*n-.277*groove


def venation(u,v,a,b,c,n):
    # The leaf blade charts share a midrib but vary from mature forest
    # green to smaller, warmer juvenile leaflets.
    i = int(u*2)
    x = abs((u*2-i)*2-1)
    t = v-.207*x-.048*x*x+.029*a
    side = sat(1-25*abs((t*7+.5)%1-.5))*(1-.61*x)
    mid = sat(1-x/(.027+.046*(1-v)))
    col = tint((.041,.178,.057),(.362,.56,.078),.206+.42*i+.46*a+.2*b+.2*x)
    col = tint(col,(.511,.711,.231),.41*side+.77*mid)
    return mix(col,1+.09*c+.034*n),.446+.141*b+.059*n,.143*mid+.071*side+.046*c+.022*n


def jade(u,v,a,b,c,n):
    # The violet calyx gives way to a pale green keel and cerulean point.
    s = .1*a+.037*b
    t = v+s
    col = tint((.32,.141,.439),(.492,.857,.517),9*(t-.091))
    col = tint(col,(.035,.776,.651),3.7*(t-.29))
    col = tint(col,(.017,.412,.497),3.4*(t-.664))
    col = mix(col,.937+.119*cos(4*TAU*u)+.082*b+.044*n)
    return col,.415+.041*c+.062*n,.046*c+.038*n+.071*sin(TAU*u*4)


def house(rock,ironwork,gold,tilemat):
    group('Paving - limestone threshold')
    box(rock,(0,0,.057),(5.29,4.163,.114),.041)
    # The paving is aligned to the four post bases and has narrow border keys.
    for sx,sy in ((1,1),(-1,-1)):
        box(ironwork,(sx*2.423,0,.114),(.034,3.81,.017),.005)
        box(ironwork,(0,sy*1.915,.114),(4.893,.034,.017),.005)
        box(gold,(sx*2.469,0,.115),(.014,3.894,.013))
        box(gold,(0,sy*1.952,.115),(4.96,.014,.013))
    group('Paving - encaustic rug')
    pts=[V((sx*2.408,sy*1.899,.12)) for sx,sy in ((1,1),(-1,1),(-1,-1),(1,-1))]
    loft(tilemat,[[p-.018*Z for p in pts],pts],smooth=False,planar=lambda p:(p.x*2.49,p.y*2.37+.5))


def column(rock,ironwork,gold,soil):
    group('Posts - volute capital and urn')
    # Eight-sided stepped planter, integral post shoe and a flared capital.
    turn(rock,(0,0,0),[(.402,.105),(.423,.142),(.412,.17),(.389,.172),
         (.344,.213),(.382,.392),(.429,.426),(.429,.473),(.409,.487),
         (.324,.487),(.311,.43)],8,phase=pi/8,smooth=False)
    turn(soil,(0,0,0),[(.323,.425),(.326,.466)],11)
    turn(ironwork,(0,0,0),[(.196,.41),(.175,.544),(.146,.56),(.131,.611),
         (.095,.66),(.073,2.36),(.091,2.394),(.093,2.471),(.116,2.494),
         (.117,2.575),(.162,2.636),(.178,2.713)],12)
    for h,r in ((.543,.175),(.635,.119),(2.386,.092),(2.535,.127),(2.691,.187)):
        turn(gold,(0,0,0),[(r-.019,h-.022),(r,h-.008),(r,h+.009),(r-.019,h+.022)],12)
    box(ironwork,(0,0,2.734),(.419,.389,.072),.017)
    turn(ironwork,(0,0,0),[(.111,2.766),(.148,2.847),(.081,2.932),(.074,2.991)],10)
    turn(gold,(0,0,0),[(.061,2.96),(.081,3.04),(.069,3.11),(.013,3.243)],10)
    for i in range(6):
        v=radial(i*TAU/6)
        cable(ironwork,[.09*v+2.376*Z,.156*v+2.541*Z,.144*v+2.674*Z],
              [.018,.037,.022],5)


def bracket(ironwork,gold):
    group('Brackets - pierced cast scrolls')
    box(ironwork,(0,0,0),(.104,.143,.915))
    # A rising crook curling back into the crossing brace.
    line=[]
    for j in range(20):
        t=j/19
        a = 1.06*pi+t*1.31*TAU
        r = .286*(1-t)**1.5+.033
        line.append((.353+r*cos(a),0,.141+r*sin(a)))
    cable(ironwork,line,.021,6)
    cable(ironwork,[(0,0,-.451),(.061,0,-.36),(.217,0,-.125),(.327,0,.061),
        (.468,0,.166),(.637,0,.304),(.789,0,.405)],.03,7)
    drum(gold,(.353,0,.141),.054,.079,12,Y,.008)
    cable(gold,[(.05,0,-.193),(.095,0,.067),(.138,0,.298),(.216,0,.461)],.014,5)


def vault(t,y):
    return V((2.144*sin(t),y,2.782+1.485*cos(t)))


def trellis(ironwork,gold):
    group('Vault - iron bow')
    cable(ironwork,[vault(pi*(i/22-.5),0) for i in range(23)],.057,8)
    group('Vault - architrave')
    for side in (-1,1):
        for z,h,m in ((2.752,.116,ironwork),(2.802,.021,gold)):
            box(m,(0,side*1.65,z),(4.453,.129,h),.012)
            box(m,(side*2.144,0,z),(.154,3.542,h),.012)
    for i in range(-3,4):
        p=vault(i*.354,0)
        box(ironwork,p,(.063,3.437,.077),rot=Matrix.Rotation(i*.354,3,'Y'))
    group('Vault - fanlight')
    cable(gold,[vault(pi*(i/18-.5),-.017)-.081*Z for i in range(19)],.021,6)
    c=V((0,0,3.476))
    halo(ironwork,c,.302,.036,28,Y)
    halo(gold,c,.253,.016,24,Y)
    drum(gold,c,.068,.093,12,Y,.008)
    for i in range(8):
        a = TAU*i/8
        v = X*sin(a)+Z*cos(a)
        q = v.cross(Y)
        cable(ironwork,[c+.05*v,c+.154*v+.041*q,c+.304*v],[.014,.034,.018],6)
        if i%2==1:
            cable(ironwork,[c+.266*v,c+.321*v+.021*q,c+.372*v+.025*q],.017,5)
    for side in (-1,1):
        for j in range(5):
            p=vault(side*(.268+j*.237),0)
            q=V((p.x-.134*side,0,2.776))
            r=(p+q)*.5
            u=X*side*(.143-.015*j)
            cable(ironwork,[q,r+u,p,r-u,q],.021,6)
            drum(gold,q,.047,.124,10,Y)
    cable(ironwork,[c-.724*Z,c+.781*Z],.021,6)
    cable(gold,[c-.422*X,c+.422*X],.02,6)
    for side in (-1,1):
        p=c+.38*X*side
        cable(ironwork,[p,p+Z*.215+X*.116*side,vault(.321*side,0)],.024,6)
        cable(ironwork,[p,p-Z*.176+X*.092*side,p-Z*.562],.024,6)


def bench(rock,ironwork,gold,moss):
    group('Seat - carved limestone and moss')
    # The risers flare to take the projecting slab. The taller rear blocks
    # carry an arched back rail with an open middle.
    for side in (-1,1):
        x=side*.87
        box(rock,(x,.416,.188),(.452,.644,.17),.039)
        box(rock,(x,.416,.31),(.296,.487,.193),.048)
        box(rock,(x,.416,.418),(.385,.546,.106),.026)
        box(rock,(x,.693,.757),(.134,.152,.691),.035)
        box(rock,(x,.423,.749),(.184,.694,.079),.021)
        turn(rock,(x,.173,0),[(.07,.533),(.06,.614),(.04,.669),(.081,.733)],10)
        drum(ironwork,(x,.154,.316),.081,.066,14,Y,.009)
        drum(gold,(x,.119,.316),.051,.018,12,Y)
    box(rock,(0,.428,.505),(2.231,.739,.147),.047)
    box(rock,(0,.691,.939),(1.744,.111,.216),.035)
    cable(rock,[(x,.697,1.08-.087*x*x) for x in [j*.11 for j in range(-8,9)]],.087,8)
    for j in range(-3,4):
        x=j*.212
        if abs(j)!=3:
            turn(rock,(x,.694,0),[(.071,.56),(.038,.632),(.056,.752),(.063,.785),(.057,.853)],9)
        # Pierced leaves in low relief along the face of the back rail.
        for side in (-1,1):
            q = V((x+side*.037,.635,.929))
            oval(rock,q,(.03,.034,.079),7,3,Matrix.Rotation(side*.386,3,'Y'))
        if not j%2:
            drum(gold,(x,.617,.926),.024,.041,10,-Y)
    # Small cushions of moss in protected corners and on the northern edge.
    for i in range(14):
        x=-.838+1.672*seed(i,833)
        oval(moss,(x,.71+.031*seed(i,458),1.147-.08*x*x),(.092,.051,.035),7,3)
    for side in (-1,1):
        for j in range(5):
            oval(moss,(side*(.948+.108*seed(j,121)),.154+j*.123,.562),
                 (.056,.107,.035+.018*seed(j,2)),7,3)


def wood(bark):
    group('Wood - twisted stems')
    # The thick stem and satellite leader cross at the nodes of each iron post.
    path=[]
    for i in range(18):
        t=i/17
        r=.218-.057*sin(t*pi)
        a=.54+t*TAU*1.37
        path.append(r*radial(a)+Z*(.39+2.553*t))
    cable(bark,path,[.098-.051*i/17+.011*sin(pi*i/4) for i in range(18)],8)
    cable(bark,[p+.061*radial(1.713*i) for i,p in enumerate(path)],
          [.049-.028*i/17 for i in range(18)],6)
    for j in range(4):
        a=TAU*j/4+.661
        cable(bark,[path[0]+Z*.311,.191*radial(a)+Z*.53,.312*radial(a)+Z*.446],
              [.062,.041,.02],6)


def canopytwigs(bark):
    group('Wood - espaliers')
    for j in range(5):
        cable(bark,[shoot(t,j) for t in range(13)],[.062-.021*sin(pi*i/12) for i in range(13)],7)
    for side in (-1,1):
        cable(bark,[(side*2.166,-1.713+j*.284,2.874+.091*cos(2.6*j)) for j in range(13)],.062,7)
        # The scaffold leaders end at the climbing trunks below.
        for y in (-1.65,1.65):
            p=V((side*2.144,y,2.74))
            q=V((side*2.144,y,0))+radial(.54+TAU*1.37)*.218+Z*2.943
            cable(bark,[p,q,(p.x,p.y,2.901)],.064,7)


def shoot(t,j):
    return (vault(pi*(t/12-.5),.826*(j-2))+
            .041*radial(j*2.153+t*1.21)+Z*(.071+.029*sin(5*t+2*j)))


def leaflet(m,p,d,f,sun):
    # Each leaflet peaks at its central rib then turns down towards the tip.
    centre,side = d.normalized(),Z.cross(d).normalized()
    w = .296*d.length
    rows,uv=[],[]
    for t in (0,.27,.658,1):
        spine=p+t*d+Z*(.157*d.length*sin(t*pi)-.164*t*t*d.length)
        wide=w*(.049+.972*sin(pi*t)**.65)
        row=[spine+side*(wide*u)-Z*(wide*(.281*abs(u)-f*u)) for u in (-1,0,1)]
        rows.append(row)
        uv.append([((.5+.463*u+int(sun))/2,.044+.911*t) for u in (-1,0,1)])
    weave(m,rows,uv)


def leafcluster(leaf,idx):
    group('Foliage - shoot '+str(idx+1))
    for i in range(5):
        a = TAU*(i/5+.14*seed(i,idx))
        h = .123+.23*seed(i+32,idx)-.091*idx
        d=radial(a)
        node = d*(.19+.111*seed(i,idx+65))+Z*h
        elbow=node*.5+Z*.043
        cable(leaf,[V((0,0,0)),elbow,node],[.012,.008,.006],4)
        for j in (-1,0,1):
            length = (.352+.139*seed(i,j+19*idx))*(1-.352*abs(j))
            point=radial(a+1.122*j)+Z*(.455*seed(i,4+j)-.254-.093*idx)
            leaflet(leaf,node,point*length,j*.343,seed(i+idx,j)<.32)


def raceme(leaf,jade,idx):
    # A raceme hangs from a bent peduncle. Each blossom is an upward swept,
    # recurved keel seated in a dark calyx. The youngest buds sit at the tip.
    group('Inflorescence - truss '+str(idx+1))
    def axis(t):
        a=(1.84+.427*idx)*pi*t
        return V((.057*sin(a),.044*(1-cos(a)),-t*(1.277+.178*idx)))
    cable(leaf,[axis(i/12) for i in range(13)],[.016-.011*i/12 for i in range(13)],6)
    count=25+idx*3
    for j in range(count):
        t = .067+(j+.224*seed(j,idx+2))*.92/(count-1)
        p=axis(t)
        a=j*2.39996+idx+.37*seed(j+11,idx)
        d=radial(a)
        side=Z.cross(d)
        length = (.203+.077*seed(j,idx))*(1-.513*t*t)
        # Wide centre, flared hood and tightly curled tip.
        bend=.325*seed(j+idx,21)-.173
        bud=sat((t-.79)*5)
        contour=[(.148,-.062,.047,.57),(.36,-.241,.154,.493),
                 (.607,-.352,.178,.117),(.863,-.217,.149,-.801)]
        pts=[p]
        faces,uv=[],[]
        # Four rounded transverse sections between the calyx and tapered point.
        # Young flowers at the end of the truss hang nearly shut.
        for k,(x,z,r,slope) in enumerate(contour):
            q=p+length*(x*(1-.61*bud)*d+(z+x*bend-.392*x*bud)*Z+.14*x*x*side)
            roll=d*sin(slope)+Z*cos(slope)
            for l in range(4):
                b=TAU*l/4+.424
                pts.append(q+r*length*(.781*cos(b)*side+sin(b)*roll))
        tip=p+length*((1.009-.691*bud)*d+(.208+bend-.782*bud)*Z+.176*side)
        pts.append(tip)
        for j in range(4):
            q=(j+1)%4
            r,s=j/4,(j+1)/4
            faces.extend([(0,q+1,j+1),(j+13,q+13,17)])
            uv.extend([[(.5,.02),(s,.157),(r,.157)],[(r,.728),(s,.728),(.5,.971)]])
            for k in range(3):
                x=4*k+1
                faces.append((x+j,x+q,x+4+q,x+4+j))
                v=.157+.19*k
                uv.append([(r,v),(s,v),(s,v+.19),(r,v+.19)])
        emit(jade,pts,faces,uv,True)


def build():
    MATS.clear()
    GEO.clear()
    metal=finish('Bottle green iron',None,.338,.562,sz=192,coat=.246,paint=iron)
    brass=finish('Cast brass',(.811,.564,.261),.341,.73,'ore',192)
    stone=finish('Lichen on limestone',None,.69,sz=256,paint=lichen,strength=.56)
    moss=finish('Feathermoss',None,.87,sz=192,paint=undergrowth,strength=.631)
    clay=finish('Four colour encaustic',None,.46,sz=256,paint=tile)
    bark=finish('Vine wood',None,.638,sz=256,paint=rind,strength=.72)
    leaf=finish('Trifoliate blade',None,.431,sz=384,paint=venation,strength=.422)
    flower=finish('Jade keel',None,.329,sz=192,coat=.19,paint=jade)
    house(stone,metal,brass,clay)
    column(stone,metal,brass,moss)
    bracket(metal,brass)
    trellis(metal,brass)
    bench(stone,metal,brass,moss)
    wood(bark)
    canopytwigs(bark)
    copies={}
    feet=[]
    spandrels=[]
    for x in (-2.144,2.144):
        for y in (-1.65,1.65):
            feet.append(((x,y,0),0,1))
            spandrels.append(((x,y,2.325),0 if x<0 else pi,1))
            spandrels.append(((x,y,2.325),pi/2 if y<0 else -pi/2,1))
    copies['Posts - volute capital and urn']=feet
    copies['Wood - twisted stems']=feet
    copies['Brackets - pierced cast scrolls']=spandrels
    copies['Vault - iron bow']=[((0,.825*(j-2),0),0,1) for j in range(5)]
    copies['Vault - fanlight']=[((0,side*1.65,0),0,1) for side in (-1,1)]
    for i in range(3):
        leafcluster(leaf,i)
        raceme(leaf,flower,i)
        copies['Foliage - shoot '+str(i+1)]=[]
        copies['Inflorescence - truss '+str(i+1)]=[]
    for j in range(5):
        for k in range(13):
            i=(j+2*k)%3+1
            a=TAU*seed(j,k)
            copies['Foliage - shoot '+str(i)].append((shoot(k,j),a,.85+.212*seed(j,k+9)))
    group("Wood - outer leaders")

    for k,j,idx,s in [
          (1,0,2,.971),(2,0,0,1.096),(3,0,2,1.157),(4,0,1,.849),
          (8,0,0,.968),(9,0,2,1.062),(10,0,1,1.292),(11,0,0,.868),
          (0,1,1,.951),(12,1,0,1.058),
          (2,2,1,1.083),(10,2,0,1.214),(3,3,1,1.155),(12,3,1,.937),
          (1,4,2,.939),(4,4,0,1.168),(9,4,1,1.047),(11,4,1,1.101)]:
        start=shoot(k,j)
        tip = start.copy()
        if j in (0,4):
            tip.y+=(-1 if j==0 else 1)*(.283+.213*seed(k,j))
        elif k in (0,12):
            tip.x+=(-1 if k==0 else 1)*.33
        else:
            tip.y+=.192
        tip.z-=.137+.062*seed(k,j+4)
        mid=(start+tip)*.5+Z*.057
        cable(bark,[start,mid,tip],[.027,.022,.013],5)
        copies['Inflorescence - truss '+str(idx+1)].append((tip,TAU*seed(k+6,j),s))
    for i,(foot,angle,scale) in enumerate(feet):
        k=(8,10,11,9)[i]
        t=k/17
        a=.54+t*TAU*1.37
        p=V(foot)+(.218-.057*sin(t*pi))*radial(a)+Z*(.39+2.553*t)
        copies['Foliage - shoot 3'].append((p,a,.639))
        for j in (0,1):
            # Young lateral shoots just above the planter lip.
            theta=.49*i+pi*j
            p=V(foot)+.159*radial(theta)+Z*.448
            copies['Foliage - shoot 1'].append((p,theta,.512))
    assemble()
    for name,items in copies.items():
        linked(name,items)

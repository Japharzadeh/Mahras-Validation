"""Independent analytical shadow reference; no Mahras imports."""
import math
import numpy as np

def sun_vector(azimuth_deg, elevation_deg):
    if not 0 < float(elevation_deg) <= 90:
        raise ValueError("elevation must be in (0, 90]")
    a,e=math.radians(float(azimuth_deg)%360),math.radians(float(elevation_deg))
    return np.array([math.cos(e)*math.sin(a),math.cos(e)*math.cos(a),math.sin(e)])

def panel_frame(p):
    c=np.array([p["x"],p["y"],p["z"]],float); w=float(p["width_m"]); d=float(p["depth_m"])
    if w<=0 or d<=0: raise ValueError("panel dimensions must be positive")
    t=math.radians(float(p.get("tilt",0))); a=math.radians(float(p.get("azimuth",180))%360)
    if not 0<=t<=math.pi/2: raise ValueError("tilt outside [0,90]")
    u=np.array([math.cos(a),-math.sin(a),0.])
    n=np.array([math.sin(t)*math.sin(a),math.sin(t)*math.cos(a),math.cos(t)])
    v=np.cross(u,n); v/=np.linalg.norm(v)
    # Keep the analytically defined outward normal. Recomputing cross(u,v)
    # reverses its sign for this right-handed panel coordinate convention.
    return c,u,v,n,w,d

def box_vertices(o):
    x,y,z=(float(o[k]) for k in ("x","y","z"))
    w,d,h=(float(o[k]) for k in ("width_m","depth_m","height_m"))
    a=math.radians(float(o.get("rotation_deg",0)))
    if min(w,d,h)<=0: raise ValueError("box dimensions must be positive")
    local=np.array([[-w/2,-d/2,0],[w/2,-d/2,0],[w/2,d/2,0],[-w/2,d/2,0],
      [-w/2,-d/2,h],[w/2,-d/2,h],[w/2,d/2,h],[-w/2,d/2,h]],float)
    c,s=math.cos(a),math.sin(a); xy=local[:,:2]@np.array([[c,-s],[s,c]]).T
    return np.c_[xy[:,0]+x,xy[:,1]+y,local[:,2]+z]

EDGES=((0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7))

def convex_hull(points):
    pts=sorted(set((float(x),float(y)) for x,y in points))
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    if len(pts)<2:return pts
    lo=[]
    for p in pts:
        while len(lo)>1 and cross(lo[-2],lo[-1],p)<=1e-12:lo.pop()
        lo.append(p)
    hi=[]
    for p in reversed(pts):
        while len(hi)>1 and cross(hi[-2],hi[-1],p)<=1e-12:hi.pop()
        hi.append(p)
    return lo[:-1]+hi[:-1]

def clip_polygon(subject,clipper):
    out=list(subject)
    for i,a in enumerate(clipper):
        b=clipper[(i+1)%len(clipper)]; ex,ey=b[0]-a[0],b[1]-a[1]
        side=lambda p:ex*(p[1]-a[1])-ey*(p[0]-a[0])
        src,out=out,[]
        if not src:break
        prev=src[-1]; pin=side(prev)>=-1e-10
        for cur in src:
            cin=side(cur)>=-1e-10
            if cin!=pin:
                den=side(prev)-side(cur)
                if abs(den)>1e-15:
                    q=side(prev)/den;out.append((prev[0]+q*(cur[0]-prev[0]),prev[1]+q*(cur[1]-prev[1])))
            if cin:out.append(cur)
            prev,pin=cur,cin
    return out

def polygon_area(poly):
    if len(poly)<3:return 0.
    return abs(sum(poly[i][0]*poly[(i+1)%len(poly)][1]-poly[(i+1)%len(poly)][0]*poly[i][1] for i in range(len(poly))))/2

def box_shadow_area_m2(panel,obstacle,azimuth,elevation):
    c,u,v,n,w,d=panel_frame(panel); sun=sun_vector(azimuth,elevation)
    den=float(sun@n)
    if den<=1e-12:return 0.
    verts=box_vertices(obstacle); signed=(verts-c)@sun; eps=1e-9
    pts=[verts[i] for i in range(8) if signed[i]>eps]
    for i,j in EDGES:
        di,dj=signed[i],signed[j]
        if (di < -eps and dj > eps) or (dj < -eps and di > eps):
            q=di/(di-dj);pts.append(verts[i]+q*(verts[j]-verts[i]))
    projected=[]
    for p in pts:
        dist=float((p-c)@n/den)
        if dist>=-eps:
            hit=p-dist*sun;delta=hit-c;projected.append((float(delta@u),float(delta@v)))
    hull=convex_hull(projected)
    if len(hull)<3:return 0.
    rect=[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
    return min(w*d,max(0.,polygon_area(clip_polygon(hull,rect))))

def box_shadow_fraction(panel,obstacle,azimuth,elevation):
    *_,w,d=panel_frame(panel)
    return min(1.,max(0.,box_shadow_area_m2(panel,obstacle,azimuth,elevation)/(w*d)))

def ray_triangle_intersection(origin,direction,triangle,min_distance=1e-9):
    o=np.asarray(origin,float);d=np.asarray(direction,float);d/=np.linalg.norm(d)
    tri=np.asarray(triangle,float).reshape(3,3);e1,e2=tri[1]-tri[0],tri[2]-tri[0]
    p=np.cross(d,e2);det=float(e1@p)
    if abs(det)<=1e-12:return None
    inv=1/det;t=o-tri[0];u=float(t@p*inv)
    if u < -1e-10 or u > 1+1e-10:return None
    q=np.cross(t,e1);v=float(d@q*inv)
    if v < -1e-10 or u+v > 1+1e-10:return None
    dist=float(e2@q*inv)
    return dist if dist>min_distance else None

def mesh_ray_shadow_fraction(panel,triangles,azimuth,elevation,grid_size=101):
    c,u,v,n,w,d=panel_frame(panel);sun=sun_vector(azimuth,elevation)
    if sun@n<=1e-12:return 0.
    tris=np.asarray(triangles,float).reshape(-1,3,3);coords=np.linspace(-.5,.5,grid_size);hits=0
    for yy in coords:
        for xx in coords:
            origin=c+u*xx*w+v*yy*d
            if any(ray_triangle_intersection(origin,sun,t) is not None for t in tris):hits+=1
    return hits/(grid_size*grid_size)

"""Independent multi-obstacle shadow reference using planar polygon union."""
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from .reference import panel_frame,box_vertices,EDGES,convex_hull,clip_polygon,sun_vector

def box_shadow_polygon(panel,obstacle,azimuth_deg,elevation_deg):
 c,u,v,n,w,d=panel_frame(panel);sun=sun_vector(azimuth_deg,elevation_deg);den=float(sun@n)
 if den<=1e-12:return []
 verts=box_vertices(obstacle);signed=(verts-c)@sun;eps=1e-9;pts=[verts[i] for i in range(8) if signed[i]>eps]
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
 if len(hull)<3:return []
 return clip_polygon(hull,[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)])

def multi_box_shadow_area_m2(panel,obstacles,azimuth_deg,elevation_deg):
 *_,w,d=panel_frame(panel);polys=[]
 for obstacle in obstacles:
  coords=box_shadow_polygon(panel,obstacle,azimuth_deg,elevation_deg)
  if len(coords)>=3:
   p=Polygon(coords)
   if not p.is_empty and p.area>1e-14:polys.append(p)
 if not polys:return 0.
 return min(w*d,max(0.,float(unary_union(polys).area)))

def multi_box_shadow_fraction(panel,obstacles,azimuth_deg,elevation_deg):
 *_,w,d=panel_frame(panel)
 return min(1.,max(0.,multi_box_shadow_area_m2(panel,obstacles,azimuth_deg,elevation_deg)/(w*d)))

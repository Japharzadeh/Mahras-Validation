import unittest
import numpy as np
from validations.solar_shadow_fhc.independent_geometry.reference import box_shadow_area_m2,box_shadow_fraction,mesh_ray_shadow_fraction,ray_triangle_intersection
from solar.obstacle_shadow_geometry import panel_sample_points,panel_shadow_fraction

class IndependentReferenceTests(unittest.TestCase):
 def setUp(self):
  self.p={"id":"p","x":0.,"y":0.,"z":5.,"width_m":2.,"depth_m":2.,"tilt":0.,"azimuth":180.}
  self.b={"id":"b","x":0.,"y":3.,"z":5.,"width_m":.8,"depth_m":.8,"height_m":3.,"rotation_deg":0.}
 def test_exact_strip_area(self):
  self.assertAlmostEqual(box_shadow_area_m2(self.p,self.b,0,30),1.6,places=8)
  self.assertAlmostEqual(box_shadow_fraction(self.p,self.b,0,30),.4,places=8)
 def test_behind_and_outside(self):
  self.assertEqual(box_shadow_fraction(self.p,dict(self.b,y=-3),0,30),0)
  self.assertEqual(box_shadow_fraction(self.p,dict(self.b,x=5),0,30),0)
 def test_full_cover(self):self.assertAlmostEqual(box_shadow_fraction(self.p,dict(self.b,width_m=5),0,30),1.)
 def test_rotated_and_tilted(self):
  self.assertGreater(box_shadow_fraction(self.p,dict(self.b,width_m=4,depth_m=.4,rotation_deg=90),0,25),0)
  f=box_shadow_fraction(dict(self.p,tilt=25),self.b,0,35);self.assertGreaterEqual(f,0);self.assertLessEqual(f,1)
 def test_sun_behind(self):self.assertEqual(box_shadow_fraction(self.p,self.b,180,30),0)
 def test_invalid_inputs(self):
  with self.assertRaises(ValueError):box_shadow_fraction(self.p,self.b,0,0)
  with self.assertRaises(ValueError):box_shadow_fraction(self.p,dict(self.b,height_m=0),0,30)
 def test_moller_trumbore(self):
  tri=np.array([[0,0,2],[1,0,2],[0,1,2]],float)
  self.assertAlmostEqual(ray_triangle_intersection([.2,.2,0],[0,0,1],tri),2)
  self.assertIsNone(ray_triangle_intersection([.2,.2,0],[1,0,0],tri))
  self.assertIsNone(ray_triangle_intersection([2,2,0],[0,0,1],tri))
 def test_secondary_mesh_ray_estimate(self):
  tris=np.array([[[-.4,3,5],[.4,3,5],[.4,3,8]],[[-.4,3,5],[.4,3,8],[-.4,3,8]]],float)
  self.assertLess(abs(mesh_ray_shadow_fraction(self.p,tris,0,30,301)-.4),.02)
 def test_mahras_grid_convergence_against_independent_reference(self):
  ref=box_shadow_fraction(self.p,self.b,0,30);errs=[]
  for n in (5,7,9,11,13,17,21,31):
   s=panel_sample_points(self.p,n);v=panel_shadow_fraction(self.p,[self.b],0,30,samples=s);errs.append(abs(v-ref))
  self.assertLess(errs[-1],.03);self.assertLessEqual(errs[-1],errs[0]+1e-12)

if __name__=="__main__":unittest.main()

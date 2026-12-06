import unittest
from validations.solar_shadow_fhc.independent_geometry.multi_obstacle import multi_box_shadow_area_m2,multi_box_shadow_fraction
from validations.solar_shadow_fhc.independent_geometry.reference import box_shadow_area_m2
from solar.obstacle_shadow_geometry import panel_sample_points,panel_shadow_fraction
class MultiObstacleReferenceTests(unittest.TestCase):
 def setUp(self):
  self.p={"id":"p","x":0.,"y":0.,"z":5.,"width_m":2.,"depth_m":2.,"tilt":0.,"azimuth":180.}
  self.a={"id":"a","x":0.,"y":3.,"z":5.,"width_m":.8,"depth_m":.8,"height_m":3.}
  self.b=dict(self.a,id="b",x=.4)
 def test_identical_overlap_not_double_counted(self):
  self.assertAlmostEqual(multi_box_shadow_area_m2(self.p,[self.a,dict(self.a,id="copy")],0,30),box_shadow_area_m2(self.p,self.a,0,30),places=8)
 def test_partial_overlap_union_bounded(self):
  area=multi_box_shadow_area_m2(self.p,[self.a,self.b],0,30);one=box_shadow_area_m2(self.p,self.a,0,30)
  self.assertGreater(area,one);self.assertLess(area,2*one);self.assertLessEqual(area,4.)
 def test_disjoint_union_additive(self):
  a=dict(self.a,x=-.65,width_m=.35);b=dict(self.a,x=.65,width_m=.35)
  self.assertAlmostEqual(multi_box_shadow_area_m2(self.p,[a,b],0,30),box_shadow_area_m2(self.p,a,0,30)+box_shadow_area_m2(self.p,b,0,30),places=7)
 def test_containment(self):
  small=dict(self.a,width_m=.3,depth_m=.3)
  self.assertAlmostEqual(multi_box_shadow_area_m2(self.p,[self.a,small],0,30),box_shadow_area_m2(self.p,self.a,0,30),places=7)
 def test_touching_and_order_invariance(self):
  a=dict(self.a,x=-.2,width_m=.4);b=dict(self.a,x=.2,width_m=.4)
  self.assertAlmostEqual(multi_box_shadow_area_m2(self.p,[a,b],0,30),multi_box_shadow_area_m2(self.p,[b,a],0,30),places=9)
 def test_rotation_and_height_variation(self):
  f=multi_box_shadow_fraction(self.p,[dict(self.a,rotation_deg=35,height_m=1.2),dict(self.b,rotation_deg=-20,height_m=4.5)],25,32)
  self.assertGreaterEqual(f,0.);self.assertLessEqual(f,1.)
 def test_production_union_against_reference(self):
  obs=[self.a,self.b,dict(self.a,id="c",x=-.55,rotation_deg=20,height_m=4.)];ref=multi_box_shadow_fraction(self.p,obs,0,30)
  vals=[panel_shadow_fraction(self.p,obs,0,30,samples=panel_sample_points(self.p,n)) for n in (21,31,51,81)]
  self.assertLess(abs(vals[-1]-ref),.04)
if __name__=="__main__":unittest.main()

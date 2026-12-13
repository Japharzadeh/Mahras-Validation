import unittest
from solar.solar_shadow_analysis import _blocked, _normal

class ShadowGeometryTests(unittest.TestCase):
    def test_horizontal_panel_normal_points_up(self):
        self.assertAlmostEqual(_normal(0,180)[2],1.0)
    def test_obstacle_blocks_when_between_panel_and_sun(self):
        p={"id":"p","x":0,"y":0,"z":1,"width_m":1,"depth_m":1}
        o={"id":"tree","x":0,"y":5,"z":0,"height_m":10,"width_m":2,"depth_m":2}
        self.assertTrue(_blocked(p,o,0,20))
        self.assertFalse(_blocked(p,o,180,20))
    def test_roof_host_building_is_excluded(self):
        p={"id":"p","host_building_id":"b","x":0,"y":0,"z":5}
        o={"id":"b","x":0,"y":0,"z":0,"height_m":6,"width_m":10,"depth_m":10}
        self.assertFalse(_blocked(p,o,0,30))
if __name__=="__main__": unittest.main()

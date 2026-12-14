from __future__ import annotations

import math
import unittest

import numpy as np
from shapely.geometry import box

from taser_stage04_geometry_corrections import (
    boundary_guided_quadtree,
    boundary_jump_test,
    project_triangles,
    run_genz_malik,
)


def horizontal_square(z=1.0):
    p00=np.array([0.0,0.0,z]); p10=np.array([1.0,0.0,z])
    p11=np.array([1.0,1.0,z]); p01=np.array([0.0,1.0,z])
    return np.asarray([[p00,p10,p11],[p00,p11,p01]],dtype=float)


class Stage04GeometryTests(unittest.TestCase):
    def setUp(self):
        self.bounds=(0.0,1.0,0.0,1.0)
        self.sun=np.array([0.0,0.0,1.0])

    def test_projected_union_counts_overlap_once(self):
        tri=horizontal_square()
        duplicate=np.concatenate([tri,tri],axis=0)
        result=project_triangles(duplicate,self.sun,10.0,self.bounds)
        self.assertAlmostEqual(result['union_area_m2'],1.0,places=12)
        self.assertAlmostEqual(result['sum_triangle_areas_m2'],2.0,places=12)
        self.assertAlmostEqual(result['union_area_m2']/1.0,1.0,places=12)

    def test_empty_projected_domain_returns_zero(self):
        tri=horizontal_square(z=-1.0)
        result=project_triangles(tri,self.sun,10.0,self.bounds)
        self.assertTrue(result['union'].is_empty)
        b=boundary_guided_quadtree(result['union'],self.bounds,max_depth=8)
        self.assertEqual(b['shadow_fraction'],0.0)
        self.assertEqual(b['error_upper_bound_fraction'],0.0)
        gm=run_genz_malik(result['union'],self.bounds)
        self.assertEqual(gm['status'],'converged_empty_domain')
        self.assertEqual(gm['indicator_evaluations'],0)

    def test_boundary_quadtree_matches_polygon_area_with_bound(self):
        region=box(0.0,0.0,0.37,1.0)
        result=boundary_guided_quadtree(region,self.bounds,max_depth=11)
        self.assertLessEqual(abs(result['shadow_fraction']-0.37),result['error_upper_bound_fraction']+1e-12)
        self.assertLess(result['error_upper_bound_fraction'],0.0025)

    def test_combined_A_plus_B_quadtree_agrees_with_geos_union(self):
        region = box(0.0, 0.0, 0.4137, 0.8261)
        b = boundary_guided_quadtree(region, self.bounds, max_depth=11)
        self.assertLessEqual(abs(b['shadow_fraction'] - region.area), b['error_upper_bound_fraction'] + 1e-12)
        self.assertLess(b['error_upper_bound_fraction'], 0.0025)

    def test_boundary_normal_probes_switch_across_edge(self):
        region=box(0.0,0.0,0.4,1.0)
        result=boundary_jump_test(region,[region],self.bounds,cell_size=0.1)
        self.assertGreater(result['boundary_samples'],0)
        self.assertEqual(result['state_switches'],result['boundary_samples'])
        self.assertEqual(result['union_vs_individual_disagreements'],0)

    def test_genz_malik_agrees_with_geos_union_reference(self):
        region=box(0.0,0.0,0.4,1.0)
        gm=run_genz_malik(region,self.bounds,abs_tol_fraction=0.0025,max_subdivisions=3000)
        self.assertEqual(gm['status'],'converged')
        self.assertLess(abs(gm['shadow_fraction']-region.area),0.0025)


if __name__=='__main__':
    unittest.main(verbosity=2)

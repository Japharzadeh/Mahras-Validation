import unittest
import numpy as np
from .dem_sensitivity import (sample_surface,correlated_error,mask_metrics,
 run_resolution_sensitivity,run_vertical_error_sensitivity,
 trapezoidal_node_weights,weighted_fraction)

class DEMSensitivityTests(unittest.TestCase):
 def test_surface_sampling_shapes_and_spacing(self):
  dem,dx,dy=sample_surface(20.0); self.assertEqual(dem.shape,(9,9))
  self.assertAlmostEqual(dx,20.0); self.assertAlmostEqual(dy,20.0)
 def test_correlated_error_reproducible_zero_mean_unit_rms(self):
  a=correlated_error((17,17),123); b=correlated_error((17,17),123); np.testing.assert_allclose(a,b)
  self.assertAlmostEqual(float(a.mean()),0.0,places=12); self.assertAlmostEqual(float(np.sqrt(np.mean(a*a))),1.0,places=12)
 def test_trapezoidal_weights_integrate_domain_area(self):
  w=trapezoidal_node_weights((9,9),20,20)
  self.assertAlmostEqual(float(w.sum()),160*160)
  self.assertAlmostEqual(float(w[0,0]),100); self.assertAlmostEqual(float(w[4,4]),400)
 def test_weighted_fraction_constant_masks(self):
  w=trapezoidal_node_weights((3,5),2,3)
  self.assertAlmostEqual(weighted_fraction(np.ones((3,5),bool),w),1)
  self.assertAlmostEqual(weighted_fraction(np.zeros((3,5),bool),w),0)
 def test_weighted_metrics(self):
  m=np.array([[False,True],[True,False]]); w=trapezoidal_node_weights(m.shape,2,4)
  q=mask_metrics(m,m.copy(),w)
  self.assertEqual(q["agreement"],1); self.assertEqual(q["disagreement_fraction"],0); self.assertEqual(q["intersection_over_union"],1)
  e=mask_metrics(np.zeros((2,2),bool),np.zeros((2,2),bool),w); self.assertEqual(e["intersection_over_union"],1)
 def test_resolution_reports_domain_area(self):
  rows=run_resolution_sensitivity(spacings=(20.,40.))
  self.assertEqual([x["spacing_m"] for x in rows],[20.,40.])
  for x in rows:
   self.assertAlmostEqual(x["domain_area_m2"],160*160)
   self.assertTrue(0<=x["agreement"]<=1)
   self.assertIn("reference_node_fraction_unweighted",x)
 def test_zero_vertical_error_preserves_masks(self):
  rows=run_vertical_error_sensitivity(spacing_m=20,amplitudes_m=(0,),seeds=(7,))
  self.assertEqual(len(rows),1); self.assertEqual(rows[0]["reference_changed_fraction"],0)
  self.assertEqual(rows[0]["production_changed_fraction"],0)
if __name__=="__main__": unittest.main()

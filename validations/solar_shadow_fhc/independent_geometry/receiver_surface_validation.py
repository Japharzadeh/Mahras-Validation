"""Independent validation on idealized ground, roof, wall and PV receiver planes."""
from __future__ import annotations
import numpy as np
from solar.obstacle_shadow_geometry import build_obj_obstacle_triangles, panel_sample_points, panel_shadow_fraction
from .obj_mesh_reference import mesh_shadow_fraction

BOX_OBJ = """v -0.5 -0.5 0
v 0.5 -0.5 0
v 0.5 0.5 0
v -0.5 0.5 0
v -0.5 -0.5 1
v 0.5 -0.5 1
v 0.5 0.5 1
v -0.5 0.5 1
f 1 4 3 2
f 5 6 7 8
f 1 2 6 5
f 2 3 7 6
f 3 4 8 7
f 4 1 5 8
"""

RECEIVERS = (
    {"receiver_type":"ground","x":0.0,"y":0.0,"z":5.0,"width_m":4.0,"depth_m":4.0,"tilt":0.0,"azimuth":180.0},
    {"receiver_type":"roof_plane","x":0.0,"y":0.0,"z":6.0,"width_m":4.0,"depth_m":4.0,"tilt":25.0,"azimuth":180.0},
    {"receiver_type":"wall","x":0.0,"y":0.0,"z":6.5,"width_m":4.0,"depth_m":3.0,"tilt":90.0,"azimuth":180.0},
    {"receiver_type":"pv_module","x":0.0,"y":0.0,"z":5.5,"width_m":2.2,"depth_m":1.2,"tilt":32.0,"azimuth":180.0},
)
SOLAR_ALTITUDES = (55.0, 8.0)
SUN_AZIMUTH = 180.0


def _obstacle_for(receiver):
    triangles = build_obj_obstacle_triangles(
        BOX_OBJ, width_m=1.0, depth_m=1.0, height_m=2.5,
        x=0.0, y=-3.5, base_z=5.0, ground_z=5.0,
    )
    if triangles is None:
        raise RuntimeError("Synthetic OBJ obstacle construction failed")
    bounds = (
        float(triangles[:,:,0].min()), float(triangles[:,:,1].min()), float(triangles[:,:,2].min()),
        float(triangles[:,:,0].max()), float(triangles[:,:,1].max()), float(triangles[:,:,2].max()),
    )
    return {"id":"validation-obstacle","mesh_triangles":triangles,"mesh_bounds":bounds}


def evaluate_case(receiver, altitude_deg, reference_grid=151, production_grid=41):
    panel = dict(receiver)
    panel["id"] = receiver["receiver_type"]
    obstacle = _obstacle_for(receiver)
    triangles = obstacle["mesh_triangles"]
    reference = mesh_shadow_fraction(panel, triangles, SUN_AZIMUTH, altitude_deg, reference_grid)
    samples = panel_sample_points(panel, grid_size=production_grid)
    production = panel_shadow_fraction(panel, [obstacle], SUN_AZIMUTH, altitude_deg, samples=samples)
    return {
        "receiver_type": receiver["receiver_type"],
        "solar_azimuth_deg": SUN_AZIMUTH,
        "solar_altitude_deg": float(altitude_deg),
        "reference_grid": int(reference_grid),
        "production_grid": int(production_grid),
        "reference_shadow_fraction": float(reference),
        "mahras_shadow_fraction": float(production),
        "signed_error": float(production-reference),
        "absolute_error": float(abs(production-reference)),
        "reference_samples": int(reference_grid**2),
        "production_samples": int(production_grid**2),
    }


def run_receiver_validation(reference_grid=151, production_grid=41):
    return [
        evaluate_case(receiver, altitude, reference_grid, production_grid)
        for receiver in RECEIVERS for altitude in SOLAR_ALTITUDES
    ]

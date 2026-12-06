"""DEM sensitivity with area-weighted nodal quadrature."""
from __future__ import annotations
import numpy as np
from .dem_terrain_reference import dem_mesh_shadow_mask, production_shadow_mask, production_search_limit_m

def synthetic_surface(x,y):
    ridge=13.0*np.exp(-((y-(0.32*x+42.0))/9.0)**2)
    hill=10.0*np.exp(-(((x-105.0)/24.0)**2+((y-112.0)/30.0)**2))
    return ridge+hill+0.012*x+0.006*y

def sample_surface(spacing_m,extent_m=160.0):
    count=int(round(extent_m/spacing_m))+1
    axis=np.linspace(0.0,extent_m,count)
    x,y=np.meshgrid(axis,axis)
    return synthetic_surface(x,y),float(axis[1]-axis[0]),float(axis[1]-axis[0])

def correlated_error(shape,seed):
    rng=np.random.default_rng(seed); coarse=rng.normal(size=(5,5))
    rr=np.linspace(0,4,shape[0]); cc=np.linspace(0,4,shape[1])
    out=np.empty(shape,dtype=float)
    for i,r in enumerate(rr):
        r0=min(int(np.floor(r)),3); fr=r-r0
        for j,c in enumerate(cc):
            c0=min(int(np.floor(c)),3); fc=c-c0
            out[i,j]=((1-fr)*(1-fc)*coarse[r0,c0]+(1-fr)*fc*coarse[r0,c0+1]+fr*(1-fc)*coarse[r0+1,c0]+fr*fc*coarse[r0+1,c0+1])
    out-=out.mean(); rms=float(np.sqrt(np.mean(out**2)))
    return out/rms if rms>0 else out

def trapezoidal_node_weights(shape,dx,dy):
    """Nodal quadrature weights in m²; sum equals rectangular domain area."""
    rows,cols=map(int,shape)
    if rows<2 or cols<2: raise ValueError("At least a 2x2 nodal grid is required")
    if not (np.isfinite(dx) and np.isfinite(dy) and dx>0 and dy>0):
        raise ValueError("Grid spacing must be finite and positive")
    wy=np.ones(rows); wx=np.ones(cols)
    wy[[0,-1]]=0.5; wx[[0,-1]]=0.5
    return np.outer(wy,wx)*float(dx)*float(dy)

def weighted_fraction(mask,weights):
    mask=np.asarray(mask,dtype=bool); weights=np.asarray(weights,dtype=float)
    if mask.shape!=weights.shape: raise ValueError("Mask and weights must have identical shapes")
    total=float(weights.sum())
    if not np.isfinite(weights).all() or np.any(weights<0) or total<=0:
        raise ValueError("Weights must be finite, non-negative and nonzero")
    return float(weights[mask].sum()/total)

def mask_metrics(reference,production,area_weights=None):
    ref=np.asarray(reference,dtype=bool); prod=np.asarray(production,dtype=bool)
    if ref.shape!=prod.shape: raise ValueError("Masks must have identical shapes")
    weights=np.ones(ref.shape) if area_weights is None else np.asarray(area_weights,dtype=float)
    if weights.shape!=ref.shape: raise ValueError("Mask and weights must have identical shapes")
    total=float(weights.sum())
    if not np.isfinite(weights).all() or np.any(weights<0) or total<=0:
        raise ValueError("Weights must be finite, non-negative and nonzero")
    tp=ref&prod; fp=~ref&prod; fn=ref&~prod; tn=~ref&~prod
    tp_a=float(weights[tp].sum()); fp_a=float(weights[fp].sum()); fn_a=float(weights[fn].sum())
    union=tp_a+fp_a+fn_a
    return {
      "reference_shadow_fraction":weighted_fraction(ref,weights),
      "production_shadow_fraction":weighted_fraction(prod,weights),
      "reference_node_fraction_unweighted":float(ref.mean()),
      "production_node_fraction_unweighted":float(prod.mean()),
      "agreement":float(weights[ref==prod].sum()/total),
      "disagreement_fraction":float(weights[ref!=prod].sum()/total),
      "intersection_over_union":float(tp_a/union) if union else 1.0,
      "tp_area_m2":tp_a,"fp_area_m2":fp_a,"fn_area_m2":fn_a,
      "tn_area_m2":float(weights[tn].sum()),
      "tp_nodes":int(tp.sum()),"fp_nodes":int(fp.sum()),
      "fn_nodes":int(fn.sum()),"tn_nodes":int(tn.sum())
    }

def run_resolution_sensitivity(spacings=(5.0,10.0,20.0,40.0),altitude_deg=18.0,azimuth_deg=135.0):
    rows=[]
    for spacing in spacings:
        dem,dx,dy=sample_surface(float(spacing)); weights=trapezoidal_node_weights(dem.shape,dx,dy)
        ref=dem_mesh_shadow_mask(dem,dx,dy,altitude_deg,azimuth_deg,max_distance_m=production_search_limit_m(dx,dy))
        prod=production_shadow_mask(dem,dx,dy,altitude_deg,azimuth_deg)
        m=mask_metrics(ref,prod,weights); area=float(weights.sum())
        rows.append({"spacing_m":float(spacing),"rows":int(dem.shape[0]),"columns":int(dem.shape[1]),
          "cell_area_m2":dx*dy,"domain_area_m2":area,
          "shadow_area_reference_m2":m["reference_shadow_fraction"]*area,
          "shadow_area_production_m2":m["production_shadow_fraction"]*area,**m})
    finest=rows[0]
    for row in rows:
        row["reference_fraction_delta_vs_finest_pp"]=100*(row["reference_shadow_fraction"]-finest["reference_shadow_fraction"])
        row["production_fraction_delta_vs_finest_pp"]=100*(row["production_shadow_fraction"]-finest["production_shadow_fraction"])
    return rows

def run_vertical_error_sensitivity(spacing_m=10.0,amplitudes_m=(0.0,0.25,0.5,1.0,2.0,5.0),seeds=(11,29,47),altitude_deg=18.0,azimuth_deg=135.0):
    dem,dx,dy=sample_surface(float(spacing_m)); weights=trapezoidal_node_weights(dem.shape,dx,dy)
    base_ref=dem_mesh_shadow_mask(dem,dx,dy,altitude_deg,azimuth_deg,max_distance_m=production_search_limit_m(dx,dy))
    base_prod=production_shadow_mask(dem,dx,dy,altitude_deg,azimuth_deg)
    rows=[]
    for amplitude in amplitudes_m:
      for seed in seeds:
        perturbed=dem+float(amplitude)*correlated_error(dem.shape,int(seed))
        ref=dem_mesh_shadow_mask(perturbed,dx,dy,altitude_deg,azimuth_deg,max_distance_m=production_search_limit_m(dx,dy))
        prod=production_shadow_mask(perturbed,dx,dy,altitude_deg,azimuth_deg)
        m=mask_metrics(ref,prod,weights)
        rows.append({"vertical_error_rms_m":float(amplitude),"seed":int(seed),
          "reference_changed_fraction":weighted_fraction(ref!=base_ref,weights),
          "production_changed_fraction":weighted_fraction(prod!=base_prod,weights),
          "reference_changed_node_fraction_unweighted":float(np.mean(ref!=base_ref)),
          "production_changed_node_fraction_unweighted":float(np.mean(prod!=base_prod)),
          "reference_shadow_fraction_delta_pp":100*(weighted_fraction(ref,weights)-weighted_fraction(base_ref,weights)),
          "production_shadow_fraction_delta_pp":100*(weighted_fraction(prod,weights)-weighted_fraction(base_prod,weights)),**m})
    return rows

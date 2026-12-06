# Field-validation dataset qualification and protocol

## Purpose

This directory separates genuine observational evidence from synthetic reference tests.
The first intake target is **ShadowTransfer**, a human-verified aerial-shadow benchmark
released under CC BY 4.0 with DOI 10.57967/hf/11483. The audit pins the published
dataset revision `5bef90e` and audits the Phoenix high-resolution held-out test split.

## Dataset qualification

ShadowTransfer contains 4,500 human-verified shadow masks across Chicago, Miami and
Phoenix, at native NAIP resolutions of 0.3 and 0.6 m/pixel. The masks are manually
verified; the dataset card reports residual annotation disagreement and recommends
a ±2 pixel boundary tolerance. This makes it useful as an observational image-space
shadow benchmark.

However, the released patch metadata provides image centre coordinates and source
tile names, but not a per-image acquisition timestamp or solar azimuth/elevation,
and the benchmark does not ship a co-registered DSM/LiDAR model for each patch.
Therefore it cannot, by itself, support a defensible quantitative comparison of
Mahras' 3D forward ray-tracing output against observed shadow geometry. It can
support a separate image-space segmentation evaluation if Mahras has an image
shadow detector; it must not be presented as validation of the 3D shadow engine.

## Complementary geometry dataset: S-EO

S-EO provides WorldView-3 imagery, LiDAR-derived DSMs, RPC camera models and
geometry/sun-position-derived shadow masks for 702 AOIs. It is well suited to a
geometry-aware cross-check and DSM/RPC pipeline test. Its annotations are generated
by a shadow simulation algorithm from DSM and sun position, and its authors state
that the data are primarily a training resource because of annotation noise.
Accordingly, S-EO is an algorithmic geometric reference, not independent observed
field truth. Results against it must be reported separately from human-verified
ShadowTransfer results.

## Planned rigorous field protocol

A quantitative 3D field validation requires, for every test scene:

1. A georeferenced orthophoto or image with acquisition date **and time** (UTC),
   camera/sensor geometry and ground sampling distance.
2. A co-registered DSM/point cloud or surveyed obstacle geometry, including
   horizontal/vertical reference systems and stated accuracy.
3. Solar azimuth/elevation calculated for the acquisition instant and scene
   location, with atmospheric/refraction assumptions documented.
4. An independently annotated shadow polygon/mask, preferably two annotators
   with adjudication and a boundary uncertainty band.
5. A fixed, held-out scene protocol; no tuning on the evaluation masks.
6. Metrics: area-weighted IoU, precision, recall, F1, absolute shadow-area error,
   boundary distance, plus paired bootstrap confidence intervals by scene.
7. Stratification by urban morphology, vegetation, shadow length, solar elevation
   and surface type.

The current intake workflow downloads and audits a bounded, DOI-pinned human-verified
subset. It is a data-readiness milestone, not a completed Mahras field-validation
experiment. The next geometry milestone is to obtain a scene source that supplies
both time-stamped imagery and aligned LiDAR/DSM, then run Mahras with those exact
acquisition solar angles and compare against manually adjudicated image masks.

## Provenance and reproducibility

- ShadowTransfer: https://huggingface.co/datasets/shagunmittal/ShadowTransfer
- DOI: https://doi.org/10.57967/hf/11483
- Pinned release: `5bef90e` (DOI-tagged v1.0 release)
- S-EO: https://centreborelli.github.io/shadow-eo/
- S-EO data: https://huggingface.co/datasets/emasquil/shadow-eo
- USGS 3DEP LiDAR: https://www.usgs.gov/3d-elevation-program

Do not commit full source imagery or LiDAR archives to Git. Store only manifests,
metadata, scripts, aggregate metrics, and derived figures; preserve dataset licenses
and cite the original providers.


## S-EO scene qualification and comparison gate

A first stratified subset uses AOIs JAX_335, OMA_893 and UCSD_204, spanning
Jacksonville, Omaha and San Diego. The qualification workflow downloads the
DSM-Max, Shadow-Max and RPC archives, extracts only files matching those AOIs,
records SHA-256 hashes, raster georeferencing and candidate acquisition/solar
metadata, and retains the small selected files as CI evidence.

No Mahras-vs-S-EO accuracy metric may be published unless each image's DSM,
shadow map, RPC camera model, timestamp, solar azimuth/elevation and validity
mask are linked unambiguously. The S-EO masks are algorithmically generated from
DSM and sun position, so the resulting comparison is classified as a geometric
cross-check, not independent observed-shadow field validation.

The current production GUI's panel-ray path and the DEM terrain path are not
interchangeable with image-space masks. A valid adapter must explicitly document
the coordinate transform, raster row orientation, pixel-centre convention,
vertical datum, DSM aggregation (Max/Min), camera/RPC projection, uncertainty
mask exclusion, and solar-angle convention. No nearest-neighbour or resampling
step may silently change the reference mask.

The S-EO archive is large (approximately 176 GB for the full dataset); the
workflow intentionally downloads only three component archives and extracts
only three predeclared AOIs. It does not download the full image corpus.

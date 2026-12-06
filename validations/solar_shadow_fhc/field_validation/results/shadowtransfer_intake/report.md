# ShadowTransfer dataset intake audit

- Dataset revision: `5bef90e`
- Held-out subset: `data_loco/fold_0_holdout_phoenix/highres/test`
- Audited image/mask pairs: **150**
- Mean annotated shadow-pixel fraction: **0.0592**

## Interpretation gate

This run audits the integrity and composition of a human-verified aerial shadow-mask subset. It does **not** validate Mahras 3D ray tracing: this dataset release does not provide co-registered per-patch LiDAR/DSM geometry and per-image acquisition timestamps/solar angles needed to run the same forward geometric experiment. The image-space labels can support a separate shadow-segmentation study, not a direct 3D shadow-casting accuracy claim.

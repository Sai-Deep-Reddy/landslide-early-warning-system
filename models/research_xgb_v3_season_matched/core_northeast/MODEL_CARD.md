# MODEL CARD - research_xgb_v3_season_matched / core_northeast
DESIGN: each positive has 2 background points whose DATE is within +/-45 days of the positive's date (season-matched), so season alone cannot separate classes. Test ROC-AUC 0.675 (38 test positives); a single feature (rain_sum_3d) scores 0.742 on the same rows, so this model does not beat a one-feature baseline. Superseded numbers from research_xgb_v2 (AUC ~0.81) were inflated by seasonality.
RESEARCH SCREENING ONLY - NOT AN OPERATIONAL WARNING. Alerts and CAP remain disabled.

- Target: label=1 NASA Global Landslide Catalog event; label=0 BACKGROUND sample (>=2 km from any event), not a confirmed absence.
- Data: NASA GLC (dated events), IMD 0.25 deg daily rainfall 2010-2017 (Pai et al. 2014), Copernicus GLO-30 DEM (EPSG:4326, ~30 m).
- Features: rain_sum_1d, rain_max_1d, rain_sum_2d, rain_max_2d, rain_sum_3d, rain_max_3d, rain_sum_7d, rain_max_7d, rain_sum_14d, rain_max_14d, rain_sum_30d, rain_max_30d, elevation_m, slope_deg, aspect_sin, aspect_cos. No coordinates or year used. No imputation; rows without IMD coverage or DEM coverage were excluded (not filled).
- Split: train 2010-2014, validation 2015 (early stopping + Platt calibration), test 2016-2017; plus 0.5 deg spatial-block 5-fold CV.
- Seed: 42. Rows: 448 (236 positives).
- Limits: event coordinates in NASA GLC are imprecise; rainfall is 25 km daily (no sub-daily); positives are reporting-biased
  (media-reported events); background samples are not absences; small counts per slice (flags in evaluation.json).
- Outputs are NOT real-world probabilities. No soil, geology, land cover, or lithology features; physics engine is not part of this model.

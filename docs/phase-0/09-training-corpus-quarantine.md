# Training Corpus Quarantine

Status: `QUARANTINED_PENDING_REBUILD`  
Date: 2026-11-21

The following files are retained for auditability only. They must not be used
as training data, historical rainfall observations, model validation evidence,
or operational risk outputs:

- `ml_pipeline/features.csv`
- `artifacts/xgb_monotone.joblib`
- `artifacts/meta_learner.joblib`
- `artifacts/fusion_report.json`
- `backend/app/data/landslides/processed/features_reproducible.json`
- derived split/completeness/hash reports that describe that feature set

## Why this is quarantined

1. The feature table is a derived extract, not a provenance-complete raw IMD
   observation archive. Its row-level raw rainfall lineage cannot currently be
   reproduced from an authenticated source archive.
2. The retired feature builder inferred daily rain from cumulative windows and
   scaled case rain to construct controls. These are calculations, not observed
   precipitation histories.
3. Controls are labelled as no-catalogued-event observations rather than
   verified negatives. A scientifically appropriate absence/control methodology
   must be approved before probability modelling.
4. The former logistic stacking implementation did not constrain all
   base-evidence coefficients to be non-negative. Its saved weights therefore
   cannot establish a monotone, safety-oriented fusion rule.
5. Feature completeness is materially uneven across the intended NER coverage;
   missing inputs cannot be imputed for scientific training or inference.

## Required evidence before rebuilding

The replacement pipeline must reject rows unless every required field has:

- source identifier, licence/terms, retrieval timestamp, spatial/temporal
  coverage, native units, and transformation record;
- an event timestamp/precision and location uncertainty compatible with each
  feature window;
- source-backed terrain and streamed susceptibility query evidence for the
  actual geographic footprint;
- an approved control/absence methodology with under-reporting limitations;
- physics inputs independently measured or sourced for the relevant material
  unit, rather than literature defaults;
- leakage-aware spatial and temporal splits, with base-model predictions made
  out-of-fold for every meta-training record;
- a non-negative constrained fusion optimiser, followed by independent
  calibration and validation before a score is called a probability.

Until those conditions are met, the services must return explicit unavailable
or quarantined states. No artifacts may be regenerated from the retired files.

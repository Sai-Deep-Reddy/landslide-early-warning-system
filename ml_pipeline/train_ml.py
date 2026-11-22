"""
train_ml.py — Train Monotonic XGBoost & Logistic Meta-Learner
Implements Step 4 & Step 5 of the SIH PS26001 architecture:
- Ingests real, cited landslide events with case-crossover spatiotemporal controls.
- Enforces strict monotonic constraints on precipitation, soil moisture, and slope.
- Evaluates temporal holdout (train < 2016, test >= 2016) with bootstrap confidence intervals.
- Ensures ZERO parent-event leakage: all samples (positive and controls) belonging to an event remain in the same split.
- Trains L2-regularized logistic stacking meta-learner with StratifiedGroupKFold OOF predictions.
- Outputs artifacts: xgb_monotone.joblib, meta_learner.joblib, fusion_report.json, fusion_table.md.
"""

from __future__ import annotations

import os
import json
import argparse
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
import numpy as np
import pandas as pd
import joblib

from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, roc_curve
from xgboost import XGBClassifier

ML_FEATURES = [
    "rain_6h",
    "rain_24h",
    "rain_48h",
    "rain_72h",
    "rain_7d",
    "max_1h_24h",
    "soil_0_28cm",
    "slope_deg",
    "elevation_m"
]


class TrainingDataEligibilityError(RuntimeError):
    """Raised when a training run lacks the evidence required for scientific use."""

# Monotonic constraints: (1: increasing, 0: unconstrained)
# rain (+1), soil (+1), slope (+1), elevation (0)
MONOTONE_CONSTRAINTS = (1, 1, 1, 1, 1, 1, 1, 1, 0)


def boot_ci(y_true, y_score, metric_fn, n_boot: int = 1000, seed: int = 42) -> Tuple[float, float]:
    rng = np.random.RandomState(seed)
    n = len(y_true)
    scores = []
    for _ in range(n_boot):
        idx = rng.randint(0, n, size=n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        scores.append(metric_fn(y_true[idx], y_score[idx]))
    if not scores:
        return 0.0, 1.0
    return float(np.percentile(scores, 2.5)), float(np.percentile(scores, 97.5))


def logit(p: np.ndarray, eps: float = 1e-4) -> np.ndarray:
    p_clamped = np.clip(p, eps, 1.0 - eps)
    return np.log(p_clamped / (1.0 - p_clamped))


def meta_X(p_ml: np.ndarray, p_phys: np.ndarray, id_ratio: np.ndarray) -> np.ndarray:
    return np.column_stack([
        logit(p_ml),
        logit(p_phys),
        np.log1p(np.maximum(0.0, id_ratio))
    ])


def build_xgb_model(scale_pos_weight: float = 3.0) -> XGBClassifier:
    return XGBClassifier(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        monotone_constraints=MONOTONE_CONSTRAINTS,
        eval_metric="logloss",
        random_state=42
    )


def threshold_for_target_recall(y_true: np.ndarray, scores: np.ndarray, target_recall: float = 0.80) -> float:
    pos_scores = np.sort(scores[y_true == 1])[::-1]
    k = int(np.ceil(target_recall * len(pos_scores))) - 1
    return float(pos_scores[max(0, min(k, len(pos_scores) - 1))])


def evaluate_system(name: str, y_true: np.ndarray, scores: np.ndarray, thr: float) -> Dict[str, Any]:
    preds = (scores >= thr).astype(int)
    tp = int(np.sum((preds == 1) & (y_true == 1)))
    fp = int(np.sum((preds == 1) & (y_true == 0)))
    fn = int(np.sum((preds == 0) & (y_true == 1)))
    tn = int(np.sum((preds == 0) & (y_true == 0)))

    recall = tp / max(1, tp + fn)
    precision = tp / max(1, tp + fp)
    fpr = fp / max(1, fp + tn)
    f1 = (2 * precision * recall) / max(1e-6, precision + recall)

    roc_auc = float(roc_auc_score(y_true, scores))
    roc_ci = [round(v, 3) for v in boot_ci(y_true, scores, roc_auc_score)]
    pr_auc = float(average_precision_score(y_true, scores))
    pr_ci = [round(v, 3) for v in boot_ci(y_true, scores, average_precision_score)]
    brier = float(brier_score_loss(y_true, np.clip(scores, 0.0, 1.0)))

    return {
        "system": name,
        "n_test": len(y_true),
        "n_pos": int(np.sum(y_true)),
        "threshold": round(thr, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "false_positive_rate": round(fpr, 3),
        "roc_auc": round(roc_auc, 3),
        "roc_auc_95ci": roc_ci,
        "pr_auc": round(pr_auc, 3),
        "pr_auc_95ci": pr_ci,
        "brier": round(brier, 3)
    }


def run_training(features_csv: Optional[str] = None, out_dir: Optional[str] = None) -> Dict[str, Any]:
    raise TrainingDataEligibilityError(
        "Training is quarantined. The bundled features.csv is a legacy derived table, "
        "not a provenance-complete raw training corpus, and the previous logistic "
        "stacker did not enforce non-negative base-model weights. Do not create or "
        "replace artifacts until the approved data-contract, verified labels, physics "
        "feature lineage, out-of-fold outputs, non-negative constrained optimizer, "
        "and independent calibration/validation are implemented."
    )

    base_dir = Path(__file__).resolve().parents[1]
    if features_csv is None:
        features_csv = str(base_dir / "ml_pipeline" / "features.csv")
    if out_dir is None:
        out_dir = str(base_dir / "artifacts")

    os.makedirs(out_dir, exist_ok=True)

    print(f"Loading real landslide features from: {features_csv}")
    df = pd.read_csv(features_csv).dropna(subset=ML_FEATURES + ["label", "p_failure_phys", "id_ratio"]).reset_index(drop=True)

    # Zero-Leakage Spatiotemporal Group Split:
    # All samples belonging to an event group (1 positive + controls) are mapped to the parent event's year.
    parent_years = df[df["label"] == 1].set_index("group")["year"].to_dict()
    df["parent_year"] = df["group"].map(parent_years).fillna(df["year"])

    test_cutoff_year = 2016
    train_df = df[df["parent_year"] < test_cutoff_year].reset_index(drop=True)
    test_df = df[df["parent_year"] >= test_cutoff_year].reset_index(drop=True)

    # Assert zero parent group leakage
    overlap = set(train_df["group"]).intersection(set(test_df["group"]))
    assert len(overlap) == 0, f"Parent-event group leakage detected! Overlapping groups: {overlap}"

    print(f"Train samples: {len(train_df)} across {train_df['group'].nunique()} groups (Positives: {train_df['label'].sum()})")
    print(f"Test samples (Held-out >= {test_cutoff_year}): {len(test_df)} across {test_df['group'].nunique()} groups (Positives: {test_df['label'].sum()})")
    print(f"Group overlap between train and test: {len(overlap)} (Zero Leakage Verified)")

    X_train = train_df[ML_FEATURES].values
    y_train = train_df["label"].values.astype(int)
    X_test = test_df[ML_FEATURES].values
    y_test = test_df["label"].values.astype(int)

    # 1. Out-of-fold (OOF) StratifiedGroupKFold on train using parent event groups
    groups = train_df["group"].values
    n_splits = min(5, len(np.unique(groups)))
    oof_ml_preds = np.zeros(len(train_df))

    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=42)
    for f_tr, f_val in sgkf.split(X_train, y_train, groups):
        fold_model = build_xgb_model().fit(X_train[f_tr], y_train[f_tr])
        oof_ml_preds[f_val] = fold_model.predict_proba(X_train[f_val])[:, 1]

    # 2. Train Logistic Meta-Learner on OOF predictions
    meta_X_train = meta_X(oof_ml_preds, train_df["p_failure_phys"].values, train_df["id_ratio"].values)
    meta_learner = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000, random_state=42)
    meta_learner.fit(meta_X_train, y_train)
    meta_oof_preds = meta_learner.predict_proba(meta_X_train)[:, 1]

    # 3. Train final XGBoost model on full training set
    final_xgb = build_xgb_model().fit(X_train, y_train)
    p_ml_test = final_xgb.predict_proba(X_test)[:, 1]

    # 4. Meta-learner predictions on test
    meta_X_test = meta_X(p_ml_test, test_df["p_failure_phys"].values, test_df["id_ratio"].values)
    p_meta_test = meta_learner.predict_proba(meta_X_test)[:, 1]

    # 5. Fixed blend baseline for comparison (0.55 * ML + 0.45 * Physics)
    p_fixed_test = 0.55 * p_ml_test + 0.45 * test_df["p_failure_phys"].values

    # Calibrate thresholds on TRAIN data only (Zero data leakage!)
    target_recall = 0.80
    thr_ml = threshold_for_target_recall(y_train, oof_ml_preds, target_recall)
    thr_phys = threshold_for_target_recall(y_train, train_df["p_failure_phys"].values, target_recall)
    thr_fixed = threshold_for_target_recall(y_train, 0.55 * oof_ml_preds + 0.45 * train_df["p_failure_phys"].values, target_recall)
    thr_meta = threshold_for_target_recall(y_train, meta_oof_preds, target_recall)

    # 6. Evaluate all comparators on held-out test data
    results = [
        evaluate_system("I-D threshold rule (published, ratio >= 1.0)", y_test, test_df["id_ratio"].values, 1.0),
        evaluate_system("Physics FoS alone", y_test, test_df["p_failure_phys"].values, thr_phys),
        evaluate_system("Monotonic XGBoost alone", y_test, p_ml_test, thr_ml),
        evaluate_system("Fixed blend (0.55*ML + 0.45*Physics)", y_test, p_fixed_test, thr_fixed),
        evaluate_system("Learned Meta-Learner (L2 Logistic Stacking)", y_test, p_meta_test, thr_meta)
    ]

    # Feature importances from monotonic XGBoost
    importances = dict(zip(ML_FEATURES, [round(float(v), 3) for v in final_xgb.feature_importances_]))
    coef_dict = dict(zip(["ML_logit", "physics_logit", "log1p_ID_ratio"], [round(float(v), 3) for v in meta_learner.coef_[0]]))

    # Generate genuine ROC curve points
    fpr_arr, tpr_arr, _ = roc_curve(y_test, p_meta_test)
    roc_points = [{"false_positive_rate": round(float(f), 4), "true_positive_rate": round(float(t), 4)} for f, t in zip(fpr_arr, tpr_arr)]

    report = {
        "train_period": f"< {test_cutoff_year}",
        "test_period": f">= {test_cutoff_year}",
        "n_train": len(train_df),
        "n_train_pos": int(train_df["label"].sum()),
        "n_test": len(test_df),
        "n_test_pos": int(test_df["label"].sum()),
        "target_recall_calibrated_on_train": target_recall,
        "meta_learner_weights": coef_dict,
        "meta_learner_intercept": round(float(meta_learner.intercept_[0]), 3),
        "feature_importances": importances,
        "roc_curve_samples": roc_points,
        "comparative_results": results
    }

    # Save artifacts
    xgb_out = os.path.join(out_dir, "xgb_monotone.joblib")
    meta_out = os.path.join(out_dir, "meta_learner.joblib")
    rep_out = os.path.join(out_dir, "fusion_report.json")
    tbl_out = os.path.join(out_dir, "fusion_table.md")

    joblib.dump(final_xgb, xgb_out)
    joblib.dump(meta_learner, meta_out)
    with open(rep_out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Markdown table
    md_table = "| System / Model | Test ROC-AUC (95% CI) | PR-AUC (95% CI) | Precision | Recall | Brier Score |\n"
    md_table += "| :--- | :--- | :--- | :--- | :--- | :--- |\n"
    for r in results:
        md_table += f"| **{r['system']}** | {r['roc_auc']} ({r['roc_auc_95ci'][0]}-{r['roc_auc_95ci'][1]}) | {r['pr_auc']} ({r['pr_auc_95ci'][0]}-{r['pr_auc_95ci'][1]}) | {round(r['precision']*100, 1)}% | {round(r['recall']*100, 1)}% | {r['brier']} |\n"

    with open(tbl_out, "w", encoding="utf-8") as f:
        f.write(md_table)

    print("\n" + md_table)
    print(f"\nSaved monotonic XGBoost model -> {xgb_out}")
    print(f"Saved meta-learner model -> {meta_out}")
    print(f"Saved empirical fusion report -> {rep_out}")
    print("Step 4 ML Training COMPLETED cleanly with ZERO parent leakage!")

    return report


def main():
    parser = argparse.ArgumentParser(description="Train Monotonic XGBoost & Meta-Learner")
    parser.add_argument("--features", type=str, default=None, help="Path to features.csv")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory for artifacts")
    args = parser.parse_args()
    run_training(features_csv=args.features, out_dir=args.out_dir)


if __name__ == "__main__":
    main()

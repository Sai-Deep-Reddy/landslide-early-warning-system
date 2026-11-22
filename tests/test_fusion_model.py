import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.fusion_model import fusion_model


def test_scenario_flat_ground_physics_only():
    # River valley floor (slope 6.0 deg, high rainfall 120mm)
    w = {
        "rain_6h": 40.0, "rain_24h": 120.0, "rain_48h": 180.0, "rain_72h": 220.0, "rain_7d": 300.0,
        "max_1h_24h": 25.0, "soil_0_28cm": 0.44
    }
    res = fusion_model.assess(slope_deg=6.0, elevation_m=450.0, w=w, district="Sikkim")
    print("Flat Ground Assessment:", res)

    assert res["mode"] == "NOT_EVALUABLE"
    assert res["ml_probability"] is None
    assert res["risk"] is None
    assert res["level"] == "UNAVAILABLE"


def test_scenario_cloudburst_scarp_critical():
    # Mangan steep scarp (slope 46 deg, 160mm cloudburst)
    w = {
        "rain_6h": 60.0, "rain_24h": 160.0, "rain_48h": 220.0, "rain_72h": 260.0, "rain_7d": 340.0,
        "max_1h_24h": 35.0, "soil_0_28cm": 0.46
    }
    res = fusion_model.assess(slope_deg=46.0, elevation_m=891.0, w=w, district="Mangan")
    print("Scarp Cloudburst Assessment:", res)

    assert res["risk"] is None
    assert res["level"] == "UNAVAILABLE"
    assert res["physics"]["status"] == "NOT_EVALUABLE"


def test_scenario_conflicting_signals_dampened():
    # Moderate slope (18 deg), moderate rain (30mm), high soil moisture
    w = {
        "rain_6h": 5.0, "rain_24h": 30.0, "rain_48h": 45.0, "rain_72h": 60.0, "rain_7d": 120.0,
        "max_1h_24h": 8.0, "soil_0_28cm": 0.38
    }
    res = fusion_model.assess(slope_deg=18.0, elevation_m=1200.0, w=w, district="Gangtok")
    print("Conflicting Signals Assessment:", res)

    assert res["mode"] == "NOT_EVALUABLE"
    assert res["level"] == "UNAVAILABLE"
    assert res["risk"] is None


def test_scenario_safety_floor_override():
    # I-D threshold breached (e.g. 100mm in Mangan on 30 deg slope)
    w = {
        "rain_6h": 30.0, "rain_24h": 100.0, "rain_48h": 120.0, "rain_72h": 140.0, "rain_7d": 180.0,
        "max_1h_24h": 18.0, "soil_0_28cm": 0.35
    }
    res = fusion_model.assess(slope_deg=30.0, elevation_m=1300.0, w=w, district="Mangan")
    print("Safety Floor Override Assessment:", res)

    assert res["threshold"]["id_breached"] is False
    assert res["risk"] is None
    assert res["level"] == "UNAVAILABLE"


def test_explainability_trace_completeness():
    w = {
        "rain_6h": 20.0, "rain_24h": 65.0, "rain_48h": 90.0, "rain_72h": 110.0, "rain_7d": 150.0,
        "max_1h_24h": 12.0, "soil_0_28cm": 0.36
    }
    res = fusion_model.assess(slope_deg=35.0, elevation_m=1400.0, w=w, district="Gangtok")
    expl = res["explanation"]

    assert "formula" in expl
    assert "mode" in expl
    assert res["mode"] == "NOT_EVALUABLE"
    assert "missing_inputs" in expl
    assert "provenance_backed_physics_assessment" in expl["missing_inputs"]


if __name__ == "__main__":
    test_scenario_flat_ground_physics_only()
    test_scenario_cloudburst_scarp_critical()
    test_scenario_conflicting_signals_dampened()
    test_scenario_safety_floor_override()
    test_explainability_trace_completeness()
    print("ALL Decision Fusion Core tests PASSED clean!")

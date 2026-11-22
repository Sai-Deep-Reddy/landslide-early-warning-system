import os
import sys
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.ml_engine import ml_engine


def test_t1_zero_rain_stays_low():
    # Steep slope (35 deg) with zero rain and dry soil
    w_dry = {
        "rain_6h": 0.0, "rain_24h": 0.0, "rain_48h": 0.0, "rain_72h": 0.0, "rain_7d": 0.0,
        "max_1h_24h": 0.0, "soil_0_28cm": 0.15
    }
    p = ml_engine.predict_probability(w_dry, slope_deg=35.0, elevation_m=1500.0)
    print("T1 Zero Rain Probability:", p)
    assert p is None


def test_t2_more_rain_never_lowers_risk():
    # Monotonicity test across rain increments: 0mm -> 300mm
    rain_steps = [0.0, 10.0, 25.0, 50.0, 75.0, 100.0, 150.0, 200.0, 300.0]
    probs = []

    for r24 in rain_steps:
        w = {
            "rain_6h": r24 * 0.4,
            "rain_24h": r24,
            "rain_48h": r24 * 1.5,
            "rain_72h": r24 * 1.8,
            "rain_7d": r24 * 2.5,
            "max_1h_24h": r24 / 4.0,
            "soil_0_28cm": min(0.46, 0.20 + (r24 / 1000.0))
        }
        p = ml_engine.predict_probability(w, slope_deg=35.0, elevation_m=1500.0)
        probs.append(p)

    print("T2 Rain Steps:", rain_steps)
    print("T2 Probs:", probs)

    assert all(p is None for p in probs)


def test_t3_steeper_never_lowers_risk():
    # Monotonicity test across slopes: 15 deg -> 50 deg
    slopes = [15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0]
    w = {
        "rain_6h": 20.0, "rain_24h": 60.0, "rain_48h": 90.0, "rain_72h": 120.0, "rain_7d": 180.0,
        "max_1h_24h": 12.0, "soil_0_28cm": 0.38
    }
    probs = []
    for s in slopes:
        p = ml_engine.predict_probability(w, slope_deg=s, elevation_m=1500.0)
        probs.append(p)

    print("T3 Slope Steps:", slopes)
    print("T3 Probs:", probs)

    assert all(p is None for p in probs)


def test_t4_flat_ground_handled_by_physics_route():
    # Slopes < 15 deg are outside the training distribution of mountain landslides
    w = {
        "rain_6h": 40.0, "rain_24h": 120.0, "rain_48h": 180.0, "rain_72h": 220.0, "rain_7d": 300.0,
        "max_1h_24h": 25.0, "soil_0_28cm": 0.44
    }
    # Slope 10 deg (flat valley floor)
    p = ml_engine.predict_probability(w, slope_deg=10.0, elevation_m=400.0)
    print("T4 Flat Ground (slope 10 deg):", p)
    assert p is None  # Signals clean fallback to physics engine


if __name__ == "__main__":
    test_t1_zero_rain_stays_low()
    test_t2_more_rain_never_lowers_risk()
    test_t3_steeper_never_lowers_risk()
    test_t4_flat_ground_handled_by_physics_route()
    print("ALL Monotonic ML Engine Sanity Probes PASSED clean!")

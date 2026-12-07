"""rehabtwin/study_sim.py: virtual cohorts, comparisons and the single-twin mode."""
import json
from pathlib import Path

from rehabtwin import study_sim as ss

STUDIES = Path(__file__).resolve().parents[1] / "studies"


def _spec(**over):
    s = {"id": "toy", "used_to_build_model": False, "design": "parallel", "duration_days": 28,
         "population": {"n": 20, "female_share": 0.5, "age": [40, 5], "bmi": [26, 2], "pal": 1.5},
         "arms": [{"name": "deficit", "intake": {"fraction_of_maintenance": 0.8}},
                  {"name": "control", "intake": {"fraction_of_maintenance": 1.0}}],
         "outcomes": []}
    s.update(over)
    return s


def test_every_seed_study_runs_and_compares_every_outcome():
    for f in sorted(STUDIES.glob("*.json")):
        spec = json.loads(f.read_text())
        spec["duration_days"] = min(spec["duration_days"], 28)       # keep the suite fast
        res = ss.run_study(spec, worlds=3)
        assert len(res["comparisons"]) == len(spec["outcomes"]), f.name
        assert res["evidence"].startswith("fresh") != spec["used_to_build_model"]


def test_model_agrees_with_its_own_prediction():
    """A study whose reported numbers are the model's own predictions must come out consistent."""
    s = _spec()
    pred = ss.run_study(s, worlds=20, seed=1)["predicted_change"]
    m = pred["deficit"]["weight_kg"]["p50"]
    s["outcomes"] = [{"measure": "weight_kg", "arm": "deficit", "mean": m, "se": 0.3},
                     {"measure": "weight_kg", "difference": ["deficit", "control"], "mean": m, "ci95": [m - 1, m + 1]}]
    res = ss.run_study(s, worlds=20, seed=2)
    assert all(c["verdict"] == "consistent" for c in res["comparisons"])
    assert res["predicted_change"]["deficit"]["weight_kg"]["p50"] < res["predicted_change"]["control"]["weight_kg"]["p50"]


def test_reported_mean_without_spread_is_judged_against_the_band():
    s = _spec(outcomes=[{"measure": "weight_kg", "arm": "control", "mean": 10.0}])
    c = ss.run_study(s, worlds=5)["comparisons"][0]
    assert c["verdict"] == "outside predicted band" and c["reported_ci95"] is None


def test_apply_flags_a_person_outside_the_population():
    spec = json.loads((STUDIES / "longland2016.json").read_text())
    spec["duration_days"] = 7
    res = ss.apply_to_person(spec, {"sex": "f", "age": 60, "height_cm": 165, "weight_kg": 72}, worlds=3)
    flags = " ".join(res["outside_study_population"])
    assert "no one of this sex" in flags and "age" in flags
    assert set(res["predicted_change"]) == {"2.4 g/kg protein", "1.2 g/kg protein"}

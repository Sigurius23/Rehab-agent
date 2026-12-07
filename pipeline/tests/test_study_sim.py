"""rehabtwin/study_sim.py: virtual cohorts, proper scoring, baselines, planted defects, pre-registration, run log."""
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from rehabtwin import lifestyle_sim as ls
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


def test_every_seed_study_runs_and_scores_every_outcome():
    for f in sorted(STUDIES.glob("*.json")):
        spec = json.loads(f.read_text())
        if not spec.get("used_to_build_model") and not spec.get("seen_before_prereg"):
            continue                       # fresh studies are never simulated outside a pre-registered run
        spec["duration_days"] = min(spec["duration_days"], 28)       # keep the suite fast
        res = ss.run_study(spec, worlds=3)
        assert len(res["comparisons"]) == len(spec["outcomes"]), f.name
        assert spec.get("assumptions"), f"{f.name}: every spec lists the assumptions it adds"
        for c in res["comparisons"]:
            assert c["crps_twin"] >= 0 and set(c["crps_baselines"]) == set(ss.BASELINES)


def test_crps_is_proper_a_wider_band_cannot_buy_a_better_score():
    rng = np.random.default_rng(0)
    y = 1.0
    sharp_right = rng.normal(1.0, 0.2, 2000)
    vague_right = rng.normal(1.0, 2.0, 2000)
    sharp_wrong = rng.normal(3.0, 0.2, 2000)
    vague_wrong = rng.normal(3.0, 3.0, 2000)
    assert ss.crps(sharp_right, y) < ss.crps(vague_right, y)          # vagueness is charged
    assert ss.crps(sharp_right, y) < ss.crps(sharp_wrong, y)
    assert ss.crps([2.5], y) == pytest.approx(1.5)                     # a point forecast scores |x - y|
    # the old overlap verdict rewarded the vague wrong forecast; CRPS still prefers the sharp right one
    assert ss.crps(sharp_right, y) < ss.crps(vague_wrong, y)


def test_model_agrees_with_its_own_prediction_and_beats_no_change():
    s = _spec()
    pred = ss.run_study(s, worlds=20, seed=1)["predicted_change"]
    m = pred["deficit"]["weight_kg"]["p50"]
    s["outcomes"] = [{"measure": "weight_kg", "arm": "deficit", "mean": m, "se": 0.3}]
    res = ss.run_study(s, worlds=20, seed=2)
    c = res["comparisons"][0]
    assert c["inside_band"] and c["crps_twin"] < c["crps_baselines"]["no change"]
    assert res["summary"]["skill_vs_no change"] > 0


def test_energy_rule_baseline():
    p = {"sex": "m", "age": 40, "height_cm": 180, "weight_kg": 80, "pal": 1.5}
    maint = ls.mifflin_rmr("m", 40, 180, 80) * 1.5
    b = ss.baseline_energy_rule({"name": "x", "intake": {"kcal": maint - 770}}, p, 10)
    assert b["weight_kg"] == pytest.approx(-1.0) and b["fat_kg"] == pytest.approx(-0.75)


def test_planted_defect_changes_the_model_and_is_restored():
    r0 = ls.EFFECTS["protein_bonus"]["range"]
    c0 = ls.FORBES_C
    with ss.mutant("protein-with-training effect reversed"):
        assert ls.EFFECTS["protein_bonus"]["range"][1] < 0
    with ss.mutant("fat/lean partition inverted"):
        assert ls.FORBES_C == pytest.approx(c0 * 10)
    assert ls.EFFECTS["protein_bonus"]["range"] == r0 and ls.FORBES_C == c0


def test_suite_catches_a_gross_defect_on_a_toy_study():
    s = _spec(outcomes=[{"measure": "weight_kg", "arm": "deficit", "mean": -2.0},
                        {"measure": "fat_kg", "arm": "deficit", "mean": -1.5}])
    res = ss.run_suite([s], worlds=6)
    rows = {r["variant"]: r for r in res["variants"]}
    assert rows["maintenance overestimated 20 %"]["caught"]


def test_fresh_study_is_refused_without_preregistration(tmp_path):
    spec = _spec(id="fresh_toy")
    p = tmp_path / "fresh_toy.json"
    p.write_text(json.dumps(spec))
    st = ss.evidence_status(spec, str(p), [])
    assert st["status"] == "fresh" and not st["evidence"]
    log = str(tmp_path / "log.jsonl")
    with pytest.raises(SystemExit, match="refused"):
        ss.main(["run", str(p), "--out", str(tmp_path / "r.json"), "--worlds", "2", "--log", log])
    # an exploratory run spends it: afterwards it is seen, never evidence
    ss.main(["run", str(p), "--out", str(tmp_path / "r.json"), "--worlds", "2", "--log", log, "--exploratory"])
    st2 = ss.evidence_status(spec, str(p), ss.read_log(log))
    assert st2["status"] == "seen" and not st2["evidence"]


def test_preregistration_must_match_be_approved_and_committed(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    spec = _spec(id="pre_toy", outcomes=[{"measure": "weight_kg", "arm": "deficit", "mean": -1.0}])
    sp = tmp_path / "pre_toy.json"
    sp.write_text(json.dumps(spec))
    (tmp_path / "prereg").mkdir()
    pr = tmp_path / "prereg" / "pre_toy.json"
    prereg = {"study_id": "pre_toy", "spec_sha256": ss.spec_sha256(spec), "approved_by": "owner", "date": "2026-12-07",
              "expected": {"outcomes": [{"index": 0, "inside_band": True}]}}
    pr.write_text(json.dumps(prereg))
    st = ss.evidence_status(spec, str(sp), [])
    assert st["status"] == "fresh" and "not committed" in st["label"]
    g = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(g + ["add", "."], check=True)
    subprocess.run(g + ["commit", "-qm", "prereg"], check=True)
    assert ss.evidence_status(spec, str(sp), [])["status"] == "preregistered"
    spec2 = dict(spec, duration_days=30)                               # the spec edited after pre-registration
    assert "changed after" in ss.evidence_status(spec2, str(sp), [])["label"]
    res = ss.run_study(spec, worlds=5)
    chk = ss.check_prereg(res, prereg)
    assert chk["outcomes"][0]["expected_inside_band"] is True and "expected_result_met" in chk


def test_run_log_is_hash_chained(tmp_path):
    log = tmp_path / "log.jsonl"
    for i in range(3):
        ss.append_log(str(log), {"study": f"s{i}", "status": "built"})
    assert ss.verify_log(str(log))
    lines = log.read_text().splitlines()
    lines[1] = lines[1].replace('"s1"', '"s9"')
    log.write_text("\n".join(lines) + "\n")
    assert not ss.verify_log(str(log))


def test_apply_flags_a_person_outside_the_population():
    spec = json.loads((STUDIES / "longland2016.json").read_text())
    spec["duration_days"] = 7
    res = ss.apply_to_person(spec, {"sex": "f", "age": 60, "height_cm": 165, "weight_kg": 72}, worlds=3)
    flags = " ".join(res["outside_study_population"])
    assert "no one of this sex" in flags and "age" in flags

"""Testing ground: simulate a published study on digital twins and compare with what the study found.

PROTOTYPE. Engine: `lifestyle_sim` (food, drink, sleep, training -> weight, fat, fat-free mass). A study is a JSON spec
(`pipeline/studies/*.json`, format below). Two uses:

    python -m rehabtwin.study_sim run studies/longland2016.json --out result.json
        virtual cohort: the study's population rebuilt as twins, every arm simulated, each reported outcome compared
    python -m rehabtwin.study_sim apply studies/longland2016.json --person me.json --out mine.json
        one twin: the study's arms run on one person (sex, age, height_cm, weight_kg, optional fat_kg, pal, trained)

Two kinds of uncertainty are kept apart. *Worlds*: the population-wide effect sizes (how strong the sleep or protein
effect is) are unknown; each world draws one value per effect from its range. *People*: within a world, each
virtual participant has their own body and their own error in maintenance energy. Predicted arm means come with a
10-90 % band over worlds; the study's reported mean with its 95 % CI is then checked against that band.

Scoring (2026-12-07, after review): each outcome is scored with the CRPS of the twins' forecast against the reported
mean (a proper scoring rule: vagueness is charged, so a wider band cannot buy a better score), next to two baselines
the twin must beat: "no change" and the 7,700 kcal/kg rule (a quarter of any change as fat-free mass). Inside or
outside the 10-90 % band is reported but is not the score.

Evidence rule, enforced: a study used to build the model, or seen in an exploratory run, is never evidence. A fresh
study runs only with a committed, approved pre-registration (studies/prereg/<id>.json: spec_sha256, expected
results, approved_by) whose spec hash matches (since 2026-12-07 the owner waived approval for this loop: approved_by
"self (...)" is accepted and labelled as weaker evidence); otherwise `run` refuses, unless --exploratory, which spends the study.
Every run is appended to a hash-chained log (validation/results/study_sim/runs.jsonl). `suite` plants known defects
in the model (reversed protein effect, no sleep effects, biased maintenance, inverted partition, reversed
ultra-processed effect) and reports whether the scoring notices each one.

Spec:
    {"id", "title", "citation", "url", "numbers_source", "used_to_build_model": bool, "design": "parallel|crossover",
     "duration_days": 28,
     "population": {"n": 40, "female_share": 0.0, "age": [23, 2], "height_cm": [179, 7], "weight_kg": [90, 9]
                    | "bmi": [27, 3], "pal": 1.6, "trained": false, "fat_pct": [mean, sd] (optional)},
     "arms": [{"name", "mode": "fixed|free",
               "intake": {"fraction_of_maintenance": 0.6, "include_training": true}
                         | {"fraction_of_rmr": 0.9} | {"kcal": 1800},
               "protein_g_per_kg": 2.4 | "protein_pct_energy": 15, "fibre_g": 25, "upf_share": 0.0, "sleep_h": 7.5,
               "caffeine": [...], "alcohol_g": 0,
               "training_week": [[{"groups": [...], "sets": 20, "rpe": 8, "minutes": 60}], [], ...]}],
     "outcomes": [{"measure": "weight_kg|fat_kg|ffm_kg", "arm": "name", "mean": -1.4, "sd"|"se"|"ci95": ...,
                   "n": 10}, {"measure": ..., "difference": ["arm A", "arm B"], "mean": ..., "ci95": [lo, hi]}]}
Outcome means are changes from baseline (end minus start), in kg.
"""
from __future__ import annotations

import argparse
import json
import math

import numpy as np

from . import lifestyle_sim as ls

WORLDS = 40
MAX_PEOPLE_PER_ARM = 60


def _norm(rng, ms, lo=None, hi=None):
    m, s = ms if isinstance(ms, (list, tuple)) else (ms, 0.0)
    v = float(rng.normal(m, s)) if s else float(m)
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def virtual_person(pop: dict, rng) -> dict:
    sex = "f" if rng.random() < float(pop.get("female_share", 0.5)) else "m"
    age = _norm(rng, pop.get("age", [40, 10]), 18, 90)
    h = _norm(rng, pop.get("height_cm", [170 if sex == "m" else 163, 7]), 140, 210)
    if "weight_kg" in pop:
        w = _norm(rng, pop["weight_kg"], 40, 200)
    else:
        w = _norm(rng, pop.get("bmi", [25, 3]), 17, 50) * (h / 100) ** 2
    p = dict(sex=sex, age=age, height_cm=h, weight_kg=w, pal=float(pop.get("pal", 1.5)),
             trained=bool(pop.get("trained", False)))
    if "fat_pct" in pop:
        p["fat_kg"] = w * _norm(rng, pop["fat_pct"], 5, 60) / 100
    return p


def arm_plan(arm: dict, person: dict, days: int) -> dict:
    """The arm's prescription turned into this person's daily plan (intake relative to their own needs)."""
    rmr = ls.mifflin_rmr(person["sex"], person["age"], person["height_cm"], person["weight_kg"])
    maint = rmr * person.get("pal", 1.5)
    week = arm.get("training_week") or [[] for _ in range(7)]
    train_kcal = np.mean([sum(float(s.get("met", ls.RESISTANCE_MET)) * person["weight_kg"] * float(s.get("minutes", 0)) / 60
                              for s in d)
                          for d in week]) if week else 0.0
    it = arm.get("intake", {"fraction_of_maintenance": 1.0})
    if "kcal" in it:
        kcal = float(it["kcal"])
    elif "kcal_per_kg" in it:                                  # e.g. 30 kcal per kg body mass
        kcal = float(it["kcal_per_kg"]) * person["weight_kg"]
    elif "delta_kcal" in it:                                   # a fixed amount above or below maintenance
        kcal = maint + float(it["delta_kcal"])
    elif "fraction_of_rmr" in it:
        kcal = float(it["fraction_of_rmr"]) * rmr
    else:
        kcal = float(it.get("fraction_of_maintenance", 1.0)) * (maint + (train_kcal if it.get("include_training") else 0.0))
    protein_g = (float(arm["protein_pct_energy"]) / 100 * kcal / 4.0 if "protein_pct_energy" in arm
                 else float(arm.get("protein_g_per_kg", 1.0)) * person["weight_kg"])
    carb = {"carb_g": float(arm["carb_pct_energy"]) / 100 * kcal / 4.0} if "carb_pct_energy" in arm else {}
    food = dict(name=arm["name"], kcal=kcal, protein_g=protein_g, **carb,
                fibre_g=float(arm.get("fibre_g", 20.0)), upf=False)
    foods = [food]
    upf = float(arm.get("upf_share", 0.0))
    if upf > 0:                              # split the energy into processed and unprocessed foods
        foods = [dict(food, kcal=kcal * (1 - upf)), dict(food, name=food["name"] + " (ultra-processed)",
                                                         kcal=kcal * upf, protein_g=0.0, fibre_g=0.0, upf=True)]
        foods[0]["protein_g"] = food["protein_g"]
        foods[0]["fibre_g"] = food["fibre_g"]
    days_list = [dict(foods=foods, sleep_h=float(arm.get("sleep_h", 7.5)), caffeine=arm.get("caffeine", []),
                      alcohol_g=float(arm.get("alcohol_g", 0.0)), training=week[i % len(week)])
                 for i in range(len(week))]
    return {"person": person, "mode": arm.get("mode", "fixed"), "n_days": days, "days": days_list}


def _world_effects(rng):
    """One world: every effect drawn from its own stream (seeded by the world and the effect's name), so adding or
    switching off one effect leaves the others' draws unchanged and regressions compare like with like."""
    import zlib
    w = int(rng.integers(0, 2 ** 31))
    return {k: ls._draw(np.random.default_rng([w, zlib.crc32(k.encode())]), k) for k in ls.EFFECTS}


def simulate_arm_people(arm, people, days, effects, rng):
    out = {"weight_kg": [], "fat_kg": [], "ffm_kg": [], "intake_kcal_day": []}
    for p in people:
        r = ls.simulate(arm_plan(arm, p, days), rng, effects=effects)
        s = r["start"]
        out["intake_kcal_day"].append(float(np.mean(r["intake_kcal"])))    # eaten per day over the study (absolute)
        out["weight_kg"].append(r["weight_kg"][-1] - s["weight_kg"])
        out["fat_kg"].append(r["fat_kg"][-1] - s["fat_kg"])
        out["ffm_kg"].append(r["ffm_kg"][-1] - s["ffm_kg"])
    return out


def outcome_mean(o: dict) -> float:
    """The reported change: given directly, or derived from printed before/after values or a daily rate."""
    if "before" in o and "after" in o:
        return float(o["after"]) - float(o["before"])
    if "per_day_g" in o and "days" in o:
        return float(o["per_day_g"]) * float(o["days"]) / 1000.0
    return float(o["mean"])


def reported_ci(o: dict):
    if "ci95" in o:
        return [float(o["ci95"][0]), float(o["ci95"][1])]
    se = float(o["se"]) if "se" in o else (float(o["sd"]) / math.sqrt(float(o["n"])) if "sd" in o and "n" in o else None)
    if se is None:
        return None
    return [outcome_mean(o) - 1.96 * se, outcome_mean(o) + 1.96 * se]


def crps(samples, y: float) -> float:
    """Continuous ranked probability score of a sample-based forecast for an observed value (kg; lower is better).
    A proper scoring rule: it charges both for being off and for being vague, so widening the band cannot buy a
    better score (the flaw of the earlier 'CI overlaps the band' verdict). A point forecast scores |x - y|."""
    x = np.sort(np.asarray(samples, float))
    n = len(x)
    if n == 1:
        return float(abs(x[0] - y))
    spread = float(np.sum(x * (2 * np.arange(1, n + 1) - n - 1)) / n ** 2)      # = 0.5 E|X - X'|
    return float(np.mean(np.abs(x - y)) - spread)


def baseline_energy_rule(arm: dict, person: dict, days: int) -> dict:
    """The naive arm the twin must beat: 7,700 kcal per kg, a quarter of any change as fat-free mass, intake as
    prescribed and maintenance from Mifflin x PAL, no adaptation, no behaviour, no sleep or protein effects."""
    plan = arm_plan(arm, person, days)
    w = person["weight_kg"]
    intake = np.mean([sum(f["kcal"] for f in d["foods"]) + 7.0 * d.get("alcohol_g", 0.0) for d in plan["days"]])
    train = np.mean([sum(float(s.get("met", ls.RESISTANCE_MET)) * w * float(s.get("minutes", 0)) / 60
                         for s in d["training"]) for d in plan["days"]])
    maint = ls.mifflin_rmr(person["sex"], person["age"], person["height_cm"], w) * person.get("pal", 1.5)
    dw = (intake - maint - train) * days / 7700.0
    return {"weight_kg": dw, "fat_kg": 0.75 * dw, "ffm_kg": 0.25 * dw, "intake_kcal_day": float(intake)}


BASELINES = ("no change", "7700 kcal/kg rule")


def run_study(spec: dict, worlds: int = WORLDS, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    pop, days = spec["population"], int(spec["duration_days"])
    arms = spec["arms"]
    keys = ("weight_kg", "fat_kg", "ffm_kg", "intake_kcal_day")   # intake: use as a difference between arms only
    n_arm = min(MAX_PEOPLE_PER_ARM, max(5, int(pop.get("n", 20)) // (1 if spec.get("design") == "crossover" else len(arms))))
    means = {a["name"]: {k: [] for k in keys} for a in arms}
    rule = {a["name"]: {k: [] for k in keys} for a in arms}
    person_sd = {a["name"]: {k: [] for k in keys} for a in arms}
    for _ in range(worlds):
        eff = _world_effects(rng)
        people = [virtual_person(pop, rng) for _ in range(n_arm)] if spec.get("design") == "crossover" else None
        for a in arms:
            ppl = people if spec.get("design") == "crossover" else [virtual_person(pop, rng) for _ in range(n_arm)]
            ch = simulate_arm_people(a, ppl, days, eff, rng)
            rb = [baseline_energy_rule(a, p, days) for p in ppl]
            for k, v in ch.items():
                means[a["name"]][k].append(float(np.mean(v)))
                person_sd[a["name"]][k].append(float(np.std(v)))
                rule[a["name"]][k].append(float(np.mean([r[k] for r in rb])))
    pred = {}
    for a, d in means.items():
        pred[a] = {k: {"p10": float(np.percentile(v, 10)), "p50": float(np.percentile(v, 50)),
                       "p90": float(np.percentile(v, 90)), "sd_between_people": float(np.mean(person_sd[a][k])),
                       "rule_p50": float(np.median(rule[a][k]))}
                   for k, v in d.items()}
    comps = []
    for o in spec.get("outcomes", []):
        k = o["measure"]
        if "difference" in o:
            a, b = o["difference"]
            vals = np.array(means[a][k]) - np.array(means[b][k])
            rvals = np.array(rule[a][k]) - np.array(rule[b][k])
            label = f"{a} minus {b}"
        else:
            vals, rvals = np.array(means[o["arm"]][k]), np.array(rule[o["arm"]][k])
            label = o["arm"]
        y = outcome_mean(o)
        band = [float(np.percentile(vals, 10)), float(np.percentile(vals, 90))]
        comps.append(dict(measure=k, what=label, reported_mean=y, reported_ci95=reported_ci(o),
                          predicted_p50=float(np.percentile(vals, 50)), predicted_p10_p90=band,
                          error=float(np.percentile(vals, 50)) - y,
                          inside_band=bool(band[0] <= y <= band[1]),
                          crps_twin=crps(vals, y),
                          crps_baselines={"no change": abs(y), "7700 kcal/kg rule": crps(rvals, y)},
                          baseline_p50={"no change": 0.0, "7700 kcal/kg rule": float(np.median(rvals))},
                          note=o.get("note")))
    summ = summarise(comps)
    return {"study": {k: spec.get(k) for k in ("id", "title", "citation", "url", "numbers_source", "design",
                                                "duration_days", "used_to_build_model", "seen_before_prereg")},
            "assumptions": spec.get("assumptions", []),
            "population": pop, "arms": [a["name"] for a in arms], "virtual_people_per_arm": n_arm, "worlds": worlds,
            "seed": seed, "predicted_change": pred, "comparisons": comps, "summary": summ,
            "engine": "lifestyle_sim (Tier C prototype)",
            "not_modelled": ["glycogen and water shifts (early scale-weight changes are larger than shown)",
                             "measurement method differences (DXA, 4-compartment, BIA)",
                             "adherence different from what the study reports"]}


def summarise(comps: list) -> dict:
    """Pooled scores over body-mass outcomes (kg); intake outcomes (kcal/day) are summarised on their own."""
    kcal = [c for c in comps if not c["measure"].endswith("_kg")]
    comps = [c for c in comps if c["measure"].endswith("_kg")]
    extra = {}
    if kcal:
        extra["kcal_outcomes"] = {"outcomes": len(kcal), "inside_band": int(sum(c["inside_band"] for c in kcal)),
                                  "mean_crps_twin_kcal": float(np.mean([c["crps_twin"] for c in kcal])),
                                  "mean_crps_no_change_kcal": float(np.mean([c["crps_baselines"]["no change"] for c in kcal]))}
    if not comps:
        return extra
    tw = float(np.mean([c["crps_twin"] for c in comps]))
    out = {"outcomes": len(comps), "inside_band": int(sum(c["inside_band"] for c in comps)),
           "mean_crps_twin_kg": tw}
    for b in BASELINES:
        mb = float(np.mean([c["crps_baselines"][b] for c in comps]))
        out[f"mean_crps_{b}_kg"] = mb
        out[f"skill_vs_{b}"] = 1 - tw / mb if mb > 0 else None          # > 0: the twin beats the baseline
        out[f"outcomes_twin_beats_{b}"] = int(sum(c["crps_twin"] < c["crps_baselines"][b] for c in comps))
    out.update(extra)
    return out


# --- evidence status, sealed pre-registration, run log ---------------------------------------------------------

def spec_sha256(spec: dict) -> str:
    import hashlib
    return hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def model_sha256() -> str:
    import hashlib
    import pathlib
    h = hashlib.sha256()
    for m in (ls.__file__, __file__):
        h.update(pathlib.Path(m).read_bytes())
    return h.hexdigest()


def _git_clean(path) -> bool:
    """The file is tracked and its committed content equals the working copy."""
    import subprocess
    import os
    d = os.path.dirname(os.path.abspath(path))
    try:
        tracked = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", os.path.abspath(path)],
                                 capture_output=True).returncode == 0
        clean = subprocess.run(["git", "-C", d, "diff", "--quiet", "HEAD", "--", os.path.abspath(path)],
                               capture_output=True).returncode == 0
    except FileNotFoundError:
        return False
    return tracked and clean


def read_log(log_path) -> list:
    import os
    if not log_path or not os.path.exists(log_path):
        return []
    return [json.loads(l) for l in open(log_path) if l.strip()]


def evidence_status(spec: dict, spec_path=None, log=()) -> dict:
    """What a run of this study can show. Order: built from it > seen before pre-registration > pre-registered >
    fresh without pre-registration (only an exploratory run, which then marks it seen)."""
    import os
    if spec.get("used_to_build_model"):
        return {"status": "built", "evidence": False,
                "label": "used to build the model: reproduces its own source, not evidence"}
    seen = spec.get("seen_before_prereg") or spec.get("spent_on") or [
        e for e in log if e.get("study") == spec.get("id") and e.get("status") in ("exploratory", "seen")]
    if seen:
        return {"status": "seen", "evidence": False,
                "label": ("holdout already run (spent): not evidence for later model versions" if spec.get("spent_on")
                          else "seen before pre-registration (an exploratory run): not evidence")}
    if spec_path:
        pre = os.path.join(os.path.dirname(os.path.abspath(spec_path)), "prereg", f'{spec["id"]}.json')
        if os.path.exists(pre):
            pr = json.load(open(pre))
            problems = []
            if pr.get("spec_sha256") != spec_sha256(spec):
                problems.append("the spec changed after pre-registration")
            if not pr.get("approved_by"):
                problems.append("no approval recorded")
            if not (_git_clean(pre) and _git_clean(spec_path)):
                problems.append("pre-registration or spec not committed unchanged")
            if not problems:
                self_ = str(pr["approved_by"]).startswith("self")
                return {"status": "preregistered", "evidence": True, "prereg": pr, "self_approved": self_,
                        "label": (f'fresh and pre-registered ({pr.get("date")}), self-approved under the owner\'s '
                                  f'waiver: evidence, weaker than owner-approved' if self_ else
                                  f'fresh and pre-registered ({pr.get("date")}, approved by {pr["approved_by"]}): evidence')}
            return {"status": "fresh", "evidence": False, "problems": problems,
                    "label": "fresh, pre-registration invalid: " + "; ".join(problems)}
    return {"status": "fresh", "evidence": False, "label": "fresh but not pre-registered"}


def check_prereg(result: dict, prereg: dict) -> dict:
    """Pre-registered expectations against the run: per outcome inside/outside band, and whether the twin beats
    the baselines."""
    exp = prereg.get("expected", {})
    rows = []
    for e in exp.get("outcomes", []):
        c = result["comparisons"][e["index"]]
        rows.append({"index": e["index"], "expected_inside_band": e["inside_band"], "got": c["inside_band"],
                     "met": e["inside_band"] == c["inside_band"]})
    beats = None
    if "beats_baselines" in exp:
        # per unit (kg outcomes, kcal outcomes): the twin's mean CRPS below each baseline's. (Until 2026-12-08 this read
        # the kg summary only, so an intake-only study always counted as not beating the baselines.)
        groups = {}
        for c in result["comparisons"]:
            groups.setdefault(c["measure"].endswith("_kg"), []).append(c)
        got = bool(groups) and all(np.mean([c["crps_twin"] for c in cs]) < np.mean([c["crps_baselines"][b] for c in cs])
                                   for cs in groups.values() for b in BASELINES)
        beats = {"expected": exp["beats_baselines"], "got": got, "met": exp["beats_baselines"] == got}
    met = all(r["met"] for r in rows) and (beats is None or beats["met"])
    return {"outcomes": rows, "beats_baselines": beats, "expected_result_met": met}


def source_trace(spec: dict):
    """How much of the spec its source supports (study_intake evidence sheet), with the trace's measured false rate.
    None when no sheet exists. Untraced outcome numbers weaken any comparison built on them."""
    from . import study_intake as si
    try:
        items, h = si.load_sheet(spec["id"])
    except FileNotFoundError:
        return None
    t = si.trace(spec, items)
    ft = si.planted_false_trace_rate(spec, items)
    return {"traced": t["traced"], "fields": t["fields"], "false_trace_rate": ft["rate"],
            "outcomes_untraced": [f for f in t["spec_diff"] if f.startswith("outcomes")],
            "spec_diff": t["spec_diff"], "evidence_sha256": h}


def append_log(log_path, entry: dict) -> dict:
    """Hash-chained, append-only: each line carries the previous line's hash, so edits and deletions show."""
    import hashlib
    import os
    prev = read_log(log_path)
    entry = dict(entry, prev=prev[-1]["hash"] if prev else None)
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
    os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
    with open(log_path, "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def verify_log(log_path) -> bool:
    import hashlib
    prev = None
    for e in read_log(log_path):
        h = e.pop("hash")
        if e.get("prev") != prev or hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest() != h:
            return False
        prev = h
    return True


# --- planted defects: does the referee notice a broken model? ----------------------------------------------------

def _mutant_patches():
    E = ls.EFFECTS
    return {
        "protein-with-training effect reversed": [("EFFECTS", "protein_bonus", (-0.45, -0.27, -0.1))],
        "protein outside training reversed": [("EFFECTS", "protein_partition_surplus", (-1.4, -1.0, -0.6)),
                                              ("EFFECTS", "protein_spares_lean_deficit", (-0.4, -0.25, -0.1))],
        "sleep effects removed": [("EFFECTS", "sleep_fat_share_per_h", (0.0, 0.0, 0.0)),
                                  ("EFFECTS", "sleep_intake_kcal_per_h", (0.0, 0.0, 0.0)),
                                  ("EFFECTS", "sleep_mps_cut", (0.0, 0.0, 0.0))],
        "maintenance overestimated 20 %": [("EFFECTS", "maintenance_error", (0.15, 0.2, 0.25))],
        "fat/lean partition inverted": [("CONST", "FORBES_C", ls.FORBES_C * 10)],
        "ultra-processed effect reversed": [("EFFECTS", "upf_intake_kcal", (-510.0, -350.0, -150.0))],
    }


class mutant:
    """Context manager that plants one defect in lifestyle_sim and restores it afterwards."""
    def __init__(self, name):
        self.patches = _mutant_patches()[name]

    def __enter__(self):
        self.saved = []
        for kind, key, val in self.patches:
            if kind == "EFFECTS":
                self.saved.append((kind, key, ls.EFFECTS[key]["range"]))
                ls.EFFECTS[key] = dict(ls.EFFECTS[key], range=val)
            else:
                self.saved.append((kind, key, getattr(ls, key)))
                setattr(ls, key, val)
        return self

    def __exit__(self, *exc):
        for kind, key, val in reversed(self.saved):
            if kind == "EFFECTS":
                ls.EFFECTS[key] = dict(ls.EFFECTS[key], range=val)
            else:
                setattr(ls, key, val)


# --- coverage: which model terms a study exercises (predictions only, never the reported outcomes) ---------------

TERMS = {          # term -> patches that switch it off (EFFECTS ranges or module constants)
    "glycogen and water": [("CONST", "GLYCOGEN_ON", False)],
    "fibre absorption": [("EFFECTS", "fibre_kcal_per_g", (0.0, 0.0, 0.0))],
    "sleep -> intake (free eating)": [("EFFECTS", "sleep_intake_kcal_per_h", (0.0, 0.0, 0.0))],
    "ultra-processed -> intake (free eating)": [("EFFECTS", "upf_intake_kcal", (0.0, 0.0, 0.0))],
    "sleep -> fat share of a loss": [("EFFECTS", "sleep_fat_share_per_h", (0.0, 0.0, 0.0))],
    "protein -> lean share of a surplus": [("EFFECTS", "protein_partition_surplus", (0.0, 0.0, 0.0))],
    "lean fraction of a surplus": [("EFFECTS", "surplus_lean_fraction", (0.0, 0.0, 0.0))],
    "protein spares lean in a deficit": [("EFFECTS", "protein_spares_lean_deficit", (0.0, 0.0, 0.0))],
    "training spares lean in a deficit": [("EFFECTS", "training_spares_lean", (0.0, 0.0, 0.0))],
    "training builds lean": [("EFFECTS", "train_ffm_kg_per_12wk", (0.0, 0.0, 0.0))],
    "protein x training gain": [("EFFECTS", "protein_bonus", (0.0, 0.0, 0.0))],
    "sleep -> muscle building": [("EFFECTS", "sleep_mps_cut", (0.0, 0.0, 0.0))],
    "adaptive thermogenesis": [("CONST", "BETA_AT", 0.0)],
}
COVERAGE_TARGET = (2, 1)  # a term counts as tested with >= 2 development studies and >= 1 holdout exercising it
ENGAGED_KG = 0.10          # a term is exercised if switching it off moves any predicted outcome by >= 0.1 kg


class patched:
    def __init__(self, patches):
        self.patches = patches

    def __enter__(self):
        self.saved = []
        for kind, key, val in self.patches:
            if kind == "EFFECTS":
                self.saved.append((kind, key, ls.EFFECTS[key]["range"]))
                ls.EFFECTS[key] = dict(ls.EFFECTS[key], range=val)
            else:
                self.saved.append((kind, key, getattr(ls, key)))
                setattr(ls, key, val)
        return self

    def __exit__(self, *exc):
        for kind, key, val in reversed(self.saved):
            if kind == "EFFECTS":
                ls.EFFECTS[key] = dict(ls.EFFECTS[key], range=val)
            else:
                setattr(ls, key, val)


def _predicted_outcomes(spec: dict, worlds: int, seed: int) -> list:
    """Median predicted value for each reported outcome's measure and arm (the reported numbers are not read)."""
    s = dict(spec)
    s["outcomes"] = [{k: v for k, v in o.items() if k in ("measure", "arm", "difference")} | {"mean": 0.0}
                     for o in spec.get("outcomes", [])]
    return [c["predicted_p50"] for c in run_study(s, worlds, seed)["comparisons"]]


def coverage(spec: dict, worlds: int = 4, seed: int = 0) -> dict:
    """How far each term moves the study's predicted outcomes when switched off (kg, max over outcomes). Uses the
    model's predictions only, so a fresh study is not spent."""
    base = _predicted_outcomes(spec, worlds, seed)
    out = {}
    for term, patches in TERMS.items():
        with patched(patches):
            alt = _predicted_outcomes(spec, worlds, seed)
        out[term] = float(max((abs(a - b) for a, b in zip(alt, base)), default=0.0))
    return out


CAUGHT_IF_WORSE = 0.10          # a planted defect is caught if the suite's mean CRPS rises by 10 % or more
CAUGHT_IF_STUDY_WORSE = 0.25    # ... or any single study's mean CRPS rises by 25 % (declared 2026-12-07 before use)


def run_suite(specs: list, worlds: int = 15, seed: int = 0) -> dict:
    """The model and every planted defect on the same studies (paired: same seeds). Fresh studies that are not
    pre-registered are left out, so the suite never spends them."""
    def total(results):
        cs = [c for r in results for c in r["comparisons"]]
        return float(np.mean([c["crps_twin"] for c in cs])), int(sum(c["inside_band"] for c in cs)), len(cs)
    base = [run_study(s, worlds, seed) for s in specs]
    b_crps, b_in, n = total(base)
    rows = [{"variant": "model as built", "mean_crps_kg": b_crps, "inside_band": b_in, "outcomes": n}]
    for name in _mutant_patches():
        with mutant(name):
            res = [run_study(s, worlds, seed) for s in specs]
        m_crps, m_in, _ = total(res)
        per = {r["study"]["id"]: r["summary"]["mean_crps_twin_kg"] for r in res}
        base_per = {r["study"]["id"]: r["summary"]["mean_crps_twin_kg"] for r in base}
        worst = max(per[k] / base_per[k] - 1 for k in per)
        rows.append({"variant": name, "mean_crps_kg": m_crps, "inside_band": m_in, "outcomes": n,
                     "crps_change": m_crps / b_crps - 1, "worst_study_change": worst,
                     "caught": m_crps / b_crps - 1 >= CAUGHT_IF_WORSE or worst >= CAUGHT_IF_STUDY_WORSE,
                     "per_study_crps": per})
    rows[0]["per_study_crps"] = {r["study"]["id"]: r["summary"]["mean_crps_twin_kg"] for r in base}
    caught = sum(r["caught"] for r in rows[1:])
    return {"studies": [s["id"] for s in specs], "worlds": worlds, "seed": seed, "rule": f"caught if pooled mean CRPS "
            f"rises >= {int(CAUGHT_IF_WORSE * 100)} % or any study's >= {int(CAUGHT_IF_STUDY_WORSE * 100)} %", "variants": rows, "caught": caught, "planted": len(rows) - 1}


def apply_to_person(spec: dict, person: dict, worlds: int = WORLDS, seed: int = 0) -> dict:
    """The study's arms run on one twin: change per arm with a band over effect worlds and the person's own
    maintenance error, plus where the person sits relative to the study's population."""
    rng = np.random.default_rng(seed)
    days = int(spec["duration_days"])
    p = dict(person)
    p.setdefault("pal", spec["population"].get("pal", 1.5))
    res = {}
    for a in spec["arms"]:
        ch = {"weight_kg": [], "fat_kg": [], "ffm_kg": []}
        for _ in range(worlds):
            r = ls.simulate(arm_plan(a, p, days), rng, effects=_world_effects(rng))
            s = r["start"]
            for k in ch:
                ch[k].append(r[k][-1] - s[k])
        res[a["name"]] = {k: {"p10": float(np.percentile(v, 10)), "p50": float(np.percentile(v, 50)),
                              "p90": float(np.percentile(v, 90))} for k, v in ch.items()}
    pop = spec["population"]
    flags = []
    bmi = p["weight_kg"] / (p["height_cm"] / 100) ** 2
    for name, val, ms in (("age", p["age"], pop.get("age")), ("BMI", bmi, pop.get("bmi")),
                          ("weight", p["weight_kg"], pop.get("weight_kg"))):
        if ms and isinstance(ms, (list, tuple)) and ms[1] and abs(val - ms[0]) > 2 * ms[1]:
            flags.append(f"{name} {val:.0f} is more than 2 SD from the study's mean {ms[0]} (SD {ms[1]})")
    fs = float(pop.get("female_share", 0.5))
    if (p["sex"] == "f" and fs == 0) or (p["sex"] == "m" and fs == 1):
        flags.append("the study included no one of this sex")
    return {"study": spec.get("id"), "person": {k: p[k] for k in ("sex", "age", "height_cm", "weight_kg")},
            "predicted_change": res, "outside_study_population": flags,
            "caveat": "A scenario from a Tier C prototype; the study's average effect may not apply to this person."}


def main(argv=None):
    import datetime
    import os
    default_log = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                               "validation", "results", "study_sim", "runs.jsonl")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="simulate the study's population and compare with its results")
    r.add_argument("spec")
    r.add_argument("--out", required=True)
    r.add_argument("--worlds", type=int, default=WORLDS)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--log", default=default_log, help="hash-chained run log")
    r.add_argument("--exploratory", action="store_true",
                   help="allow a fresh study without pre-registration; it is then marked seen and stops being fresh")
    a = sub.add_parser("apply", help="run the study's arms on one person")
    a.add_argument("spec")
    a.add_argument("--person", required=True, help="JSON: sex, age, height_cm, weight_kg, optional fat_kg, pal")
    a.add_argument("--out", required=True)
    a.add_argument("--worlds", type=int, default=WORLDS)
    a.add_argument("--seed", type=int, default=0)
    su = sub.add_parser("suite", help="model vs planted defects on the non-fresh studies: does the referee notice?")
    su.add_argument("specs", nargs="+")
    su.add_argument("--out", required=True)
    su.add_argument("--worlds", type=int, default=15)
    su.add_argument("--log", default=default_log)
    sub.add_parser("verify-log", help="check the run log's hash chain").add_argument("--log", default=default_log)
    rg = sub.add_parser("regress", help="rerun every non-fresh study on the current model; compare with the last run")
    rg.add_argument("specs", nargs="+")
    rg.add_argument("--out", required=True, help="this regression's JSON")
    rg.add_argument("--previous", help="an earlier regression JSON to compare with")
    rg.add_argument("--worlds", type=int, default=20)
    rg.add_argument("--log", default=default_log)
    cv = sub.add_parser("coverage", help="which model terms each study exercises (predictions only; fresh studies "
                                        "are not spent)")
    cv.add_argument("specs", nargs="+")
    cv.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "verify-log":
        ok = verify_log(args.log)
        print("run log intact" if ok else "RUN LOG TAMPERED: hash chain broken")
        raise SystemExit(0 if ok else 1)
    if args.cmd == "regress":
        log = read_log(args.log)
        prev = json.load(open(args.previous))["studies"] if args.previous else {}
        out = {"model_sha256": model_sha256(), "worlds": args.worlds, "studies": {}}
        for p in args.specs:
            sp = json.load(open(p))
            if evidence_status(sp, p, log)["status"] == "fresh":
                print(f"{sp['id']:<26} left out: fresh")
                continue
            r = run_study(sp, args.worlds, 0)
            sm = r["summary"]
            if "mean_crps_twin_kg" not in sm:                     # intake-only study: no kg score to regress
                k = sm.get("kcal_outcomes", {})
                print(f"{sp['id']:<26} intake only: twin {k.get('mean_crps_twin_kcal', float('nan')):.0f} kcal/day")
                out.setdefault("intake_studies", {})[sp["id"]] = {"kcal": k, "comparisons": r["comparisons"]}
                continue
            out["studies"][sp["id"]] = {"mean_crps_twin_kg": sm["mean_crps_twin_kg"],
                                        "mean_crps_rule_kg": sm["mean_crps_7700 kcal/kg rule_kg"],
                                        "inside_band": sm["inside_band"], "outcomes": sm["outcomes"],
                                        "role": sp.get("role"), "comparisons": r["comparisons"]}
            old_ = prev.get(sp["id"], {}).get("mean_crps_twin_kg")
            flag = "" if old_ is None else (f"  {sm['mean_crps_twin_kg'] / old_ - 1:+.0%}" +
                                            ("  WORSE" if sm["mean_crps_twin_kg"] > old_ * 1.10 else ""))
            print(f"{sp['id']:<26} twin {sm['mean_crps_twin_kg']:.2f}  rule {sm['mean_crps_7700 kcal/kg rule_kg']:.2f}  "
                  f"in band {sm['inside_band']}/{sm['outcomes']}{flag}")
        cs = [c for v in out["studies"].values() for c in v["comparisons"] if c["measure"].endswith("_kg")]
        out["pooled_crps_twin_kg"] = float(np.mean([c["crps_twin"] for c in cs]))
        out["pooled_crps_rule_kg"] = float(np.mean([c["crps_baselines"]["7700 kcal/kg rule"] for c in cs]))
        print(f"pooled CRPS twin {out['pooled_crps_twin_kg']:.2f} kg, 7700 rule {out['pooled_crps_rule_kg']:.2f} kg, "
              f"{len(cs)} outcomes")
        json.dump(out, open(args.out, "w"), indent=1)
        return
    if args.cmd == "coverage":
        rows = {}
        for p in args.specs:
            sp = json.load(open(p))
            rows[sp["id"]] = {"coverage_kg": coverage(sp), "role": sp.get("role"),
                              "population": sp["population"], "duration_days": sp["duration_days"]}
        terms = list(TERMS)
        print(" " * 36 + "  ".join(f"{r[:10]:>10}" for r in rows))
        for t in terms:
            print(f"{t[:36]:<36}" + "  ".join(f'{rows[r]["coverage_kg"][t]:>10.2f}' for r in rows) +
                  ("   <- not exercised" if all(rows[r]["coverage_kg"][t] < ENGAGED_KG for r in rows) else ""))
        target = {}
        for t in terms:
            dev = [r for r in rows if rows[r]["coverage_kg"][t] >= ENGAGED_KG and rows[r]["role"] != "holdout"]
            hold = [r for r in rows if rows[r]["coverage_kg"][t] >= ENGAGED_KG and rows[r]["role"] == "holdout"]
            target[t] = {"development": len(dev), "holdout": len(hold),
                         "met": len(dev) >= COVERAGE_TARGET[0] and len(hold) >= COVERAGE_TARGET[1]}
        print(f"\ncoverage target (>= {COVERAGE_TARGET[0]} development and {COVERAGE_TARGET[1]} holdout studies per term):")
        for t, v in target.items():
            print(f"  {'met ' if v['met'] else 'OPEN'} {t:<40} dev {v['development']}  holdout {v['holdout']}")
        json.dump({"engaged_if_kg": ENGAGED_KG, "terms": terms, "studies": rows, "target": target},
                  open(args.out, "w"), indent=1)
        return
    if args.cmd == "suite":
        specs = []
        log = read_log(args.log)
        for p in args.specs:
            sp = json.load(open(p))
            st = evidence_status(sp, p, log)
            if st["status"] == "fresh":
                print(f"left out {sp['id']}: fresh, would be spent")
                continue
            specs.append(sp)
        res = run_suite(specs, args.worlds)
        for v in res["variants"]:
            print(f'{v["variant"]:<34} mean CRPS {v["mean_crps_kg"]:.2f} kg  inside band {v["inside_band"]}/{v["outcomes"]}'
                  + ("" if "caught" not in v else f'  {v["crps_change"]:+.0%}  {"caught" if v["caught"] else "MISSED"}'))
        json.dump(res, open(args.out, "w"), indent=1)
        return
    spec = json.load(open(args.spec))
    if args.cmd == "apply":
        res = apply_to_person(spec, json.load(open(args.person)), args.worlds, args.seed)
        print(json.dumps(res, indent=1))
        json.dump(res, open(args.out, "w"), indent=1)
        return
    log = read_log(args.log)
    st = evidence_status(spec, args.spec, log)
    if st["status"] == "fresh":
        if not args.exploratory:
            raise SystemExit(f"refused: {spec['id']} is fresh and {st['label'].split(', ', 1)[-1]}. Write and commit "
                             f"studies/prereg/{spec['id']}.json (spec_sha256 {spec_sha256(spec)}, expected, "
                             f"approved_by), or pass --exploratory to spend it.")
        st = {"status": "exploratory", "evidence": False,
              "label": "exploratory run of a fresh study: not evidence, and the study is now seen"}
    res = run_study(spec, args.worlds, args.seed)
    res["source_trace"] = source_trace(spec)
    res["evidence"] = st["label"]
    res["evidence_status"] = st["status"]
    if st["status"] == "preregistered":
        res["prereg_check"] = check_prereg(res, st["prereg"])
    entry = append_log(args.log, {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                                  "study": spec["id"], "status": st["status"], "spec_sha256": spec_sha256(spec),
                                  "model_sha256": model_sha256(), "worlds": args.worlds, "seed": args.seed,
                                  "summary": res["summary"],
                                  "expected_result_met": res.get("prereg_check", {}).get("expected_result_met")})
    res["log_hash"] = entry["hash"]
    print(res["evidence"])
    s = res["summary"]
    if s.get("kcal_outcomes"):
        k = s["kcal_outcomes"]
        print(f'intake outcomes: twin mean CRPS {k["mean_crps_twin_kcal"]:.0f} kcal/day; no change '
              f'{k["mean_crps_no_change_kcal"]:.0f}; inside band {k["inside_band"]}/{k["outcomes"]}')
    if "mean_crps_twin_kg" in s:
        print(f'twin mean CRPS {s["mean_crps_twin_kg"]:.2f} kg; no change {s["mean_crps_no change_kg"]:.2f}; '
              f'7700 rule {s["mean_crps_7700 kcal/kg rule_kg"]:.2f}; inside band {s["inside_band"]}/{s["outcomes"]}')
    elif not s:
        print("no reported outcomes in the spec: nothing scored")
    for c in res["comparisons"]:
        print(f'{c["measure"]:>9} {c["what"]:<34} reported {c["reported_mean"]:+.2f}  twin {c["predicted_p50"]:+.2f} '
              f'[{c["predicted_p10_p90"][0]:+.2f}, {c["predicted_p10_p90"][1]:+.2f}] CRPS {c["crps_twin"]:.2f}  '
              f'rule {c["baseline_p50"]["7700 kcal/kg rule"]:+.2f} CRPS {c["crps_baselines"]["7700 kcal/kg rule"]:.2f}')
    if "prereg_check" in res:
        print("expected result", "MET" if res["prereg_check"]["expected_result_met"] else "NOT MET")
    json.dump(res, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()

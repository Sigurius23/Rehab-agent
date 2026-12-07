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

Honesty rule: a study whose numbers were used to build the model (`used_to_build_model: true`) cannot test it; the
result says "reproduces its own source". Only studies marked fresh are evidence about the model, and their
expected result belongs in the plan before the run, as for every other test.

Spec:
    {"id", "title", "citation", "url", "numbers_source", "used_to_build_model": bool, "design": "parallel|crossover",
     "duration_days": 28,
     "population": {"n": 40, "female_share": 0.0, "age": [23, 2], "height_cm": [179, 7], "weight_kg": [90, 9]
                    | "bmi": [27, 3], "pal": 1.6, "trained": false, "fat_pct": [mean, sd] (optional)},
     "arms": [{"name", "mode": "fixed|free",
               "intake": {"fraction_of_maintenance": 0.6, "include_training": true}
                         | {"fraction_of_rmr": 0.9} | {"kcal": 1800},
               "protein_g_per_kg": 2.4, "fibre_g": 25, "upf_share": 0.0, "sleep_h": 7.5,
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
    elif "fraction_of_rmr" in it:
        kcal = float(it["fraction_of_rmr"]) * rmr
    else:
        kcal = float(it.get("fraction_of_maintenance", 1.0)) * (maint + (train_kcal if it.get("include_training") else 0.0))
    food = dict(name=arm["name"], kcal=kcal, protein_g=float(arm.get("protein_g_per_kg", 1.0)) * person["weight_kg"],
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
    return {k: ls._draw(rng, k) for k in ls.EFFECTS}


def simulate_arm_people(arm, people, days, effects, rng):
    out = {"weight_kg": [], "fat_kg": [], "ffm_kg": []}
    for p in people:
        r = ls.simulate(arm_plan(arm, p, days), rng, effects=effects)
        s = r["start"]
        out["weight_kg"].append(r["weight_kg"][-1] - s["weight_kg"])
        out["fat_kg"].append(r["fat_kg"][-1] - s["fat_kg"])
        out["ffm_kg"].append(r["ffm_kg"][-1] - s["ffm_kg"])
    return out


def reported_ci(o: dict):
    if "ci95" in o:
        return [float(o["ci95"][0]), float(o["ci95"][1])]
    se = float(o["se"]) if "se" in o else (float(o["sd"]) / math.sqrt(float(o["n"])) if "sd" in o and "n" in o else None)
    if se is None:
        return None
    return [o["mean"] - 1.96 * se, o["mean"] + 1.96 * se]


def run_study(spec: dict, worlds: int = WORLDS, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    pop, days = spec["population"], int(spec["duration_days"])
    arms = spec["arms"]
    n_arm = min(MAX_PEOPLE_PER_ARM, max(5, int(pop.get("n", 20)) // (1 if spec.get("design") == "crossover" else len(arms))))
    means = {a["name"]: {k: [] for k in ("weight_kg", "fat_kg", "ffm_kg")} for a in arms}
    person_sd = {a["name"]: {k: [] for k in ("weight_kg", "fat_kg", "ffm_kg")} for a in arms}
    for _ in range(worlds):
        eff = _world_effects(rng)
        people = [virtual_person(pop, rng) for _ in range(n_arm)] if spec.get("design") == "crossover" else None
        for a in arms:
            ppl = people if spec.get("design") == "crossover" else [virtual_person(pop, rng) for _ in range(n_arm)]
            ch = simulate_arm_people(a, ppl, days, eff, rng)
            for k, v in ch.items():
                means[a["name"]][k].append(float(np.mean(v)))
                person_sd[a["name"]][k].append(float(np.std(v)))
    pred = {}
    for a, d in means.items():
        pred[a] = {k: {"p10": float(np.percentile(v, 10)), "p50": float(np.percentile(v, 50)),
                       "p90": float(np.percentile(v, 90)), "sd_between_people": float(np.mean(person_sd[a][k]))}
                   for k, v in d.items()}
    comps = []
    for o in spec.get("outcomes", []):
        k = o["measure"]
        if "difference" in o:
            a, b = o["difference"]
            vals = np.array(means[a][k]) - np.array(means[b][k])
            label = f"{a} minus {b}"
        else:
            vals = np.array(means[o["arm"]][k])
            label = o["arm"]
        band = [float(np.percentile(vals, 10)), float(np.percentile(vals, 90))]
        mid = float(np.percentile(vals, 50))
        ci = reported_ci(o)
        if ci is None:                       # no spread reported: only whether the mean falls in the band
            verdict = "inside predicted band" if band[0] <= float(o["mean"]) <= band[1] else "outside predicted band"
        else:
            verdict = "consistent" if (ci[0] <= band[1] and ci[1] >= band[0]) else "not consistent"
        comps.append(dict(measure=k, what=label, reported_mean=float(o["mean"]), reported_ci95=ci,
                          predicted_p50=mid, predicted_p10_p90=band, error=mid - float(o["mean"]), verdict=verdict,
                          note=o.get("note")))
    fresh = not spec.get("used_to_build_model", False)
    return {"study": {k: spec.get(k) for k in ("id", "title", "citation", "url", "numbers_source", "design",
                                                "duration_days", "used_to_build_model")},
            "population": pop, "arms": [a["name"] for a in arms], "virtual_people_per_arm": n_arm, "worlds": worlds,
            "seed": seed, "predicted_change": pred, "comparisons": comps,
            "evidence": ("fresh: evidence about the model" if fresh else
                         "used to build the model: reproduces its own source, not evidence"),
            "engine": "lifestyle_sim (Tier C prototype)",
            "not_modelled": ["glycogen and water shifts (early scale-weight changes are larger than shown)",
                             "measurement method differences (DXA, 4-compartment, BIA)",
                             "adherence different from what the study reports"]}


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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="simulate the study's population and compare with its results")
    r.add_argument("spec")
    r.add_argument("--out", required=True)
    r.add_argument("--worlds", type=int, default=WORLDS)
    r.add_argument("--seed", type=int, default=0)
    a = sub.add_parser("apply", help="run the study's arms on one person")
    a.add_argument("spec")
    a.add_argument("--person", required=True, help="JSON: sex, age, height_cm, weight_kg, optional fat_kg, pal")
    a.add_argument("--out", required=True)
    a.add_argument("--worlds", type=int, default=WORLDS)
    a.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    spec = json.load(open(args.spec))
    if args.cmd == "run":
        res = run_study(spec, args.worlds, args.seed)
        print(res["evidence"])
        for c in res["comparisons"]:
            print(f'{c["measure"]:>9} {c["what"]:<40} reported {c["reported_mean"]:+.2f} '
                  f'{"" if not c["reported_ci95"] else "[%+.2f, %+.2f]" % tuple(c["reported_ci95"])}  '
                  f'predicted {c["predicted_p50"]:+.2f} [{c["predicted_p10_p90"][0]:+.2f}, {c["predicted_p10_p90"][1]:+.2f}]'
                  f'  {c["verdict"]}')
    else:
        res = apply_to_person(spec, json.load(open(args.person)), args.worlds, args.seed)
        print(json.dumps(res, indent=1))
    json.dump(res, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()

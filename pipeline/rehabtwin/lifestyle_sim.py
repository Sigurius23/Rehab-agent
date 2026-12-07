"""Day-by-day simulation of body composition, sleep and recovery from a plan of food, drink, sleep and training.

PROTOTYPE, Tier C: the core energy model is validated on group averages; every modifier on top of it is a
published average effect or a labelled assumption, and none of the combination has been tested against a person.
Evidence and sources: docs/research-diet-simulation.md.

    python -m rehabtwin.lifestyle_sim plan.json --out result.json [--samples 200 --seed 0]

Core (Hall et al. 2011, Lancet, web appendix; adult model): fat mass F and fat-free mass L (kg), glycogen G following
carbohydrate intake with 2.7 g water per g (added 2026-12-07; weight and fat-free mass include it; sodium and
extracellular water are not modelled), energy expenditure from body composition,
physical activity, the thermic effect of food and adaptive thermogenesis (14-day lag), partition of an imbalance
between F and L by the Forbes curve p = C / (C + F). Constants are Hall's.

Modifiers (each sampled from a range in the Monte Carlo; `EFFECTS` lists source and grade):
- absorbed energy: fibre raises energy lost in stool (Corbin 2023, ~116 kcal/day high vs low fibre; scaled per g)
- mode "free" only (how much people choose to eat): short sleep raises intake (Tasali 2022, meta-analysis);
  ultra-processed share raises intake (Hall 2019)
- short sleep during a deficit lowers the fat share of what is lost (Nedeltcheva 2010; Wang 2018)
- resistance training spares lean tissue in a deficit (meta-analysis; >= 10 sets/week per group) and adds
  fat-free mass at average rates (assumption from training studies), more with protein up
  to ~1.6 g/kg/day (Morton 2018), none with a deficit of ~500 kcal/day or more (review), less with short sleep
  (Lamon 2021, as an assumption)
- sleep: planned hours minus caffeine near bedtime (Gardiner 2023); alcohol lowers a REM/quality score (Gardiner 2025)
- recovery: each session's fatigue per muscle group decays exponentially, faster when trained, slower with short
  sleep (assumption), a little faster with enough protein (meta-analysis on soreness)

Plan (JSON): see `example_plan()`; `days` are cycled (e.g. 7 for a weekly pattern) for `n_days`.
"""
from __future__ import annotations

import argparse
import json
import math

import numpy as np

# --- Hall 2011 constants ---------------------------------------------------------------------------------------
RHO_F, RHO_L = 9440.0, 1816.0          # kcal/kg stored in fat / fat-free tissue
GAMMA_F, GAMMA_L = 3.2, 22.0           # kcal/kg/day maintenance
ETA_F, ETA_L = 180.0, 230.0            # kcal/kg cost of depositing
BETA_TEF, BETA_AT, TAU_AT = 0.1, 0.14, 14.0
FORBES_C = 10.4 * RHO_L / RHO_F        # kg
# glycogen (Hall 2011 appendix): rho_G dG/dt = CI - k_G G^2, k_G = CI_b / G_b^2; each g stored with ~2.7 g water.
# Added 2026-12-07 after Nedeltcheva 2010 and Hamano 2024 showed early weight changes the model could not make.
RHO_G, G_B, GLYCOGEN_WATER = 4206.0, 0.5, 2.7
GLYCOGEN_ON = True                     # switch for coverage checks
CARB_SHARE_DEFAULT = 0.5               # share of food energy from carbohydrate when the plan gives no carb_g
EXTRA_INTAKE_CARB_SHARE = 0.55         # extra energy eaten freely: Hall 2019, +280 of +508 kcal/day from carbohydrate
PROTEIN_EAR = 0.66                     # g/kg/day, average protein requirement (WHO/FAO/UNU 2007)

MUSCLE_GROUPS = ("legs", "hips", "back", "chest", "shoulders", "arms", "core")

# effect ranges (low, mid, high); each Monte Carlo sample draws one value per effect (triangular)
EFFECTS = {
    "maintenance_error": dict(range=(-0.15, 0.0, 0.15), grade="equation error (the largest uncertainty)",
                              source="Mifflin-St Jeor resting energy within +-10 % in ~70-80 % of adults "
                                     "(Frankenfield 2005 review); activity level (PAL) is a guess on top",
                              note="relative error of the estimated maintenance intake; a weight log can measure it"),
    "fibre_kcal_per_g": dict(range=(1.8, 3.6, 5.4), grade="one controlled-feeding trial",
                             source="Corbin 2023 Nat Commun: +116 kcal/day stool energy, high- vs low-fibre diet",
                             note="scaled linearly per g of fibre above 15 g/day (assumption)"),
    "sleep_intake_kcal_per_h": dict(range=(120.0, 190.0, 250.0), grade="RCT + meta-analysis", mode="free",
                                    source="Tasali 2022 JAMA IM: -270 kcal/day for +1.2 h measured sleep (~225 per h; "
                                           "-162 per h by association); partial sleep deprivation meta-analysis +385 "
                                           "kcal/day. Round 2 (2026-12-07): mid raised from 130 to these sources",
                                    note="per hour below 7 h"),
    "upf_intake_kcal": dict(range=(150.0, 350.0, 510.0), grade="inpatient RCT + replications", mode="free",
                            source="Hall 2019 Cell Metab (+508 kcal/day); eating-rate trial 2025 (369); UPDATE 327",
                            note="at 100 % ultra-processed energy, scaled by share"),
    "sleep_fat_share_per_h": dict(range=(0.04, 0.10, 0.18), grade="two small RCTs",
                                  source="Nedeltcheva 2010 (fat share of loss 56 % -> 25 %, 8.5 -> 5.5 h); "
                                         "Wang 2018 Sleep",
                                  note="relative cut in the fat share of a loss per hour below 7 h"),
    "train_ffm_kg_per_12wk": dict(range=(0.5, 1.0, 1.5), grade="assumption from training-study averages",
                                  source="resistance-training trials (Morton 2018 data set)",
                                  note="untrained, >= 2 sessions/week of the group; trained x0.5"),
    "protein_partition_surplus": dict(range=(0.6, 1.0, 1.4), grade="physiology anchor + assumption on shape",
                                      source="nitrogen balance: below the average requirement (0.66 g/kg/day, WHO/FAO/UNU "
                                             "2007) lean tissue is lost; plateau ~1.6 g/kg (Morton 2018)",
                                      note="in a surplus the Forbes lean share scales with protein: unchanged at >= 1.6 g/kg, "
                                           "cut by this much at 0.66 g/kg, negative below (added 2026-12-07 after Bray 2012)"),
    "surplus_lean_fraction": dict(range=(0.30, 0.40, 0.50), grade="calibrated on development studies",
                                  source="overfeeding with adequate protein: Bouchard 1990 (lean 33 % of +8.1 kg) and Bray "
                                         "2012 (47-49 % at 15-25 % protein); round 2, 2026-12-07",
                                  note="lean share of weight gained in a surplus (replaces Forbes for gains: Forbes gave "
                                       "~60 % in lean men, twice Bouchard's); scaled by the protein term"),
    "protein_spares_lean_deficit": dict(range=(0.1, 0.25, 0.4), grade="meta-regression",
                                        source="Krieger 2006 Am J Clin Nutr: higher protein during energy restriction "
                                               "retained more fat-free mass",
                                        note="relative cut in the lean share of a loss at >= 1.6 g/kg/day, linear from 0.8"),
    "training_spares_lean": dict(range=(0.5, 0.75, 0.95), grade="meta-analysis (older adults) + review",
                                 source="Nutrients 2018 (PMC5946208): resistance training prevents muscle loss in "
                                        "caloric restriction; Roth 2022 Eur J Appl Physiol: >= 10 weekly sets per "
                                        "group -> low-to-no lean loss",
                                 note="relative cut in the lean share of a loss at >= 10 hard sets/week per group"),
    "protein_bonus": dict(range=(0.1, 0.27, 0.45), grade="meta-analysis",
                          source="Morton 2018 BJSM: +0.3 kg FFM with protein, plateau ~1.6 g/kg/day",
                          note="relative extra gain at >= 1.6 g/kg/day, linear from 0.8"),
    "deficit_stop_kcal": dict(range=(350.0, 500.0, 700.0), grade="meta-regression (review)",
                              source="recomposition review 2025/2026: ~500 kcal/day deficit abolishes FFM gain in "
                                     "resistance-trained people",
                              note="gain scales linearly to 0 at this deficit (trained people)"),
    "deficit_stop_untrained_kcal": dict(range=(800.0, 1200.0, 1800.0), grade="review statement + development studies",
                                        source="recomposition review 2025/2026: beginners and people with more body fat "
                                               "gain lean mass in a moderate deficit; round 3 (2026-12-07) after Longland "
                                               "2016 and the 2010 DASH + training holdout",
                                        note="the same cut-off for untrained people"),
    "sleep_mps_cut": dict(range=(0.0, 0.18, 0.25), grade="one acute crossover (n 13), extrapolated",
                          source="Lamon 2021: -18 % muscle protein synthesis after one night without sleep",
                          note="assumption: scales with hours below 7, full at 0 h"),
    "caffeine_tst_min": dict(range=(25.0, 45.0, 60.0), grade="meta-analysis",
                             source="Gardiner 2023 Sleep Med Rev: -45 min total sleep; >= 8.8 h before bed avoids it",
                             note="per 107 mg, linear in time before bed from 0 to 8.8 h (assumption)"),
    "alcohol_rem_per_g_kg": dict(range=(0.15, 0.3, 0.45), grade="meta-analysis (dose-response)",
                                 source="Gardiner 2025 Sleep Med Rev: REM falls with dose from ~0.5 g/kg",
                                 note="relative REM loss per g/kg above 0.25 g/kg (assumption)"),
    "recovery_tau_days_untrained": dict(range=(1.8, 2.5, 4.0), grade="time-course studies (assumption)",
                                        source="untrained strength still ~40 % down at 72 h after damaging exercise",
                                        note="fatigue decay time constant"),
    "recovery_tau_days_trained": dict(range=(0.9, 1.3, 1.8), grade="time-course studies (assumption)",
                                      source="trained strength near baseline by day 3",
                                      note="fatigue decay time constant"),
    "sleep_recovery_slow_per_h": dict(range=(0.0, 0.1, 0.2), grade="assumption",
                                      source="no direct trial; acute anabolic-resistance data (Lamon 2021)",
                                      note="relative slowing of recovery per hour of sleep below 7 h"),
    "protein_recovery_speed": dict(range=(0.0, 0.1, 0.2), grade="meta-analysis (soreness)",
                                   source="Eur J Clin Nutr 2022: small-medium benefit 24-96 h",
                                   note="relative speed-up at >= 1.6 g/kg/day"),
}

SLEEP_REF_H = 7.0
FIBRE_REF_G = 15.0
PROTEIN_LO, PROTEIN_HI = 0.8, 1.6       # g/kg/day
CAFFEINE_REF_MG, CAFFEINE_SAFE_H = 107.0, 8.8
ALCOHOL_FREE_G_KG = 0.25
FATIGUE_REF_SETS = 10.0                 # readiness 0.5 at this many hard sets of fatigue left
RESISTANCE_MET = 5.0


def cun_bae_fat_pct(age, sex, bmi):
    """Body fat % from age, sex and BMI (CUN-BAE, Gomez-Ambrosi 2012; best of seven models in a 2026 external
    validation in 8,228 adults)."""
    s = 1.0 if sex == "f" else 0.0
    return (-44.988 + 0.503 * age + 10.689 * s + 3.172 * bmi - 0.026 * bmi ** 2 + 0.181 * bmi * s
            - 0.02 * bmi * age - 0.005 * bmi ** 2 * s + 0.00021 * bmi ** 2 * age)


def mifflin_rmr(sex, age, height_cm, weight_kg):
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if sex == "m" else -161)


def day_inputs(day: dict, weight_kg: float) -> dict:
    foods = day.get("foods", [])
    tot = {k: sum(float(f.get(k, 0.0)) for f in foods) for k in ("kcal", "protein_g", "carb_g", "fat_g", "fibre_g")}
    carb_kcal = 4.0 * tot["carb_g"] if any("carb_g" in f for f in foods) else CARB_SHARE_DEFAULT * tot["kcal"]
    upf = sum(float(f.get("kcal", 0.0)) for f in foods if f.get("upf")) / tot["kcal"] if tot["kcal"] > 0 else 0.0
    alcohol_g = float(day.get("alcohol_g", 0.0)) + sum(float(f.get("alcohol_g", 0.0)) for f in foods)
    tot["kcal"] += 7.0 * float(day.get("alcohol_g", 0.0))         # alcohol given outside foods carries 7 kcal/g
    sets = {g: 0.0 for g in MUSCLE_GROUPS}
    train_kcal = 0.0
    for s in day.get("training", []):
        groups = [g for g in s.get("groups", []) if g in sets] or list(MUSCLE_GROUPS)
        hard = float(s.get("sets", 0.0)) * min(max(float(s.get("rpe", 8.0)), 0.0), 10.0) / 10.0
        for g in groups:                       # the session's hard sets, shared over the groups it trains
            sets[g] += hard / len(groups)
        train_kcal += float(s.get("met", RESISTANCE_MET)) * weight_kg * float(s.get("minutes", 0.0)) / 60.0
    return dict(kcal=tot["kcal"], protein_g=tot["protein_g"], fibre_g=tot["fibre_g"], upf_share=upf, carb_kcal=carb_kcal,
                alcohol_g=alcohol_g, caffeine=day.get("caffeine", []), sleep_h=float(day.get("sleep_h", 7.5)),
                sets=sets, train_kcal=train_kcal)


def _draw(rng, name):
    """One value per effect; always consumes one random number, so switching an effect off (a degenerate range) does
    not shift the draws of everything after it (common random numbers for coverage and defect runs)."""
    lo, mid, hi = EFFECTS[name]["range"]
    if rng is None:
        return mid
    u = float(rng.random())
    if hi <= lo:
        return mid
    c = (mid - lo) / (hi - lo)                                    # inverse CDF of the triangular distribution
    return lo + math.sqrt(u * (hi - lo) * (mid - lo)) if u < c else hi - math.sqrt((1 - u) * (hi - lo) * (hi - mid))


def simulate(plan: dict, rng=None, effects: dict | None = None) -> dict:
    """One run. rng None = every effect at its middle value. `effects` fixes the population-wide effect values (one
    'world' of a virtual cohort); the person's own maintenance error is still drawn from rng."""
    pe = plan["person"]
    sex, age, h_cm, w0 = pe["sex"], float(pe["age"]), float(pe["height_cm"]), float(pe["weight_kg"])
    pal = float(pe.get("pal", 1.5))
    trained = bool(pe.get("trained", False))
    f0 = float(pe["fat_kg"]) if pe.get("fat_kg") is not None else \
        w0 * cun_bae_fat_pct(age, sex, w0 / (h_cm / 100) ** 2) / 100.0
    l0 = w0 - f0
    rmr0 = mifflin_rmr(sex, age, h_cm, w0)
    e = dict(effects) if effects is not None else {k: _draw(rng, k) for k in EFFECTS}
    if effects is not None:
        e["maintenance_error"] = _draw(rng, "maintenance_error")
    ei0 = pal * rmr0 * (1 + e["maintenance_error"])          # the person's true maintenance (unknown: sampled)
    delta = ((1 - BETA_TEF) * pal - 1) * rmr0 / w0
    K = ei0 - GAMMA_F * f0 - GAMMA_L * l0 - delta * w0
    free = plan.get("mode", "fixed") == "free"
    tau_rec = e["recovery_tau_days_trained" if trained else "recovery_tau_days_untrained"]
    days = plan["days"]
    n = int(plan.get("n_days", len(days)))
    F, L, AT = f0, l0, 0.0
    fatigue = {g: 0.0 for g in MUSCLE_GROUPS}
    weekly_sets = {g: [] for g in MUSCLE_GROUPS}
    out = {k: [] for k in ("weight_kg", "fat_kg", "ffm_kg", "intake_kcal", "absorbed_kcal", "expenditure_kcal",
                           "sleep_h", "sleep_quality", "ffm_from_training_kg")}
    out["readiness"] = {g: [] for g in MUSCLE_GROUPS}
    trained_ffm = 0.0
    k_g = CARB_SHARE_DEFAULT * ei0 / G_B ** 2
    G = G_B
    for t in range(n):
        d = day_inputs(days[t % len(days)], F + L)
        W = F + L
        # sleep: caffeine near bedtime shortens it; alcohol lowers REM / quality
        sleep = d["sleep_h"]
        for c in d["caffeine"]:
            hb = float(c.get("hours_before_bed", 12.0))
            sleep -= e["caffeine_tst_min"] / 60 * float(c.get("mg", 0.0)) / CAFFEINE_REF_MG * \
                max(0.0, (CAFFEINE_SAFE_H - hb) / CAFFEINE_SAFE_H)
        sleep = max(sleep, 0.0)
        g_kg = d["alcohol_g"] / W
        rem_loss = min(0.9, e["alcohol_rem_per_g_kg"] * max(0.0, g_kg - ALCOHOL_FREE_G_KG))
        short = max(0.0, SLEEP_REF_H - sleep)
        quality = max(0.0, min(1.0, sleep / SLEEP_REF_H)) * (1 - 0.5 * rem_loss)
        # intake
        ei = d["kcal"]
        if free:
            ei += e["sleep_intake_kcal_per_h"] * short + e["upf_intake_kcal"] * d["upf_share"]
        absorbed = ei - e["fibre_kcal_per_g"] * max(0.0, d["fibre_g"] - FIBRE_REF_G)
        # glycogen follows carbohydrate intake (10 sub-steps: the store settles within days)
        ci = (d["carb_kcal"] + EXTRA_INTAKE_CARB_SHARE * (ei - d["kcal"])) * (absorbed / ei if ei > 0 else 0.0)
        g0 = G
        for _ in range(10 if GLYCOGEN_ON else 0):
            G = max(0.05, G + 0.1 * (ci - k_g * G * G) / RHO_G)
        dG = G - g0
        # Hall 2011 expenditure
        p = FORBES_C / (FORBES_C + F)
        dei = absorbed - ei0
        AT += (BETA_AT * dei - AT) / TAU_AT
        a = ETA_F / RHO_F * (1 - p) + ETA_L / RHO_L * p
        ee = (K + GAMMA_F * F + GAMMA_L * L + delta * W + BETA_TEF * dei + AT + a * absorbed) / (1 + a)
        ee += d["train_kcal"]
        bal = absorbed - ee - RHO_G * dG               # energy left for fat and lean tissue after glycogen
        prot = d["protein_g"] / W
        # partition: short sleep moves a loss towards fat-free tissue
        for g in MUSCLE_GROUPS:
            weekly_sets[g].append(d["sets"][g])
        stim = float(np.mean([min(1.0, sum(weekly_sets[g][-7:]) / 10.0) for g in MUSCLE_GROUPS]))  # ~10 sets/wk saturates
        fat_share = 1 - p
        if bal >= 0:                       # surplus: a lean share of the weight gained, cut when protein is low
            gp = min(1.0, max(-0.6, (prot - PROTEIN_EAR) / (PROTEIN_HI - PROTEIN_EAR)))
            fl = e["surplus_lean_fraction"] * (1 - e["protein_partition_surplus"] * (1 - gp))   # lean mass fraction
            fat_share = 1 - fl * RHO_L / (fl * RHO_L + (1 - fl) * RHO_F)                  # as an energy fraction
        else:
            fat_share *= max(0.0, 1 - e["sleep_fat_share_per_h"] * short)
            fat_share = 1 - (1 - fat_share) * (1 - e["training_spares_lean"] * stim)   # training spares lean tissue
            fat_share = 1 - (1 - fat_share) * (1 - e["protein_spares_lean_deficit"] *     # so does protein
                                               min(1.0, max(0.0, (prot - PROTEIN_LO) / (PROTEIN_HI - PROTEIN_LO))))
        dF = fat_share * bal / RHO_F
        dL = (1 - fat_share) * bal / RHO_L
        # resistance training adds fat-free mass (energy taken from fat), per trained group, at average rates
        pf = 1 + e["protein_bonus"] * min(1.0, max(0.0, (prot - PROTEIN_LO) / (PROTEIN_HI - PROTEIN_LO)))
        deficit = max(0.0, -bal)
        df = max(0.0, 1 - deficit / e["deficit_stop_kcal" if trained else "deficit_stop_untrained_kcal"])
        sf = 1 - e["sleep_mps_cut"] * min(1.0, short / SLEEP_REF_H)
        gain = stim * e["train_ffm_kg_per_12wk"] / 84.0 * (0.5 if trained else 1.0) * pf * df * sf
        dL += gain
        dF -= gain * RHO_L / RHO_F
        trained_ffm += gain
        F, L = max(F + dF, 0.5), L + dL
        # recovery
        tau = tau_rec * (1 + e["sleep_recovery_slow_per_h"] * short) * \
            (1 - e["protein_recovery_speed"] * min(1.0, max(0.0, (prot - PROTEIN_LO) / (PROTEIN_HI - PROTEIN_LO))))
        for g in MUSCLE_GROUPS:
            fatigue[g] = fatigue[g] * math.exp(-1.0 / tau) + d["sets"][g]
            out["readiness"][g].append(1.0 / (1.0 + fatigue[g] / FATIGUE_REF_SETS))
        gw = (1 + GLYCOGEN_WATER) * (G - G_B)          # glycogen and its water: weight and fat-free mass, not tissue
        for k, v in (("weight_kg", F + L + gw), ("fat_kg", F), ("ffm_kg", L + gw), ("intake_kcal", ei),
                     ("absorbed_kcal", absorbed), ("expenditure_kcal", ee), ("sleep_h", sleep),
                     ("sleep_quality", quality), ("ffm_from_training_kg", trained_ffm)):
            out[k].append(float(v))
    out["start"] = dict(weight_kg=w0, fat_kg=f0, ffm_kg=l0, maintenance_kcal=pal * rmr0,
                        fat_source="given" if pe.get("fat_kg") is not None else "CUN-BAE estimate from age, sex, BMI")
    out["effects_drawn"] = e
    return out


def run(plan: dict, samples: int = 200, seed: int = 0) -> dict:
    """Middle-value run plus a Monte Carlo band (10th, 50th, 90th percentiles) over the effect ranges."""
    mid = simulate(plan)
    rng = np.random.default_rng(seed)
    runs = [simulate(plan, rng) for _ in range(samples)]
    band = {}
    for k in ("weight_kg", "fat_kg", "ffm_kg", "absorbed_kcal", "sleep_h", "sleep_quality", "ffm_from_training_kg"):
        a = np.array([r[k] for r in runs])
        band[k] = {q: np.percentile(a, p, axis=0).round(3).tolist() for q, p in (("p10", 10), ("p50", 50), ("p90", 90))}
    band["readiness"] = {g: {q: np.percentile(np.array([r["readiness"][g] for r in runs]), p, axis=0).round(3).tolist()
                             for q, p in (("p10", 10), ("p50", 50), ("p90", 90))} for g in MUSCLE_GROUPS}
    mode = plan.get("mode", "fixed")
    return {"tier": "C (prototype; core model validated on group averages only)", "mode": mode,
            "start": mid["start"], "middle": {k: v for k, v in mid.items() if k not in ("start", "effects_drawn")},
            "band": band, "samples": samples, "seed": seed,
            "effects": {k: {kk: vv for kk, vv in v.items()} for k, v in EFFECTS.items()
                        if v.get("mode", mode) == mode or "mode" not in v},
            "not_modelled": ["glycogen and water shifts of the first days (scale weight dips faster than shown)",
                             "where on the body fat and muscle change (done by the animation step)",
                             "gut microbiome beyond the fibre absorption term", "genetics",
                             "adherence: the plan is assumed eaten as written (mode fixed)"]}


def example_plan() -> dict:
    """12 weeks, 3 full-body sessions a week, ~500 kcal under maintenance, 1.6 g/kg protein (illustrative)."""
    meal = lambda name, kcal, p, c, f, fib, upf=False: dict(name=name, kcal=kcal, protein_g=p, carb_g=c, fat_g=f,
                                                             fibre_g=fib, upf=upf)
    base = [meal("oats with yoghurt", 420, 25, 60, 9, 8), meal("chicken, rice, vegetables", 600, 45, 70, 12, 8),
            meal("lentil soup and bread", 500, 28, 70, 10, 14), meal("quark and fruit", 250, 25, 30, 1, 4)]
    train = dict(groups=["legs", "hips", "back", "chest", "shoulders", "arms", "core"], sets=18, rpe=8, minutes=60)
    day = lambda tr: dict(foods=base, sleep_h=7.5, caffeine=[dict(mg=100, hours_before_bed=12)],
                          training=[train] if tr else [])
    return {"person": dict(sex="f", age=35, height_cm=165, weight_kg=72, pal=1.5, trained=False),
            "mode": "fixed", "n_days": 84,
            "days": [day(True), day(False), day(True), day(False), day(True), day(False), day(False)]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plan", nargs="?", help="plan JSON (omit with --example)")
    ap.add_argument("--example", action="store_true", help="run the built-in example plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    plan = example_plan() if a.example else json.load(open(a.plan))
    res = run(plan, a.samples, a.seed)
    json.dump(res, open(a.out, "w"))
    m, b = res["middle"], res["band"]
    print(json.dumps({"start": res["start"], "end_middle": {k: round(m[k][-1], 2) for k in
                                                            ("weight_kg", "fat_kg", "ffm_kg", "ffm_from_training_kg")},
                      "end_band_fat_kg": [b["fat_kg"]["p10"][-1], b["fat_kg"]["p90"][-1]],
                      "end_band_ffm_kg": [b["ffm_kg"]["p10"][-1], b["ffm_kg"]["p90"][-1]]}, indent=1))


if __name__ == "__main__":
    main()

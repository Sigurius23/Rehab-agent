"""rehabtwin/lifestyle_sim.py: the Hall core against its published rules, and the direction of every modifier."""
from rehabtwin import lifestyle_sim as ls

PERSON = dict(sex="m", age=40, height_cm=178, weight_kg=85, pal=1.6, fat_kg=22.0)


def _maint():
    return ls.mifflin_rmr("m", 40, 178, 85) * 1.6


def _plan(kcal_delta=0.0, n=84, sleep=7.5, protein_g=100.0, fibre_g=15.0, training=None, mode="fixed", upf=False,
          caffeine=None, trained=False):
    food = dict(kcal=_maint() + kcal_delta, protein_g=protein_g, fibre_g=fibre_g, upf=upf)
    day = dict(foods=[food], sleep_h=sleep, training=training or [], caffeine=caffeine or [])
    return {"person": dict(PERSON, trained=trained), "mode": mode, "n_days": n, "days": [day]}


def test_maintenance_is_stable():
    r = ls.simulate(_plan(n=365))
    assert abs(r["weight_kg"][-1] - 85) < 0.05


def test_hall_rule_10_kcal_per_pound():
    """Hall 2011: each 10 kcal/day sustained change -> ~1 lb (0.45 kg) at steady state, about half within a year."""
    r = ls.simulate(_plan(-100, n=365 * 6))
    d6 = 85 - r["weight_kg"][-1]
    d1 = 85 - r["weight_kg"][364]
    assert 3.4 < d6 < 5.6
    assert 0.35 < d1 / d6 < 0.7


def test_short_sleep_moves_loss_to_lean():
    a, b = ls.simulate(_plan(-500, sleep=8.5)), ls.simulate(_plan(-500, sleep=5.5))
    lost_fat = lambda r: 22.0 - r["fat_kg"][-1]
    assert lost_fat(b) < lost_fat(a)
    assert (85 - b["ffm_kg"][-1] - 63) > (85 - a["ffm_kg"][-1] - 63)


def test_training_adds_ffm_unless_deficit_is_large():
    tr = [dict(groups=list(ls.MUSCLE_GROUPS), sets=21, rpe=8, minutes=0)]
    base = ls.simulate(_plan(0, protein_g=140))
    gym = ls.simulate(_plan(0, protein_g=140, training=tr))
    starve = ls.simulate(_plan(-900, protein_g=140, training=tr))
    assert gym["ffm_from_training_kg"][-1] > 0.5
    assert gym["ffm_kg"][-1] > base["ffm_kg"][-1]
    assert starve["ffm_from_training_kg"][-1] < 0.05
    low_p = ls.simulate(_plan(0, protein_g=60, training=tr))
    assert low_p["ffm_from_training_kg"][-1] < gym["ffm_from_training_kg"][-1]


def test_late_caffeine_shortens_sleep_early_does_not():
    late = ls.simulate(_plan(caffeine=[dict(mg=200, hours_before_bed=3)], n=7))
    early = ls.simulate(_plan(caffeine=[dict(mg=200, hours_before_bed=10)], n=7))
    assert late["sleep_h"][0] < 7.5 - 0.5
    assert early["sleep_h"][0] == 7.5


def test_free_mode_behaviour_effects_only_when_free():
    fixed = ls.simulate(_plan(upf=True, sleep=5.5))
    free = ls.simulate(_plan(upf=True, sleep=5.5, mode="free"))
    assert fixed["intake_kcal"][0] == _maint()
    assert free["intake_kcal"][0] > _maint() + 300


def test_fibre_lowers_absorbed_energy_and_recovery_tracks_sessions():
    r = ls.simulate(_plan(fibre_g=45, n=3))
    assert r["absorbed_kcal"][0] < r["intake_kcal"][0] - 50
    tr = [dict(groups=["legs"], sets=10, rpe=10, minutes=0)]
    p = _plan(n=5)
    p["days"] = [dict(p["days"][0], training=tr)] + [p["days"][0]] * 4
    rd = ls.simulate(p)["readiness"]["legs"]
    assert rd[0] < 0.6 and rd[1] > rd[0] and rd[4] > 0.8          # untrained: still not fully back after 72 h
    p["person"]["trained"] = True
    rt = ls.simulate(p)["readiness"]["legs"]
    assert rt[3] > 0.9 and rt[3] > rd[3]                           # trained: near baseline by day 3


def test_run_band_brackets_middle():
    res = ls.run(_plan(-500, n=28), samples=40)
    b = res["band"]["fat_kg"]
    assert b["p10"][-1] <= res["middle"]["fat_kg"][-1] + 0.2 and b["p90"][-1] >= res["middle"]["fat_kg"][-1] - 0.2


def test_training_spares_lean_tissue_in_a_deficit():
    tr = [dict(groups=list(ls.MUSCLE_GROUPS), sets=30, rpe=8, minutes=0)]
    diet = ls.simulate(_plan(-600, protein_g=140))
    both = ls.simulate(_plan(-600, protein_g=140, training=tr))
    lean_lost = lambda r: 63.0 - r["ffm_kg"][-1]
    assert lean_lost(both) < 0.5 * lean_lost(diet)

"""One HTML page from study_sim results (standard library only):

    python -m rehabtwin.study_report run1.json run2.json ... [--apply apply.json ...] --out studies.html

Per study: what it tested, whether it is evidence (fresh) or the model's own source, and each reported outcome
against the twins' predicted band. The page holds no personal data unless an `apply` result for a real person is
passed; keep such pages private.
"""
from __future__ import annotations

import argparse
import html
import json

PAGE = r"""<title>Study Testing Ground</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@600;800&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: a trial registry. One record per study; each reported outcome is a row on a kg scale against the twins' band. */
:root { --bg:#f4f5f2; --panel:#ffffff; --ink:#1a1f1c; --ink-2:#4d5650; --ink-3:#808a83; --line:#d9ddd6;
  --pred:#1f6f8b; --pred-soft:#cfe3ea; --ok:#2e7d32; --bad:#c0392b; --warn:#a86b00; --zero:#a9b1aa;
  --f-display:"Archivo","Helvetica Neue",Arial,sans-serif; --f-body:"IBM Plex Sans",system-ui,sans-serif;
  --f-mono:"IBM Plex Mono",ui-monospace,Menlo,monospace; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#121513; --panel:#1b201d; --ink:#e7ebe7;
  --ink-2:#adb6af; --ink-3:#7f8a83; --line:#2d3530; --pred:#5fb3cf; --pred-soft:#1d3a45; --ok:#66bb6a; --bad:#ef6f5e;
  --warn:#e0a640; --zero:#4a544e; color-scheme:dark; } }
:root[data-theme="dark"] { --bg:#121513; --panel:#1b201d; --ink:#e7ebe7; --ink-2:#adb6af; --ink-3:#7f8a83; --line:#2d3530;
  --pred:#5fb3cf; --pred-soft:#1d3a45; --ok:#66bb6a; --bad:#ef6f5e; --warn:#e0a640; --zero:#4a544e; color-scheme:dark; }
* { box-sizing:border-box; }
body { background:var(--bg); color:var(--ink); font:14px/1.5 var(--f-body); padding-block:28px 56px;
  padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }
.wrap { max-width:1080px; margin:0 auto; display:flex; flex-direction:column; gap:22px; }
h1 { font:800 clamp(26px,3.6vw,38px) var(--f-display); margin:0; letter-spacing:-0.01em; text-wrap:balance; }
.lede { color:var(--ink-2); max-width:70ch; margin:6px 0 0; }
.summary { display:flex; flex-wrap:wrap; gap:10px 28px; font-family:var(--f-mono); font-size:12px; color:var(--ink-2); }
.summary b { display:block; font:800 24px var(--f-display); color:var(--ink); font-variant-numeric:tabular-nums; }
.legend { display:flex; flex-wrap:wrap; gap:8px 22px; font-size:12.5px; color:var(--ink-2); align-items:center; }
.legend svg { vertical-align:middle; }
.study { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:18px 20px; display:flex; flex-direction:column; gap:12px; }
.study header { display:flex; flex-wrap:wrap; justify-content:space-between; gap:8px 16px; align-items:start; }
.study h2 { font:700 19px var(--f-display); margin:0; text-wrap:balance; }
.cite { font-size:12.5px; color:var(--ink-3); margin-top:2px; }
.cite a { color:var(--pred); }
.badge { font:500 12px var(--f-body); border-radius:999px; padding:3px 10px; border:1px solid; white-space:nowrap; }
.badge.fresh { color:var(--ok); border-color:var(--ok); }
.badge.source { color:var(--warn); border-color:var(--warn); }
.meta { display:flex; flex-wrap:wrap; gap:4px 18px; font-size:12.5px; color:var(--ink-2); }
.meta b { color:var(--ink); font-weight:600; }
.chart { overflow-x:auto; }
.chart svg { display:block; width:100%; min-width:520px; height:auto; }
.chart text { font-family:var(--f-body); font-size:12px; fill:var(--ink-2); }
.chart .lbl { fill:var(--ink); font-weight:500; }
.chart .tick { font-family:var(--f-mono); font-size:10.5px; fill:var(--ink-3); }
.notes { font-size:12.5px; color:var(--ink-3); margin:0; }
.verdict { font-weight:600; }
.v-ok { fill:var(--ok); color:var(--ok); } .v-bad { fill:var(--bad); color:var(--bad); }
.panel { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:16px 20px; }
.panel h2 { font:700 17px var(--f-display); margin:0 0 6px; }
.panel p { margin:6px 0; color:var(--ink-2); max-width:78ch; }
code, pre { font-family:var(--f-mono); font-size:12.5px; }
pre { background:var(--bg); border:1px solid var(--line); border-radius:6px; padding:10px 12px; overflow-x:auto; margin:8px 0; }
table { border-collapse:collapse; font-size:13px; font-variant-numeric:tabular-nums; }
td, th { padding:4px 12px 4px 0; text-align:left; border-bottom:1px solid var(--line); }
th { font-weight:600; color:var(--ink-2); font-size:12px; }
.flag { color:var(--warn); font-size:13px; }
</style>
<div class="wrap">
  <div>
    <h1>Study testing ground</h1>
    <p class="lede">Published studies rebuilt as cohorts of digital twins and run through the lifestyle simulation. For each reported outcome, the blue bar is the range the twins predict for the group mean (10 to 90 % over the uncertain effect sizes) and the dot is what the study found, with its 95 % interval where one was reported. Each result is scored with the CRPS (continuous ranked probability score, in kg): it charges for being off and for being vague, so a wider band cannot buy a better score. The twin must beat two baselines: no change, and the 7,700 kcal per kg rule. Only pre-registered fresh studies count as evidence; studies used to build the model, or seen in an exploratory run, only show whether it reproduces them.</p>
  </div>
  <div class="summary" id="summary"></div>
  <div class="legend">
    <span><svg width="44" height="14" aria-hidden="true"><rect x="2" y="3" width="40" height="8" rx="3" style="fill:var(--pred-soft);stroke:var(--pred)"/><line x1="22" x2="22" y1="1" y2="13" style="stroke:var(--pred);stroke-width:2"/></svg> twins' prediction (median and 10-90 %)</span>
    <span><svg width="44" height="14" aria-hidden="true"><line x1="4" x2="40" y1="7" y2="7" style="stroke:var(--ink);stroke-width:1.5"/><circle cx="22" cy="7" r="4.5" style="fill:var(--ink)"/></svg> study's result (95 % CI)</span>
    <span><svg width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="6" class="v-ok"/></svg> reported result inside the 10-90 % band</span>
    <span><svg width="14" height="14" aria-hidden="true"><rect x="1" y="1" width="12" height="12" class="v-bad"/></svg> outside the band; "!" = the twin scores worse than a baseline</span>
  </div>
  <div id="studies" style="display:flex;flex-direction:column;gap:18px"></div>
  <div id="suite"></div>
  <div id="apply"></div>
  <section class="panel">
    <h2>Run a study</h2>
    <p>Write the study as a JSON spec in <code>pipeline/studies/</code> (population, arms with intake relative to each person's needs, protein, fibre, processed-food share, sleep, training week, and the reported outcomes). Write the expected result in the plan before running a fresh study. Then:</p>
    <pre>python -m rehabtwin.study_sim run studies/NAME.json --out result.json
python -m rehabtwin.study_sim apply studies/NAME.json --person person.json --out mine.json
python -m rehabtwin.study_report result*.json --apply mine.json --out studies.html</pre>
    <p>Engine: lifestyle_sim, a Tier C prototype (Hall 2011 energy model plus published modifiers). Not modelled: early water and glycogen shifts, differences between body-composition methods, adherence other than as specified.</p>
  </section>
</div>
<script>
const DATA = __DATA__;
const APPLY = __APPLY__;
const SUITE = __SUITE__;
const NAMES = { weight_kg: "Weight", fat_kg: "Fat mass", ffm_kg: "Fat-free mass" };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const ok = c => c.inside_band;
const f = x => (x >= 0 ? "+" : "") + x.toFixed(1);

function chart(cs) {
  const W = 760, rowH = 38, top = 26, left = 250, right = 120, H = top + rowH * cs.length + 8;
  let lo = 0, hi = 0;
  cs.forEach(c => { [c.reported_mean, ...c.predicted_p10_p90, ...(c.reported_ci95 || [])].forEach(v => { lo = Math.min(lo, v); hi = Math.max(hi, v); }); });
  const pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
  const x = v => left + (v - lo) / (hi - lo) * (W - left - right);
  const step = (hi - lo) > 8 ? 2 : (hi - lo) > 3 ? 1 : 0.5;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Reported against predicted changes">`;
  for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) {
    s += `<line x1="${x(t)}" x2="${x(t)}" y1="${top - 6}" y2="${H - 6}" style="stroke:${Math.abs(t) < 1e-9 ? "var(--zero)" : "var(--line)"};stroke-width:${Math.abs(t) < 1e-9 ? 1.5 : 1}"/>`;
    s += `<text class="tick" x="${x(t)}" y="${top - 10}" text-anchor="middle">${f(t)}</text>`;
  }
  s += `<text class="tick" x="${W - right + 8}" y="${top - 10}">kg change</text>`;
  cs.forEach((c, i) => {
    const y = top + i * rowH + rowH / 2;
    const [b0, b1] = c.predicted_p10_p90;
    s += `<text class="lbl" x="0" y="${y - 3}">${esc(NAMES[c.measure] || c.measure)}</text><text x="0" y="${y + 12}">${esc(c.what)}</text>`;
    s += `<rect x="${x(b0)}" y="${y - 7}" width="${Math.max(2, x(b1) - x(b0))}" height="14" rx="3" style="fill:var(--pred-soft);stroke:var(--pred)"><title>predicted ${f(c.predicted_p50)} kg (10-90 %: ${f(b0)} to ${f(b1)})</title></rect>`;
    s += `<line x1="${x(c.predicted_p50)}" x2="${x(c.predicted_p50)}" y1="${y - 9}" y2="${y + 9}" style="stroke:var(--pred);stroke-width:2.5"/>`;
    if (c.reported_ci95) s += `<line x1="${x(c.reported_ci95[0])}" x2="${x(c.reported_ci95[1])}" y1="${y}" y2="${y}" style="stroke:var(--ink);stroke-width:1.5"/>`;
    s += `<circle cx="${x(c.reported_mean)}" cy="${y}" r="5" style="fill:var(--ink);stroke:var(--panel);stroke-width:2"><title>reported ${f(c.reported_mean)} kg</title></circle>`;
    const good = c.inside_band;
    const rule = c.crps_baselines["7700 kcal/kg rule"], beat = c.crps_twin < Math.min(rule, c.crps_baselines["no change"]);
    s += good ? `<circle cx="${W - right + 14}" cy="${y}" r="6" class="v-ok"/>` : `<rect x="${W - right + 8}" y="${y - 6}" width="12" height="12" class="v-bad"/>`;
    s += `<text x="${W - right + 26}" y="${y - 1}" class="${good ? "v-ok" : "v-bad"}" style="font-weight:600">${good ? "in band" : "off"}</text>`;
    s += `<text class="tick" x="${W - right + 26}" y="${y + 12}">CRPS ${c.crps_twin.toFixed(2)} · rule ${rule.toFixed(2)}${beat ? "" : " !"}</text>`;
  });
  return s + "</svg>";
}

function render() {
  const cs = DATA.flatMap(d => d.comparisons);
  const fresh = DATA.filter(d => !d.study.used_to_build_model);
  const sum = document.getElementById("summary");
  const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
  const tw = mean(cs.map(c => c.crps_twin)), ru = mean(cs.map(c => c.crps_baselines["7700 kcal/kg rule"])), nc = mean(cs.map(c => c.crps_baselines["no change"]));
  const ev = DATA.filter(d => d.evidence_status === "preregistered").length;
  sum.innerHTML = `<span><b>${DATA.length}</b>studies</span><span><b>${ev}</b>counting as evidence</span>` +
    `<span><b>${cs.filter(ok).length}/${cs.length}</b>results inside the band</span>` +
    `<span><b>${tw.toFixed(2)}</b>twin, mean CRPS kg</span><span><b>${ru.toFixed(2)}</b>7,700 kcal rule</span><span><b>${nc.toFixed(2)}</b>no change</span>`;
  const box = document.getElementById("studies");
  DATA.forEach(d => {
    const st = d.study, el = document.createElement("article"); el.className = "study";
    const freshB = d.evidence_status === "preregistered";
    const sm = d.summary || {};
    el.innerHTML = `<header><div><h2>${esc(st.title)}</h2><div class="cite">${esc(st.citation)} · <a href="${esc(st.url)}" target="_blank" rel="noopener">source</a></div></div>
      <span class="badge ${freshB ? "fresh" : "source"}">${freshB ? "Pre-registered: evidence" : (d.evidence_status === "seen" ? "Seen before pre-registration" : "Used to build the model")}</span></header>
      <div class="meta"><span><b>${esc(st.design)}</b>, ${st.duration_days} days</span><span><b>${d.population.n}</b> people, ${Math.round(100 * (d.population.female_share || 0))} % women</span>
      <span>arms: ${d.arms.map(esc).join(" · ")}</span><span>${d.virtual_people_per_arm} twins per arm × ${d.worlds} worlds</span></div>
      <div class="meta"><span>Score (mean CRPS, kg, lower is better): <b>twin ${(sm.mean_crps_twin_kg ?? 0).toFixed(2)}</b></span>
      <span>7,700 kcal rule ${(sm["mean_crps_7700 kcal/kg rule_kg"] ?? 0).toFixed(2)}</span><span>no change ${(sm["mean_crps_no change_kg"] ?? 0).toFixed(2)}</span>
      <span>twin better than the rule on ${sm["outcomes_twin_beats_7700 kcal/kg rule"]} of ${sm.outcomes} results</span></div>
      <div class="chart">${chart(d.comparisons)}</div>
      <details><summary class="notes" style="cursor:pointer">Assumptions this spec adds (${(d.assumptions || []).length})</summary><ul class="notes">${(d.assumptions || []).map(a => `<li>${esc(a)}</li>`).join("")}</ul></details>
      <p class="notes">Numbers: ${esc(st.numbers_source || "")}${d.notes ? " · " + esc(d.notes) : ""}</p>`;
    box.append(el);
  });
  if (SUITE) {
    const el = document.getElementById("suite"); el.className = "panel";
    const ids = SUITE.studies;
    const base = SUITE.variants[0].per_study_crps;
    let rows = SUITE.variants.map((v, i) => `<tr><td>${esc(v.variant)}</td><td>${v.mean_crps_kg.toFixed(2)}${i ? ` <span style="color:var(--ink-3)">(${v.crps_change >= 0 ? "+" : ""}${Math.round(100 * v.crps_change)} %)</span>` : ""}</td>` +
      ids.map(k => { const x = v.per_study_crps[k], ch = i ? x / base[k] - 1 : 0; return `<td>${x.toFixed(2)}${i ? ` <span style="color:${ch >= 0.25 ? "var(--ok)" : ch < 0 ? "var(--bad)" : "var(--ink-3)"}">${ch >= 0 ? "+" : ""}${Math.round(100 * ch)} %</span>` : ""}</td>`; }).join("") +
      `<td>${i ? (v.caught ? '<span class="v-ok" style="font-weight:600">caught</span>' : '<span class="v-bad" style="font-weight:600">missed</span>') : ""}</td></tr>`).join("");
    el.innerHTML = `<h2>Does the referee notice a broken model?</h2>
      <p>Known defects planted in the simulator, run on the same studies with the same seeds. Rule, set before the run: a defect is caught if the pooled mean CRPS rises by 10 % or more. ${SUITE.caught} of ${SUITE.planted} caught. Per-study changes in green rise by 25 % or more; red means the broken model scores <em>better</em> on that study, a sign the model is far off there.</p>
      <div style="overflow-x:auto"><table><tr><th>Model</th><th>Pooled CRPS</th>${ids.map(k => `<th>${esc(k)}</th>`).join("")}<th></th></tr>${rows}</table></div>
      <p>The reversed protein effect changes nothing: in every one of these studies the deficit is large enough to switch the protein term off, so no study can see it. A study set must exercise each part of the model before its score says anything about that part.</p>`;
  }
  const ap = document.getElementById("apply");
  APPLY.forEach(a => {
    const p = a.person, el = document.createElement("section"); el.className = "panel";
    let rows = "";
    Object.entries(a.predicted_change).forEach(([arm, v]) => {
      rows += `<tr><td>${esc(arm)}</td>` + ["weight_kg", "fat_kg", "ffm_kg"].map(k => `<td>${f(v[k].p50)} <span style="color:var(--ink-3)">(${f(v[k].p10)} to ${f(v[k].p90)})</span></td>`).join("") + "</tr>";
    });
    el.innerHTML = `<h2>One twin: ${esc(a.label || "example person")} in ${esc(a.study)}</h2>
      <p>${p.sex === "f" ? "Woman" : "Man"}, ${Math.round(p.age)} years, ${Math.round(p.height_cm)} cm, ${p.weight_kg.toFixed(0)} kg. Predicted change by the end of the study, median and 10-90 %:</p>
      <div style="overflow-x:auto"><table><tr><th>Arm</th><th>Weight</th><th>Fat mass</th><th>Fat-free mass</th></tr>${rows}</table></div>
      ${a.outside_study_population.length ? `<p class="flag">Outside the study's population: ${a.outside_study_population.map(esc).join("; ")}. The study says little about this person.</p>` : ""}
      <p>${esc(a.caveat)}</p>`;
    ap.append(el);
  });
}
render();
</script>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("results", nargs="+")
    ap.add_argument("--apply", nargs="*", default=[], help="apply results (one twin); label with --apply-label")
    ap.add_argument("--apply-label", default="example person (not a real participant)")
    ap.add_argument("--spec-dir", help="folder of the study specs, to show their notes")
    ap.add_argument("--suite", help="study_sim suite result (planted defects)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    data = [json.load(open(p)) for p in a.results]
    if a.spec_dir:
        import os
        for d in data:
            p = os.path.join(a.spec_dir, f'{d["study"]["id"]}.json')
            if os.path.exists(p):
                d["notes"] = json.load(open(p)).get("notes")
    applies = [dict(json.load(open(p)), label=a.apply_label) for p in a.apply]
    page = PAGE.replace("__DATA__", json.dumps(data).replace("</", "<\\/")).replace(
        "__APPLY__", json.dumps(applies).replace("</", "<\\/")).replace(
        "__SUITE__", json.dumps(json.load(open(a.suite)) if a.suite else None).replace("</", "<\\/"))
    open(a.out, "w").write(page)
    print(a.out, html.escape(f"{len(data)} studies"))


if __name__ == "__main__":
    main()

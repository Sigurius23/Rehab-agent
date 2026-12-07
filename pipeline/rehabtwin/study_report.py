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
    <p class="lede">Published studies rebuilt as cohorts of digital twins and run through the lifestyle simulation. For each reported outcome, the blue bar is the range the twins predict for the group mean (10 to 90 % over the uncertain effect sizes) and the dot is what the study found, with its 95 % interval where one was reported. Studies used to build the model can only show whether it reproduces its sources; fresh studies are evidence.</p>
  </div>
  <div class="summary" id="summary"></div>
  <div class="legend">
    <span><svg width="44" height="14" aria-hidden="true"><rect x="2" y="3" width="40" height="8" rx="3" style="fill:var(--pred-soft);stroke:var(--pred)"/><line x1="22" x2="22" y1="1" y2="13" style="stroke:var(--pred);stroke-width:2"/></svg> twins' prediction (median and 10-90 %)</span>
    <span><svg width="44" height="14" aria-hidden="true"><line x1="4" x2="40" y1="7" y2="7" style="stroke:var(--ink);stroke-width:1.5"/><circle cx="22" cy="7" r="4.5" style="fill:var(--ink)"/></svg> study's result (95 % CI)</span>
    <span><svg width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="6" class="v-ok"/></svg> consistent or inside the band</span>
    <span><svg width="14" height="14" aria-hidden="true"><rect x="1" y="1" width="12" height="12" class="v-bad"/></svg> not consistent</span>
  </div>
  <div id="studies" style="display:flex;flex-direction:column;gap:18px"></div>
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
const NAMES = { weight_kg: "Weight", fat_kg: "Fat mass", ffm_kg: "Fat-free mass" };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const ok = v => v === "consistent" || v === "inside predicted band";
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
    const good = ok(c.verdict);
    s += good ? `<circle cx="${W - right + 14}" cy="${y}" r="6" class="v-ok"/>` : `<rect x="${W - right + 8}" y="${y - 6}" width="12" height="12" class="v-bad"/>`;
    s += `<text x="${W - right + 26}" y="${y - 1}" class="${good ? "v-ok" : "v-bad"}" style="font-weight:600">${good ? "consistent" : "off"}</text>`;
    s += `<text class="tick" x="${W - right + 26}" y="${y + 12}">${f(c.reported_mean)} vs ${f(c.predicted_p50)}</text>`;
  });
  return s + "</svg>";
}

function render() {
  const cs = DATA.flatMap(d => d.comparisons);
  const fresh = DATA.filter(d => !d.study.used_to_build_model);
  const sum = document.getElementById("summary");
  sum.innerHTML = `<span><b>${DATA.length}</b>studies</span><span><b>${fresh.length}</b>fresh</span>` +
    `<span><b>${cs.length}</b>reported outcomes</span><span><b>${cs.filter(c => ok(c.verdict)).length}</b>reproduced</span>`;
  const box = document.getElementById("studies");
  DATA.forEach(d => {
    const st = d.study, el = document.createElement("article"); el.className = "study";
    const freshB = !st.used_to_build_model;
    el.innerHTML = `<header><div><h2>${esc(st.title)}</h2><div class="cite">${esc(st.citation)} · <a href="${esc(st.url)}" target="_blank" rel="noopener">source</a></div></div>
      <span class="badge ${freshB ? "fresh" : "source"}">${freshB ? "Fresh: evidence about the model" : "Used to build the model"}</span></header>
      <div class="meta"><span><b>${esc(st.design)}</b>, ${st.duration_days} days</span><span><b>${d.population.n}</b> people, ${Math.round(100 * (d.population.female_share || 0))} % women</span>
      <span>arms: ${d.arms.map(esc).join(" · ")}</span><span>${d.virtual_people_per_arm} twins per arm × ${d.worlds} worlds</span></div>
      <div class="chart">${chart(d.comparisons)}</div>
      <p class="notes">Numbers: ${esc(st.numbers_source || "")}${d.notes ? " · " + esc(d.notes) : ""}</p>`;
    box.append(el);
  });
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
        "__APPLY__", json.dumps(applies).replace("</", "<\\/"))
    open(a.out, "w").write(page)
    print(a.out, html.escape(f"{len(data)} studies"))


if __name__ == "__main__":
    main()

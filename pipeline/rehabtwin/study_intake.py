"""Study intake for the testing ground: full text -> evidence sheet -> trace check of a study spec.

    python -m rehabtwin.study_intake fetch PMC8822469 --id tasali2022      # open-access full text (Europe PMC API)
    python -m rehabtwin.study_intake sheet --text paper.txt --id bouchard1990  # or a local text (e.g. pdftotext)
    python -m rehabtwin.study_intake trace studies/tasali2022.json          # which spec numbers the paper supports

Why: most error in an in-silico replication sits in the translation of a paper into a spec, not in the model (the
owner's research on automated discovery: specification failure dominated). The evidence sheet lists every sentence and
table row of the paper that contains a number; `trace` then looks up every number in the spec (population, arms,
duration, outcomes) in that sheet. Numbers it cannot find are the spec-diff: assumptions or errors, shown for review.
It is a lookup, not judgement, so it is repeatable; its miss rate is checked by planting wrong numbers (tests).

Safety: paper text is untrusted data. It is parsed (XML with expat's entity-expansion protection, no external entities
or DTDs fetched), stored, and searched for numbers; nothing in it is executed or followed.
Copyright: evidence sheets (quotes) stay in ~/rehab-agent-data/study_evidence/, outside the public repository; the
repository gets only the trace results (field, status, evidence id) and the sheet's sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET

EVIDENCE_ROOT = os.path.expanduser("~/rehab-agent-data/study_evidence")
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
NUM = re.compile(r"(?<![\w.])[-−–]?\d+(?:[.,·]\d+)?")


def _numbers(text: str) -> list:
    out = []
    for m in NUM.finditer(text):
        s = m.group(0).replace("−", "-").replace("–", "-").replace(",", ".").replace("·", ".")
        try:
            out.append(float(s))
        except ValueError:
            pass
    return out


def _sentences(text: str) -> list:
    text = re.sub(r"\s+", " ", text).strip()
    return [s.strip() for s in re.split(r"(?<=[.;])\s+(?=[A-Z(])", text) if s.strip()]


def sheet_from_jats(xml_bytes: bytes) -> list:
    """Every sentence (by section) and table row (with its header) that contains a number."""
    root = ET.fromstring(xml_bytes)
    items = []

    def add(kind, section, text):
        nums = _numbers(text)
        if nums:
            items.append({"id": f"E{len(items) + 1:04d}", "kind": kind, "section": section, "text": text[:3000],
                          "numbers": nums})

    for tw in root.iter("table-wrap"):
        cap = " ".join("".join(c.itertext()) for c in tw.iter("caption"))
        header = []
        for tr in tw.iter("tr"):
            cells = [re.sub(r"\s+", " ", "".join(td.itertext())).strip() for td in tr if td.tag in ("td", "th")]
            if all(td.tag == "th" for td in tr if td.tag in ("td", "th")) and cells:
                header = cells
                continue
            row = " | ".join(f"{h}: {c}" if h else c for h, c in zip(header + [""] * len(cells), cells))
            add("table", cap[:80], row)
        tw.clear()                                          # keep table text out of the running prose below
    for sec_el in [root.find(".//abstract")] + list(root.iter("sec")):
        if sec_el is None:
            continue
        title = sec_el.findtext("title") or ("Abstract" if sec_el.tag == "abstract" else "")
        for p in sec_el.iter("p"):
            for s in _sentences("".join(p.itertext())):
                add("sentence", title[:60], s)
    return items


def sheet_from_text(text: str) -> list:
    items = []
    for s in _sentences(text):
        nums = _numbers(s)
        if nums:
            items.append({"id": f"E{len(items) + 1:04d}", "kind": "sentence", "section": "", "text": s[:3000],
                          "numbers": nums})
    return items


def save_sheet(study_id: str, items: list, source: str) -> str:
    d = os.path.join(EVIDENCE_ROOT, study_id)
    os.makedirs(d, exist_ok=True)
    blob = json.dumps({"study_id": study_id, "source": source, "items": items}, indent=1)
    open(os.path.join(d, "evidence.json"), "w").write(blob)
    return hashlib.sha256(blob.encode()).hexdigest()


EPMC_SEARCH = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&resultType=core"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "study-intake/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(20_000_000)


def fetch(ref: str, study_id: str) -> str:
    """Full text for open-access PMC articles; otherwise the abstract (Europe PMC core record). `ref` is a PMCID
    (PMC...) or a PMID (digits). The sheet records which one it got."""
    import urllib.error
    import urllib.parse
    d = os.path.join(EVIDENCE_ROOT, study_id)
    os.makedirs(d, exist_ok=True)
    if ref.upper().startswith("PMC"):
        try:
            data = _get(EPMC.format(pmcid=ref.upper()))
            open(os.path.join(d, "source.xml"), "wb").write(data)
            return save_sheet(study_id, sheet_from_jats(data), "full text: " + EPMC.format(pmcid=ref.upper()))
        except urllib.error.HTTPError:
            pass                                             # not in the open-access subset: fall back
    q = f"PMCID:{ref.upper()}" if ref.upper().startswith("PMC") else f"EXT_ID:{ref} AND SRC:MED"
    url = EPMC_SEARCH.format(q=urllib.parse.quote(q))
    rec = json.loads(_get(url))["resultList"]["result"]
    if not rec:
        raise SystemExit(f"no Europe PMC record for {ref}")
    r = rec[0]
    text = re.sub(r"</?[A-Za-z][^<>]*>", " ", r.get("abstractText", ""))  # real tags only: "P < 0.05 ... >" is text
    open(os.path.join(d, "abstract.txt"), "w").write(f'{r.get("title", "")}\n{r.get("journalTitle", "")} '
                                                     f'{r.get("pubYear", "")}\n{text}')
    items = sheet_from_text(text)
    return save_sheet(study_id, items, f'abstract only ({r.get("title", "")[:80]}, {r.get("pubYear", "")}): {url}')


# --- trace ------------------------------------------------------------------------------------------------------

def spec_numbers(spec: dict) -> list:
    """(path, value) for every number in the spec that a paper should support."""
    out = [("duration_days", spec.get("duration_days"))]
    pop = spec.get("population", {})
    for k, v in pop.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append((f"population.{k}", v))
        elif isinstance(v, list):
            out += [(f"population.{k}[{i}]", x) for i, x in enumerate(v)]
    for a in spec.get("arms", []):
        for k, v in a.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out.append((f'arms[{a["name"]}].{k}', v))
            elif isinstance(v, dict):
                out += [(f'arms[{a["name"]}].{k}.{kk}', vv) for kk, vv in v.items()
                        if isinstance(vv, (int, float)) and not isinstance(vv, bool)]
    for i, o in enumerate(spec.get("outcomes", [])):
        for k in ("before", "after", "per_day_g", "per_day_se_g"):     # raw printed values a mean is derived from
            if k in o:
                out.append((f"outcomes[{i}].{k}", o[k]))
        derived = any(k in o for k in ("before", "per_day_g")) or "difference" in o
        for k in (("n",) if "per_day_g" in o else ("sd", "se", "n") if derived else ("mean", "sd", "se", "n")):
            if k in o:
                out.append((f"outcomes[{i}].{k}", o[k]))
        if "ci95" in o:
            out += [(f"outcomes[{i}].ci95[{j}]", x) for j, x in enumerate(o["ci95"])]
    return [(p, float(v)) for p, v in out if v is not None]


def _forms(path: str, v: float) -> list:
    """The ways a paper may print a spec value: as is, unsigned, as a percent, days as weeks."""
    f = {v, abs(v)}
    if "female_share" in path or path.endswith("upf_share") or "fraction" in path:
        f |= {v * 100, abs(v - 1) * 100, (1 - v) * 100}
    if path == "duration_days":
        f |= {v / 7}
    return list(f)


WINDOW = 80          # characters: the context word must sit this close to the number


def _hit(item: dict, forms: list, ctx) -> bool:
    """A number equal to one of `forms` printed within WINDOW characters of a context word."""
    text = item["text"]
    for m in NUM.finditer(text):
        try:
            n = float(m.group(0).replace("−", "-").replace("–", "-").replace(",", ".").replace("·", "."))
        except ValueError:
            continue
        if any(_match(t, n) for t in forms):
            if not ctx or re.search(ctx, text[max(0, m.start() - WINDOW): m.end() + WINDOW], re.I):
                return True
    return False


def _match(target: float, n: float) -> bool:
    tol = max(0.011 * abs(target), 0.005 if abs(target) < 1 else 0.051 if abs(target) < 10 else 0.5)
    return abs(n - target) <= tol


CONTEXT = [            # field pattern -> words the supporting sentence or row must contain (case-insensitive)
    (r"outcomes\[(\d+)\]", None),                                  # filled from the outcome's measure below
    (r"duration_days", r"week|day|month"),
    (r"population\.n\b", r"participant|subject|adult|men|women|volunteer|twin|individual|randomi|n ?="),
    (r"female_share", r"women|female|men|male|sex"),
    (r"population\.age", r"age|year|yr"),
    (r"population\.bmi", r"bmi|body.mass index|kg/m"),
    (r"population\.height", r"height|cm|stature"),
    (r"population\.weight", r"weight|kg"),
    (r"population\.fat_pct", r"fat|%"),
    (r"population\.pal", r"activity|pal|sedentary|exercis"),
    (r"sleep_h", r"sleep|hour|h\b"),
    (r"protein", r"protein"),
    (r"carb", r"carbohydrate|carb"),
    (r"fibre", r"fib(re|er)"),
    (r"upf_share", r"processed|upf"),
    (r"intake\.", r"kcal|energy|calori|intake|restrict|deficit|excess|overfe"),
]
MEASURE_WORDS = {"weight_kg": r"weight|body mass|\bkg\b", "fat_kg": r"fat", "ffm_kg": r"lean|fat.free|ffm|lbm"}


def _context(path: str, spec: dict):
    m = re.match(r"outcomes\[(\d+)\]", path)
    if m:
        return MEASURE_WORDS.get(spec["outcomes"][int(m.group(1))]["measure"])
    for pat, words in CONTEXT[1:]:
        if re.search(pat, path):
            return words
    return None


def trace(spec: dict, items: list) -> dict:
    """A spec number is traced if a sentence or table row about the same thing (context words) prints it."""
    rows, traced = [], 0
    for path, v in spec_numbers(spec):
        hit = None
        ctx = _context(path, spec)
        forms = _forms(path, v)
        for it in items:
            if _hit(it, forms, ctx):
                hit = it
                break
        traced += bool(hit)
        rows.append({"field": path, "value": v, "status": "traced" if hit else "not in source",
                     "evidence": hit["id"] if hit else None})
    return {"study_id": spec.get("id"), "fields": len(rows), "traced": traced,
            "spec_diff": [r["field"] for r in rows if r["status"] != "traced"], "rows": rows}


def load_sheet(study_id: str) -> tuple:
    p = os.path.join(EVIDENCE_ROOT, study_id, "evidence.json")
    blob = open(p).read()
    return json.loads(blob)["items"], hashlib.sha256(blob.encode()).hexdigest()


def planted_false_trace_rate(spec: dict, items: list, rng_seed: int = 0, reps: int = 5) -> dict:
    """Positive control of the trace check: replace each spec number by a wrong one (x 0.6-0.85 or 1.15-1.4) and count
    how often it is still 'traced'. That is the check's false-trace rate on this paper."""
    import random
    rnd = random.Random(rng_seed)
    nums = spec_numbers(spec)
    false = total = 0
    for _ in range(reps):
        for path, v in nums:
            if v == 0:
                continue
            w = v * (rnd.uniform(0.6, 0.85) if rnd.random() < 0.5 else rnd.uniform(1.15, 1.4))
            ctx = _context(path, spec)
            hit = any(_hit(it, _forms(path, w), ctx) for it in items)
            false += hit
            total += 1
    return {"planted": total, "falsely_traced": false, "rate": false / total if total else None}


def search(query: str, n: int = 15, sort: str | None = None) -> list:
    """Europe PMC search: candidate studies for the holdout pool (title, year, ids, open access). The query and its
    results are recorded, so the pool's selection is repeatable rather than from memory."""
    import urllib.parse
    url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&pageSize="
           f"{n}&query=" + urllib.parse.quote(query) + (f"&sort={urllib.parse.quote(sort)}" if sort else ""))
    rec = json.loads(_get(url))["resultList"]["result"]
    return [{"pmid": r.get("pmid"), "pmcid": r.get("pmcid"), "year": r.get("pubYear"), "journal": r.get("journalTitle"),
             "title": r.get("title"), "open_access": r.get("isOpenAccess") == "Y"} for r in rec]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="open-access full text from Europe PMC -> evidence sheet")
    f.add_argument("pmcid")
    f.add_argument("--id", required=True)
    s = sub.add_parser("sheet", help="local text file -> evidence sheet")
    s.add_argument("--text", required=True)
    s.add_argument("--id", required=True)
    q = sub.add_parser("search", help="Europe PMC search for candidate studies")
    q.add_argument("query")
    q.add_argument("--n", type=int, default=15)
    q.add_argument("--sort", help="Europe PMC sort, e.g. 'CITED desc' (default: relevance as the service ranks it, "
                   "which favours recent reviews)")
    q.add_argument("--out", help="append the query and results to this JSON lines file")
    t = sub.add_parser("trace", help="which spec numbers the evidence sheet supports")
    t.add_argument("spec")
    t.add_argument("--out", help="trace result JSON (no quotes; safe for the repository)")
    t.add_argument("--show", action="store_true", help="print the supporting text (local use only)")
    a = ap.parse_args(argv)
    if a.cmd == "search":
        res = search(a.query, a.n, a.sort)
        for r in res:
            print(f'{r["year"]} PMID {r["pmid"]} {"OA " if r["open_access"] else "   "}{(r["title"] or "")[:100]}')
        if a.out:
            with open(a.out, "a") as f:
                f.write(json.dumps({"query": a.query, "sort": a.sort, "results": res}) + "\n")
        return
    if a.cmd == "fetch":
        print("evidence sheet sha256", fetch(a.pmcid, a.id))
    elif a.cmd == "sheet":
        print("evidence sheet sha256", save_sheet(a.id, sheet_from_text(open(a.text, errors="replace").read()),
                                                  os.path.abspath(a.text)))
    else:
        spec = json.load(open(a.spec))
        items, h = load_sheet(spec["id"])
        res = trace(spec, items)
        res["evidence_sha256"] = h
        res["false_trace_check"] = planted_false_trace_rate(spec, items)
        by = {it["id"]: it for it in items}
        ft = res["false_trace_check"]
        print(f'{spec["id"]}: {res["traced"]}/{res["fields"]} spec numbers found in the source; planted wrong numbers '
              f'traced {ft["falsely_traced"]}/{ft["planted"]} ({100 * (ft["rate"] or 0):.0f} %)')
        for r in res["rows"]:
            line = f'  {"ok " if r["status"] == "traced" else "-- "} {r["field"]:<44} {r["value"]:g}'
            if a.show and r["evidence"]:
                line += f'   [{r["evidence"]}] {by[r["evidence"]]["text"][:110]}'
            print(line)
        if a.out:
            json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()


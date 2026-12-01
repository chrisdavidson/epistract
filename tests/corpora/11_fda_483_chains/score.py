"""Score a built fda-483 graph + claims layer against the blind gold labels.

Usage:
    python tests/corpora/11_fda_483_chains/score.py [output_dir] [--json score.json]

Gold labels (gold/<chain>.json) were written from the source text alone, without
the domain's SKILL.md or any extraction (see gold/SCHEMA.md).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("fda483_epistemic", HERE.parents[2] / "domains" / "fda-483" / "epistemic.py")
ep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ep)


def norm(s: str) -> str:
    s = re.sub(r"\b(system|systems)\b", "", str(s).lower())
    return re.sub(r"[^a-z0-9]+", " ", s.replace("&", "and")).strip()


def file_to_doc_id(fname: str) -> str:
    stem = Path(fname).stem.lower()
    return re.sub(r"[^a-z0-9]+", "_", stem).strip("_")


def obs_key(fei: str, d: str, n: int | str) -> str:
    return f"FEI{fei}/{d}/OBS{n}"


def load_graph(out: Path):
    g = json.loads((out / "graph_data.json").read_text())
    claims = json.loads((out / "claims_layer.json").read_text())
    nodes = g["nodes"]
    by_id = {n["id"]: n for n in nodes}
    by_name = {}
    for n in nodes:
        if n.get("entity_type") == "OBSERVATION":
            k = ep.parse_obs_key(n["name"])
            if k:
                by_name[obs_key(k["fei"], k["date"].isoformat(), k["number"])] = n
    out_links = defaultdict(lambda: defaultdict(set))  # src -> rel -> {target names}
    in_links = defaultdict(lambda: defaultdict(set))   # tgt -> rel -> {source ids}
    for lk in g["links"]:
        s, t, r = lk["source"], lk["target"], lk.get("relation_type")
        out_links[s][r].add(by_id.get(t, {}).get("name", t))
        in_links[t][r].add(s)
    return g, claims, by_id, by_name, out_links, in_links


def score(out: Path) -> dict:
    g, claims, by_id, by_name, out_links, in_links = load_graph(out)
    findings = (claims.get("super_domain") or {}).get("custom_findings") or {}
    report: dict = {"chains": {}, "totals": defaultdict(int), "misses": []}
    T = report["totals"]

    for gold_path in sorted((HERE / "gold").glob("*.json")):
        gold = json.loads(gold_path.read_text())
        fei = str(gold["fei"])
        chain = gold["chain"]
        C = defaultdict(int)
        miss = report["misses"]
        form_dates = {}

        for doc in gold["documents"]:
            dtype = doc["doc_type"]
            if dtype in ("483", "Amended 483"):
                d = doc["letter_or_issue_date"]
                already = d in form_dates.values()
                form_dates[doc["file"]] = d
                if already:
                    continue  # an amendment restating an inspection already scored
                gold_ns = {int(o["n"]) for o in doc["observations"]}
                graph_ns = {int(k.rsplit("OBS", 1)[1]) for k in by_name if k.startswith(f"FEI{fei}/{d}/")}
                C["obs_gold"] += len(gold_ns)
                C["obs_found"] += len(gold_ns & graph_ns)
                C["obs_extra"] += len(graph_ns - gold_ns)
                for n in sorted(gold_ns - graph_ns):
                    miss.append(f"{chain}: missing observation {obs_key(fei, d, n)}")
                for n in sorted(graph_ns - gold_ns):
                    miss.append(f"{chain}: extra observation {obs_key(fei, d, n)}")
                for o in doc["observations"]:
                    node = by_name.get(obs_key(fei, d, o["n"]))
                    if not node:
                        continue
                    links = out_links[node["id"]]
                    qs = {norm(x) for x in links.get("FALLS_UNDER", ())}
                    C["qs_gold"] += 1
                    if norm(o["quality_system"]) in qs:
                        C["qs_match"] += 1
                    else:
                        miss.append(f"{chain}: {node['name']} quality system {sorted(links.get('FALLS_UNDER', ()))} vs gold {o['quality_system']}")
                    themes = {norm(x) for x in links.get("EXHIBITS_THEME", ())}
                    gthemes = {norm(x) for x in o.get("themes", [])}
                    C["theme_gold"] += len(gthemes)
                    C["theme_pred"] += len(themes)
                    C["theme_tp"] += len(gthemes & themes)
                    if gthemes and not gthemes & themes:
                        miss.append(f"{chain}: {node['name']} themes {sorted(links.get('EXHIBITS_THEME', ()))} share none with gold {o['themes']}")

        for doc in gold["documents"]:
            if doc["doc_type"] == "483 Response":
                resp_id = file_to_doc_id(doc["file"])
                # The response answers the latest 483 on or before its filename date.
                rdate = re.search(r"_(\d{4}-\d{2}-\d{2})_", doc["file"]).group(1)
                form_d = max(d for d in form_dates.values() if d <= rdate)
                cov = [f for f in findings.get("response_coverage", []) if f.get("response_document") == resp_id]
                by_obs = defaultdict(set)
                for f in cov:
                    by_obs[f["observation"]].add(f["type"])
                for r in doc["responses"]:
                    key = obs_key(fei, form_d, r["obs_n"])
                    node = by_name.get(key)
                    types = by_obs.get(key, set())
                    C["resp_gold"] += 1
                    disputed = bool(node) and bool(in_links[node["id"]].get("DISPUTES"))
                    # "Addressed" = answered: a corrective action, or a reasoned dispute.
                    addressed = bool(node) and (bool(in_links[node["id"]].get("ADDRESSES")) or disputed)
                    gold_disp = r.get("disputed") or r.get("partially_disputed")
                    if r["addressed"] == addressed:
                        C["resp_addressed_match"] += 1
                    else:
                        miss.append(f"{chain}: {key} addressed graph={addressed} gold={r['addressed']}")
                    if bool(gold_disp) == disputed:
                        C["resp_disputed_match"] += 1
                    else:
                        miss.append(f"{chain}: {key} disputed graph={disputed} gold={gold_disp}")
                    if bool(r.get("retraining_only")) == ("retraining_only" in types):
                        C["resp_retraining_match"] += 1
                    else:
                        miss.append(f"{chain}: {key} retraining_only rule={'retraining_only' in types} gold={r.get('retraining_only')}")
                    has_actions = bool(node) and bool(in_links[node["id"]].get("ADDRESSES"))
                    if bool(r.get("retrospective_review")) == ("no_retrospective_review" not in types and has_actions):
                        C["resp_retro_match"] += 1
                    else:
                        miss.append(f"{chain}: {key} retrospective review rule={'no_retrospective_review' not in types} gold={r.get('retrospective_review')}")
                for t in gold.get("response_timeliness", []):
                    if t["response_file"] != doc["file"]:
                        continue
                    rule = [f for f in findings.get("response_timeliness", []) if f.get("response_document") == resp_id]
                    C["timeliness_gold"] += 1
                    got = rule[0].get("business_days") if rule else None
                    if got is not None and abs(int(got) - int(t["business_days"])) <= 0:
                        C["timeliness_match"] += 1
                    else:
                        miss.append(f"{chain}: timeliness rule={got} gold={t['business_days']} ({t.get('note', '')})")

            if doc["doc_type"] == "EIR":
                eir_id = file_to_doc_id(doc["file"])
                form_d = sorted(form_dates.values())[-1] if form_dates else None
                for n in doc.get("eir", {}).get("observations_discussed", []):
                    node = by_name.get(obs_key(fei, form_d, n))
                    C["eir_obs_gold"] += 1
                    if node and eir_id in node.get("source_documents", []):
                        C["eir_obs_linked"] += 1
                    else:
                        miss.append(f"{chain}: EIR does not reach {obs_key(fei, form_d, n)}")

        rep = [f for f in findings.get("repeat_observations", []) if f.get("fei") == fei]
        for r in gold.get("repeat_findings", []):
            keys = set()
            for occ in r["occurrences"]:
                d = form_dates.get(occ["file"])
                if d:
                    keys.add(obs_key(fei, d, occ["obs_n"]))
            strong = r.get("strength") == "same specific failure"
            C["repeat_gold"] += 1
            C["repeat_gold_strong"] += strong
            hit = any(len(keys & set(f.get("observations", []))) >= 2 for f in rep)
            if hit:
                C["repeat_found"] += 1
                C["repeat_found_strong"] += strong
            else:
                miss.append(f"{chain}: repeat not found: {r['theme']} {sorted(keys)}")
        gold_pairs = set()
        for r in gold.get("repeat_findings", []):
            ks = [obs_key(fei, form_dates.get(o["file"], "?"), o["obs_n"]) for o in r["occurrences"]]
            gold_pairs |= {frozenset((a, b)) for a in ks for b in ks if a < b}
        unconfirmed = 0
        for f in rep:
            obs = f.get("observations", [])
            pairs = {frozenset((a, b)) for a in obs for b in obs if a < b and a.split("/")[1] != b.split("/")[1]}
            if pairs and not pairs & gold_pairs:
                unconfirmed += 1
        C["repeat_rule_findings"] += len(rep)
        C["repeat_rule_unconfirmed"] += unconfirmed

        ests = [n for n in g["nodes"] if n.get("entity_type") == "ESTABLISHMENT" and fei in json.dumps(n.get("attributes", {}))]
        C["establishment_nodes"] = len(ests)
        if len(ests) != 1:
            miss.append(f"{chain}: {len(ests)} ESTABLISHMENT nodes for FEI {fei}: {[e['name'] for e in ests]}")
        report["chains"][chain] = dict(C)
        for k, v in C.items():
            if k != "establishment_nodes":
                T[k] += v

    # Cross-site: a theme the blind readers marked as a repeat finding at *each*
    # of two sister sites is an independent expectation for a "recurring"
    # cross-site finding. (Gold readers list only repeats they would defend,
    # so recurring clusters outside this set are "not confirmed", not wrong.)
    golds = {str(json.loads(p.read_text())["fei"]): json.loads(p.read_text())
             for p in (HERE / "gold").glob("*.json")}
    repeat_themes = {fei: {norm(r["theme"]) for r in g.get("repeat_findings", [])} for fei, g in golds.items()}
    cross = findings.get("cross_site_pattern", [])
    expected: set[str] = set()
    recurring = [f for f in cross if f.get("strength") == "recurring"]
    for f in cross:
        sites = [s for s in f.get("sites", []) if s in repeat_themes]
        if len(sites) >= 2:
            expected |= set.intersection(*(repeat_themes[s] for s in sites))
    found = set()
    confirmed = 0
    for f in recurring:
        themes = {norm(t) for t in f.get("themes", [])}
        if themes & expected:
            confirmed += 1
            found |= themes & expected
        else:
            report["misses"].append(f"cross-site recurring, not in gold repeats at both sites: {' / '.join(f['labels'])}")
    for t in sorted(expected - found):
        report["misses"].append(f"cross-site: gold repeat at both sites not reported as recurring: {t}")
    T["cross_expected"] = len(expected)
    T["cross_expected_found"] = len(found)
    T["cross_recurring"] = len(recurring)
    T["cross_recurring_confirmed"] = confirmed
    T["cross_procedure"] = sum(1 for f in cross if f.get("strength") == "shared_procedure")
    T["cross_total"] = len(cross)

    statuses = claims.get("epistemic_status_counts", {})
    T["negative_status"] = statuses.get("negative", 0)
    rel = [lk for lk in g["links"] if lk.get("relation_type") not in ("MENTIONED_IN",)]
    T["typed_relations"] = len(rel)
    T["fallback_relations"] = sum(lk.get("relation_type") == "ASSOCIATED_WITH" for lk in rel)
    firms = [n["name"] for n in g["nodes"] if n.get("entity_type") == "FIRM"]
    report["firm_nodes"] = firms
    report["statuses"] = statuses
    report["totals"] = dict(T)
    return report


def ratio(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "n/a"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("output", nargs="?", default=str(HERE / "output"))
    ap.add_argument("--json")
    a = ap.parse_args()
    r = score(Path(a.output))
    T = defaultdict(int, r["totals"])
    print("Observation recall      ", ratio(T["obs_found"], T["obs_gold"]), f"(+{T['obs_extra']} extra)")
    print("Quality system match    ", ratio(T["qs_match"], T["qs_gold"]))
    tp, gp, pp = T["theme_tp"], T["theme_gold"], T["theme_pred"]
    print("Theme recall / precision", ratio(tp, gp), "/", ratio(tp, pp))
    print("Response addressed      ", ratio(T["resp_addressed_match"], T["resp_gold"]))
    print("Response disputed       ", ratio(T["resp_disputed_match"], T["resp_gold"]))
    print("Response retraining-only", ratio(T["resp_retraining_match"], T["resp_gold"]))
    print("Response retrospective  ", ratio(T["resp_retro_match"], T["resp_gold"]))
    print("Timeliness (exact days) ", ratio(T["timeliness_match"], T["timeliness_gold"]))
    print("EIR reaches observations", ratio(T["eir_obs_linked"], T["eir_obs_gold"]))
    print("Repeat findings recall  ", ratio(T["repeat_found"], T["repeat_gold"]),
          "| strong:", ratio(T["repeat_found_strong"], T["repeat_gold_strong"]))
    print("Repeat rule findings    ", T["repeat_rule_findings"], f"({T['repeat_rule_unconfirmed']} with no gold-confirmed pair)")
    print("Cross-site: gold themes ", ratio(T["cross_expected_found"], T["cross_expected"]),
          "| recurring confirmed", ratio(T["cross_recurring_confirmed"], T["cross_recurring"]),
          f"| {T['cross_procedure']} shared procedures | {T['cross_total']} findings in all")
    print("Fallback relations      ", T["fallback_relations"], "/", T["typed_relations"])
    print("Negative statuses       ", T["negative_status"])
    print("FIRM nodes              ", r["firm_nodes"])
    for c, v in r["chains"].items():
        print(f"  {c}: establishments={v.get('establishment_nodes')}")
    print(f"\n{len(r['misses'])} misses:")
    for m in r["misses"]:
        print("  -", m)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=2, default=str))


if __name__ == "__main__":
    main()

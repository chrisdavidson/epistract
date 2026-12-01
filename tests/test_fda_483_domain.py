"""Tests for the fda-483 domain (FDA Form 483 inspectional observations).

Covers: domain resolution and package layout, the epistemic dispatch (483
deficiency wording must never be classified "negative"), the inspection-history
rules (repeats, response coverage, timeliness, cross-site), the validation
hook, observation-key merge behaviour through a real sift-kg build, and the
v2 entity-resolution skip list.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from core.domain_resolver import list_domains, resolve_domain
from core.label_epistemic import _load_domain_epistemic, analyze_epistemic

ROOT = Path(__file__).resolve().parent.parent
DOMAIN_DIR = ROOT / "domains" / "fda-483"

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Synthetic graph helpers
# ---------------------------------------------------------------------------

STAQ_26 = "483_fei3015144909_2026_09_08_staq_pharma_inc_196834"
STAQ_21 = "483_fei3015144909_2021_09_29_staq_pharma_inc_158588"
STAQ_R = "483r_fei3015144909_2026_09_22_staq_pharma_inc_199999"
BAX_A = "483_fei1416980_2026_04_02_baxter_healthcare_corporation_196306"
BAX_B = "483_fei3002806419_2025_09_26_baxter_oncology_gmbh_190881"


def _node(etype: str, name: str, docs: list[str], **attrs) -> dict:
    return {
        "id": f"{etype.lower()}:{name.lower()}",
        "entity_type": etype,
        "name": name,
        "confidence": 0.9,
        "source_documents": docs,
        "attributes": attrs,
    }


def _link(src: dict, rel: str, tgt: dict, doc: str, evidence: str = "x", confidence: float = 0.95) -> dict:
    return {
        "source": src["id"],
        "target": tgt["id"],
        "relation_type": rel,
        "confidence": confidence,
        "evidence": evidence,
        "source_document": doc,
        "support_documents": [doc],
    }


def _graph() -> dict:
    est = _node("ESTABLISHMENT", "STAQ Pharma, Inc. (FEI 3015144909)", [STAQ_26, STAQ_21], fei="3015144909")
    bax1 = _node("ESTABLISHMENT", "Baxter Healthcare Corporation (FEI 1416980)", [BAX_A], fei="1416980")
    bax2 = _node("ESTABLISHMENT", "Baxter Oncology GmbH (FEI 3002806419)", [BAX_B], fei="3002806419")
    reg = _node("REGULATION", "21 CFR 211.113(b)", [STAQ_26, STAQ_21])
    reg192 = _node("REGULATION", "21 CFR 211.192", [BAX_A, BAX_B])
    theme = _node("DEFICIENCY_THEME", "Aseptic Practice", [STAQ_26, STAQ_21])
    theme_oos = _node("DEFICIENCY_THEME", "Investigations and OOS", [BAX_A, BAX_B])
    qs = _node("QUALITY_SYSTEM", "Production System", [STAQ_26])
    o26_1 = _node("OBSERVATION", "FEI3015144909/2026-09-08/OBS1", [STAQ_26, STAQ_R], number="1")
    o26_2 = _node("OBSERVATION", "FEI3015144909/2026-09-08/OBS2", [STAQ_26, STAQ_R], number="2", hedged=True)
    o26_3 = _node("OBSERVATION", "FEI3015144909/2026-09-08/OBS3", [STAQ_26], number="3")
    o21_1 = _node("OBSERVATION", "FEI3015144909/2021-09-29/OBS1", [STAQ_21], number="1", repeat_flag=False)
    ob_a = _node("OBSERVATION", "FEI1416980/2026-04-02/OBS1", [BAX_A], number="1")
    ob_b = _node("OBSERVATION", "FEI3002806419/2025-09-26/OBS4", [BAX_B], number="4")
    ca1 = _node("CORRECTIVE_ACTION", "FEI3015144909/2026-09-08/OBS1: replace mezzanine flooring",
                [STAQ_R], status="committed", due_date="2026-12-31", includes_retrospective_review=True)
    ca2 = _node("CORRECTIVE_ACTION", "FEI3015144909/2026-09-08/OBS2: retrain filling technicians",
                [STAQ_R], status="committed", retraining_only=True)
    docs = [_node("DOCUMENT", d, [d]) for d in (STAQ_26, STAQ_21, STAQ_R, BAX_A, BAX_B)]
    for d in docs:
        d["id"] = f"doc:{d['name']}"
    nodes = [est, bax1, bax2, reg, reg192, theme, theme_oos, qs, o26_1, o26_2, o26_3, o21_1,
             ob_a, ob_b, ca1, ca2, *docs]
    links = [
        _link(o26_1, "CITES", reg, STAQ_26, "Procedures ... are not followed", 0.95),
        _link(o21_1, "CITES", reg, STAQ_21, "Procedures ... were not established", 0.95),
        _link(o26_2, "EXHIBITS_THEME", theme, STAQ_26, "observed extending her arms fully into the hood", 0.6),
        _link(o21_1, "EXHIBITS_THEME", theme, STAQ_21, "aseptic technique", 0.6),
        _link(o26_1, "FALLS_UNDER", qs, STAQ_26, "x", 0.7),
        _link(o26_3, "AFFECTS_PRODUCT", reg, STAQ_26,
              "Your firm failed to establish adequate written procedures; the media fill was not performed", 0.95),
        _link(o26_2, "OBSERVED_AT", theme, STAQ_26, "what appeared to be rust on the LAFW", 0.9),
        _link(ca1, "ADDRESSES", o26_1, STAQ_R, "We will replace the flooring by 31-Dec-2026"),
        _link(ca2, "ADDRESSES", o26_2, STAQ_R, "All technicians were retrained"),
        _link(ob_a, "CITES", reg192, BAX_A, "There is a failure to thoroughly review", 0.95),
        _link(ob_b, "CITES", reg192, BAX_B, "There is a failure to thoroughly review", 0.95),
        _link(ob_a, "EXHIBITS_THEME", theme_oos, BAX_A, "x", 0.6),
        _link(ob_b, "EXHIBITS_THEME", theme_oos, BAX_B, "x", 0.6),
        {"source": est["id"], "target": f"doc:{STAQ_26}", "relation_type": "MENTIONED_IN",
         "confidence": 0.5, "evidence": "", "source_document": STAQ_26},
    ]
    return {"metadata": {"domain": "fda-483"}, "nodes": nodes, "links": links}


@pytest.fixture
def epi():
    mod = _load_domain_epistemic("fda-483")
    assert mod is not None
    return mod


# ---------------------------------------------------------------------------
# Package layout
# ---------------------------------------------------------------------------


def test_domain_is_listed_and_resolves():
    assert "fda-483" in list_domains()
    info = resolve_domain("fda-483")
    assert info["schema"]["name"] == "fda-483"
    assert Path(info["skill_path"]).is_file()
    assert info["validation_dir"] is not None


@pytest.mark.parametrize(
    "rel",
    [
        "references/entity-types.md",
        "references/relation-types.md",
        "references/cfr-citation-headlines.md",
        "references/six-systems.md",
        "references/deficiency-themes.md",
        "workbench/template.yaml",
        "crosswalk.yaml",
        "epistemic.py",
        "__init__.py",
    ],
)
def test_package_files_exist(rel):
    assert (DOMAIN_DIR / rel).is_file()


def test_every_relation_declares_endpoints_except_fallback():
    schema = resolve_domain("fda-483")["schema"]
    entity_types = set(schema["entity_types"])
    for name, spec in schema["relation_types"].items():
        if name == schema["fallback_relation"]:
            continue
        assert spec.get("source_types"), name
        assert spec.get("target_types"), name
        assert set(spec["source_types"]) <= entity_types, name
        assert set(spec["target_types"]) <= entity_types, name


def test_skill_covers_every_schema_type():
    schema = resolve_domain("fda-483")["schema"]
    skill = (DOMAIN_DIR / "SKILL.md").read_text()
    for name in list(schema["entity_types"]) + list(schema["relation_types"]):
        assert name in skill, f"{name} not documented in SKILL.md"


def test_reference_vocabularies_are_consistent():
    """Themes and systems used in the CFR table exist in their vocabularies."""
    import re

    themes_md = (DOMAIN_DIR / "references" / "deficiency-themes.md").read_text()
    systems_md = (DOMAIN_DIR / "references" / "six-systems.md").read_text()
    themes = set(re.findall(r"^\| ([A-Z][^|]+?) \|", themes_md, re.M)) - {"Theme"}
    systems = set(re.findall(r"^\| ([A-Z][^|]+?) \|", systems_md, re.M)) - {"Name"}
    table = (DOMAIN_DIR / "references" / "cfr-citation-headlines.md").read_text()
    for row in re.findall(r"^\| (?!Headline|---)(.+)$", table, re.M):
        cells = [c.strip() for c in row.rstrip("|").split("|")]
        assert len(cells) == 4, row
        assert cells[2] in systems, f"unknown quality system {cells[2]!r}"
        for t in cells[3].split(";"):
            assert t.strip() in themes, f"unknown theme {t.strip()!r}"


# ---------------------------------------------------------------------------
# Epistemic layer
# ---------------------------------------------------------------------------


def test_dispatch_uses_domain_module_and_never_negative(tmp_path):
    g = _graph()
    (tmp_path / "graph_data.json").write_text(json.dumps(g))
    claims = analyze_epistemic(tmp_path, domain_name="fda-483", narrate=False)
    assert claims["metadata"]["domain"] == "fda-483"
    written = json.loads((tmp_path / "graph_data.json").read_text())
    statuses = {link.get("epistemic_status") for link in written["links"]}
    assert "negative" not in statuses
    # "failed to ... was not performed" is an observed deficiency.
    failed = next(lk for lk in written["links"] if "failed to" in lk["evidence"])
    assert failed["epistemic_status"] == "observed"
    # CUSTOM_RULES ran and are keyed by rule name.
    custom = claims["super_domain"]["custom_findings"]
    assert set(custom) >= {"repeat_observations", "response_coverage", "response_timeliness",
                           "escalation_chain", "cross_site_pattern", "hedged_findings"}
    assert all(f.get("status") != "error" for fs in custom.values() for f in fs)


def test_link_statuses(epi):
    g = _graph()
    epi.analyze_fda_483_epistemic(Path("."), g)
    by_rel_ev = {(lk["relation_type"], lk["evidence"]): lk.get("epistemic_status") for lk in g["links"]}
    assert by_rel_ev[("EXHIBITS_THEME", "aseptic technique")] == "inferred"
    assert by_rel_ev[("FALLS_UNDER", "x")] == "inferred"
    assert by_rel_ev[("CITES", "Procedures ... are not followed")] == "observed"
    assert by_rel_ev[("OBSERVED_AT", "what appeared to be rust on the LAFW")] == "observed-hedged"
    assert by_rel_ev[("ADDRESSES", "We will replace the flooring by 31-Dec-2026")] == "committed"
    mentioned = next(lk for lk in g["links"] if lk["relation_type"] == "MENTIONED_IN")
    assert "epistemic_status" not in mentioned


def test_purporting_is_not_a_hedge(epi):
    assert not epi.HEDGE_RE.search("drug products purporting to be sterile are not followed")
    assert epi.HEDGE_RE.search("what appeared to be rust")
    assert not epi.HEDGE_RE.search("audit trail data can potentially be modified")
    assert not epi.HEDGE_RE.search("potential for microbial contamination")


def test_repeat_observations_across_inspections(epi):
    g = _graph()
    found = epi.repeat_observations(g["nodes"], g["links"], {})
    regs = [f for f in found if f["type"] == "repeat_regulation"]
    assert len(regs) == 1
    assert regs[0]["cited"] == "21 CFR 211.113(b)"
    assert regs[0]["inspections"] == ["2021-09-29", "2026-09-08"]
    assert regs[0]["severity"] == "MEDIUM"
    assert any(f["type"] == "repeat_theme" and f["cited"] == "Aseptic Practice" for f in found)
    # Different FEIs never form a repeat (Baxter sites share 211.192).
    assert not any(f["cited"] == "21 CFR 211.192" for f in found)


def test_response_coverage(epi):
    g = _graph()
    found = epi.response_coverage(g["nodes"], g["links"], {})
    kinds = {(f["type"], f["observation"]) for f in found}
    assert ("unaddressed", "FEI3015144909/2026-09-08/OBS3") in kinds
    assert ("retraining_only", "FEI3015144909/2026-09-08/OBS2") in kinds
    assert ("undated_commitment", "FEI3015144909/2026-09-08/OBS2") in kinds
    assert not any(f["observation"] == "FEI3015144909/2026-09-08/OBS1" for f in found)
    # The 2021 483 has no response in the corpus, so it is not judged.
    assert not any("2021" in f["observation"] for f in found)


def test_response_timeliness(epi):
    g = _graph()
    (t,) = epi.response_timeliness(g["nodes"], g["links"], {})
    assert t["business_days"] == 10
    assert t["type"] == "timely_response"


def test_business_days():
    from importlib import import_module  # noqa: F401

    mod = _load_domain_epistemic("fda-483")
    assert mod.business_days_between(date(2026, 9, 8), date(2026, 9, 29)) == 15
    assert mod.business_days_between(date(2026, 9, 8), date(2026, 9, 30)) == 16


def test_cross_site_pattern_groups_by_parent_name(epi):
    g = _graph()
    found = epi.cross_site_pattern(g["nodes"], g["links"], {})
    # 211.192 and "Investigations and OOS" rest on the same two observations:
    # one problem, one finding.
    (f,) = found
    assert f["parent"] == "baxter"
    assert f["sites"] == ["1416980", "3002806419"]
    assert set(f["labels"]) == {"21 CFR 211.192", "Investigations and OOS"}
    assert f["strength"] == "concurrent"  # one 483 per site, within three years


def test_claims_layer_feeds_dashboard_health(epi):
    from core.epistemic_health import build_epistemic_health

    g = _graph()
    claims = epi.analyze_fda_483_epistemic(Path("."), g)
    health = build_epistemic_health(claims, g["nodes"])
    assert health["available"]
    keys = {s["key"] for s in health["sections"]}
    assert {"risks", "coverage_gaps"} <= keys


def test_doc_id_parsing(epi):
    assert epi.parse_doc_id(STAQ_R)["doc_type"] == "response"
    assert epi.parse_doc_id(STAQ_26)["date"] == date(2026, 9, 8)
    assert epi.parse_doc_id("eir_fei3013736415_2020_10_01_juno_147869")["doc_type"] == "eir"
    assert epi.parse_doc_id("random_paper")["doc_type"] == "unknown"


# ---------------------------------------------------------------------------
# Validation hook
# ---------------------------------------------------------------------------


def _load_validation():
    from core.run_sift import _load_validation_module

    return _load_validation_module(DOMAIN_DIR / "validation")


def test_validation_flags_bad_extractions(tmp_path):
    val = _load_validation()
    out = tmp_path / "out"
    (out / "extractions").mkdir(parents=True)
    (out / "ingested").mkdir()
    doc_id = STAQ_26
    (out / "ingested" / f"{doc_id}.txt").write_text(
        "OBSERVATION 1\nBuildings ...\nOBSERVATION 2\nProcedures ...\nOBSERVATION 3\nX\n"
    )
    extraction = {
        "document_id": doc_id,
        "entities": [
            {"name": "STAQ (FEI 3015144909)", "entity_type": "ESTABLISHMENT", "attributes": {"fei": "30151449O9"}},
            {"name": "FEI3015144909/2026-09-08/OBS1", "entity_type": "OBSERVATION"},
            {"name": "Procedures designed to prevent microbiological contamination", "entity_type": "OBSERVATION"},
            {"name": "[REDACTED-b4] Laminar Airflow Workstation", "entity_type": "LOCATION_AREA"},
            {"name": "21 CFR 211.113(b)", "entity_type": "REGULATION"},
            {"name": "21 CFR 999.1", "entity_type": "REGULATION"},
            {"name": "FEI3015144909/2026-08-24..2026-09-08", "entity_type": "INSPECTION",
             "attributes": {"start_date": "2026-09-08", "end_date": "2026-08-24", "observation_count": 3}},
        ],
        "relations": [],
    }
    (out / "extractions" / f"{doc_id}.json").write_text(json.dumps(extraction))
    report = val.run_validation(out)
    checks = {i["check"] for i in report["issues"]}
    assert report["status"] == "issues"
    assert {"fei_format", "observation_key", "redaction_leak", "regulation_unlisted",
            "date_order", "observation_count"} <= checks
    assert not any(i["entity"] == "21 CFR 211.113(b)" for i in report["issues"])


def test_validation_passes_clean_extraction(tmp_path):
    val = _load_validation()
    out = tmp_path / "out"
    (out / "extractions").mkdir(parents=True)
    extraction = {
        "document_id": STAQ_26,
        "entities": [
            {"name": "STAQ Pharma, Inc. (FEI 3015144909)", "entity_type": "ESTABLISHMENT",
             "attributes": {"fei": "3015144909"}},
            {"name": "FEI3015144909/2026-09-08/OBS1", "entity_type": "OBSERVATION"},
            {"name": "21 CFR 211.58", "entity_type": "REGULATION"},
            {"name": "FEI3015144909/2026-08-24..2026-09-08", "entity_type": "INSPECTION",
             "attributes": {"start_date": "2026-08-24", "end_date": "2026-09-08",
                            "issue_date": "2026-09-08", "observation_count": 1}},
        ],
        "relations": [],
    }
    (out / "extractions" / f"{STAQ_26}.json").write_text(json.dumps(extraction))
    report = val.run_validation(out)
    assert report["status"] == "ok", report["issues"]
    assert report["documents_validated"] == 1


# ---------------------------------------------------------------------------
# Merge behaviour
# ---------------------------------------------------------------------------


def test_v2_resolution_skips_observation_keys():
    from core.entity_resolution_v2 import domain_skip_types, resolve_entities

    skip = domain_skip_types("fda-483")
    assert {"DOCUMENT", "OBSERVATION", "REGULATION", "LOT"} <= skip
    nodes = [
        {"id": "o2", "name": "FEI3015144909/2026-09-08/OBS2", "entity_type": "OBSERVATION"},
        {"id": "o3", "name": "FEI3015144909/2026-09-08/OBS3", "entity_type": "OBSERVATION"},
    ]
    assert resolve_entities(nodes)["merge_map"]  # the hazard the skip list guards
    assert resolve_entities(nodes, skip_types=skip)["merge_map"] == {}
    assert domain_skip_types("drug-discovery") == frozenset({"DOCUMENT"})
    assert domain_skip_types(None) == frozenset({"DOCUMENT"})


@pytest.mark.integration
def test_sift_build_keeps_firms_apart_and_merges_citation_text(tmp_path):
    sift = pytest.importorskip("sift_kg")
    headline = "Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not followed"
    out = tmp_path / "out"
    (out / "extractions").mkdir(parents=True)
    for doc_id, fei, d in ((STAQ_26, "3015144909", "2026-09-08"), (BAX_A, "1416980", "2026-04-02")):
        key = f"FEI{fei}/{d}/OBS2"
        doc = {
            "document_id": doc_id, "document_path": "", "chunks_processed": 1, "domain_name": "fda-483",
            "entities": [
                {"name": key, "entity_type": "OBSERVATION", "attributes": {"headline": headline},
                 "confidence": 0.95, "context": headline},
                {"name": headline, "entity_type": "CITATION_TEXT", "attributes": {},
                 "confidence": 0.95, "context": headline},
            ],
            "relations": [{"relation_type": "CITES_STANDARD_TEXT", "source_entity": key,
                           "target_entity": headline, "confidence": 0.95, "evidence": headline}],
        }
        (out / "extractions" / f"{doc_id}.json").write_text(json.dumps(doc))
    sift.run_build(out, sift.load_domain(domain_path=DOMAIN_DIR / "domain.yaml"))
    g = json.loads((out / "graph_data.json").read_text())
    obs = [n for n in g["nodes"] if n["entity_type"] == "OBSERVATION"]
    cit = [n for n in g["nodes"] if n["entity_type"] == "CITATION_TEXT"]
    assert len(obs) == 2
    assert len(cit) == 1
    rels = [lk for lk in g["links"] if lk["relation_type"] == "CITES_STANDARD_TEXT"]
    assert len(rels) == 2


# ---------------------------------------------------------------------------
# Reference corpus regression (tests/corpora/10_fda_483)
# ---------------------------------------------------------------------------

CORPUS = ROOT / "tests" / "corpora" / "10_fda_483"


@pytest.mark.integration
def test_build_guard_keeps_same_fei_observations_apart(tmp_path):
    """sift-kg's SemHash pre-dedup merges OBS1/OBS2 of one 483 unless guarded."""
    pytest.importorskip("sift_kg")
    from core.run_sift import cmd_build

    out = tmp_path / "out"
    (out / "extractions").mkdir(parents=True)
    ents = [
        {"name": f"FEI3015144909/2026-09-08/OBS{i}", "entity_type": "OBSERVATION",
         "attributes": {}, "confidence": 0.95, "context": f"OBSERVATION {i}"}
        for i in range(1, 5)
    ]
    insp = "FEI3015144909/2026-08-24..2026-09-08"
    ents.append({"name": insp, "entity_type": "INSPECTION", "attributes": {},
                 "confidence": 0.95, "context": "8/24/2026 - 9/8/2026"})
    rels = [{"relation_type": "RECORDS_OBSERVATION", "source_entity": insp, "target_entity": e["name"],
             "confidence": 0.95, "evidence": e["context"]} for e in ents[:4]]
    doc = {"document_id": STAQ_26, "document_path": "", "chunks_processed": 1,
           "domain_name": "fda-483", "entities": ents, "relations": rels}

    def count(out_dir):
        g = json.loads((out_dir / "graph_data.json").read_text())
        return sum(1 for n in g["nodes"] if n["entity_type"] == "OBSERVATION")

    # Control: plain sift-kg build (no guard) collapses the keys.
    import sift_kg

    raw = tmp_path / "raw"
    (raw / "extractions").mkdir(parents=True)
    (raw / "extractions" / f"{STAQ_26}.json").write_text(json.dumps(doc))
    sift_kg.run_build(raw, sift_kg.load_domain(domain_path=DOMAIN_DIR / "domain.yaml"))
    assert count(raw) < 4

    (out / "extractions" / f"{STAQ_26}.json").write_text(json.dumps(doc))
    cmd_build(str(out), "fda-483")
    assert count(out) == 4


@pytest.mark.integration
def test_reference_corpus_rebuild_meets_floors(tmp_path):
    pytest.importorskip("sift_kg")
    import shutil

    from core.run_sift import cmd_build

    expected = json.loads((CORPUS / "expected.json").read_text())
    out = tmp_path / "out"
    shutil.copytree(CORPUS / "output" / "extractions", out / "extractions")
    shutil.copytree(CORPUS / "output" / "ingested", out / "ingested")
    cmd_build(str(out), "fda-483")
    claims = analyze_epistemic(out, domain_name="fda-483", narrate=False)
    g = json.loads((out / "graph_data.json").read_text())
    floors = expected["floors"]

    by_type: dict[str, list[dict]] = {}
    for n in g["nodes"]:
        by_type.setdefault(n["entity_type"], []).append(n)
    assert len(g["nodes"]) >= floors["nodes"]
    assert len(g["links"]) >= floors["edges"]
    assert len(by_type["OBSERVATION"]) == floors["observations"]
    assert len(by_type["ESTABLISHMENT"]) == floors["establishments"]
    assert len(by_type["INSPECTION"]) == floors["inspections"]

    # Per-document observation counts match the gold structure.
    for doc_id, gold in expected["documents"].items():
        obs = [n for n in by_type["OBSERVATION"] if doc_id in n["source_documents"]]
        assert len(obs) == gold["observations"], doc_id
        assert all(n["name"].startswith(f"FEI{gold['fei']}/{gold['issue_date']}/OBS") for n in obs), doc_id

    # No redaction junk became an entity; no deficiency read as "negative".
    import re

    junk = re.compile(r"REDACTED|\(b\)\s*\(?[46]|@@", re.I)
    assert not [n["name"] for n in g["nodes"] if junk.search(n["name"])]
    assert "negative" not in {lk.get("epistemic_status") for lk in g["links"]}

    typed = [lk for lk in g["links"] if lk["relation_type"] != "MENTIONED_IN"]
    fallback = sum(1 for lk in typed if lk["relation_type"] == "ASSOCIATED_WITH")
    assert fallback / len(typed) <= floors["max_fallback_ratio"]

    report = json.loads((out / "validation_report.json").read_text())
    assert report["errors"] == floors["validation_errors"], report["issues"]
    assert claims["summary"]["cross_site_patterns"] >= floors["cross_site_patterns"]
    assert claims["summary"]["observations"] == floors["observations"]

    # Inspection chains (Juno, SCA Little Rock, SCA 3013736415).
    chains = expected["chains"]
    found = claims["super_domain"]["custom_findings"]
    timelines = {f["fei"]: f for f in found["escalation_chain"]}
    for fei, n in chains["inspections_per_fei"].items():
        assert timelines[fei]["form_483_count"] == n, fei  # the amendment is not a 6th inspection
    amended = chains["amended_483"]
    entry = next(t for t in timelines["3013736415"]["timeline"] if t["document"] == amended["document"])
    assert entry["doc_type"] == "amended_483" and entry["date"] == amended["amends_issue_date"]
    for doc_id in chains["record_date_not_issue_date"]:
        fei = expected["documents"][doc_id]["fei"]
        entry = next(t for t in timelines[fei]["timeline"] if t["document"] == doc_id)
        assert entry["date"] == expected["documents"][doc_id]["issue_date"], doc_id  # not the FOIA date

    timeliness = {f["fei"]: f for f in found["response_timeliness"]}
    for fei, days in chains["response_timeliness_business_days"].items():
        assert timeliness[fei]["business_days"] == days, fei
        assert timeliness[fei]["responded"] == chains["response_letter_dates"][fei], fei
        assert timeliness[fei]["type"] == "timely_response", fei

    disputed = {f["observation"] for f in found["response_coverage"] if f["type"] == "disputed"}
    for fei, nums in chains["disputed_observations"].items():
        mine = {o.rsplit("/", 1)[1] for o in disputed if o.startswith(f"FEI{fei}/")}
        assert mine == set(nums), fei
    assert not [f for f in found["response_coverage"] if f["type"] == "unaddressed"]

    stated = [f for f in found["repeat_observations"] if f["type"] == "stated_repeat"]
    assert [f["observations"] for f in stated] == [[chains["stated_repeat"]]]

    cross = [f for f in found["cross_site_pattern"] if f["parent"] == "sca"]
    recurring_themes = {t for f in cross if f["strength"] == "recurring" for t in f["themes"]}
    assert set(chains["repeat_themes_both_sca_sites"]) <= recurring_themes
    assert {f["procedure"] for f in cross if f["strength"] == "shared_procedure"} == set(chains["shared_procedures"])

    # One ESTABLISHMENT per FEI, whatever the printed firm name that year.
    feis = [str(n["attributes"].get("fei")) for n in by_type["ESTABLISHMENT"]]
    assert len(feis) == len(set(feis))


# ---------------------------------------------------------------------------
# Regressions found by the Juno / SCA inspection chains in tests/corpora/10_fda_483
# ---------------------------------------------------------------------------

JUNO_483 = "483_fei3011834594_2020_10_16_juno_therapeutics_inc_144142"
JUNO_R = "483r_fei3011834594_2021_01_06_juno_therapeutics_inc_145363"
SCA_14 = "483_fei3010683157_2015_07_10_sca_pharmaceuticals_llc_88411"
SCA_18 = "483_fei3013736415_2018_04_09_sca_pharmaceuticals_llc_112499"
SCA_18A = "483_fei3013736415_2018_10_24_sca_pharmaceuticals_llc_112089"
SCA_23 = "483_fei3013736415_2023_10_20_sca_pharmaceuticals_llc_174927"


def test_business_days_exclude_federal_holidays(epi):
    # SCA Little Rock: 483 2025-10-30, letter 2025-11-21, Veterans Day in between.
    assert epi.business_days_between(date(2025, 10, 30), date(2025, 11, 21)) == 15
    # SCA 3013736415: Veterans Day 2023 fell on a Saturday, observed Friday 11-10.
    assert epi.business_days_between(date(2023, 10, 20), date(2023, 11, 10)) == 14
    assert epi.business_days_between(date(2020, 10, 16), date(2020, 11, 5)) == 14
    assert date(2023, 11, 10) in epi.us_federal_holidays(2023)
    assert date(2021, 12, 31) in epi.us_federal_holidays(2021)  # New Year 2022 was a Saturday
    assert date(2025, 11, 27) in epi.us_federal_holidays(2025)  # Thanksgiving


def test_response_dated_by_letter_not_record_date(epi):
    """Juno's response is filed as 2021-01-06 but the letter is dated 2020-11-05."""
    insp = _node("INSPECTION", "FEI3011834594/2020-10-07..2020-10-16", [JUNO_483, JUNO_R],
                 response_date="2020-11-05")
    o1 = _node("OBSERVATION", "FEI3011834594/2020-10-16/OBS1", [JUNO_483, JUNO_R])
    ca = _node("CORRECTIVE_ACTION", "FEI3011834594/2020-10-16/OBS1: open CAPA", [JUNO_R], status="completed")
    nodes = [insp, o1, ca]
    links = [_link(insp, "RECORDS_OBSERVATION", o1, JUNO_483), _link(ca, "ADDRESSES", o1, JUNO_R)]
    (t,) = epi.response_timeliness(nodes, links, {})
    assert t["business_days"] == 14
    assert t["type"] == "timely_response"
    assert t["responded"] == "2020-11-05"
    assert t["response_date_basis"] == "letter_date"


def test_document_dates_come_from_observation_keys(epi):
    """SCA Little Rock's 2014 483 is filed under the FOIA record date 2015-07-10."""
    o = _node("OBSERVATION", "FEI3010683157/2014-04-01/OBS1", [SCA_14])
    (chain,) = epi.escalation_chain([o], [], {})
    (entry,) = chain["timeline"]
    assert entry["date"] == "2014-04-01"
    assert entry["record_date"] == "2015-07-10"
    assert entry["date_basis"] == "observation_key"


def _amended_graph(keyed_by_amendment: bool) -> dict:
    """The 2018 SCA 483 and its amendment, plus a 2023 483 citing the same section."""
    reg = _node("REGULATION", "21 CFR 211.113(b)", [SCA_18, SCA_18A, SCA_23])
    insp18 = _node("INSPECTION", "FEI3013736415/2018-02-12..2018-03-05", [SCA_18, SCA_18A])
    insp23 = _node("INSPECTION", "FEI3013736415/2023-09-18..2023-10-20", [SCA_23])
    o23 = _node("OBSERVATION", "FEI3013736415/2023-10-20/OBS5", [SCA_23])
    if keyed_by_amendment:  # v0.1 behaviour: new keys + SUPERSEDES
        orig = _node("OBSERVATION", "FEI3013736415/2018-03-05/OBS2", [SCA_18, SCA_18A])
        amd = _node("OBSERVATION", "FEI3013736415/2018-10-24/OBS2", [SCA_18A])
        nodes = [reg, insp18, insp23, orig, amd, o23]
        links = [
            _link(insp18, "RECORDS_OBSERVATION", orig, SCA_18),
            _link(insp18, "RECORDS_OBSERVATION", amd, SCA_18A),
            _link(amd, "SUPERSEDES", orig, SCA_18A),
            _link(orig, "CITES", reg, SCA_18), _link(amd, "CITES", reg, SCA_18A),
        ]
    else:  # v0.2 rule: same printed issue date -> same keys
        merged = _node("OBSERVATION", "FEI3013736415/2018-03-05/OBS2", [SCA_18, SCA_18A], amended=True)
        nodes = [reg, insp18, insp23, merged, o23]
        links = [_link(insp18, "RECORDS_OBSERVATION", merged, SCA_18), _link(merged, "CITES", reg, SCA_18A)]
    links += [_link(insp23, "RECORDS_OBSERVATION", o23, SCA_23), _link(o23, "CITES", reg, SCA_23)]
    return {"nodes": nodes, "links": links}


@pytest.mark.parametrize("keyed_by_amendment", [False, True])
def test_amendment_is_not_a_second_inspection(epi, keyed_by_amendment):
    g = _amended_graph(keyed_by_amendment)
    reps = [f for f in epi.repeat_observations(g["nodes"], g["links"], {}) if f["type"] == "repeat_regulation"]
    (rep,) = reps
    assert len(rep["inspections"]) == 2  # 2018 and 2023, not 2018 twice
    (chain,) = epi.escalation_chain(g["nodes"], g["links"], {})
    assert chain["form_483_count"] == 2
    types = {e["document"]: e["doc_type"] for e in chain["timeline"]}
    assert types[SCA_18A] == "amended_483"


def test_cross_site_groups_stated_owner_with_unowned_sibling(epi):
    """One SCA site had a FIRM owner node, its sibling did not; 'SCA' is 3 letters."""
    lr = _node("ESTABLISHMENT", "SCA Pharmaceuticals (FEI 3010683157)", [SCA_14], fei="3010683157")
    ct = _node("ESTABLISHMENT", "SCA Pharmaceuticals (FEI 3013736415)", [SCA_23], fei="3013736415")
    firm = _node("FIRM", "SCA Pharmaceuticals, LLC", [SCA_23])
    theme = _node("DEFICIENCY_THEME", "Environmental Monitoring", [SCA_14, SCA_23])
    a = _node("OBSERVATION", "FEI3010683157/2014-04-01/OBS3", [SCA_14])
    b = _node("OBSERVATION", "FEI3013736415/2023-10-20/OBS6", [SCA_23])
    nodes = [lr, ct, firm, theme, a, b]
    links = [_link(firm, "OWNS", ct, SCA_23), _link(a, "EXHIBITS_THEME", theme, SCA_14),
             _link(b, "EXHIBITS_THEME", theme, SCA_23)]
    (f,) = epi.cross_site_pattern(nodes, links, {})
    assert f["parent"] == "sca"
    assert f["sites"] == ["3010683157", "3013736415"]


def test_explicit_hedged_false_overrides_hedge_words(epi):
    """'Totes appeared to have scratches' describes what was seen, not doubt."""
    o = _node("OBSERVATION", "FEI3013736415/2023-10-20/OBS7", [SCA_23], hedged=False,
              evidence_summary="The totes appeared to have scratches and appeared to be shedding.")
    t = _node("DEFICIENCY_THEME", "Cleaning and Disinfection", [SCA_23])
    lk = _link(o, "EXHIBITS_THEME", t, SCA_23, "totes appeared to have scratches")
    lk["relation_type"] = "OBSERVED_AT"
    assert epi.hedged_findings([o], [], {}) == []
    assert epi.classify_link(lk, epi._index([o, t]), set(), epi.load_rules()) == "observed"


@pytest.mark.parametrize("text,expected", [
    ("OBSERVATION 1\nx\nOBSERVATIO N 2\nx\nOBSERVATION 3\nx\nOBSERVA TJON 4\nx\nOBSERVATION 5\nx\nOBSERVATION 6\n", 6),
    ("OBSf.R\\'ATIO. 1\nx\nOBSERVATION 2\nOBSERVAl'lON 3\nOBSE RVATIO~ 6\nOBSERVATJOI\\\\ 7\n"
     "OBSERVATION 8\nOBSERVATIO 9\nOBSERVATION JO\nOBSERVATION II\n", 11),
    ("I (WE) OBSERVED:\n\n] .There is a failure to thoroughly review\n2. Written records of\n"
     "3. The written procedure\n4. Procedures designed\n5. Laboratory controls\n6. Deviations from\n"
     "FORM FDA 482\n1. DISTRICT OFFICE ADDRESS\n3. DATE\n", 6),
])
def test_marker_count_handles_ocr_and_numbered_styles(text, expected):
    assert _load_validation()._marker_count(text) == expected


def test_validation_flags_establishment_split(tmp_path):
    val = _load_validation()
    ext = tmp_path / "extractions"
    ext.mkdir()
    for doc_id, name in ((SCA_18, "SCA Pharmaceuticals, LLC (FEI 3013736415)"),
                         (SCA_23, "SCA Pharmaceuticals (FEI 3013736415)")):
        (ext / f"{doc_id}.json").write_text(json.dumps({
            "document_id": doc_id,
            "entities": [{"name": name, "entity_type": "ESTABLISHMENT", "attributes": {"fei": "3013736415"}}],
            "relations": [],
        }))
    report = val.run_validation(tmp_path)
    splits = [i for i in report["issues"] if i["check"] == "establishment_split"]
    assert len(splits) == 1 and splits[0]["level"] == "error"


def _sister_sites(lr_dates, ct_dates, theme_name="Environmental Monitoring", evidence="x"):
    """Two SCA sites; one observation per listed date, all tagged with one theme."""
    lr = _node("ESTABLISHMENT", "SCA Pharmaceuticals (FEI 3010683157)", [SCA_14], fei="3010683157")
    ct = _node("ESTABLISHMENT", "SCA Pharmaceuticals (FEI 3013736415)", [SCA_23], fei="3013736415")
    theme = _node("DEFICIENCY_THEME", theme_name, [SCA_14, SCA_23])
    nodes, links = [lr, ct, theme], []
    for fei, dates in (("3010683157", lr_dates), ("3013736415", ct_dates)):
        for d in dates:
            doc = f"483_fei{fei}_{d.replace('-', '_')}_sca_pharmaceuticals_1"
            o = _node("OBSERVATION", f"FEI{fei}/{d}/OBS1", [doc])
            nodes.append(o)
            links.append(_link(o, "EXHIBITS_THEME", theme, doc, evidence))
    return nodes, links


@pytest.mark.parametrize("lr,ct,strength", [
    (["2014-04-01", "2023-05-17"], ["2018-03-05", "2024-12-20"], "recurring"),
    (["2023-05-17"], ["2024-12-20"], "concurrent"),
    (["2014-04-01"], ["2024-12-20"], "isolated"),
])
def test_cross_site_grades_by_recurrence(epi, lr, ct, strength):
    nodes, links = _sister_sites(lr, ct)
    (f,) = epi.cross_site_pattern(nodes, links, {})
    assert f["strength"] == strength
    claims = epi.analyze_fda_483_epistemic(Path("."), {"nodes": nodes, "links": links})
    in_risks = any("Environmental Monitoring" in r["description"] for r in claims["super_domain"]["risks"])
    assert in_risks == (strength != "isolated")


def test_procedure_ids_normalize_site_suffix(epi):
    ids = epi.procedure_ids("SOP ILP-001-LR, form LAB-007-5-LR, ILP-001-W; DEV-2020-03108, CAPA-2023-0031")
    assert set(ids) == {"ILP-001", "LAB-007"}
    assert ids["ILP-001"] == {"ILP-001-LR", "ILP-001-W"}


def test_cross_site_shared_procedure_ignores_response_text(epi):
    nodes, links = _sister_sites(["2025-10-30"], ["2023-10-20"], theme_name="Written Procedures")
    lr_obs, ct_obs = [n for n in nodes if n["entity_type"] == "OBSERVATION"]
    rec = _node("SYSTEM_OR_RECORD", "Visual inspection procedure", [SCA_14, SCA_23])
    lr_doc, ct_doc = lr_obs["source_documents"][0], ct_obs["source_documents"][0]
    links += [_link(lr_obs, "INVOLVES_RECORD", rec, lr_doc, "SOP ILP-001-LR does not distinguish"),
              _link(ct_obs, "INVOLVES_RECORD", rec, ct_doc, "SOP ILP-001-W does not require")]
    procs = [f for f in epi.cross_site_pattern(nodes + [rec], links, {}) if f["type"] == "cross_site_procedure"]
    (p,) = procs
    assert p["procedure"] == "ILP-001" and p["severity"] == "HIGH"
    assert p["printed_as"] == ["ILP-001-LR", "ILP-001-W"]
    # The same number appearing only in a firm's response does not count.
    links[-1]["source_document"] = links[-1]["support_documents"][0] = (
        "483r_fei3013736415_2023_11_10_sca_pharmaceuticals_llc_174928")
    assert not [f for f in epi.cross_site_pattern(nodes + [rec], links, {}) if f["type"] == "cross_site_procedure"]

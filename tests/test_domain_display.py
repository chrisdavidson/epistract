"""Tests for schema-declared display in the shipped domains, templates and loaders."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from core.graph_display import ALLOWED_SHAPES, RELATION_CATEGORIES, resolve_display

ROOT = Path(__file__).resolve().parent.parent
DOMAINS = ROOT / "domains"
GLP1 = ROOT / "tests" / "corpora" / "06_glp1_landscape" / "output-v3"

DOMAIN_NAMES = [
    "drug-discovery",
    "contracts",
    "clinicaltrials",
    "pharmacovigilance",
    "fda-product-labels",
    "crosswalk",
    "fda-483",
]

COUNTS = {
    "drug-discovery": (17, 33),
    "contracts": (9, 9),
    "clinicaltrials": (17, 26),
    "pharmacovigilance": (12, 21),
    "fda-product-labels": (17, 21),
    "crosswalk": (6, 4),
    "fda-483": (14, 23),
}

# Entity family assignment table (family -> member types).
ENTITY_FAMILIES: dict[str, dict[str, list[str]]] = {
    "drug-discovery": {
        "Interventions": ["COMPOUND", "METABOLITE"],
        "Molecular": ["GENE", "PROTEIN", "PROTEIN_DOMAIN", "SEQUENCE_VARIANT", "CELL_OR_TISSUE"],
        "Concepts": ["MECHANISM_OF_ACTION", "PATHWAY", "BIOMARKER", "PHENOTYPE"],
        "Conditions": ["DISEASE", "ADVERSE_EVENT"],
        "Evidence": ["CLINICAL_TRIAL", "REGULATORY_ACTION"],
        "Actors": ["ORGANIZATION"],
        "Sources": ["PUBLICATION"],
    },
    "contracts": {
        "Actors": ["PARTY", "VENUE"],
        "Agreements": ["CONTRACT"],
        "Terms": ["OBLIGATION", "DEADLINE", "PENALTY", "INSURANCE"],
        "Financials": ["COST"],
        "Services": ["SERVICE"],
    },
    "clinicaltrials": {
        "Evidence": [
            "Trial", "TrialPhase", "Outcome", "StandardOutcome", "OutcomeAnalysis",
        ],
        "Interventions": ["Intervention", "Compound"],
        "Conditions": ["Condition", "AdverseEvent"],
        "Actors": ["Sponsor", "Investigator", "Site"],
        "Concepts": ["Biomarker", "OrganSystem", "StatisticalMethod"],
        "Populations": ["Cohort", "Population"],
    },
    "pharmacovigilance": {
        "Interventions": ["Drug", "Concomitant"],
        "Conditions": ["AdverseEvent", "Indication"],
        "Actors": ["Patient", "Reporter"],
        "Evidence": ["ReportType", "RegulatoryAction", "CausalitySignal"],
        "Concepts": ["TemporalRelationship", "DechallengeRechallenge", "Outcome"],
    },
    "fda-product-labels": {
        "Interventions": [
            "DRUG_PRODUCT",
            "ACTIVE_INGREDIENT",
            "INACTIVE_INGREDIENT",
            "DOSAGE_REGIMEN",
        ],
        "Actors": ["MANUFACTURER", "PATIENT_POPULATION"],
        "Conditions": ["INDICATION", "CONTRAINDICATION", "ADVERSE_REACTION", "WARNING"],
        "Concepts": [
            "MECHANISM_OF_ACTION",
            "PHARMACOKINETIC_PROPERTY",
            "PHARMACOLOGIC_CLASS",
            "DRUG_INTERACTION",
        ],
        "Evidence": ["CLINICAL_STUDY", "LABTEST", "REGULATORY_IDENTIFIER"],
    },
    "crosswalk": {
        "Sources": ["Graph"],
        "Evidence": ["Trial", "Outcome"],
        "Interventions": ["Drug"],
        "Conditions": ["AdverseEvent", "Indication"],
    },
    "fda-483": {
        "Actors": ["ESTABLISHMENT", "FIRM", "PERSON"],
        "Evidence": ["INSPECTION", "SYSTEM_OR_RECORD", "CORRECTIVE_ACTION"],
        "Conditions": ["OBSERVATION"],
        "Concepts": [
            "CITATION_TEXT", "REGULATION", "QUALITY_SYSTEM", "DEFICIENCY_THEME",
            "LOCATION_AREA",
        ],
        "Interventions": ["PRODUCT", "LOT"],
    },
}

# Relation category assignment table (category -> member relation types).
RELATION_CATS: dict[str, dict[str, list[str]]] = {
    "drug-discovery": {
        "mechanism": [
            "TARGETS", "INHIBITS", "ACTIVATES", "BINDS_TO", "HAS_MECHANISM",
            "PARTICIPATES_IN", "INTERACTS_WITH", "METABOLIZES", "PHOSPHORYLATES",
            "FORMS_COMPLEX_WITH", "REGULATES_EXPRESSION", "PRODUCES_METABOLITE",
        ],
        "therapeutic": ["INDICATED_FOR", "CONTRAINDICATED_FOR", "EVALUATED_IN", "COMBINED_WITH"],
        "causal": ["CAUSES", "IMPLICATED_IN", "CONFERS_RESISTANCE_TO"],
        "association": ["PREDICTS_RESPONSE_TO", "DIAGNOSTIC_FOR", "ASSOCIATED_WITH"],
        "structural": [
            "DERIVED_FROM", "ENCODES", "EXPRESSED_IN", "HAS_VARIANT", "HAS_DOMAIN",
            "LOCALIZED_TO",
        ],
        "organizational": ["DEVELOPS"],
        "provenance": ["PUBLISHED_IN"],
        "regulatory": ["GRANTS_APPROVAL_FOR", "APPLIES_TO", "ISSUES"],
    },
    "contracts": {
        "organizational": ["OBLIGATED_TO", "SIGNS", "PROVIDES_SERVICE", "HELD_AT"],
        "structural": ["HAS_DEADLINE", "COSTS", "CROSS_REFERENCES"],
        "regulatory": ["REQUIRES_INSURANCE", "PENALIZES"],
    },
    "clinicaltrials": {
        "therapeutic": [
            "tests", "treats", "evaluated_for", "compared_with", "co_intervention",
            "receives", "uses_background_drug", "assesses_effect_of",
        ],
        "organizational": [
            "sponsored_by", "investigates", "has_investigator", "conducted_at", "affiliated_with",
        ],
        "association": [
            "has_outcome", "uses_biomarker", "observed_in", "measures", "analyzes",
        ],
        "structural": [
            "enrolls", "is_phase", "affects_organ_system", "contains_compound",
            "compares", "uses_method",
        ],
        "mechanism": ["targets"],
        "provenance": ["reports_adverse_event"],
    },
    "pharmacovigilance": {
        "causal": [
            "EXPERIENCED", "RESULTED_IN", "RESOLVED_ON_DECHALLENGE",
            "RECURRED_ON_RECHALLENGE", "CAUSES", "PROGRESSED_TO", "CHALLENGES",
            "WORSENING_OF",
        ],
        "therapeutic": [
            "TOOK", "INDICATED_FOR", "CO_ADMINISTERED_WITH", "INTERACTS_WITH",
            "HAS_CONDITION",
        ],
        "provenance": ["REPORTS"],
        "association": ["OCCURRED_AFTER", "CONTRADICTS", "SUPPORTS", "ASSESSES", "HAS_ONSET"],
        "regulatory": ["TRIGGERED", "APPLIES_TO"],
    },
    "fda-product-labels": {
        "structural": ["HAS_ACTIVE_INGREDIENT", "HAS_INACTIVE_INGREDIENT", "BELONGS_TO_CLASS"],
        "organizational": ["MANUFACTURES"],
        "therapeutic": [
            "INDICATED_FOR", "CONTRAINDICATED_IN", "DOSED_VIA", "EVALUATED_IN",
            "CONTRAINDICATED_WITH", "HAS_LABTEST",
        ],
        "causal": ["CAUSES_ADVERSE_REACTION", "INCREASES_RISK_OF"],
        "regulatory": ["HAS_WARNING", "IDENTIFIES", "WARNS_OF"],
        "mechanism": ["INTERACTS_WITH", "HAS_MECHANISM", "HAS_PK_PROPERTY", "INVOLVES"],
        "association": ["STUDIED_IN_POPULATION", "SPECIFIC_TO"],
    },
    "crosswalk": {
        "provenance": ["PRESENT_IN"],
        "causal": ["UNLABELED_ADVERSE_EVENT"],
        "association": ["COVERAGE_GAP"],
        "therapeutic": ["OFF_LABEL_EXPOSURE"],
    },
    "fda-483": {
        "organizational": ["OWNS", "EMPLOYS", "MANUFACTURES"],
        "regulatory": [
            "HAS_INSPECTION", "INSPECTS", "RECEIVES_REPORT", "RECORDS_OBSERVATION",
            "CITES", "MAPS_TO", "ADDRESSES", "DISPUTES",
        ],
        "structural": ["CITES_STANDARD_TEXT", "FALLS_UNDER", "LOT_OF", "REFERENCES"],
        "association": ["EXHIBITS_THEME", "OBSERVED_AT", "INVOLVES_RECORD", "REPEATS", "ASSOCIATED_WITH"],
        "causal": ["AFFECTS_PRODUCT", "AFFECTS_LOT"],
        "provenance": ["SUPERSEDES"],
    },
}


def _schema(domain: str) -> dict:
    return yaml.safe_load((DOMAINS / domain / "domain.yaml").read_text())


# ---------------------------------------------------------------------------
# Shipped domain.yaml files
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("domain", DOMAIN_NAMES)
def test_shipped_domains_declare_display(domain):
    schema = _schema(domain)
    for name, spec in schema["entity_types"].items():
        display = spec.get("display")
        assert isinstance(display, dict), f"{domain}/{name} has no display block"
        assert display.get("family"), f"{domain}/{name} has no family"
        assert display.get("shape") in ALLOWED_SHAPES, f"{domain}/{name} bad shape"
        assert re.fullmatch(r"#[0-9a-f]{6}", display.get("color", "")), (
            f"{domain}/{name} bad color {display.get('color')!r}"
        )
    for name, spec in schema["relation_types"].items():
        assert spec.get("category") in RELATION_CATEGORIES, f"{domain}/{name} bad category"


@pytest.mark.parametrize("domain", DOMAIN_NAMES)
def test_shipped_domains_resolve_clean(domain):
    schema = _schema(domain)
    out = resolve_display(schema, ["DOCUMENT"], None)
    assert out["warnings"] == [], out["warnings"]
    colors = [t["color"] for t in out["types"].values()]
    assert len(colors) == len(set(colors)), f"{domain} has duplicate colors"
    for name in schema["entity_types"]:
        assert out["types"][name]["origin"] == "declared", f"{domain}/{name} not declared"


@pytest.mark.parametrize("domain", DOMAIN_NAMES)
def test_shipped_domains_family_shape(domain):
    schema = _schema(domain)
    shapes: dict[str, set[str]] = {}
    for spec in schema["entity_types"].values():
        shapes.setdefault(spec["display"]["family"], set()).add(spec["display"]["shape"])
    for family, found in shapes.items():
        assert len(found) == 1, f"{domain} family {family} has shapes {found}"
    if domain == "drug-discovery":
        used = {s for found in shapes.values() for s in found}
        assert used == set(ALLOWED_SHAPES)


@pytest.mark.parametrize("domain", DOMAIN_NAMES)
def test_shipped_domains_match_assignment_table(domain):
    schema = _schema(domain)
    expected = {t: fam for fam, types in ENTITY_FAMILIES[domain].items() for t in types}
    actual = {n: s["display"]["family"] for n, s in schema["entity_types"].items()}
    assert actual == expected
    expected_cat = {t: c for c, types in RELATION_CATS[domain].items() for t in types}
    actual_cat = {n: s["category"] for n, s in schema["relation_types"].items()}
    assert actual_cat == expected_cat


@pytest.mark.parametrize("domain", DOMAIN_NAMES)
def test_shipped_domains_sift_load(domain):
    sift_kg = pytest.importorskip("sift_kg")
    loaded = sift_kg.load_domain(domain_path=DOMAINS / domain / "domain.yaml")
    entities, relations = COUNTS[domain]
    assert len(loaded.entity_types) == entities
    assert len(loaded.relation_types) == relations


def test_glp1_shapes_vary():
    observed = {n["entity_type"] for n in json.loads((GLP1 / "graph_data.json").read_text())["nodes"]}
    out = resolve_display(_schema("drug-discovery"), observed, None)
    types = {t: out["types"][t] for t in observed}
    assert len({t["shape"] for t in types.values()}) >= 6
    assert len({t["color"] for t in types.values()}) == len(observed) == 13
    assert all(t["origin"] in ("declared", "pipeline") for t in types.values())


# ---------------------------------------------------------------------------
# Templates and loader
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("domain", DOMAIN_NAMES)
def test_shipped_templates_have_no_entity_colors(domain):
    raw = yaml.safe_load((DOMAINS / domain / "workbench" / "template.yaml").read_text())
    assert raw.get("entity_colors") in (None, {})


def _toy_domains(tmp_path: Path, colors: dict) -> Path:
    root = tmp_path / "domains"
    (root / "toy" / "workbench").mkdir(parents=True, exist_ok=True)
    (root / "toy" / "domain.yaml").write_text(
        yaml.safe_dump({"entity_types": {"A": {"description": "a"}, "B": {"description": "b"}}})
    )
    (root / "toy" / "workbench" / "template.yaml").write_text(
        yaml.safe_dump({"entity_colors": colors})
    )
    return root


def test_load_template_warns_unknown_key(tmp_path, monkeypatch, capsys):
    from examples.workbench import template_loader

    monkeypatch.setattr(
        template_loader, "DOMAINS_DIR", _toy_domains(tmp_path, {"A": "#112233", "ZZZ": "#445566"})
    )
    template = template_loader.load_template("toy")
    assert template["entity_colors"]["A"] == "#112233"
    err = capsys.readouterr().err
    assert "ZZZ" in err and "entity_colors key" in err

    monkeypatch.setattr(template_loader, "DOMAINS_DIR", _toy_domains(tmp_path, {"A": "#112233"}))
    template_loader.load_template("toy")
    assert "entity_colors key" not in capsys.readouterr().err


def test_load_template_warning_rejects_traversal(capsys):
    from examples.workbench import template_loader

    template = template_loader.load_template("../etc")
    assert template == template_loader.GENERIC_TEMPLATE
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err and "Traceback" not in captured.out
    assert template_loader._schema_entity_types("../etc") is None
    assert template_loader._schema_entity_types("a/b") is None
    assert template_loader._schema_entity_types("_x") is None
    assert template_loader._schema_entity_types("..") is None


def test_resolved_entity_colors_glp1(tmp_path):
    from core import run_sift

    shutil.copy(GLP1 / "graph_data.json", tmp_path / "graph_data.json")
    colors = run_sift._resolved_entity_colors(tmp_path, "drug-discovery", {"entity_colors": {}})
    observed = {n["entity_type"] for n in json.loads((tmp_path / "graph_data.json").read_text())["nodes"]}
    assert observed <= set(colors)
    assert len({colors[t] for t in observed}) == 13
    expected = resolve_display(_schema("drug-discovery"), observed, None)["types"]
    for t in observed:
        assert colors[t] == expected[t]["color"]


def test_resolved_entity_colors_override(tmp_path):
    from core import run_sift

    shutil.copy(GLP1 / "graph_data.json", tmp_path / "graph_data.json")
    colors = run_sift._resolved_entity_colors(
        tmp_path, "drug-discovery", {"entity_colors": {"COMPOUND": "#123456"}}
    )
    assert colors["COMPOUND"] == "#123456"

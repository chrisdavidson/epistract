#!/usr/bin/env python3
"""Epistemic analysis for the fda-483 domain.

Why this module must exist: without ``analyze_fda_483_epistemic`` epistract
falls back to the built-in biomedical classifier, which labels evidence
containing "failed to", "were not", "did not" as ``negative`` (no association).
That is exactly how 483 observations are written, so every deficiency would
be read as a non-finding. This module replaces it with a 483 status
vocabulary and inspection-history rules.

Link statuses (``link["epistemic_status"]``):

    observed         investigator-asserted condition (default for a 483/EIR)
    observed-hedged  the investigator qualified it ("appeared to be", "apparently")
    inferred         analyst mapping, not printed (theme, quality system,
                     CFR section inferred from the headline)
    annotated        the firm reported a correction during the inspection
    committed        the firm commits to / reports a corrective action (483 Response)
    disputed         the firm contests the observation (483 Response)
    confirmed        FDA restated it in a letter (warning / untitled letter)
    superseded       replaced by an Amended 483

Super-domain findings (claims_layer["super_domain"]):

    risks                  repeat findings, weak responses, late responses,
                           cross-site patterns (shown on the workbench dashboard)
    coverage_gaps          observations the firm's 483 Response leaves unaddressed
    conflicts              observations the firm disputes
    six_system_profile     observations per quality system, per FEI
    inspection_timelines   per-FEI document timeline (escalation chain)

CUSTOM_RULES expose the same analyses individually under
``super_domain.custom_findings`` (repeat_observations, response_coverage,
response_timeliness, escalation_chain, cross_site_pattern, hedged_findings).
Thresholds are read from ``epistemic_rules`` in this domain's domain.yaml.

Pure Python, no network, no LLM.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DOMAIN_DIR = Path(__file__).parent

DEFAULT_RULES: dict = {
    "repeat_min_inspections": 2,
    "repeat_high_inspections": 3,
    "response_window_business_days": 15,
    "cross_site_min_sites": 2,
    "cross_site_recurring_min_inspections": 2,
    "cross_site_concurrent_years": 3,
    "cross_site_cluster_overlap": 0.5,
    "inferred_confidence_below": 0.9,
}

# Filename prefixes written by the fda483 downloader (config.RECORD_TYPE_PREFIX),
# lowercased by core.ingest_documents.sanitize_doc_id.
DOC_TYPE_BY_PREFIX: dict[str, str] = {
    "483": "483",
    "483a": "amended_483",
    "483r": "response",
    "eir": "eir",
    "wlr": "warning_letter_response",
    "ul": "letter",
    "wl": "letter",
}

# Evidence tier by document type (higher = stronger agency position).
DOC_TYPE_TIER: dict[str, int] = {
    "letter": 5,
    "eir": 4,
    "amended_483": 3,
    "483": 3,
    "response": 1,
    "warning_letter_response": 1,
    "unknown": 2,
}

DOC_ID_RE = re.compile(
    r"^(?P<prefix>[a-z0-9]+?)_fei(?P<fei>[0-9a-z]+?)_"
    r"(?P<y>\d{4})_(?P<m>\d{2})_(?P<d>\d{2})_"
)
OBS_KEY_RE = re.compile(
    r"fei\s*(?P<fei>\d{5,12})\s*/\s*(?P<date>\d{4}-\d{2}-\d{2})\s*/\s*obs\s*(?P<num>\d+)",
    re.IGNORECASE,
)

# Hedging the investigator applies to a finding. "purporting to be sterile" is
# regulatory wording, not a hedge, so it is excluded explicitly.
# "potential"/"possible" are deliberately absent: in 483s they describe a risk
# or capability ("potential for contamination", "can potentially be modified"),
# which is the finding itself, not doubt about it.
HEDGE_RE = re.compile(
    r"\b(appear(?:s|ed)? to (?:be|have)|what appeared to|apparent(?:ly)?|"
    r"may have been|might have been|suspected|it is unclear)\b",
    re.IGNORECASE,
)
ANNOTATION_RE = re.compile(
    r"\b(corrected and verified|promised to correct|under consideration|"
    r"corrected,? not verified)\b",
    re.IGNORECASE,
)
DISPUTE_RE = re.compile(
    r"\b(disagree|dispute|respectfully (?:submit|disagree)|do(?:es)? not agree|"
    r"not accurate|we object)\b",
    re.IGNORECASE,
)
RETRAINING_RE = re.compile(r"\b(re-?train(?:ed|ing)?|training)\b", re.IGNORECASE)

# Relations whose truth is an analyst mapping rather than printed text.
ALWAYS_INFERRED = {"FALLS_UNDER", "EXHIBITS_THEME"}
MAYBE_INFERRED = {"CITES", "MAPS_TO"}
RESPONSE_RELATIONS = {"ADDRESSES", "DISPUTES"}
PROVENANCE_RELATIONS = {"MENTIONED_IN"}

STATUSES = (
    "observed",
    "observed-hedged",
    "inferred",
    "annotated",
    "committed",
    "disputed",
    "confirmed",
    "superseded",
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def load_rules() -> dict:
    """Merge ``epistemic_rules`` from domain.yaml over DEFAULT_RULES."""
    rules = dict(DEFAULT_RULES)
    try:
        import yaml

        raw = yaml.safe_load((DOMAIN_DIR / "domain.yaml").read_text()) or {}
        custom = raw.get("epistemic_rules") or {}
        if isinstance(custom, dict):
            rules.update({k: v for k, v in custom.items() if k in DEFAULT_RULES})
    except Exception:  # noqa: BLE001 — thresholds fall back to defaults
        pass
    return rules


def parse_doc_id(doc_id: str) -> dict:
    """Return ``{doc_type, fei, date}`` for an fda483 bundle document id."""
    m = DOC_ID_RE.match(str(doc_id or "").lower())
    if not m:
        return {"doc_type": "unknown", "fei": None, "date": None}
    try:
        d = date(int(m["y"]), int(m["m"]), int(m["d"]))
    except ValueError:
        d = None
    return {
        "doc_type": DOC_TYPE_BY_PREFIX.get(m["prefix"], "unknown"),
        "fei": m["fei"].lstrip("0") or m["fei"],
        "date": d,
    }


def parse_obs_key(name: str) -> dict | None:
    """Parse ``FEI<fei>/<YYYY-MM-DD>/OBS<n>`` (case/space tolerant)."""
    m = OBS_KEY_RE.search(str(name or ""))
    if not m:
        return None
    try:
        d = date.fromisoformat(m["date"])
    except ValueError:
        return None
    return {"fei": m["fei"].lstrip("0") or m["fei"], "date": d, "number": int(m["num"])}


def parse_iso(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def us_federal_holidays(year: int) -> set[date]:
    """US federal holidays observed in ``year`` (5 U.S.C. 6103, weekend-shifted)."""
    fixed = [date(year, 1, 1), date(year, 7, 4), date(year, 11, 11), date(year, 12, 25)]
    if year >= 2021:
        fixed.append(date(year, 6, 19))  # Juneteenth
    observed = set()
    for d in fixed:
        if d.weekday() == 5:
            observed.add(d - timedelta(days=1))
        elif d.weekday() == 6:
            observed.add(d + timedelta(days=1))
        else:
            observed.add(d)
    # New Year's Day on a Saturday is observed on Dec 31 of the prior year.
    if date(year + 1, 1, 1).weekday() == 5:
        observed.add(date(year, 12, 31))
    observed |= {
        _nth_weekday(year, 1, 0, 3),   # Martin Luther King Jr. Day
        _nth_weekday(year, 2, 0, 3),   # Washington's Birthday
        _last_weekday(year, 5, 0),     # Memorial Day
        _nth_weekday(year, 9, 0, 1),   # Labor Day
        _nth_weekday(year, 10, 0, 2),  # Columbus Day
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving
    }
    return {d for d in observed if d.year == year}


def business_days_between(start: date, end: date) -> int:
    """Federal business days after ``start`` up to and including ``end``.

    Weekends and US federal holidays (observed dates) are excluded, which is how
    FDA counts the 15-business-day 483 response window.
    """
    if end <= start:
        return 0
    holidays: set[date] = set()
    for y in range(start.year, end.year + 1):
        holidays |= us_federal_holidays(y)
    days = 0
    cur = start
    while cur < end:
        cur += timedelta(days=1)
        if cur.weekday() < 5 and cur not in holidays:
            days += 1
    return days


def _truthy(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1"}


def _attrs(node: dict) -> dict:
    attrs = node.get("attributes")
    return attrs if isinstance(attrs, dict) else {}


def _link_docs(link: dict) -> list[str]:
    docs = link.get("support_documents")
    if isinstance(docs, list) and docs:
        return [str(d) for d in docs]
    doc = link.get("source_document")
    return [str(doc)] if doc else []


def _best_doc_type(doc_ids: list[str]) -> str:
    """The highest-tier document type among a link's supporting documents."""
    types = [parse_doc_id(d)["doc_type"] for d in doc_ids] or ["unknown"]
    return max(types, key=lambda t: DOC_TYPE_TIER.get(t, 0))


def _index(nodes: list[dict]) -> dict[str, dict]:
    return {n["id"]: n for n in nodes if isinstance(n, dict) and isinstance(n.get("id"), str)}


def _observation_nodes(nodes: list[dict]) -> list[tuple[dict, dict]]:
    """``(node, parsed_key)`` for every OBSERVATION with a parseable key."""
    out = []
    for n in nodes:
        if n.get("entity_type") != "OBSERVATION":
            continue
        key = parse_obs_key(n.get("name", "")) or parse_obs_key(n.get("id", ""))
        if key:
            out.append((n, key))
    return out


def _targets_by_relation(links: list[dict], relation: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for link in links:
        if link.get("relation_type") == relation:
            out[link.get("source")].add(link.get("target"))
    return out


def _name(index: dict[str, dict], node_id: str) -> str:
    node = index.get(node_id)
    return str(node.get("name")) if node else str(node_id)


RESPONSE_DATE_ATTRS = ("response_date", "letter_date")


def _documents_by_fei(nodes: list[dict]) -> dict[str, list[dict]]:
    """Per-FEI list of ``{doc_id, doc_type, date, date_basis, form_date, record_date}``.

    The date in an fda483 filename is the FOIA reading-room RECORD DATE, which can
    be months after the 483 was issued or the response was written (SCA Little
    Rock's 2014 483 is filed as 2015-07-10; Juno's 2020-11-05 response as
    2021-01-06). Dates therefore come from the extracted content first:

    - 483 / Amended 483 / EIR: the issue date in the observation keys the
      document produced (``form_date``), ``date_basis = "observation_key"``.
    - 483 Response: the letter date the extractor recorded as ``response_date``
      on a node sourced from the response (``date_basis = "letter_date"``);
      ``form_date`` is the issue date of the observation keys it answers.
    - Otherwise the filename date (``date_basis = "record_date"``).

    When two 483 documents carry the same form date, the later-filed one is an
    amendment of the first (``doc_type = "amended_483"``).
    """
    seen: set[str] = set()
    doc_ids: list[str] = []
    obs_dates: dict[str, Counter] = defaultdict(Counter)
    letter_dates: dict[str, Counter] = defaultdict(Counter)
    for n in nodes:
        if n.get("entity_type") == "DOCUMENT":
            did = str(n.get("name") or n.get("id", "")).removeprefix("doc:")
            if did not in seen:
                seen.add(did)
                doc_ids.append(did)
        srcs = [str(d) for d in n.get("source_documents") or []]
        for did in srcs:
            if did not in seen:
                seen.add(did)
                doc_ids.append(did)
        if n.get("entity_type") == "OBSERVATION":
            key = parse_obs_key(n.get("name", ""))
            if key:
                for did in srcs:
                    obs_dates[did][key["date"]] += 1
        attrs = _attrs(n)
        for attr in RESPONSE_DATE_ATTRS:
            d = parse_iso(attrs.get(attr))
            if d:
                for did in srcs:
                    if parse_doc_id(did)["doc_type"] in ("response", "warning_letter_response"):
                        letter_dates[did][d] += 1

    by_fei: dict[str, list[dict]] = defaultdict(list)
    for did in doc_ids:
        info = parse_doc_id(did)
        if not info["fei"]:
            continue
        record_date = info["date"]
        form_date = obs_dates[did].most_common(1)[0][0] if obs_dates.get(did) else None
        doc = {"doc_id": did, **info, "record_date": record_date, "form_date": form_date,
               "date_basis": "record_date"}
        if info["doc_type"] in ("response", "warning_letter_response"):
            if letter_dates.get(did):
                doc["date"], doc["date_basis"] = letter_dates[did].most_common(1)[0][0], "letter_date"
        elif form_date:
            doc["date"], doc["date_basis"] = form_date, "observation_key"
        by_fei[info["fei"]].append(doc)

    for docs in by_fei.values():
        docs.sort(key=lambda d: (d["date"] or date.min, d["record_date"] or date.min, d["doc_id"]))
        first_form: dict[date, str] = {}
        for d in docs:
            if d["doc_type"] in ("483", "amended_483") and d["form_date"]:
                if d["form_date"] in first_form:
                    d["doc_type"] = "amended_483"
                    d["amends"] = first_form[d["form_date"]]
                else:
                    first_form[d["form_date"]] = d["doc_id"]
    return by_fei


def _inspection_of(links: list[dict]) -> dict[str, str]:
    """OBSERVATION id -> INSPECTION id, from RECORDS_OBSERVATION edges."""
    out: dict[str, str] = {}
    for link in links:
        if link.get("relation_type") == "RECORDS_OBSERVATION":
            out.setdefault(link.get("target"), link.get("source"))
    return out


# ---------------------------------------------------------------------------
# Link status classification
# ---------------------------------------------------------------------------


def classify_link(link: dict, index: dict[str, dict], superseded: set[str], rules: dict) -> str | None:
    """Return the 483 epistemic status for one link (None for provenance edges)."""
    rel = link.get("relation_type", "")
    if rel in PROVENANCE_RELATIONS:
        return None
    evidence = str(link.get("evidence") or "")
    confidence = link.get("confidence")
    confidence = confidence if isinstance(confidence, (int, float)) else 0.5
    doc_type = _best_doc_type(_link_docs(link))
    source = index.get(link.get("source"), {})
    target = index.get(link.get("target"), {})

    if link.get("source") in superseded or link.get("target") in superseded:
        if rel != "SUPERSEDES":
            return "superseded"

    if rel == "DISPUTES":
        return "disputed"
    if rel == "ADDRESSES":
        status = str(_attrs(source).get("status", "")).lower()
        if status == "disputed" or DISPUTE_RE.search(evidence):
            return "disputed"
        if doc_type == "483" and ANNOTATION_RE.search(evidence):
            return "annotated"
        return "committed"
    # A firm document restating the 483 (RECORDS_OBSERVATION, CITES, ...) does
    # not change what the investigator observed; only firm actions get the
    # committed/disputed statuses (handled above, via ADDRESSES/DISPUTES), plus
    # any link that touches a CORRECTIVE_ACTION.
    if doc_type in ("response", "warning_letter_response") and (
        source.get("entity_type") == "CORRECTIVE_ACTION"
        or target.get("entity_type") == "CORRECTIVE_ACTION"
    ):
        return "disputed" if DISPUTE_RE.search(evidence) else "committed"
    if doc_type == "letter":
        return "confirmed"

    if rel in ALWAYS_INFERRED:
        return "inferred"
    if rel in MAYBE_INFERRED:
        basis = str((link.get("attributes") or {}).get("basis", "")).lower()
        if basis == "inferred" or (basis != "stated" and confidence < rules["inferred_confidence_below"]):
            return "inferred"

    obs = source if source.get("entity_type") == "OBSERVATION" else target
    if obs.get("entity_type") == "OBSERVATION":
        oattrs = _attrs(obs)
        if rel == "RECORDS_OBSERVATION" and ANNOTATION_RE.search(str(oattrs.get("annotation", ""))):
            return "annotated"
        if "hedged" in oattrs:
            # The extractor's explicit judgment wins over the regex: "totes
            # appeared to have scratches" describes what was seen, not doubt.
            return "observed-hedged" if _truthy(oattrs["hedged"]) else "observed"
    if HEDGE_RE.search(evidence):
        return "observed-hedged"
    return "observed"


# ---------------------------------------------------------------------------
# Rules (each usable on its own as a CUSTOM_RULE)
# ---------------------------------------------------------------------------


def repeat_observations(nodes: list[dict], links: list[dict], context: dict | None = None) -> list[dict]:
    """Same regulation, citation text or theme cited at one FEI on >= N distinct 483s."""
    rules = load_rules()
    index = _index(nodes)
    findings: list[dict] = []
    # An amended 483 restates the same inspection's observations: superseded
    # originals are dropped, and observations are grouped by INSPECTION node
    # (falling back to the key's issue date) so one inspection never counts twice.
    superseded = {lk.get("target") for lk in links if lk.get("relation_type") == "SUPERSEDES"}
    inspection_of = _inspection_of(links)
    per_fei: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
    for node, key in _observation_nodes(nodes):
        if node["id"] in superseded:
            continue
        per_fei[key["fei"]].append((node, {**key, "inspection": inspection_of.get(node["id"]) or key["date"]}))

    axes = {
        "regulation": _targets_by_relation(links, "CITES"),
        "citation_text": _targets_by_relation(links, "CITES_STANDARD_TEXT"),
        "theme": _targets_by_relation(links, "EXHIBITS_THEME"),
    }
    for fei, obs in sorted(per_fei.items()):
        if len({k["inspection"] for _, k in obs}) < rules["repeat_min_inspections"]:
            continue
        for axis, targets in axes.items():
            grouped: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
            for node, key in obs:
                for t in targets.get(node["id"], ()):
                    grouped[t].append((node, key))
            for target_id, hits in sorted(grouped.items()):
                first_date: dict = {}
                for _, k in hits:
                    first_date[k["inspection"]] = min(first_date.get(k["inspection"], k["date"]), k["date"])
                dates = sorted(set(first_date.values()))
                if len(first_date) < rules["repeat_min_inspections"]:
                    continue
                severity = "HIGH" if len(dates) >= rules["repeat_high_inspections"] else "MEDIUM"
                findings.append({
                    "rule_name": "repeat_observations",
                    "type": f"repeat_{axis}",
                    "severity": severity,
                    "fei": fei,
                    "cited": _name(index, target_id),
                    "cited_id": target_id,
                    "inspections": [d.isoformat() for d in dates],
                    "observations": sorted(n["name"] for n, _ in hits),
                    "description": (
                        f"FEI {fei}: {_name(index, target_id)} cited on "
                        f"{len(dates)} separate 483s ({', '.join(d.isoformat() for d in dates)})"
                    ),
                })
    # Repeats the investigator marked explicitly.
    for node, key in _observation_nodes(nodes):
        if _truthy(_attrs(node).get("repeat_flag", False)):
            findings.append({
                "rule_name": "repeat_observations",
                "type": "stated_repeat",
                "severity": "HIGH",
                "fei": key["fei"],
                "observations": [node["name"]],
                "description": f"{node['name']} is marked as a repeat observation on the 483",
            })
    return findings


def _response_pairs(nodes: list[dict]) -> list[dict]:
    """Pair each response with the 483 it answers.

    The answered 483 is the one whose observation keys the response restates
    (``form_date``). That works even when the 483 itself is not in the corpus.
    Without keys, fall back to the latest 483 at the FEI on or before the response.
    """
    pairs = []
    for fei, docs in _documents_by_fei(nodes).items():
        forms = [d for d in docs if d["doc_type"] in ("483", "amended_483") and d["date"]]
        for resp in (d for d in docs if d["doc_type"] == "response"):
            if resp.get("form_date"):
                match = [f for f in forms if f["form_date"] == resp["form_date"] and f["doc_type"] == "483"]
                form = match[0] if match else {
                    "doc_id": None, "doc_type": "483", "date": resp["form_date"],
                    "form_date": resp["form_date"], "date_basis": "observation_key",
                }
                pairs.append({"fei": fei, "form": form, "response": resp})
                continue
            prior = [f for f in forms if resp["date"] is None or f["date"] <= resp["date"]]
            if prior:
                pairs.append({"fei": fei, "form": prior[-1], "response": resp})
    return pairs


def response_coverage(nodes: list[dict], links: list[dict], context: dict | None = None) -> list[dict]:
    """For every 483 with a firm response in the corpus: unanswered and weakly answered observations."""
    index = _index(nodes)
    findings: list[dict] = []
    actions_for: dict[str, list[dict]] = defaultdict(list)
    disputed: set[str] = set()
    for link in links:
        if link.get("relation_type") == "ADDRESSES":
            action = index.get(link.get("source"))
            if action:
                actions_for[link.get("target")].append(action)
        elif link.get("relation_type") == "DISPUTES":
            disputed.add(link.get("target"))

    observations = _observation_nodes(nodes)
    for pair in _response_pairs(nodes):
        form_date = pair["form"]["date"]
        obs = [(n, k) for n, k in observations if k["fei"] == pair["fei"] and k["date"] == form_date]
        if not obs:
            continue
        for node, key in sorted(obs, key=lambda x: x[1]["number"]):
            acts = actions_for.get(node["id"], [])
            base = {
                "rule_name": "response_coverage",
                "fei": pair["fei"],
                "observation": node["name"],
                "observation_id": node["id"],
                "response_document": pair["response"]["doc_id"],
            }
            if not acts and node["id"] not in disputed:
                findings.append({**base, "type": "unaddressed", "severity": "HIGH",
                                 "description": f"{node['name']} has no corrective action in the firm's response"})
                continue
            if node["id"] in disputed:
                findings.append({**base, "type": "disputed", "severity": "MEDIUM",
                                 "description": f"The firm disputes {node['name']}"})
            if acts and all(
                _truthy(_attrs(a).get("retraining_only", False))
                or (RETRAINING_RE.search(str(a.get("name", ""))) and len(acts) == 1)
                for a in acts
            ):
                findings.append({**base, "type": "retraining_only", "severity": "MEDIUM",
                                 "actions": [a["name"] for a in acts],
                                 "description": f"The only fix offered for {node['name']} is retraining"})
            committed = [a for a in acts if str(_attrs(a).get("status", "")).lower() == "committed"]
            if committed and not any(_attrs(a).get("due_date") for a in committed):
                findings.append({**base, "type": "undated_commitment", "severity": "LOW",
                                 "actions": [a["name"] for a in committed],
                                 "description": f"Commitments for {node['name']} carry no completion date"})
            if acts and not any(_truthy(_attrs(a).get("includes_retrospective_review", False)) for a in acts):
                findings.append({**base, "type": "no_retrospective_review", "severity": "LOW",
                                 "description": f"No retrospective review of affected batches/data offered for {node['name']}"})
    return findings


def response_timeliness(nodes: list[dict], links: list[dict], context: dict | None = None) -> list[dict]:
    """Was each response dated within N business days of its 483?"""
    window = load_rules()["response_window_business_days"]
    findings = []
    for pair in _response_pairs(nodes):
        issued, responded = pair["form"]["date"], pair["response"]["date"]
        if not (issued and responded):
            continue
        days = business_days_between(issued, responded)
        late = days > window
        findings.append({
            "rule_name": "response_timeliness",
            "type": "late_response" if late else "timely_response",
            "severity": "MEDIUM" if late else "INFO",
            "fei": pair["fei"],
            "form_document": pair["form"]["doc_id"],
            "response_document": pair["response"]["doc_id"],
            "business_days": days,
            "issued": issued.isoformat(),
            "responded": responded.isoformat(),
            "response_date_basis": pair["response"].get("date_basis"),
            "description": (
                f"FEI {pair['fei']}: response dated {responded.isoformat()}, {days} business days after the "
                f"{issued.isoformat()} 483 ({'outside' if late else 'within'} the {window}-day window)"
                + (" — no letter date extracted; the FOIA record date was used"
                   if pair["response"].get("date_basis") == "record_date" else "")
            ),
        })
    return findings


def escalation_chain(nodes: list[dict], links: list[dict], context: dict | None = None) -> list[dict]:
    """Per-FEI timeline of 483s, responses, EIRs and letters; flags escalation."""
    findings = []
    for fei, docs in sorted(_documents_by_fei(nodes).items()):
        timeline = []
        for d in docs:
            entry = {"date": d["date"].isoformat() if d["date"] else None, "doc_type": d["doc_type"],
                     "document": d["doc_id"], "date_basis": d["date_basis"]}
            if d["record_date"] and d["record_date"] != d["date"]:
                entry["record_date"] = d["record_date"].isoformat()
            if d.get("amends"):
                entry["amends"] = d["amends"]
            timeline.append(entry)
        # Count inspections, not files: an amended 483 restates the same inspection.
        n483 = sum(1 for d in docs if d["doc_type"] == "483")
        has_letter = any(d["doc_type"] == "letter" for d in docs)
        has_response = any(d["doc_type"] == "response" for d in docs)
        if has_letter:
            severity, note = "HIGH", "escalated to an FDA letter"
        elif n483 >= 3:
            severity, note = "MEDIUM", f"{n483} 483s on record"
        else:
            severity, note = "INFO", f"{n483} 483(s) on record"
        if n483 and not has_response:
            note += "; no firm response in this corpus"
        findings.append({
            "rule_name": "escalation_chain",
            "type": "timeline",
            "severity": severity,
            "fei": fei,
            "form_483_count": n483,
            "timeline": timeline,
            "description": f"FEI {fei}: {note}",
        })
    return findings


_LEGAL_SUFFIX = re.compile(
    r"\b(inc|llc|ltd|limited|corp|corporation|co|company|gmbh|ag|sa|plc|pvt|private|"
    r"pharmaceuticals?|pharma|healthcare|the)\b\.?",
    re.IGNORECASE,
)


def _name_token(name: str) -> str | None:
    """First distinctive token of a company name ("SCA Pharmaceuticals, LLC" -> "sca")."""
    name = re.sub(r"\(FEI[^)]*\)", "", str(name or ""), flags=re.IGNORECASE)
    tokens = [t for t in re.split(r"[^A-Za-z0-9]+", _LEGAL_SUFFIX.sub(" ", name)) if len(t) >= 3]
    return tokens[0].lower() if tokens else None


def _parent_key(est: dict, owners: dict[str, str]) -> tuple[str, str] | None:
    """Group sites by owner when one is stated, else by the establishment's name.

    Both paths reduce to the same name token, so a site with a stated FIRM and a
    sibling site without one still land in one group.
    """
    if est["id"] in owners:
        token = _name_token(owners[est["id"]])
        if token:
            return token, "stated_owner"
    token = _name_token(est.get("name", ""))
    return (token, "name_prefix") if token else None


# Procedure numbers like ILP-001-LR / ILP-001-W / LAB-007-5-LR (a form of LAB-007):
# a letter prefix and exactly three digits, then optional form number and site
# suffix. Four-digit years (DEV-2020-03108, CAPA-2023-0031) never match.
PROCEDURE_ID_RE = re.compile(r"\b([A-Z]{2,5})-(\d{3})(?:-(\d{1,2}))?(?:-([A-Z]{1,3}))?\b")
NOT_PROCEDURES = {"DEV", "CAPA", "MOC", "DAR", "EXC", "CUS", "OOS", "NOE", "DCR", "DCC", "RA", "ES",
                  "VAL", "CAR", "BLA", "NDA", "ANDA", "FEI", "OBS", "USP", "ISO", "CFR"}
FORM_DOC_TYPES = {"483", "amended_483", "eir"}


def procedure_ids(text: str) -> dict[str, set[str]]:
    """``{base: {printed forms}}``: ``ILP-001-LR`` and ``ILP-001-W`` share base ``ILP-001``."""
    out: dict[str, set[str]] = defaultdict(set)
    for m in PROCEDURE_ID_RE.finditer(str(text or "")):
        if m.group(1) in NOT_PROCEDURES:
            continue
        out[f"{m.group(1)}-{m.group(2)}"].add(m.group(0))
    return out


def _site_groups(nodes: list[dict], links: list[dict], index: dict[str, dict]) -> tuple[dict, dict]:
    """``({parent_key: {fei, ...}}, {parent_key: grouping_basis})``."""
    owners: dict[str, str] = {}
    for link in links:
        if link.get("relation_type") == "OWNS":
            owners[link.get("target")] = _name(index, link.get("source"))
    groups: dict[str, set[str]] = defaultdict(set)
    basis_of: dict[str, str] = {}
    for n in nodes:
        if n.get("entity_type") != "ESTABLISHMENT":
            continue
        fei = str(_attrs(n).get("fei", "")).strip()
        m = re.search(r"FEI\s*(\d+)", str(n.get("name", "")), re.IGNORECASE)
        fei = (fei or (m.group(1) if m else "")).replace(" ", "").lstrip("0")
        pk = _parent_key(n, owners) if fei else None
        if pk:
            groups[pk[0]].add(fei)
            basis_of[pk[0]] = "stated_owner" if "stated_owner" in (basis_of.get(pk[0]), pk[1]) else pk[1]
    return groups, basis_of


def _span(dates: list[date]) -> str:
    years = sorted({d.year for d in dates})
    return str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"


def cross_site_pattern(nodes: list[dict], links: list[dict], context: dict | None = None) -> list[dict]:
    """Problems shared by several sites of one parent (corporate quality-system signal).

    Reports problems, not labels:

    - Themes and regulations backed by largely the same observations (Jaccard
      >= ``cross_site_cluster_overlap``) are merged into one finding, so "Data
      Integrity", "Computerized Systems" and "21 CFR 211.68(b)" resting on the
      same two observations are one finding, not three.
    - Each finding is graded by recurrence. ``recurring`` (HIGH): every site
      shows it in at least ``cross_site_recurring_min_inspections`` separate
      inspections. ``concurrent`` (MEDIUM): the sites were cited within
      ``cross_site_concurrent_years`` of each other. ``isolated`` (LOW): one-off
      citations years apart, kept for reference and left out of the risks.
    - ``cross_site_procedure`` (HIGH): the same corporate procedure, by number
      with the site suffix removed (ILP-001-LR / ILP-001-W), cited in 483 or EIR
      observations at several sites.
    """
    rules = load_rules()
    index = _index(nodes)
    groups, basis_of = _site_groups(nodes, links, index)
    superseded = {lk.get("target") for lk in links if lk.get("relation_type") == "SUPERSEDES"}
    inspection_of = _inspection_of(links)

    obs_key: dict[str, dict] = {}
    for node, key in _observation_nodes(nodes):
        if node["id"] not in superseded:
            obs_key[node["id"]] = {**key, "inspection": inspection_of.get(node["id"]) or key["date"]}

    label_obs: dict[str, set[str]] = defaultdict(set)
    label_axis: dict[str, str] = {}
    for axis, rel in (("theme", "EXHIBITS_THEME"), ("regulation", "CITES")):
        for src, tgts in _targets_by_relation(links, rel).items():
            if src in obs_key:
                for t in tgts:
                    label_obs[t].add(src)
                    label_axis[t] = axis

    # Procedure numbers per observation, from its own attributes and from the
    # quoted evidence of its links in a 483/EIR (not the firm's response).
    obs_procs: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for oid in obs_key:
        for base, printed in procedure_ids(" ".join(str(v) for v in _attrs(index[oid]).values())).items():
            obs_procs[oid][base] |= printed
    for link in links:
        oid = link.get("source")
        if oid in obs_key and {parse_doc_id(d)["doc_type"] for d in _link_docs(link)} & FORM_DOC_TYPES:
            for base, printed in procedure_ids(link.get("evidence", "")).items():
                obs_procs[oid][base] |= printed

    min_insp = rules["cross_site_recurring_min_inspections"]
    window = rules["cross_site_concurrent_years"]

    def per_site(obs_ids: set[str], feis: set[str]) -> dict[str, dict]:
        out = {}
        for fei in sorted(feis):
            mine = sorted((o for o in obs_ids if obs_key[o]["fei"] == fei), key=lambda o: obs_key[o]["date"])
            if mine:
                insp = {obs_key[o]["inspection"] for o in mine}
                out[fei] = {"inspections": len(insp),
                            "dates": sorted({obs_key[o]["date"].isoformat() for o in mine}),
                            "observations": [index[o]["name"] for o in mine]}
        return out

    def grade(sites: dict[str, dict]) -> tuple[str, str]:
        if all(v["inspections"] >= min_insp for v in sites.values()):
            return "recurring", "HIGH"
        dated = {f: [date.fromisoformat(d) for d in v["dates"]] for f, v in sites.items()}
        feis = list(dated)
        close = all(
            any(abs((a - b).days) <= 365 * window for a in dated[f] for b in dated[g])
            for i, f in enumerate(feis) for g in feis[i + 1:]
        )
        return ("concurrent", "MEDIUM") if close else ("isolated", "LOW")

    def site_text(sites: dict[str, dict]) -> str:
        return "; ".join(
            f"FEI {f}: {v['inspections']} inspection{'s' if v['inspections'] != 1 else ''} "
            f"({_span([date.fromisoformat(d) for d in v['dates']])})"
            for f, v in sites.items()
        )

    findings: list[dict] = []
    for parent, feis in sorted(groups.items()):
        if len(feis) < rules["cross_site_min_sites"]:
            continue
        # Labels present at >= min_sites sites of this parent.
        shared = {}
        for t, obs in label_obs.items():
            mine = {o for o in obs if obs_key[o]["fei"] in feis}
            if len({obs_key[o]["fei"] for o in mine}) >= rules["cross_site_min_sites"]:
                shared[t] = mine
        # Cluster labels backed by largely the same observations (union-find).
        parent_of = {t: t for t in shared}

        def find(t: str) -> str:
            while parent_of[t] != t:
                parent_of[t] = parent_of[parent_of[t]]
                t = parent_of[t]
            return t

        labels = sorted(shared, key=lambda t: (-len(shared[t]), _name(index, t)))
        for i, a in enumerate(labels):
            for b in labels[i + 1:]:
                inter = len(shared[a] & shared[b])
                if inter and inter / len(shared[a] | shared[b]) >= rules["cross_site_cluster_overlap"]:
                    parent_of[find(b)] = find(a)
        # A label standing alone whose observations all sit under a larger label
        # (211.42(c)(10)(iv) inside Environmental Monitoring) is the same
        # problem: attach it. Only singletons attach, so two large themes never
        # chain together through a small shared regulation.
        sizes: dict[str, int] = defaultdict(int)
        for t in labels:
            sizes[find(t)] += 1
        for t in reversed(labels):
            if sizes[find(t)] != 1 or len(shared[t]) < 2:
                continue
            hosts = [u for u in labels if u != t and len(shared[u]) > len(shared[t]) and shared[t] <= shared[u]]
            if hosts:
                parent_of[find(t)] = find(hosts[0])
        clusters: dict[str, list[str]] = defaultdict(list)
        for t in labels:
            clusters[find(t)].append(t)

        for members in clusters.values():
            obs_ids = set().union(*(shared[t] for t in members))
            sites = per_site(obs_ids, feis)
            strength, severity = grade(sites)
            names = [_name(index, t) for t in members]
            findings.append({
                "rule_name": "cross_site_pattern",
                "type": f"cross_site_{strength}",
                "strength": strength,
                "severity": severity,
                "parent": parent,
                "grouping_basis": basis_of.get(parent),
                "cited": names[0],
                "labels": names,
                "themes": [_name(index, t) for t in members if label_axis[t] == "theme"],
                "regulations": [_name(index, t) for t in members if label_axis[t] == "regulation"],
                "sites": sorted(sites),
                "per_site": sites,
                "description": f"{' / '.join(names)} at {len(sites)} {parent} sites — {site_text(sites)}",
            })

        # Shared corporate procedures.
        proc_obs: dict[str, set[str]] = defaultdict(set)
        printed: dict[str, set[str]] = defaultdict(set)
        for oid, procs in obs_procs.items():
            if obs_key[oid]["fei"] in feis:
                for base, forms in procs.items():
                    proc_obs[base].add(oid)
                    printed[base] |= forms
        for base, obs_ids in sorted(proc_obs.items()):
            sites = per_site(obs_ids, feis)
            if len(sites) < rules["cross_site_min_sites"]:
                continue
            findings.append({
                "rule_name": "cross_site_pattern",
                "type": "cross_site_procedure",
                "strength": "shared_procedure",
                "severity": "HIGH",
                "parent": parent,
                "grouping_basis": basis_of.get(parent),
                "cited": base,
                "labels": [base],
                "procedure": base,
                "printed_as": sorted(printed[base]),
                "sites": sorted(sites),
                "per_site": sites,
                "description": (f"Procedure {base} ({', '.join(sorted(printed[base]))}) cited at "
                                f"{len(sites)} {parent} sites — {site_text(sites)}"),
            })

    order = {"shared_procedure": 0, "recurring": 1, "concurrent": 2, "isolated": 3}
    findings.sort(key=lambda f: (f["parent"], order[f["strength"]],
                                 -sum(v["inspections"] for v in f["per_site"].values())))
    return findings


def hedged_findings(nodes: list[dict], links: list[dict], context: dict | None = None) -> list[dict]:
    """Observations the investigator qualified, for reviewers to weigh."""
    findings = []
    for node, key in _observation_nodes(nodes):
        attrs = _attrs(node)
        text = " ".join(str(attrs.get(k, "")) for k in ("headline", "evidence_summary"))
        hedged = _truthy(attrs["hedged"]) if "hedged" in attrs else bool(HEDGE_RE.search(text))
        if hedged:
            findings.append({
                "rule_name": "hedged_findings",
                "type": "hedged",
                "severity": "INFO",
                "fei": key["fei"],
                "observation": node["name"],
                "description": f"{node['name']} is qualified by the investigator",
            })
    return findings


def six_system_profile(nodes: list[dict], links: list[dict]) -> dict:
    """``{fei: {quality_system: observation_count}}`` plus an all-sites total."""
    index = _index(nodes)
    falls = _targets_by_relation(links, "FALLS_UNDER")
    profile: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for node, key in _observation_nodes(nodes):
        for t in falls.get(node["id"], ()):
            name = _name(index, t)
            profile[key["fei"]][name] += 1
            profile["ALL"][name] += 1
    return {fei: dict(v) for fei, v in profile.items()}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def analyze_fda_483_epistemic(output_dir: Path, graph_data: dict) -> dict:
    """Annotate links with 483 epistemic statuses and build the claims layer.

    Args:
        output_dir: Directory containing graph outputs.
        graph_data: Parsed graph_data.json; ``links`` are annotated in place.

    Returns:
        Dict with keys: metadata, summary, base_domain, super_domain.
    """
    rules = load_rules()
    nodes = graph_data.get("nodes", [])
    links = graph_data.get("links", [])
    index = _index(nodes)

    superseded = {lk.get("target") for lk in links if lk.get("relation_type") == "SUPERSEDES"}

    counts = {s: 0 for s in STATUSES}
    for link in links:
        status = classify_link(link, index, superseded, rules)
        if status is None:
            continue
        link["epistemic_status"] = status
        counts[status] += 1

    repeats = repeat_observations(nodes, links)
    coverage = response_coverage(nodes, links)
    timeliness = response_timeliness(nodes, links)
    chains = escalation_chain(nodes, links)
    cross = cross_site_pattern(nodes, links)
    hedged = hedged_findings(nodes, links)

    risks: list[dict] = []
    cross_risks = [c for c in cross if c["strength"] != "isolated"]
    for f in repeats + cross_risks + [c for c in coverage if c["type"] in ("retraining_only", "undated_commitment")] + [
        t for t in timeliness if t["type"] == "late_response"
    ]:
        risks.append({
            "id": f"risk_{len(risks) + 1}",
            "description": f["description"],
            "severity": f["severity"],
            "category": f["type"],
            "suggested_action": _suggest(f["type"]),
        })
    gaps = [
        {
            "id": f"gap_{i + 1}",
            "missing_type": "CORRECTIVE_ACTION",
            "description": f["description"],
            "affected_entities": [f["observation_id"]],
            "severity": f["severity"],
            "suggested_action": "Ask the firm for a corrective action, owner and completion date for this observation.",
        }
        for i, f in enumerate(c for c in coverage if c["type"] == "unaddressed")
    ]
    conflicts = [
        {
            "id": f"conflict_{i + 1}",
            "type": "disputed_observation",
            "description": f["description"],
            "entities_involved": [f["observation_id"]],
            "suggested_action": "Compare the firm's rebuttal with the 483 evidence and the EIR, if available.",
        }
        for i, f in enumerate(c for c in coverage if c["type"] == "disputed")
    ]

    obs_count = len(_observation_nodes(nodes))
    claims_layer = {
        "metadata": {
            "domain": "fda-483",
            "description": "483 epistemic analysis: observation status, repeats, response coverage, escalation",
            "generated_from": str(Path(output_dir) / "graph_data.json"),
            "total_relations": len(links),
            "rules": rules,
        },
        "epistemic_status_counts": counts,
        "summary": {
            "observations": obs_count,
            "repeat_findings": len(repeats),
            "unaddressed_observations": len(gaps),
            "disputed_observations": len(conflicts),
            "late_responses": sum(1 for t in timeliness if t["type"] == "late_response"),
            "cross_site_patterns": len(cross_risks),
            "cross_site_isolated": len(cross) - len(cross_risks),
            "hedged_observations": len(hedged),
            "document_types": _document_type_counts(nodes),
            "epistemic_status_counts": counts,
        },
        "base_domain": {
            "description": "Investigator-observed conditions and their stated links",
            "relation_count": counts["observed"] + counts["observed-hedged"],
        },
        "super_domain": {
            "domain": "fda-483",
            "description": "Inspection-history layer: repeats, responses, escalation, cross-site patterns",
            "risks": risks,
            "coverage_gaps": gaps,
            "conflicts": conflicts,
            "six_system_profile": six_system_profile(nodes, links),
            "inspection_timelines": chains,
            "response_timeliness": timeliness,
            "hedged_observations": hedged,
        },
    }
    return claims_layer


def _document_type_counts(nodes: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for docs in _documents_by_fei(nodes).values():
        for d in docs:
            counts[d["doc_type"]] += 1
    return dict(counts)


def _suggest(kind: str) -> str:
    return {
        "repeat_regulation": "Treat as a systemic failure: a repeat citation is a common precursor to a warning letter.",
        "repeat_citation_text": "Check whether the earlier response's corrective actions were implemented and effective.",
        "repeat_theme": "Review the quality system behind this theme across inspections, not the single instance.",
        "stated_repeat": "The investigator flagged this as a repeat; verify the prior CAPA's effectiveness.",
        "cross_site_recurring": "Recurs at every site across inspections: look for a corporate quality-system cause.",
        "cross_site_concurrent": "Cited at these sites in the same period: check for a shared corporate procedure or oversight gap.",
        "cross_site_procedure": "The same corporate procedure is cited at several sites: fix it at corporate level, not site by site.",
        "retraining_only": "FDA often finds retraining-only responses inadequate; add a systemic fix.",
        "undated_commitment": "Add completion dates and owners to each commitment.",
        "late_response": "Responses after 15 business days may not be considered before FDA decides on further action.",
    }.get(kind, "Review this finding.")


# ---------------------------------------------------------------------------
# CUSTOM_RULES (FIDL-07): findings land in super_domain.custom_findings
# ---------------------------------------------------------------------------

CUSTOM_RULES: list = [
    repeat_observations,
    response_coverage,
    response_timeliness,
    escalation_chain,
    cross_site_pattern,
    hedged_findings,
]

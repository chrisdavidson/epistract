#!/usr/bin/env python3
"""Post-build validation for the fda-483 domain.

Auto-discovered by ``core.domain_resolver.get_validation_dir`` and run by
``core.run_sift.cmd_build`` after the graph is built; the returned dict is
written to ``validation_report.json``.

Checks, per extraction in ``<output_dir>/extractions/*.json``:

- **fei_format**: ESTABLISHMENT FEI is 5-12 digits.
- **observation_key**: every OBSERVATION is named ``FEI<fei>/<YYYY-MM-DD>/OBS<n>``
  (headline-named observations merge across firms).
- **regulation_format**: REGULATION names are canonical ("21 CFR 211.192",
  "FD&C Act 501(a)(2)(A)"); a canonical section missing from
  references/cfr-citation-headlines.md is reported as ``unlisted`` (a warning).
- **date_order**: INSPECTION start <= end <= issue date.
- **observation_count**: the number of OBSERVATION entities keyed to this
  483 matches the observation markers in the ingested text (fewer = error,
  more = warning, since OCR can hide a marker) and the INSPECTION's
  ``observation_count`` attribute. Markers are matched fuzzily
  ("OBSf.R'ATIO. 1", "OBSERVATION JO" = 10); 483s numbered "1." / "2."
  (CBER style) are counted from the numbered list.
- **redaction_leak**: no redaction token or OCR junk in an entity name.

Corpus-wide:

- **establishment_split**: one ESTABLISHMENT name per FEI across all
  documents (printed firm names change between years; an FEI that splits
  breaks repeat, response and timeline analysis).
- **record_date** (info): the filename / RECORD DATE differs from the issue
  date printed on the 483. The FOIA record date is not the issue date.

Non-fatal by design: returns ``status`` "ok" (no errors) or "issues".
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parent.parent

FEI_RE = re.compile(r"^\d{5,12}$")
OBS_KEY_RE = re.compile(r"^FEI\d{5,12}/\d{4}-\d{2}-\d{2}/OBS\d+$")
REG_RE = re.compile(
    r"^(21 CFR \d{1,4}\.\d{1,4}(\([0-9a-z]+\))*|FD&C Act \d{3}[A-Z]?(\([0-9a-zA-Z]+\))*)$"
)
REDACTION_RE = re.compile(
    r"REDACTED|\(b\)\s*\(?[46]\)?|\(\s*6\s*\)\s*\(\s*4\s*\)|\{b|@@|\(f>|~",
    re.IGNORECASE,
)
JUNK_NAME_RE = re.compile(r"^(mw|ww|gw|g|@+|~+|[^A-Za-z0-9]+)$", re.IGNORECASE)
# "OBSERVATION 3", "OBSERVATION 3:" at line start, OCR-tolerant
# ("Observat1on", "0BSERVATION"). Kept alongside the fuzzy line matcher below.
MARKER_RE = re.compile(
    r"^[\s\W]*[O0]BS[E3]RVAT[I1lL]ON\s*(\d{1,3})\b", re.IGNORECASE | re.MULTILINE
)
# A short line that is a garbled "OBSERVATION <n>": "OBSf.R\\'ATIO. 1",
# "OBSE RVATIO~ 6", "OBSERVATION JO" (10), "OBSERVATION II" (11).
FUZZY_MARKER_LINE = re.compile(r"^[^A-Za-z0-9]{0,3}(.+?)\s*([0-9IlJ|\]O!]{1,3})\s*[:.]?$")
_OCR_DIGITS = str.maketrans({"I": "1", "l": "1", "|": "1", "J": "1", "]": "1", "!": "1", "O": "0"})
# Bare numbered observations ("1. There is ...", CBER style). OCR can turn the
# first number into "] ." or "t.".
NUMBERED_RE = re.compile(r"^\s{0,4}(\d{1,2})\s?\.\s*[A-Z]", re.MULTILINE)
GARBLED_FIRST_RE = re.compile(r"^\s{0,4}[\]|lIt!]\s?\.\s*[A-Z]", re.MULTILINE)


def _listed_sections() -> set[str]:
    ref = DOMAIN_DIR / "references" / "cfr-citation-headlines.md"
    if not ref.is_file():
        return set()
    found = re.findall(r"\|\s*(21 CFR [^|]+?|FD&C Act [^|]+?)\s*\|", ref.read_text())
    return {_base_section(s) for s in found}


def _base_section(reg: str) -> str:
    """'21 CFR 211.42(c)(10)(iv)' -> '21 CFR 211.42'."""
    return re.sub(r"\(.*$", "", reg.strip())


def _iso(value: object) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _fuzzy_marker_numbers(text: str) -> set[int]:
    from difflib import SequenceMatcher

    nums: set[int] = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > 30:
            continue
        m = FUZZY_MARKER_LINE.match(line)
        if not m:
            continue
        word = re.sub(r"[^A-Za-z0-9]", "", m.group(1)).upper()
        if not 8 <= len(word) <= 13:
            continue
        word = word.replace("0", "O").replace("1", "I").replace("3", "E")
        if SequenceMatcher(None, word, "OBSERVATION").ratio() < 0.75:
            continue
        n = m.group(2).translate(_OCR_DIGITS)
        if n.isdigit() and 0 < int(n) < 100:
            nums.add(int(n))
    return nums


def _numbered_count(text: str) -> int | None:
    """Longest 1, 2, 3, ... run of numbered paragraphs (CBER-style 483s)."""
    start = re.search(r"OBSERVED\s*:", text, re.IGNORECASE)
    body = text[start.end():] if start else text
    seq = [int(n) for n in NUMBERED_RE.findall(body)]
    best, run, prev = 0, 0, None
    for n in seq:
        run = run + 1 if prev is not None and n == prev + 1 else (1 if n in (1, 2) else 0)
        prev = n
        best = max(best, run if run and seq else 0)
    if not best:
        return None
    second = re.search(r"^\s{0,4}2\s?\.\s*[A-Z]", body, re.MULTILINE)
    head = body[: second.start()] if second else body
    first = re.search(r"^\s{0,4}1\s?\.\s*[A-Z]", head, re.MULTILINE)
    if not first and GARBLED_FIRST_RE.search(head):
        best += 1  # "] .There is ..." = observation 1
    return best if best >= 2 else None


def _marker_count(text: str) -> int | None:
    """Expected number of observations in a 483's ingested text, or None."""
    nums = {int(n) for n in MARKER_RE.findall(text)} | _fuzzy_marker_numbers(text)
    if nums:
        # A marker numbered n implies n observations even when OCR hid others,
        # unless the number is implausible (a misread "18" for "10").
        top = max(nums)
        return top if top <= 2 * len(nums) + 2 else len(nums)
    return _numbered_count(text)


def validate_extraction(doc: dict, ingested_text: str | None, listed: set[str]) -> list[dict]:
    """Return issue dicts for one extraction document."""
    issues: list[dict] = []
    doc_id = doc.get("document_id", "")
    ents = doc.get("entities") or []

    def add(check: str, level: str, message: str, entity: str | None = None) -> None:
        issues.append({"document_id": doc_id, "check": check, "level": level,
                       "entity": entity, "message": message})

    for e in ents:
        name = str(e.get("name", ""))
        etype = e.get("entity_type")
        attrs = e.get("attributes") or {}
        if REDACTION_RE.search(name) or JUNK_NAME_RE.match(name.strip()):
            add("redaction_leak", "error", "redaction token or OCR junk in entity name", name)
        if etype == "ESTABLISHMENT":
            fei = str(attrs.get("fei", "")).replace(" ", "")
            if not FEI_RE.match(fei):
                add("fei_format", "error", f"ESTABLISHMENT fei {fei!r} is not 5-12 digits", name)
        elif etype == "OBSERVATION":
            if not OBS_KEY_RE.match(name):
                add("observation_key", "error",
                    "OBSERVATION must be named FEI<fei>/<YYYY-MM-DD>/OBS<n>", name)
        elif etype == "REGULATION":
            if not REG_RE.match(name):
                add("regulation_format", "warning", "REGULATION name is not canonical", name)
            elif listed and _base_section(name) not in listed:
                add("regulation_unlisted", "warning",
                    "section not in references/cfr-citation-headlines.md (check it exists)", name)
        elif etype == "INSPECTION":
            start, end, issued = (_iso(attrs.get(k)) for k in ("start_date", "end_date", "issue_date"))
            seq = [d for d in (start, end, issued) if d]
            if seq != sorted(seq):
                add("date_order", "error", f"dates out of order: start={start} end={end} issued={issued}", name)

    # Observation counts (483 / Amended 483 only; responses restate a subset).
    record_483 = re.match(r"^(483|483a)_", str(doc_id))
    all_obs = [str(e.get("name")) for e in ents if e.get("entity_type") == "OBSERVATION"]
    # Count only this 483's own observations (the most common issue date among
    # its keys); SUPERSEDES targets from an earlier 483 are not part of it.
    dates = [n.split("/")[1] for n in all_obs if OBS_KEY_RE.match(n)]
    own = max(set(dates), key=dates.count) if dates else None
    obs = {n for n in all_obs if own is None or f"/{own}/" in n}
    if record_483:
        if ingested_text is not None:
            expected = _marker_count(ingested_text)
            if expected is not None and len(obs) < expected:
                add("observation_count", "error",
                    f"{len(obs)} OBSERVATION entities but {expected} 'OBSERVATION n' markers in the text")
            elif expected is not None and len(obs) > expected:
                add("observation_count", "warning",
                    f"{len(obs)} OBSERVATION entities but only {expected} markers found "
                    "(OCR may have garbled a marker; check by hand)")
        for e in ents:
            if e.get("entity_type") == "INSPECTION":
                stated = (e.get("attributes") or {}).get("observation_count")
                try:
                    if stated is not None and int(stated) != len(obs):
                        add("observation_count", "warning",
                            f"INSPECTION.observation_count={stated} but {len(obs)} OBSERVATION entities",
                            e.get("name"))
                except (TypeError, ValueError):
                    pass
    return issues


def run_validation(output_dir: Path) -> dict:
    """Validate every extraction under ``output_dir/extractions``."""
    out = Path(output_dir)
    ext_dir = out / "extractions"
    report = {"status": "ok", "documents_validated": 0, "errors": 0, "warnings": 0,
              "issues": [], "read_errors": []}
    if not ext_dir.is_dir():
        return report
    listed = _listed_sections()
    est_names: dict[str, dict[str, list[str]]] = {}
    for path in sorted(ext_dir.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            doc = json.loads(path.read_text())
        except (OSError, ValueError) as exc:
            report["read_errors"].append(f"{path.name}: {exc}")
            continue
        if not isinstance(doc, dict):
            continue
        doc_id = doc.get("document_id") or path.stem
        doc.setdefault("document_id", doc_id)
        txt = out / "ingested" / f"{doc_id}.txt"
        text = txt.read_text(errors="replace") if txt.is_file() else None
        issues = validate_extraction(doc, text, listed)
        report["documents_validated"] += 1
        report["issues"].extend(issues)
        for e in doc.get("entities") or []:
            if e.get("entity_type") == "ESTABLISHMENT":
                fei = str((e.get("attributes") or {}).get("fei", "")).replace(" ", "").lstrip("0")
                if fei:
                    est_names.setdefault(fei, {}).setdefault(str(e.get("name")), []).append(doc_id)
            if e.get("entity_type") == "INSPECTION" and text:
                issued = _iso((e.get("attributes") or {}).get("issue_date"))
                rec = re.search(r"RECORD DATE:\s*(\d{4}-\d{2}-\d{2})", text[:600])
                if issued and rec and rec.group(1) != issued.isoformat() and re.match(r"^(483|483a)_", doc_id):
                    report["issues"].append({
                        "document_id": doc_id, "check": "record_date", "level": "info",
                        "entity": e.get("name"),
                        "message": f"RECORD DATE {rec.group(1)} is not the printed issue date {issued}; "
                                   "observation keys and timelines use the printed date",
                    })
    for fei, names in sorted(est_names.items()):
        if len(names) > 1:
            report["issues"].append({
                "document_id": None, "check": "establishment_split", "level": "error",
                "entity": None,
                "message": f"FEI {fei} has {len(names)} ESTABLISHMENT names: "
                           + "; ".join(f"{n!r} ({len(d)} docs)" for n, d in names.items()),
            })
    report["errors"] = sum(1 for i in report["issues"] if i["level"] == "error")
    report["warnings"] = sum(1 for i in report["issues"] if i["level"] == "warning")
    if report["errors"]:
        report["status"] = "issues"
    return report


if __name__ == "__main__":
    import sys

    print(json.dumps(run_validation(Path(sys.argv[1])), indent=2))

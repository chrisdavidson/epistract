# Scenario 10: FDA Form 483 inspection records (fda-483 v0.2)

**Status:** v0.2. Pipeline validated end to end on 20 real FDA inspection records.
**Run date:** 2026-12-01
**Domain:** `fda-483` (14 entity types, 23 relation types, 483 epistemic statuses and CUSTOM_RULES)
**Output:** [`tests/corpora/10_fda_483/output/`](../corpora/10_fda_483/output/)
(`graph.html` and `graph_data.json` are not tracked; the commands below rebuild them)
**Expected structure:** [`tests/corpora/10_fda_483/expected.json`](../corpora/10_fda_483/expected.json)

---

## Purpose

A Form 483 lists the objectionable conditions an FDA investigator observed at the
close of an inspection. Its surrounding records (the firm's 483 Response, the
Establishment Inspection Report, an Amended 483, later 483s at the same site)
form a chain. The scenario tests what breaks a generic pipeline:

1. **Negative grammar is the finding.** "Procedures … are not followed" is a
   deficiency, not a negative result. The domain's `epistemic.py` replaces the
   biomedical fallback, which would label it `negative`.
2. **Headlines are standard FDA wording reused across firms.** Observations are
   keyed `FEI<fei>/<issue-date>/OBS<n>` so they never merge across firms; the
   headline (`CITATION_TEXT`) merges on purpose.
3. **Scanned forms with FOIA redactions and OCR noise.**
4. **Chains:** responses, an EIR and an Amended 483 must land on the 483's own
   observation nodes; repeats must be counted per inspection; response
   timeliness must use the letter date in federal business days; sister sites of
   one firm must be compared.

## Corpus

From the FDA OII FOIA Electronic Reading Room, fetched and cleaned with the
`fda483` downloader (`fda483 bundle --fei <fei> --chain`: per-page OCR,
redaction masking, header stripping, metadata header).

| Site | FEI | Records |
|---|---|---|
| STAQ Pharma, Denver CO (503B) | 3015144909 | 483 2026-09-08 (3 obs) |
| Baxter Pharmaceutical Solutions | 10000115571 | 483 2024-07-26 (1 obs, truncated page) |
| Baxter Healthcare, IL | 1416980 | 483 2025-11-25 (5 obs) |
| Baxter Oncology, Germany | 3002806419 | 483 2024-08-27 (6 obs, heavy redaction) |
| Juno Therapeutics, Bothell WA (CAR-T, CBER) | 3011834594 | 483 2020-10-16 ("1."-numbered, 6 obs), EIR (77 pages), 483 Response (letter 2020-11-05) |
| SCA Pharmaceuticals, Little Rock AR (503B) | 3010683157 | 483s issued 2014-04-01, 2017-09-29, 2019-11-07, 2023-05-17, 2025-10-30; Response 2025-11-21 |
| SCA Pharmaceuticals (503B, second site) | 3013736415 | 483 2018-03-05 and its Amendment 1, 483s 2019-11-19, 2023-10-20, 2024-12-20, 2026-03-13; Response 2023-11-10 |

The three Baxter sites and the two SCA sites test the cross-site rule.

## How to run

```bash
cd ~/Projects/epistract-fda483     # working copy, branch feature/fda-483-domain

# 1. Ingest the cleaned text
.venv/bin/python -m core.ingest_documents tests/corpora/10_fda_483/docs \
    --output tests/corpora/10_fda_483/output --domain fda-483

# 2. Extraction (v0.2 was extracted by Claude agents following domains/fda-483/SKILL.md;
#    with an OpenRouter or local LLM key, use the scripted path instead)
.venv/bin/python scripts/extract_corpus.py tests/corpora/10_fda_483/output --domain fda-483

# 3. Normalize, build (runs validation/run_validation.py), epistemic, view
.venv/bin/python core/normalize_extractions.py tests/corpora/10_fda_483/output --fail-threshold 0.95
.venv/bin/python core/run_sift.py build tests/corpora/10_fda_483/output --domain fda-483
.venv/bin/python -c "from pathlib import Path; from core.label_epistemic import analyze_epistemic; \
  analyze_epistemic(Path('tests/corpora/10_fda_483/output'), 'fda-483', narrate=False)"
.venv/bin/python core/run_sift.py view tests/corpora/10_fda_483/output

# Regression (rebuilds from the checked-in extractions; no LLM)
.venv/bin/python -m pytest tests/test_fda_483_domain.py -q
```

## Results (2026-12-01)

| Measure | Result |
|---|---|
| Nodes / edges | 749 / 2851 |
| Observations | **82 of 82**, every one keyed `FEI…/date/OBSn`; per-document counts match `expected.json` for all 20 records |
| Sites / inspections | 7 ESTABLISHMENT nodes (one per FEI, despite "LLC" / "Inc." drift) / 15 inspections |
| Fallback (`ASSOCIATED_WITH`) and `negative` statuses | **0** |
| Validation | 0 errors, 1 warning (Baxter Oncology: OCR split the "Observation 6" marker) |
| Inspection timelines | Dated from the printed form, not the FOIA record date (SCA's 2014 483 is filed as 2015-07-10). 5 inspections at each SCA site; the Amended 483 is typed `amended_483`, not a sixth inspection |
| Response timeliness | Juno 14, SCA Little Rock 15, SCA 3013736415 14 federal business days: all timely, matching hand counts |
| Response coverage | Every observation of the three answered 483s addressed; disputes found at SCA Little Rock (all 4), SCA 3013736415 (1, 3, 4, 6, partial) and Juno (1, 2, partial), matching hand labels |
| EIR | Reaches all 6 Juno observations |
| Repeat findings | 57 across the two SCA chains, including the 2024 "REPEAT OBSERVATION" printed by FDA |
| Cross-site | 23 graded findings (see below), including 2 shared corporate SOPs at the SCA sites |

Measured against blind labels written by hand from the source text (kept outside
the repo), the extracted chains scored 67/67 observations, 26/26 repeat findings
(15/15 "same specific failure"), 3/3 response timeliness to the day, 20/20
response observations answered and disputed correctly, 6/6 EIR observations,
82% quality-system agreement and 86% theme recall.

### Cross-site findings

The rule reports problems, not labels:

1. **Merges labels backed by the same observations** (Jaccard ≥ 0.5, or a label
   whose observations all sit inside a larger one), so "Investigations and OOS"
   and 21 CFR 211.192 are one finding.
2. **Grades by recurrence.** `recurring` (HIGH): every site cited in ≥ 2
   inspections. `concurrent` (MEDIUM): cited within 3 years of each other.
   `isolated` (LOW): kept for reference, not a risk.
3. **Links shared corporate procedures.** SOP numbers lose their site suffix
   (ILP-001-LR / ILP-001-W → ILP-001), taken from the observation's own text in
   a 483 or EIR (never the firm's response; `procedure_ids` attribute).

| Grade | SCA findings |
|---|---|
| Shared procedure (HIGH) | **ILP-001** visual inspection (Little Rock 2025; second site 2023, 2024); **LAB-007** environmental monitoring (Little Rock 2023, 2025; second site 2024) |
| Recurring (HIGH) | Investigations / 211.192 (5 + 5 inspections); Environmental Monitoring / 211.42(c)(10)(iv) (4 + 5); Aseptic Practice (3 + 4); Cleaning and Disinfection (3 + 4); 211.113(b) (3 + 4); Smoke Studies (3 + 3); HVAC (4 + 2); Release Testing (3 + 2); Equipment Qualification (2 + 3); Sterility and Endotoxin Testing (2 + 3); Labeling Control / 503B(a)(10)(A) (2 + 2) |
| Concurrent (MEDIUM) | Written Procedures; Batch Records; Contamination Control; Method Validation / 211.165(b) |
| Isolated (LOW) | Component Testing; Data Integrity / Computerized Systems / 211.68(b); Facility Maintenance |

The five themes the hand labels mark as repeat problems at *both* SCA sites
(Aseptic Practice, Cleaning and Disinfection, Environmental Monitoring,
Investigations, Smoke Studies) are all graded `recurring`. The Baxter sites (one
483 each, 2024–2025) give 3 `concurrent` findings: Equipment Qualification,
Data Integrity / Computerized Systems, Written Procedures.

### Defects found and fixed while running S10

1. **sift-kg pre-dedup collapsed observations.** The build-time SemHash pass
   merged `…/OBS2`–`…/OBS6` into `…/OBS1` (15 observations became 4). Fixed with
   an opt-in guard: `core/run_sift._prededup_guard` drops pre-dedup merges for the
   domain's `entity_resolution.skip_types`. `/epistract:enhance` v2 resolution
   uses the same list (`core.entity_resolution_v2.domain_skip_types`).
2. **FOIA record dates used as issue and letter dates.** Juno's 14-day response
   scored 58 days late. Documents are now dated from their observation keys and
   the response's `response_date`; the validator reports each mismatch.
3. **No federal holidays in the 15-business-day window** (SCA Little Rock was
   flagged late at 16). `business_days_between` uses the 5 U.S.C. 6103 calendar.
4. **The Amended 483 counted as a second inspection** (~20 spurious repeats).
   Repeats group by INSPECTION node; same-date 483s are typed `amended_483`.
5. **Establishment names split across years.** Sites are named
   `<firm short name> (FEI <fei>)`; the validator errors on a split FEI.
6. **Cross-site rule** silent for SCA ("SCA" was under the 4-letter token
   minimum; mixed grouping), then too broad (29 label overlaps). Fixed as above.
7. **Observation-count check blind to real OCR** ("OBSf.R'ATIO. 1",
   "OBSERVATION JO", CBER "1." numbering with "] ." for 1).
8. **CFR table gaps:** 16 common headlines added, plus a Compounding Eligibility
   theme. Hedge regex narrowed; explicit `hedged: false` wins.
9. **Prompt gaps** reported by the extractors: headline-matching tolerance,
   partial disputes, sub-item responses, response letter dates, amendments,
   biologic product naming, FDA and firm staff roles.

### Known disagreements

- **Quality system (82%).** Aseptic-area and EM findings (211.42(c)(10)) are
  filed under Facilities and Equipment per `references/six-systems.md`; hand
  labellers often choose Production.
- **Retrospective review** flags and the boundary of a "partial dispute" stay
  extractor judgment calls.

## Not yet covered

- Device, BIMO, GLP, blood and PET 483s; warning-letter chains (escalation).

# Scenario 10: FDA Form 483 Inspectional Observations (fda-483 v0.1)

**Status:** v0.1. Pipeline validated end to end on 4 real 483s. Not yet scored against a gold recall set.
**Run date:** 2026-12-01
**Domain:** `fda-483` (14 entity types, 23 relation types, 483 epistemic statuses and CUSTOM_RULES)
**Output:** [`tests/corpora/10_fda_483/output/`](../corpora/10_fda_483/output/)
**Gold structure and floors:** [`tests/corpora/10_fda_483/expected.json`](../corpora/10_fda_483/expected.json)

---

## Purpose

A Form 483 lists the objectionable conditions an FDA investigator observed at the close of an inspection. Three features of 483s break a generic pipeline, and S10 tests each:

1. **Negative grammar is the finding.** "Procedures … are not followed" and "your firm failed to" are deficiencies. epistract's biomedical fallback classifier would label them `negative` (no association). The domain's own `epistemic.py` must replace it.
2. **Headlines are standard FDA wording reused across firms.** Observations named by headline would merge every firm's finding into one node. S10 checks that observation keys (`FEI<fei>/<date>/OBS<n>`) stay distinct and that the shared headline (`CITATION_TEXT`) merges on purpose.
3. **Scanned forms with FOIA redactions.** OCR noise and `(b)(4)` fragments must not become entities.

## Corpus

Four 483s from the FDA OII FOIA Electronic Reading Room, cleaned by the `fda483` downloader (per-page OCR, redaction masking, header and 704(b) stripping, metadata header):

| File | Site | Type | Observations | Stress |
|---|---|---|---|---|
| `483_FEI3015144909_2026-09-08_STAQ-Pharma-Inc_196834` | STAQ Pharma, Denver CO | 503B sterile compounding | 3 | Named products and lots; OCR ("mug product", "di1.1g") |
| `483_FEI10000115571_2024-07-26_Baxter-Pharmaceutical-Solutions-LLC_195577` | Baxter Pharmaceutical Solutions | Drug manufacturer | 1 | Truncated page; printed FEI OCR-garbled |
| `483_FEI1416980_2025-11-25_Baxter-Healthcare-Corporation_195554` | Baxter Healthcare, IL | Contract laboratory | 5 | Data integrity / lab controls; products all redacted |
| `483_FEI3002806419_2024-08-27_Baxter-Oncology-GmbH_189489` | Baxter Oncology, Germany | Foreign drug product | 6 | Heavy redaction noise; "Observation 6" marker split by OCR; no headline matches the standard table |

The three Baxter sites test the cross-site rule. No responses, EIRs or Amended 483s yet; those rules are covered by unit tests on synthetic graphs (`tests/test_fda_483_domain.py`).

## How to run

```bash
cd ~/Projects/epistract-fda483     # working copy, branch feature/fda-483-domain

# 1. Ingest the cleaned text
.venv/bin/python -m core.ingest_documents tests/corpora/10_fda_483/docs \
    --output tests/corpora/10_fda_483/output --domain fda-483

# 2. Extraction (v0.1 was extracted by Claude agents following domains/fda-483/SKILL.md;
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
| Nodes / edges | 118 / 298 (167 typed relations + 131 MENTIONED_IN) |
| Observations | **15 of 15** (3 + 1 + 5 + 6), every one keyed `FEI…/date/OBSn` |
| Establishments / inspections | 4 / 4 |
| Fallback (`ASSOCIATED_WITH`) | **0 / 167** |
| Redaction or OCR-junk entities | **0** |
| Epistemic statuses | observed 101, inferred 66; **negative 0** |
| Validation | 0 errors, 1 warning (Baxter Oncology: 6 observations vs 5 detectable markers; the 6th is real, OCR split its marker) |
| Cross-site findings | 4, all across the Baxter sites: Computerized Systems and Data Integrity (FEI 1416980 + 3002806419), Equipment Qualification (10000115571 + 3002806419), Written Procedures (10000115571 + 1416980) |
| Six-system profile | Production 5, Facilities and Equipment 5, Laboratory Control 2, Quality 2, Materials 1 |

### Defects found and fixed while running S10

1. **sift-kg pre-dedup collapsed observations.** The build-time SemHash pass (0.95) merged `…/OBS2` to `…/OBS6` into `…/OBS1`: 15 observations became 4. Fixed with an opt-in guard: `core/run_sift._prededup_guard` drops pre-dedup merges for the domain's `entity_resolution.skip_types`. Pinned by `test_build_guard_keeps_same_fei_observations_apart`, whose control build shows the collapse without the guard.
2. **`/epistract:enhance` v2 resolution would do the same** (`OBS2` vs `OBS3` lexical similarity 0.92, above the 0.85 auto-merge bar). Fixed with the same skip list (`core.entity_resolution_v2.domain_skip_types`).
3. **Hedge regex was too broad.** "data can potentially be modified" and "potential for contamination" state the finding, not doubt about it. "potential" and "possible" were removed from the hedge markers.
4. **Observation-count check failed on OCR-split markers.** Fewer extracted observations than markers is now an error; more is a warning.
5. **Prompt gaps reported by the extractors:** metadata-header fallback for missing header fields, near-match citation inference, missing-procedure records, the `raw_text` redaction token, the quality system when no regulation applies, and conflicts between printed and metadata FEIs. All were added to SKILL.md.

## Not yet covered (next corpus)

- Real 483 Responses, EIRs and Amended 483s: the Juno chain (144142 / 147869 / 145363) and SCA Little Rock 2015–2025 (repeat findings), per build plan §5C.
- Gold recall scoring (`expected.json` per observation: CFR, products, lots), sets A, B and D.
- Device, BIMO, GLP, blood and PET 483s.

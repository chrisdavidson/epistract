# Scenario 11: FDA 483 inspection chains (Juno, SCA) — fda-483 v0.2

**Status:** v0.2. 16 real documents, scored against blind gold labels.
**Run date:** 2026-12-01
**Domain:** `fda-483`
**Corpus:** [`tests/corpora/11_fda_483_chains/`](../corpora/11_fda_483_chains/)
**Gold labels:** [`gold/`](../corpora/11_fda_483_chains/gold/) (schema in `gold/SCHEMA.md`); scorer [`score.py`](../corpora/11_fda_483_chains/score.py)

---

## Purpose

Scenario 10 tested single 483s. Scenario 11 tests what only a *chain* of records for
one site can test: 483 Responses, an EIR, an Amended 483, repeat findings across a
decade of inspections, response timeliness, and two sites of one firm.

## Corpus

All from the FDA OII FOIA Electronic Reading Room, fetched and cleaned with the
`fda483` downloader (`fda483 bundle --fei <fei> --chain`).

| Chain | FEI | Documents |
|---|---|---|
| Juno Therapeutics, Bothell WA (CAR-T, CBER pre-license inspection) | 3011834594 | 483 (2020-10-16, "1."-numbered), EIR (77 pages), 483 Response (letter 2020-11-05) |
| SCA Pharmaceuticals, Little Rock AR (503B) | 3010683157 | 483s issued 2014-04-01, 2017-09-29, 2019-11-07, 2023-05-17, 2025-10-30; Response 2025-11-21 |
| SCA Pharmaceuticals, Windsor CT area (503B) | 3013736415 | 483 2018-03-05 + its Amendment 1, 483s 2019-11-19, 2023-10-20, 2024-12-20, 2026-03-13; Response 2023-11-10 |

## Method

1. **Gold first, blind.** Three agents read the source text (and PDF page images
   where OCR failed) and wrote `gold/<chain>.json`: every observation with
   headline, quality system and themes; per-observation response coverage
   (addressed, disputed, retraining-only, retrospective review, dated
   commitments); EIR discussion; repeat findings across inspections graded
   "same specific failure" or "same theme only"; response timeliness in
   federal business days. They were not allowed to read the domain's SKILL.md,
   epistemic code or any extraction.
2. **Extraction.** Eight agents extracted the 16 documents following only
   `domains/fda-483/SKILL.md` (`EXTRACTOR_BRIEF.md`), without the gold.
3. **Build, epistemic, validate, score** (`score.py`).
4. Fix what the score exposed, re-extract with the revised SKILL.md, rescore.

## Results

| Measure | v0.1 | v0.2 |
|---|---|---|
| Observations found (gold 67) | 67 | 67, 0 extra |
| Response timeliness, exact business days | **0 / 3** | 3 / 3 |
| Repeat findings recalled (gold 26; 15 "same specific failure") | 25 / 26 | 26 / 26 (15 / 15) |
| Repeat findings with no gold-confirmed pair | 29 of 70 | 12 of 57 |
| Inspections at FEI 3013736415 (gold 5) | 6 (amendment counted) | 5 |
| ESTABLISHMENT nodes per FEI | 2 at two sites | 1 everywhere |
| Cross-site findings between the two SCA sites | 0 | 20, graded: 2 shared corporate SOPs, 11 recurring, 4 concurrent, 3 isolated |
| Gold "repeat at both sites" themes reported as recurring (of 5) | 0 | 5 |
| Response observations answered / disputed correctly (gold 20) | 20 / 17 | 20 / 20 |
| Retrospective review flag | 17 / 20 | 17 / 20 |
| EIR reaches the 483 observations | 6 / 6 | 6 / 6 |
| Quality system agrees with gold | 84% | 82% |
| Theme recall / precision | 83% / 78% | 86% / 78% |
| Fallback relations, `negative` statuses, validation errors | 0, 0, 0 | 0, 0, 0 |

(v0.1 figures rescored with the final scorer; v0.1 extractions kept out of the repo.)

### Defects found and fixed

1. **FOIA record dates used as issue/letter dates.** The filename date is when
   FDA posted the record: SCA Little Rock's 2014 483 is filed 2015-07-10, its
   2017 483 2018-01-08, and Juno's 2020-11-05 response 2021-01-06. Timelines
   showed the wrong years and Juno's 14-day response came out as 58 days late.
   `epistemic._documents_by_fei` now dates documents from their observation keys
   and the response's `response_date`; SKILL.md requires the printed dates; the
   validator reports each mismatch (`record_date`, info).
2. **No federal holidays in the 15-business-day window.** SCA Little Rock
   answered in exactly 15 business days (Veterans Day excluded) and was
   flagged late at 16. `business_days_between` now uses the 5 U.S.C. 6103
   calendar with weekend-observed dates.
3. **The Amended 483 counted as a second inspection,** producing ~20 spurious
   "repeat" findings between the March 2018 483 and its own amendment and a
   6-inspection timeline. Repeats now group by INSPECTION node and drop
   superseded observations; a second 483 document with the same form date is
   typed `amended_483`; SKILL.md keys an amendment that reprints the original
   DATE ISSUED with the original keys.
4. **Establishment names split across years** ("SCA Pharmaceuticals, LLC" vs
   "…, Inc." vs "SCA Pharmaceuticals"). SKILL.md now names sites
   `<firm short name> (FEI <fei>)` with legal-form words removed; persons
   `First Last`. The validator errors on an FEI with two ESTABLISHMENT names.
5. **Cross-site rule silent for SCA:** one site was grouped by its FIRM node,
   the other by name prefix, and the prefix rule dropped tokens under four
   letters ("SCA"). Both paths now reduce to the same name token.
6. **Observation-count check blind to real OCR.** "OBSf.R'ATIO. 1",
   "OBSERVATION JO" (10), "OBSERVATION II" (11), and CBER "1."-numbering with
   "] ." for 1 now count correctly (all 16 documents match gold).
7. **CFR table gaps:** 16 common headlines added (211.22(a) no QC unit,
   211.103 yield, 211.188, 211.165(b), 211.56(a), 211.28(a), 211.84(a), …), plus
   the "established and followed" / "written" variants of 211.113(b) and a
   503B "essentially a copy" row with a new *Compounding Eligibility* theme.
8. **Prompt gaps** reported by the extractors: headline-matching tolerance,
   partial disputes (`DISPUTES.scope`), sub-item responses, response letter
   date, explicit `hedged: false` overriding the hedge regex, biologic product
   naming, equipment as LOCATION_AREA, FDA and firm staff roles.

### Cross-site findings (revised after review)

The first v0.2 run reported 29 cross-site findings: one per theme or regulation
seen at least once at each SCA site, at any time. That counted labels, not
problems. Three labels could rest on the same two observations, and one
citation at each site, years apart, was enough. The rule now:

1. **Merges labels backed by the same observations** (Jaccard ≥ 0.5, or a
   label whose observations all sit inside a larger one). For example,
   "Investigations and OOS", 211.192, CAPA Effectiveness and Complaint Handling
   are one problem.
2. **Grades by recurrence.** `recurring` (HIGH): every site cited in ≥ 2
   inspections. `concurrent` (MEDIUM): cited within 3 years of each other.
   `isolated` (LOW): kept for reference, not a risk.
3. **Links shared corporate procedures.** SOP numbers are normalized by
   dropping the site suffix (ILP-001-LR / ILP-001-W → ILP-001), from the
   observation's own text in a 483 or EIR (never the firm's response). The
   new `procedure_ids` observation attribute carries them.

| Grade | SCA findings |
|---|---|
| Shared procedure (HIGH) | **ILP-001** visual inspection (LR 2025; CT 2023, 2024); **LAB-007** environmental monitoring (LR 2023, 2025; CT 2024) |
| Recurring (HIGH) | Investigations / 211.192 (5 + 5 inspections); Environmental Monitoring / 211.42(c)(10)(iv) (4 + 5); Aseptic Practice (3 + 4); Cleaning and Disinfection (3 + 4); 211.113(b) (3 + 4); Smoke Studies (3 + 3); HVAC (4 + 2); Release Testing (3 + 2); Equipment Qualification (2 + 3); Sterility and Endotoxin Testing (2 + 3); Labeling Control / 503B(a)(10)(A) (2 + 2) |
| Concurrent (MEDIUM) | Written Procedures; Batch Records; Contamination Control; Method Validation / 211.165(b) |
| Isolated (LOW) | Component Testing; Data Integrity / Computerized Systems / 211.68(b); Facility Maintenance |

The gold readers marked five themes as repeat problems at *both* sites
(Aseptic Practice, Cleaning and Disinfection, Environmental Monitoring,
Investigations, Smoke Studies). All five are graded `recurring`. The other six
recurring clusters recur in the extracted graph but were judged repeats at
only one site by the readers. They are "not confirmed", not refuted.
Neither shared SOP was found by the gold readers or by the old rule.

### Known disagreements (not fixed)

- **Quality system (12 of 67).** Mostly a convention: the domain files aseptic
  areas and EM (211.42(c)(10)) under Facilities and Equipment, following
  `references/six-systems.md`; the gold readers, without that file, chose
  Production. Others are genuine judgment calls (a 503B "copies" finding).
- **Retrospective review (3 of 20)** and the exact boundary of a "partial
  dispute" stay extractor judgment calls; the gold notes accept "partial" for
  SCA Little Rock.
- Gold-derived CFR rows make the observation-level scores here partly in-sample;
  new chains are the real test.

## How to run

```bash
cd ~/Projects/epistract-fda483
.venv/bin/python core/run_sift.py build tests/corpora/11_fda_483_chains/output --domain fda-483
.venv/bin/python -c "from pathlib import Path; from core.label_epistemic import analyze_epistemic; \
  analyze_epistemic(Path('tests/corpora/11_fda_483_chains/output'), 'fda-483', narrate=False)"
.venv/bin/python tests/corpora/11_fda_483_chains/score.py
.venv/bin/python -m pytest tests/test_fda_483_domain.py -q
```

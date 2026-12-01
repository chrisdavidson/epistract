# fda-483 domain (v0.2.0)

Knowledge graphs from FDA Form 483 Inspectional Observations and the records
around an inspection: Amended 483s, firm 483 Responses, Establishment
Inspection Reports (EIRs) and letters. It covers drug, biologic, device,
compounding (503A/503B), API, PET, GLP, blood and tissue, and
clinical-investigator (BIMO) inspections.

It is built to take **pre-cleaned text from the `fda483` downloader**
(`~/Projects/483s-downloader`). That tool OCRs image-only pages, masks
redaction boxes, strips the repeating header and the 704(b) page, and writes a
metadata header plus the filename `<type>_FEI<fei>_<date>_<firm>_<media-id>.txt`.
The domain relies on that filename to tell document types apart.

## Package

| File | What it does |
|---|---|
| `domain.yaml` | 14 entity types and 23 relation types (every relation has `source_types`/`target_types`), `fallback_relation`, `review_required` on sensitive edges, `entity_resolution.skip_types`, `epistemic_rules` thresholds |
| `SKILL.md` | Extraction prompt: canonical ID capture (FEI, observation key, CFR format), Form 483 header field guide, disambiguation, the **inverted negation rule**, redaction and OCR rules, confidence rubric, and strategies per document type |
| `epistemic.py` | `analyze_fda_483_epistemic` with 483 statuses (observed, observed-hedged, inferred, annotated, committed, disputed, confirmed, superseded) plus `CUSTOM_RULES`: repeat_observations, response_coverage, response_timeliness, escalation_chain, cross_site_pattern, hedged_findings |
| `validation/run_validation.py` | Runs after every build: FEI format, observation key format, canonical CFR form and membership in the reference table, date order, observation count against the text, redaction leaks |
| `references/` | Entity and relation docs, the CFR headline lookup, six quality systems (plus device QMSR subsystems), the deficiency-theme vocabulary |
| `workbench/template.yaml` | GMP compliance analyst persona with citation discipline (`FEI · date · Obs n`) and starter questions |
| `crosswalk.yaml` | PRODUCT → the central `drug` axis, for joins with fda-product-labels and pharmacovigilance graphs |

### Key design decisions

- **Observations are named by a unique key** (`FEI3015144909/2026-09-08/OBS2`),
  never by their headline. The same headline is cited at hundreds of firms, and
  epistract merges entities on `(name, type)`. The headline becomes a
  `CITATION_TEXT` entity, which *should* merge: it is the cross-firm hub.
- **The domain ships its own epistemic module.** Without it, epistract's
  biomedical fallback labels "failed to", "were not" and "did not" as
  `negative`, so every 483 deficiency would read as a non-finding.
- **Sites are named by FEI-stable short names** (`SCA Pharmaceuticals (FEI
  3013736415)`), because printed firm names drift between years. Documents are
  dated by their printed dates; the fda483 filename date is the FOIA record
  date, which can be a year later.
- **Structured keys are excluded from `/epistract:enhance` v2 entity
  resolution** (`entity_resolution.skip_types`). `…/OBS2` and `…/OBS3` score
  0.92 lexical similarity, above the 0.85 auto-merge bar. This needed a small
  core hook: `core/entity_resolution_v2.domain_skip_types`, read by
  `core/cli.py` enhance. Domains without the key behave exactly as before.

## Test it from this working copy

This branch (`feature/fda-483-domain`) is a git worktree of the epistract
fork, at `~/Projects/epistract-fda483`. The installed plugin is not touched.

```bash
cd ~/Projects/epistract-fda483

# Unit and integration tests for the domain
.venv/bin/python -m pytest tests/test_fda_483_domain.py tests/test_domain_display.py -q

# Offline rebuild of the reference corpus (extractions are checked in)
.venv/bin/python core/run_sift.py build tests/corpora/10_fda_483/output --domain fda-483
.venv/bin/python -c "from pathlib import Path; from core.label_epistemic import analyze_epistemic; \
  analyze_epistemic(Path('tests/corpora/10_fda_483/output'), 'fda-483', narrate=False)"
.venv/bin/python core/run_sift.py view tests/corpora/10_fda_483/output
```

To use the slash commands against this copy instead of the installed plugin,
start Claude Code with the working copy as the plugin directory:

```bash
claude --plugin-dir ~/Projects/epistract-fda483
# then, with a bundle from the downloader:
/epistract:init my-483s --domain fda-483
/epistract:add-files ~/Projects/483s-downloader/data/bundles/<name>/*.txt --project my-483s
/epistract:ingest ~/Projects/483s-downloader/data/bundles/<name> --domain fda-483
```

## Tested on

`tests/corpora/10_fda_483` (scenario S10): 20 real records from the FDA reading
room. Four single 483s (STAQ Pharma, three Baxter sites) and three inspection
chains: Juno Therapeutics (483, EIR, response), SCA Pharmaceuticals Little Rock
(five 483s 2014–2025 and a response) and SCA's second site (five inspections
2018–2026 including an Amended 483, and a response). `expected.json` holds the
hand-labelled structure the regression test checks: per-document observation
counts and keys, inspections per site, response dates and business-day
timeliness, disputes, repeat themes shared by the SCA sites and their shared
corporate SOPs. Against blind hand labels: 67/67 chain observations, 26/26
repeat findings, 3/3 response timeliness to the day.

## Known gaps (v0.2)

- **Quality-system convention.** Aseptic-area and EM findings (211.42(c)(10))
  are filed under Facilities and Equipment; a reader without
  `references/six-systems.md` often says Production. 82% agreement with gold.
- **Gold covers drug/biologic and 503B only.** Device, BIMO, GLP, blood and PET
  483s and warning letters are untested.
- **No establishment / FEI crosswalk axis.** `crosswalks/pharma.yaml` has none,
  and adding one is a core change.
- **Bi-temporal layer:** `core/epistemic_temporal.py` has no per-domain hook.
  Supersession is handled in this domain's epistemic module instead.
- `ingest --enrich` stays clinicaltrials-only. Enrichment for 483s belongs in
  the downloader's metadata header (offline by design).

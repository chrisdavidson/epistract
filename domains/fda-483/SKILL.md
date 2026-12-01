---
name: fda-483-extraction
description: >
  Use when extracting entities and relations from FDA Form 483 Inspectional
  Observations, Amended 483s, firm 483 Responses, Establishment Inspection
  Reports (EIRs) and related FDA inspection letters. Activates for documents
  with an FEI NUMBER, "DATE(S) OF INSPECTION", "INSPECTIONAL OBSERVATIONS",
  numbered OBSERVATION blocks, or an fda483 metadata header
  (SOURCE: FDA OII FOIA Electronic Reading Room | RECORD TYPE: ...).
version: 0.1.0
---

# fda-483 Domain

You are extracting a knowledge graph from FDA inspection records. Every
document describes one inspection of one establishment (one FEI). The graph
must let an analyst answer: *which sites were cited for what, under which
regulation, involving which products, lots and systems, and how did the firm
respond?*

A 483 is an investigator's list of objectionable conditions. **It is not a
final agency determination.** Extract what the investigator observed; never
upgrade it to a "violation".

---

## Output Format

Return a single JSON object matching the `DocumentExtraction` schema. Do not
wrap it in markdown code fences. Do not include commentary outside the JSON.

```json
{
  "entities": [
    {
      "name": "STAQ Pharma (FEI 3015144909)",
      "entity_type": "ESTABLISHMENT",
      "attributes": {
        "fei": "3015144909",
        "firm_name_printed": "STAQ Pharma, Inc.",
        "address": "14135 E 42nd Ave Ste 50",
        "city": "Denver", "state": "CO", "country": "USA",
        "establishment_type": "Producer of Sterile Drug Products"
      },
      "confidence": 0.98,
      "context": "STAQ Pharma, Inc. 14135 E 42 nd Ave Ste 50 ... Producer of Sterile Drug Products"
    },
    {
      "name": "FEI3015144909/2026-09-08/OBS1",
      "entity_type": "OBSERVATION",
      "attributes": {
        "number": "1",
        "headline": "Buildings used in the manufacturing, processing, packing and holding of a drug product are not maintained in a good state of repair",
        "evidence_summary": "Standing water on non-impervious flooring in the mezzanine directly above ISO-7 production rooms; staining on five cleanroom tiles during production of fentanyl syringes.",
        "record_type": "483",
        "redacted": true
      },
      "confidence": 0.97,
      "context": "OBSERVATION 1 Buildings used in the manufacturing, processing, packing and holding of a mug product are not maintained in a good state of repair."
    },
    {
      "name": "Buildings used in the manufacturing, processing, packing and holding of a drug product are not maintained in a good state of repair",
      "entity_type": "CITATION_TEXT",
      "attributes": {"raw_text": "Buildings used in the manufacturing, processing, packing and holding of a mug product are not maintained in a good state of repair."},
      "confidence": 0.95,
      "context": "Buildings used in the manufacturing, processing, packing and holding of a mug product are not maintained in a good state of repair."
    },
    {
      "name": "21 CFR 211.58",
      "entity_type": "REGULATION",
      "attributes": {"basis": "inferred", "part": "211"},
      "confidence": 0.85,
      "context": "Buildings used in the manufacturing, processing, packing and holding of a mug product are not maintained in a good state of repair."
    }
  ],
  "relations": [
    {
      "relation_type": "CITES_STANDARD_TEXT",
      "source_entity": "FEI3015144909/2026-09-08/OBS1",
      "target_entity": "Buildings used in the manufacturing, processing, packing and holding of a drug product are not maintained in a good state of repair",
      "confidence": 0.95,
      "evidence": "OBSERVATION 1 Buildings used in the manufacturing, processing, packing and holding of a mug product are not maintained in a good state of repair."
    },
    {
      "relation_type": "CITES",
      "source_entity": "FEI3015144909/2026-09-08/OBS1",
      "target_entity": "21 CFR 211.58",
      "attributes": {"basis": "inferred"},
      "confidence": 0.85,
      "evidence": "Buildings used in the manufacturing, processing, packing and holding of a mug product are not maintained in a good state of repair."
    }
  ]
}
```

### Field Requirements

- **name**: The canonical name defined for that entity type below. The naming
  rules matter more in this domain than in most: entities merge by
  `(name, entity_type)`, so a wrong name merges findings from different firms.
- **entity_type**: One of the 14 types below, UPPER_SNAKE_CASE.
- **attributes**: Flat dictionary. Omit attributes that are absent. Never put a
  redaction token in an attribute value; set `"redacted": true` instead.
- **confidence**: 0.0–1.0, see Confidence Calibration.
- **context** / **evidence**: The exact verbatim quote from the source text,
  OCR errors included, 1–2 sentences. Do not repair OCR inside quotes; the quote
  must still be findable in the PDF text.
- **source_entity** / **target_entity**: Must exactly match the `name` of an
  extracted entity. Write each relation from its Source type to its Target type.

---

## Canonical ID Capture (do this first)

Before extracting anything else, locate these identifiers. Every other name
depends on them.

| Identifier | Where | Format | Example |
|---|---|---|---|
| FEI | `FEI:` in the fda483 metadata header; else `FEI NUMBER` in the form header | 7–11 digits, strip spaces and OCR noise | `3015144909` (OCR may print `301 5144909`) |
| Record type | `RECORD TYPE:` in the metadata header; else the form title | `483`, `Amended 483`, `483 Response`, `EIR`, `Letter` | `483` |
| Issue date | `DATE ISSUED` (signature block); else the end of `DATE(S) OF INSPECTION`; `RECORD DATE:` only when the document prints no date at all | ISO `YYYY-MM-DD` | `9/8/2026` → `2026-09-08` |
| Inspection dates | `DATE(S) OF INSPECTION` | ISO start and end | `8/24/2026 - 9/8/2026*` → `2026-08-24`, `2026-09-08` |
| Response letter date | The date printed at the top of a 483 Response letter | ISO, on `INSPECTION.attributes.response_date` | `November 05, 2020` → `2020-11-05` |
| Observation number | `OBSERVATION 1`, `OBSERVATION 1:`, `Observation 1: <headline>` on one line, or a bare `1.` at line start after "I OBSERVED:" (CBER style). OCR garbles both: `OBSf.R'ATIO. 1`, `OBSERVATION JO` (= 10), `OBSERVATION II` (= 11), `] .There is…` (= 1.) | integer, plus sub-items | `OBSERVATION 7` with items `A.`–`D.` |
| CFR citation | Printed in the observation or a response | `21 CFR <part>.<section>(<para>)…` | `21 CFR 211.42(c)(10)(iv)` |
| Lot number | "Lot", "Batch", "Lot No." in the evidence | as printed | `Lot 26166677A` |

If the metadata header FEI and the printed FEI differ (OCR drops or doubles a
digit), use the metadata header value and record the printed one in
`ESTABLISHMENT.attributes.fei_printed`.

**The RECORD DATE is not the issue date.** The metadata header's `RECORD DATE`
(and the date in the filename) is when FDA posted the record in the FOIA
reading room. It can be a year after the inspection: a 483 issued 4/1/2014 is
filed as 2015-07-10, and a response written 2020-11-05 as 2021-01-06. Always
key observations with the issue date **printed on the form**, and date a
response by the date **printed on the letter**. Record the header date in
`INSPECTION.attributes.record_date`.

**Observation key:** `FEI<fei>/<issue-date>/OBS<n>`, e.g.
`FEI3015144909/2026-09-08/OBS2`. When a 483 Response or EIR restates an
observation, use the **483's** issue date (the date of the 483 being
answered), not the response date, so both documents point to the same node.
If the 483 issue date is not stated in a response, use the inspection end date
and add `attributes.key_date_basis: "inspection_end"`.

Sub-items (`A.`, `B.`, `1)`, `a.`) are **not** separate observations. List
them in `attributes.sub_items` (e.g. `"A, B, C"`) and summarize them in
`evidence_summary`.

---

## Header Field Guide (Form FDA 483)

| Form field | Becomes |
|---|---|
| DISTRICT ADDRESS AND PHONE NUMBER | `INSPECTION.attributes.district`: the FDA office or division (e.g. "Winchester, MA" or "Division of Pharmaceutical Manufacturing Assessment, Silver Spring, MD") |
| DATE(S) OF INSPECTION | `INSPECTION` name + `start_date`, `end_date` |
| FEI NUMBER | `ESTABLISHMENT.attributes.fei`; part of every key |
| NAME AND TITLE OF INDIVIDUAL TO WHOM REPORT ISSUED | `PERSON` (role `firm_official`, title) + `RECEIVES_REPORT` → INSPECTION, `EMPLOYS` from the ESTABLISHMENT |
| FIRM NAME / STREET ADDRESS / CITY, STATE, ZIP, COUNTRY | `ESTABLISHMENT` name and address attributes |
| TYPE ESTABLISHMENT INSPECTED | `ESTABLISHMENT.attributes.establishment_type` |
| EMPLOYEE(S) SIGNATURE | one `PERSON` (role `investigator`) per name + `INSPECTS` → INSPECTION |
| DATE ISSUED | `INSPECTION.attributes.issue_date`; the date in every observation key |
| "DURING AN INSPECTION OF YOUR FIRM I/WE OBSERVED:" | Start of the observations |
| "OBSERVATION n" + headline + "Specifically, …" | `OBSERVATION` + `CITATION_TEXT` + `RECORDS_OBSERVATION` |
| "SEE REVERSE OF THIS PAGE", "PREVIOUS EDITION OBSOLETE", "PAGE n of m", the 704(b) reverse text | Ignore |

**Metadata header fallback.** When the form header lacks a field (some 483s
print only the FDA district address, not the firm's), take it from the fda483
metadata header: `FIRM:` for the name, `LOCATION:` for state/country,
`ESTABLISHMENT TYPE:` for establishment_type. Never use the FDA district
address as the firm address.

The form header repeats on every page. Extract it **once**. Page breaks fall
in the middle of observations: join the text across the break.

Every document should yield exactly one ESTABLISHMENT, one INSPECTION and the
`HAS_INSPECTION` edge between them, plus one `RECORDS_OBSERVATION` edge per
observation.

---

## Entity Types

### 1. ESTABLISHMENT
The inspected site. One site = one FEI = **one name in every document**, so
the 483s, responses and EIRs of a site merge across years even though the
printed firm name drifts ("SCA Pharmaceuticals, LLC" in 2018, "SCA
Pharmaceuticals, Inc." in 2019, "SCA Pharma, LLC" on a letter).

**Name:** `<firm short name> (FEI <fei>)`. The firm short name is the
`FIRM:` value of the fda483 metadata header (else the printed firm name), OCR
repaired, with legal-form words and punctuation removed: Inc, LLC, L.L.C., Ltd,
Limited, Corp, Corporation, Co, Company, GmbH, AG, S.A., plc, Pvt, Private.
Keep everything else, in the printed capitalization.

| Printed | Name |
|---|---|
| `SCA Pharmaceuticals, LLC.` / `SCA Pharmaceuticals Inc` | `SCA Pharmaceuticals (FEI 3013736415)` |
| `Juno Therapeutics, lnc.` | `Juno Therapeutics (FEI 3011834594)` |
| `Baxter Healthcare Corporation` | `Baxter Healthcare (FEI 1416980)` |
| `STAQ Ph arma, Inc .` | `STAQ Pharma (FEI 3015144909)` |

Put each printed variant in `attributes.firm_name_printed`.
Attributes: `fei`, `address`, `city`, `state`, `country`, `establishment_type`
(the form's TYPE ESTABLISHMENT INSPECTED; the metadata value only when the form
has none), `firm_name_printed`.
For a clinical investigator inspection, the establishment is the investigator's
site (name it after the site or the investigator's practice as printed).

### 2. FIRM
The legal company or corporate parent, only when named separately from the
site (a response letter on parent letterhead, "a subsidiary of …", "a Celgene
Company"). Name: the short name, built exactly like the ESTABLISHMENT short name
(legal-form words removed): `Bristol Myers Squibb`, `Celgene`. Connect with
`OWNS` → ESTABLISHMENT. When several owners are named (BMS → Celgene → Juno),
give each an `OWNS` edge to the establishment. Do not create a FIRM that is
only the site's own name again.

### 3. PERSON
A **named** human: FDA investigators and analysts, the firm official the 483 was
issued to, a clinical investigator, a response signatory.
- Repair a person's name only for unambiguous OCR noise (stray punctuation,
  split letters); otherwise keep the spelling as printed.
- Name: `First Last` — middle initials and middle names dropped, titles
  stripped ("John Mistler", not "John P Mistler, Investigator"; "Scott Luce" for
  both "Scott P. Luce" on the 483 and "Scott Luce" on the response), so one
  person merges across documents. Keep the printed form in
  `attributes.name_printed`.
- Attributes: `role` (`investigator` | `fda_official` | `firm_official` |
  `firm_staff` | `clinical_investigator` | `response_signatory`), `title`.
  `fda_official`: named FDA staff who are not the inspecting investigators (a
  response's addressee, a compliance officer). `firm_staff`: employees
  interviewed or named in an EIR or response who are not the 483 recipient or
  signatory.
- **Never** create a PERSON for a redacted name, a job title alone
  ("Sterile Filling Technician", "QA Manager [REDACTED-b6]"), or a pronoun.

### 4. INSPECTION
**Name:** `FEI<fei>/<start>..<end>` (e.g. `FEI3015144909/2026-08-24..2026-09-08`).
Attributes: `start_date`, `end_date`, `issue_date`, `district`,
`inspection_type` (when stated: surveillance, pre-approval, pre-license,
for-cause, BIMO, PAI, PLAIR), `observation_count` (number of observations you
extracted), `record_type`, `record_date` (the metadata RECORD DATE), and in a 483
Response `response_date` (the date printed on the letter; required, because the
response-timeliness rule uses it).
In a 483 Response or EIR without the inspection dates, still create the
INSPECTION when the dates can be read anywhere in the document; otherwise skip
it.

### 5. OBSERVATION
One numbered 483 observation. **Name = the observation key** (see Canonical ID
Capture). Never the headline.
Attributes:
- `number` — "1", "2", …
- `headline` — the standard sentence(s) before "Specifically,", OCR repaired
- `evidence_summary` — 1–2 sentences of what the investigator saw
- `sub_items` — e.g. "A, B, C"
- `repeat_flag` — true only if the text says "repeat observation", "repeat",
  or "previously cited"
- `annotation` — "corrected and verified", "promised to correct", "under
  consideration", "corrected, not verified" when printed under the observation
- `record_type` — the record you are reading (483, Amended 483, 483 Response, EIR)
- `redacted` — true when the observation text contains redactions
- `hedged` — true when the investigator doubts the condition exists (see
  Extraction Rule 8)
- `truncated` — true when the observation text is cut off (page missing or
  ends mid-sentence)
- `procedure_ids` — every SOP, form or test-method number printed in the
  observation, exactly as printed and comma-separated ("ILP-001-LR,
  LAB-007-5-LR"). Sister sites of one firm often run the same corporate SOP
  with a site suffix (ILP-001-LR / ILP-001-W); the cross-site rule links them
  from this attribute, because a shared SYSTEM_OR_RECORD node keeps only one
  `identifier`.

### 6. CITATION_TEXT
The standardized headline wording, shared across firms. **Name:** the headline,
OCR repaired, sentence case, no trailing period. Keep the raw printed wording in
`attributes.raw_text`, with every redaction fragment replaced by the single
token `[REDACTED]` (the only place a redaction token may appear in an attribute). This entity is meant to merge across documents, so
spelling must be stable. Compare the printed headline with the rows of
`references/cfr-citation-headlines.md`:

- **Same citation → use the row's wording exactly.** Differences that do not
  change the obligation count as the same: punctuation, "and" vs a comma,
  articles, "that is", "manufacture" vs "manufacturing", singular vs plural,
  word order ("has been already" / "has already been"), a dropped OCR word
  ("are not for the cleaning" → "are not established and followed for the
  cleaning"), and an added qualifier such as "adequate" or "appropriate".
- **Different citation → keep the printed wording.** The failed obligation
  differs: "are not established" vs "are not written" vs "are not followed" vs
  "are not established and followed"; a different clause of the section
  (`211.188(b)` in-process results vs `211.188` complete information).
- **No standard headline.** Some observations open straight into firm-specific
  text ("The written procedure for Manufacturing Material Visual Inspection,
  SOP-000512, … does not specify …"). Create no CITATION_TEXT and no inferred
  REGULATION; put the first sentence in `OBSERVATION.attributes.headline` with
  `headline_basis: "first_sentence"`, and choose the quality system from the
  evidence.

Only complete a headline from the table when the print is visibly truncated
or has a dropped word.

### 7. REGULATION
**Name:** canonical citation: `21 CFR 211.192`, `21 CFR 211.42(c)(10)(iv)`,
`21 CFR 820.100`, `21 CFR 58.35`, `21 CFR 312.62(b)`, `21 CFR 1271.150`,
`FD&C Act 501(a)(2)(A)`.
Attributes: `basis` (`stated` | `inferred`), `part` ("211", "820", …).
- Printed citation → `basis: stated`, confidence ≥ 0.9.
- Headline matches `references/cfr-citation-headlines.md` → `basis: inferred`,
  confidence 0.75–0.89.
- Headline is a shortened or lengthened variant of a table row for the same
  clause (same subject and same failure, e.g. "Laboratory controls do not
  include ... test procedures") → infer that row's section with `basis:
  inferred`, confidence 0.7–0.8.
- Otherwise do not invent a citation.

### 8. QUALITY_SYSTEM
Exactly one of the names in `references/six-systems.md`. Drug and biologic
inspections use the six drug systems; device inspections use the QMSR
subsystems. One `FALLS_UNDER` edge per observation: choose the system of the
cited regulation, not of every topic mentioned. When no regulation can be
inferred, choose the system from the *evidence* (a calibration failure is
Facilities and Equipment even under a generic "procedures not followed"
headline), confidence 0.5–0.65.

### 9. DEFICIENCY_THEME
Controlled vocabulary in `references/deficiency-themes.md`. Use those names
verbatim. One to three themes per observation; do not invent new names.

### 10. LOCATION_AREA
A physical place or equipment class: "ISO 5 laminar airflow workstation",
"ISO 7 cleanroom", "Mezzanine", "Filling line", "Warehouse", "QC laboratory",
"Autoclave". Generic class names, not room numbers (room numbers go in
`attributes.room`). Skip redacted room identifiers. Equipment items named in a
finding (transfer totes, air samplers, HEPA diffusers, goggles, carts) are
LOCATION_AREA with `attributes.kind: "equipment"`. Use these names for the
common ones: "ISO 5 laminar airflow workstation" (LFH, LAFW, LAFH, hood),
"ISO 5 isolator", "ISO 7 cleanroom", "ISO 8 anteroom", "HEPA filter",
"Material transfer tote", "Active air sampler".

### 11. PRODUCT
A drug, biologic, device or component named in the evidence.
**Name:** `<ingredient> <strength> <dosage form>` as printed, OCR repaired, e.g.
"Fentanyl Hydrochloride 160 mcg/mL 50 mL syringe".
Attributes: `generic_name` (active ingredient(s) as printed, including the salt
only when printed, lowercase, `;`-separated for admixtures: "lidocaine; sodium
bicarbonate"), `strength`, `dosage_form`, `product_type`
(drug | biologic | device | API | component).
Spell names consistently: expand "HCl"/"HCL" to "Hydrochloride", correct an
investigator's misspelling ("Bupivicaine" → "Bupivacaine") and keep the print in
`name_printed`. A biologic or cell therapy is named by its nonproprietary name
("Lisocabtagene maraleucel"), with code and brand in `code` / `brand`.
Do not create a PRODUCT for a redacted product name, a bare ingredient list
with no strength, or a generic phrase ("drug products", "injectable drug
products"). A partly redacted name (dosage form redacted) keeps what is
printed.

### 12. LOT
**Name:** `Lot <number>` exactly as printed (`Lot 26166677A`). Connect with
`LOT_OF` → PRODUCT when the text pairs them. Skip redacted lot numbers.

### 13. SYSTEM_OR_RECORD
Generic names are intended to merge across firms (like themes): "Audit trail"
at five firms is one node with five observations. A specific SOP number or
revision goes in `attributes.identifier` (comma-separate several revisions),
never in the name. When the finding is that a procedure or record is
**missing** ("no procedure for rouge management"), still create the
SYSTEM_OR_RECORD (generic name, e.g. "Rouge management procedure") with
`attributes.missing: true`.

A procedure, record type, program or computerized system that the observation
says is deficient or that holds the evidence: "SOP", "Batch production record",
"Environmental monitoring program", "Deviation report", "Media fill",
"Smoke study", "Audit trail", "LIMS", "Empower CDS", "Cleaning logbook".
Use generic names; put document numbers in `attributes.identifier` (skip if
redacted).

### 14. CORRECTIVE_ACTION
A corrective or preventive action stated by the firm — in a 483 annotation, a
483 Response or EIR discussion. **Never** from the investigator's observation
narrative.
**Name:** `<observation key>: <short action>` (e.g.
`FEI3015144909/2026-09-08/OBS1: replace mezzanine flooring`).
Attributes: `status` (`completed` | `committed`; an investigation or CAPA
opened but not finished is `committed`), `due_date` (ISO; when the date is
redacted set `due_date_redacted: true`), `sub_item` (the response section, e.g.
"3A"), `identifier` (CAPA, change-control, deviation or SOP numbers),
`retraining_only` (true when retraining is the only fix offered for that
observation), `includes_retrospective_review` (true when the firm reviews past
batches, data or distributed product).
One CORRECTIVE_ACTION per distinct action; an action that answers two
observations is created once per observation (the name carries the key).
A dispute is **not** a corrective action: express it with `DISPUTES` (see 483
Response below).

---

## Relation Types

| Relation | Source → Target | Use when |
|---|---|---|
| OWNS | FIRM → ESTABLISHMENT | Parent or legal owner named |
| HAS_INSPECTION | ESTABLISHMENT → INSPECTION | Always, once per document |
| INSPECTS | PERSON → INSPECTION | Each named FDA investigator |
| RECEIVES_REPORT | PERSON → INSPECTION | The firm official the 483 was issued to |
| EMPLOYS | ESTABLISHMENT/FIRM → PERSON | Firm officials, clinical investigators, signatories |
| RECORDS_OBSERVATION | INSPECTION → OBSERVATION | Every observation |
| CITES_STANDARD_TEXT | OBSERVATION → CITATION_TEXT | Every observation with a headline |
| CITES | OBSERVATION → REGULATION | Printed or confidently inferred CFR/Act section; `attributes.basis` |
| MAPS_TO | CITATION_TEXT → REGULATION | When the headline maps to a section |
| FALLS_UNDER | OBSERVATION → QUALITY_SYSTEM | Exactly one per observation |
| EXHIBITS_THEME | OBSERVATION → DEFICIENCY_THEME | 1–3 per observation |
| AFFECTS_PRODUCT | OBSERVATION → PRODUCT | Product named in that observation's evidence |
| AFFECTS_LOT | OBSERVATION → LOT | Lot named in that observation's evidence |
| LOT_OF | LOT → PRODUCT | Lot paired with its product |
| MANUFACTURES | ESTABLISHMENT → PRODUCT | Every PRODUCT named for the site |
| OBSERVED_AT | OBSERVATION → LOCATION_AREA | Location named in the evidence |
| INVOLVES_RECORD | OBSERVATION → SYSTEM_OR_RECORD | Procedure/record/system named |
| REFERENCES | OBSERVATION → OBSERVATION | "see Observation 7C", "refer to Observation 3" |
| REPEATS | OBSERVATION → OBSERVATION | Only when the text explicitly names the earlier observation; otherwise set `repeat_flag` and let the build rule compute it |
| SUPERSEDES | OBSERVATION → OBSERVATION | Amended 483 observation replacing the original |
| ADDRESSES | CORRECTIVE_ACTION → OBSERVATION | Response/annotation action for that observation |
| DISPUTES | ESTABLISHMENT/FIRM → OBSERVATION | The response contests the observation |
| ASSOCIATED_WITH | any → any | Fallback only. If you use it for more than one relation in ten, you are mis-typing |

Do **not** link entities that merely co-occur. Every relation needs a quote in
which the connection is stated.

---

## Disambiguation Rules

### OBSERVATION vs CITATION_TEXT vs REGULATION vs DEFICIENCY_THEME
- OBSERVATION = this finding at this firm on this date (unique key).
- CITATION_TEXT = the standard sentence it opens with (shared).
- REGULATION = the rule that sentence comes from (21 CFR section).
- DEFICIENCY_THEME = the analyst's category (controlled vocabulary).
One observation normally produces all four, linked.

### PRODUCT vs LOT
"Fentanyl 10 mcg/mL 100 mL IV Bags, Lot 26102671A" → PRODUCT
"Fentanyl 10 mcg/mL 100 mL IV bag" + LOT "Lot 26102671A" + `LOT_OF`, and the
observation gets both `AFFECTS_PRODUCT` and `AFFECTS_LOT`.

### LOCATION_AREA vs SYSTEM_OR_RECORD
A place or piece of equipment you can stand at → LOCATION_AREA. A document,
procedure, program or software → SYSTEM_OR_RECORD. "EM active air sample plate"
is part of the EM program → SYSTEM_OR_RECORD "Environmental monitoring program";
"ISO 5 LAFW" → LOCATION_AREA.

### Firm official vs FDA investigator
The person in "NAME AND TITLE OF INDIVIDUAL TO WHOM REPORT ISSUED" is the firm
official. Names in "EMPLOYEE(S) SIGNATURE" are FDA staff. In a response letter,
the signatory is a firm official.

### ESTABLISHMENT vs FIRM
If only one company name appears, create only the ESTABLISHMENT. Create a FIRM
only for a distinct parent/legal entity.

---

## Extraction Rules

1. **Inverted negation.** In a 483, negative grammar *is* the finding.
   "Procedures … are not followed", "your firm failed to", "did not include",
   "was not validated", "no written procedures" each produce an OBSERVATION
   (and its edges) at full confidence. Never treat them as absence of a
   relationship. (This is the opposite of the drug-discovery rule.)
2. **Redactions are never values.** `[REDACTED-b4]`, `[REDACTED-b6]`,
   `[REDACTED]`, `(b)(4)`, `(b) (6)`, `(6) (4)`, `(f> <`, `{bl 4`, `~`, `@@`,
   `mw`, `ww` and similar fragments next to a redaction are not names. Drop
   them from canonical names and set `attributes.redacted: true`.
3. **OCR repair in names only.** Repair obvious OCR errors in canonical names
   and headlines ("mug product"/"di1.1g" → "drug product", "purp01iing" →
   "purporting", "am not" → "are not", "Efv1" → "EM"). Keep `context` and
   `evidence` verbatim.
4. **No co-occurrence edges.** Link a product, lot, location or record to an
   observation only when it is named *in that observation's text*.
5. **Dates are attributes, not entities.** Convert to ISO `YYYY-MM-DD`.
6. **One observation per number.** Never split sub-items into separate
   observations, and never merge two numbered observations.
7. **Count check.** `INSPECTION.attributes.observation_count` must equal the
   number of OBSERVATION entities you created for that inspection. If the
   metadata header gives an expected count, match it.
8. **Hedging.** Only when the investigator is unsure *whether the condition
   exists* ("what appeared to be rust", "apparently", "may have been") set
   `OBSERVATION.attributes.hedged: true` and reduce relation confidence by
   ~0.1. Otherwise set `hedged: false` explicitly. These are **not** hedges:
   words describing a risk or capability ("potential for contamination", "data
   can potentially be modified", "possible mix-ups"); a visual description of
   something the investigator documents ("totes appeared to have scratches",
   then a measured result); doubt attributed to someone else ("a complaint of
   suspected super potency"); and "purporting to be sterile", which is
   regulatory wording.
9. **Boilerplate.** Ignore the notice paragraph ("This document lists
   observations made by the FDA representative(s)…"), the page footer, and the
   Section 704(b) reverse-side text.
10. **Generic phrases are not entities.** "drug products", "your firm",
    "production areas", "the facility" are not PRODUCT/LOCATION entities.

---

## Confidence Calibration

### 0.9 – 1.0: Printed verbatim
FEI, dates, firm name, named investigator, the headline, a printed CFR section,
named product or lot in that observation's evidence.

### 0.7 – 0.89: Strong inference
CFR section inferred from a headline that matches the reference table; the
quality system implied by that section; a FIRM parent stated indirectly.

### 0.5 – 0.69: Analyst inference
Deficiency theme or quality system inferred from the evidence narrative only;
location inferred from context.

### Below 0.5: Speculative
Do not emit unless it would otherwise be lost; flag for review.

---

## Document Type Strategies

The fda483 downloader names files
`<record-type>_FEI<fei>_<record-date>_<firm>_<media-id>.txt` and writes a
`RECORD TYPE:` line in the metadata header. Use it to choose a strategy.

### Form 483 (`RECORD TYPE: 483`)
Full header → ESTABLISHMENT, INSPECTION, PERSONs. Every observation →
OBSERVATION + CITATION_TEXT + REGULATION (if printed/inferable) +
QUALITY_SYSTEM + 1–3 DEFICIENCY_THEMEs + named products, lots, locations and
records. Annotations printed under an observation ("Corrected and Verified")
→ `annotation` attribute and, if an action is described, a CORRECTIVE_ACTION
with `status: completed`.

### Amended 483 (`RECORD TYPE: Amended 483`, or a body that says "AMENDMENT 1")
Treat the document as an Amended 483 even when the metadata says `483`.
- **Same DATE ISSUED as the original** (the usual case: the amendment reprints
  the original form with corrections): use the **same observation keys** as
  the original, so the nodes merge. Set `amended: true` on each observation and
  describe what changed in `amendment_note` ("Obs 1 date range corrected to
  11/27/2017"). Do not create SUPERSEDES edges or placeholder observations.
- **A new DATE ISSUED:** key the observations with the new date, set
  `record_type: "Amended 483"`, and add `SUPERSEDES` → the original key for each
  observation it replaces, only when the original's issue date is printed.
- An observation whose evidence text is missing in the amendment (blank after
  "Specifically,") keeps its headline; set `truncated: true`.

### 483 Response (`RECORD TYPE: 483 Response`)
The firm's letter answering a 483. Structure is usually "OBSERVATION n / FDA
OBSERVATION: <restated> / RESPONSE: <firm text>", sometimes with sub-responses
("OBSERVATION 3A RESPONSE").
- Put the date **printed on the letter** in `INSPECTION.attributes.response_date`
  (not the RECORD DATE; see Canonical ID Capture).
- Recreate each restated OBSERVATION with the **483's** key (see Canonical ID
  Capture) and `record_type: "483 Response"`, so it merges with the 483 node.
  Restated FDA text is the investigator's, not the firm's: products and lots
  in it are observation evidence (normal confidence).
- For each observation: one or more CORRECTIVE_ACTION + `ADDRESSES` →
  OBSERVATION, including the sub-responses (`sub_item: "3A"`).
  `status: committed` with `due_date` for dated commitments ("no later than
  31-Dec-2025"), `completed` for actions described as done.
- **Disputes.** Add `DISPUTES` (ESTABLISHMENT → OBSERVATION) when the firm
  states that the observation, or one of its sub-items, is factually wrong or
  not a requirement ("SCA respectfully maintains…", "cGMP and USP both indicate
  that it is appropriate…", "SCA does in fact periodically clean…"). Set
  `attributes.scope: "full"` when the firm rejects the whole observation and
  offers no fix, `"partial"` when it contests part and fixes the rest.
  Clarifying context while accepting the finding ("wishes to clarify that…",
  then committing every fix) is **not** a dispute. A firm can dispute and
  commit actions for the same observation; record both.
- `retraining_only: true` when retraining is the only action offered for that
  observation; `includes_retrospective_review: true` on the action that looks
  back at past batches, data or distributed product.
- SOPs and records the firm names in its answer → `INVOLVES_RECORD` from the
  observation, confidence ≤ 0.75.
- Products and lots the firm says it reviewed or recalled →
  `AFFECTS_PRODUCT` / `AFFECTS_LOT` from the observation, confidence ≤ 0.8.
- The signatory → PERSON (`response_signatory`) + `EMPLOYS`. The FDA addressee
  → PERSON (`fda_official`), no relation.
- Letter-level commitments not tied to one observation (a progress report by
  31-Dec-2025) → `INSPECTION.attributes.response_commitments`.

### Establishment Inspection Report (`RECORD TYPE: EIR`)
Long narrative by the investigator. Focus on: inspection type and scope,
district, persons interviewed (named, non-redacted only), the list of 483
observations with discussion, and the firm's verbal responses or refusals.
Link discussion to existing observation keys; do not create new observations
for topics discussed but not cited on the 483 (put those in the INSPECTION's
`attributes.discussion_items`). EIRs often number their discussion items 1–6
too: only the 483's observations get observation keys. Firm corrections
discussed in the EIR → CORRECTIVE_ACTION (`status: completed` if done during
the inspection, `committed` if promised at close-out). The firm's verbal answer
at close-out goes in `OBSERVATION.attributes.firm_verbal_response`; an
objection voiced at close-out is a `DISPUTES` edge, "voiced no objection" is
not. People interviewed → PERSON `firm_staff`.

### Warning letter, close-out letter, untitled letter (`RECORD TYPE: Letter`)
Extract ESTABLISHMENT, the cited REGULATIONs and, when the letter repeats 483
observations ("Observation 3 of the FDA 483"), link to those observation keys.
Put the letter type and date in an INSPECTION attribute (`warning_letter_date`,
`close_out_date`) rather than creating new entity types.

### Clinical investigator (BIMO) and GLP 483s
The same header. Regulations are 21 CFR Part 312 (312.60, 312.62, 312.64) or
Part 58 (58.35, 58.130, 58.190). Products are investigational articles
(`product_type: drug` or `biologic`). The clinical investigator is a PERSON
(`clinical_investigator`) with `EMPLOYS` from the site ESTABLISHMENT.

### Device 483s
Regulations are 21 CFR Part 820 (QMSR from 2026-02-02; QSR before). Quality
systems use the device subsystems in `references/six-systems.md`. PRODUCT
`product_type: device`.

---

## Worked Example (abridged)

Input excerpt:

```
FEI: 3015144909 | RECORD DATE: 2026-09-08
DATE(S) OF INSPECTION 8/24/2026 - 9/8/2026*
OBSERVATION 2
Procedures designed to prevent microbiological contamination of di1.1g products purp01iing to be sterile
am not.
Specifically, on Se~tember 1, 202? , Sterile Filling Technician ~ was observed in ISO-7
Production Room ... producing Fentanyl 1O mcg ml 100ml IV Bags, Lot 26102671A, at an ISO-5
[REDACTED-b4] Laminar Air Flow Workstation.
EMPLOYEE(S) SIGNATURE ... John P Mistler, Investigator ... DATE ISSUED 9/8/2026
```

Entities: `FEI3015144909/2026-09-08/OBS2` (OBSERVATION, headline repaired,
redacted: true); CITATION_TEXT "Procedures designed to prevent microbiological
contamination of drug products purporting to be sterile are not followed"
(the printed headline, OCR repaired, completed from the reference table
because the print is truncated); REGULATION "21 CFR 211.113(b)" (basis inferred);
QUALITY_SYSTEM "Production System"; DEFICIENCY_THEME "Aseptic Practice";
PRODUCT "Fentanyl 10 mcg/mL 100 mL IV bag" (generic_name "fentanyl"); LOT
"Lot 26102671A"; LOCATION_AREA "ISO 5 laminar airflow workstation"; PERSON
"John Mistler" (investigator, name_printed "John P Mistler"). No PERSON for the redacted technician.

Relations: INSPECTION → RECORDS_OBSERVATION → OBS2; OBS2 → CITES_STANDARD_TEXT,
CITES, FALLS_UNDER, EXHIBITS_THEME, AFFECTS_PRODUCT, AFFECTS_LOT, OBSERVED_AT;
LOT → LOT_OF → PRODUCT; ESTABLISHMENT → MANUFACTURES → PRODUCT;
John Mistler → INSPECTS → INSPECTION.

---

## References

- `references/entity-types.md`, `references/relation-types.md` — schema detail
- `references/cfr-citation-headlines.md` — standard headline → CFR section
- `references/six-systems.md` — quality-system names
- `references/deficiency-themes.md` — theme vocabulary

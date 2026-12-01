# fda-483 entity types

Generated from domain.yaml. Extraction rules are in SKILL.md.

## ESTABLISHMENT

The inspected facility, identified by FEI number, firm name as printed, address and FDA establishment type (e.g. Outsourcing Facility, Producer of Sterile Drug Products, Finished Pharmaceutical Manufacturer, Clinical Investigator).

- Display family: Actors
- Hint: Take FIRM NAME, STREET ADDRESS, CITY/STATE/ZIP/COUNTRY, FEI NUMBER and TYPE ESTABLISHMENT INSPECTED from the 483 header or the fda483 metadata header
- Hint: Name it '<firm short name> (FEI <fei>)': the metadata FIRM value without Inc/LLC/Ltd/Corp/GmbH and punctuation, identical in every document for that FEI; attributes: fei, address, city, state, country, establishment_type, firm_name_printed
- Hint: One ESTABLISHMENT per FEI. A clinical investigator's site is an ESTABLISHMENT too

## FIRM

The legal company or corporate parent that owns or operates the establishment, when named separately from the site (e.g. 'Baxter International' for 'Baxter Oncology GmbH').

- Display family: Actors
- Hint: Only create when the text names a parent or legal entity distinct from the establishment

## PERSON

A named FDA investigator or analyst, or the firm official the 483 was issued to. Attributes: role (investigator | firm_official | clinical_investigator), title. Never a redacted employee.

- Display family: Actors
- Hint: Firm official from 'NAME AND TITLE OF INDIVIDUAL TO WHOM REPORT ISSUED'
- Hint: Investigators from 'EMPLOYEE(S) SIGNATURE' (strip the trailing title such as 'Investigator')
- Hint: Job titles of redacted employees ('Sterile Filling Technician [REDACTED-b6]') are NOT persons

## INSPECTION

One FDA inspection: start and end dates, the 483 issue date, FDA district/office address, and inspection type (surveillance, pre-approval, for-cause, BIMO, PAI) when stated.

- Display family: Evidence
- Hint: Name 'FEI<fei>/<start>..<end>' with ISO dates from DATE(S) OF INSPECTION; attributes: start_date, end_date, issue_date, district, inspection_type, observation_count
- Hint: A trailing '*' on the date range means an inspection day was not consecutive; ignore it

## OBSERVATION

One numbered observation from a 483 (or the 483 observation restated in a response or EIR). Name is the unique key FEI<fei>/<issue-date>/OBS<n>. Attributes: number, headline, evidence_summary, sub_items, repeat_flag, annotation, record_type, redacted.

- Display family: Conditions
- Hint: Recognize 'OBSERVATION 1', 'OBSERVATION 1:', and bare '1.' numbering
- Hint: headline = the sentence(s) before 'Specifically,'; evidence_summary = 1-2 sentence summary of what follows
- Hint: repeat_flag true only when the text says 'repeat observation' or 'previously cited'
- Hint: annotation = 'corrected and verified' | 'promised to correct' | 'under consideration' when printed

## CITATION_TEXT

The standardized headline wording of an observation, shared across firms (e.g. 'Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not followed'). Merges across documents by design.

- Display family: Concepts
- Hint: Repair OCR in the name ('mug product' -> 'drug product', 'am not' -> 'are not'); keep the raw wording in attributes.raw_text

## REGULATION

The requirement an observation maps to: a 21 CFR section (211.113(b), 211.192, 820.100, 58.35, 312.62, 600.14), an FD&C Act section (501(a)(2)(A) insanitary conditions, 503B), or an FDA guidance. Attribute basis = stated | inferred.

- Display family: Concepts
- Hint: Use the canonical form '21 CFR 211.192'; keep paragraph suffixes when printed
- Hint: If not printed, infer from the headline using references/cfr-citation-headlines.md and set basis: inferred

## QUALITY_SYSTEM

One of FDA's six drug quality systems — Quality System, Facilities and Equipment System, Materials System, Production System, Packaging and Labeling System, Laboratory Control System — or, for devices, a QMSR subsystem (Management, Design Controls, CAPA, Production and Process Controls, Records/Documents/Change Control, Material Controls, Facility and Equipment Controls).

- Display family: Concepts
- Hint: Use exactly the names in references/six-systems.md

## DEFICIENCY_THEME

A cross-cutting theme from the controlled vocabulary in references/deficiency-themes.md (e.g. Aseptic Practice, Environmental Monitoring, Data Integrity, OOS Investigations, Cleaning Validation, Quality Unit Oversight).

- Display family: Concepts
- Hint: Pick from references/deficiency-themes.md; do not invent new theme names

## LOCATION_AREA

A specific area, room, line or equipment class in the facility (ISO 5 LAFW, ISO 7 cleanroom, mezzanine, filling line, autoclave, warehouse, QC laboratory).

- Display family: Concepts

## PRODUCT

A drug, biologic, device or component named in the evidence, with strength and dosage form (e.g. 'Fentanyl Hydrochloride 160 mcg/mL 50 mL syringe'). Attribute generic_name holds the active ingredient (salt kept) for the crosswalk drug axis.

- Display family: Interventions
- Hint: attributes: generic_name, strength, dosage_form; never a redacted product

## LOT

A batch or lot number cited as affected (e.g. 'Lot 26166677A').

- Display family: Interventions
- Hint: Name 'Lot <number>' exactly as printed; skip redacted lot numbers

## SYSTEM_OR_RECORD

A procedure, record type, program or computerized system named in the evidence (SOP, batch record, EM program, deviation report, LIMS, Empower CDS, audit trail, logbook, media fill record).

- Display family: Evidence

## CORRECTIVE_ACTION

A corrective or preventive action the firm states or commits to — in a 483 annotation, a 483 Response or an EIR discussion. Attributes: status (completed | committed | disputed), due_date, retraining_only (true when the only fix is retraining).

- Display family: Evidence
- Hint: Name by a short description of the action prefixed with the observation key (e.g. 'FEI3015144909/2026-09-08/OBS1: repair mezzanine flooring')
- Hint: Only from response text, annotations or EIR discussion, never from the 483 observation narrative itself

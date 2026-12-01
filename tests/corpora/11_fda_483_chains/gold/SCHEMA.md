# Gold label schema (one JSON file per chain: gold/<chain>.json)

Labels are written by a human-style reader from the source text alone, without
looking at the fda-483 domain's SKILL.md, epistemic.py, or any extraction.

```json
{
  "chain": "juno | sca-little-rock | sca-3013736415",
  "fei": "3011834594",
  "documents": [
    {
      "file": "<filename in docs/>",
      "doc_type": "483 | Amended 483 | 483 Response | EIR",
      "letter_or_issue_date": "YYYY-MM-DD",          // 483 issue date, or the date printed on the response letter
      "inspection_start": "YYYY-MM-DD", "inspection_end": "YYYY-MM-DD",   // null if not stated
      "firm_name_as_printed": "...",
      "investigators": ["..."],                        // FDA staff names printed (not redacted)
      "observations": [                                // 483s only, in document order
        {"n": 1, "headline": "first sentence, verbatim-ish",
         "quality_system": "Quality | Facilities and Equipment | Materials | Production | Packaging and Labeling | Laboratory Control",
         "themes": ["<from THEMES list, 1-3>"],
         "cfr_printed": ["21 CFR ..."],                // only if the document prints a citation; else []
         "products": ["..."], "lots": ["..."],         // only names/lot numbers printed (not redacted)
         "numbering_style": "OBSERVATION n | n. | other"}
      ],
      "responses": [                                   // 483 Responses only: one per 483 observation
        {"obs_n": 1, "addressed": true, "disputed": false, "partially_disputed": false,
         "action_types": ["procedure revision | retraining | retrospective review | CAPA | equipment/facility change | validation/qualification | testing | investigation | product action (recall/hold) | other"],
         "retraining_only": false, "retrospective_review": true,
         "commitment_dates": ["YYYY-MM-DD"],           // dates the firm commits to complete something
         "completed_dates": ["YYYY-MM-DD"],            // dates it says actions were already completed
         "evidence": "short quote"}
      ],
      "eir": {                                         // EIRs only
        "observations_discussed": [1,2,3],
        "firm_verbal_responses": [{"obs_n": 1, "summary": "...", "promised_correction": true, "disputed": false}],
        "corrections_during_inspection": ["..."],
        "refusals": ["..."],
        "people": [{"name": "...", "role": "firm_official | fda_staff", "title": "..."}],
        "products": ["..."],
        "other_key_facts": ["..."]
      },
      "parsing_pitfalls": ["OCR, numbering, redaction issues a parser would trip on"]
    }
  ],
  "repeat_findings": [                                 // same deficiency recurring across inspections of this FEI
    {"theme": "<THEMES>", "occurrences": [{"file": "...", "obs_n": 2}],
     "strength": "same specific failure | same theme only", "note": "why you judge them repeats"}
  ],
  "response_timeliness": [{"response_file": "...", "form_file": "...", "business_days": 16, "note": "..."}],
  "notes": ["anything else a test should assert"]
}
```

THEMES: Aseptic Practice; Environmental Monitoring; Media Fills and Process Simulation;
Smoke Studies and Airflow; HVAC and Pressure Differentials; Sterilization Validation;
Sterility and Endotoxin Testing; Cleaning and Disinfection; Cleaning Validation;
Contamination Control; Insanitary Conditions; Facility Maintenance; Pest Control;
Equipment Qualification; Computerized Systems; Data Integrity; Investigations and OOS;
CAPA Effectiveness; Quality Unit Oversight; Written Procedures; Training; Batch Records;
Process Validation; Component Testing; Supplier Control; Laboratory Controls;
Laboratory Records; Method Validation; Release Testing; Stability Program; Labeling Control;
Complaint Handling; Annual Product Review; Design Controls; Protocol Compliance;
Clinical Records; Investigational Product Accountability

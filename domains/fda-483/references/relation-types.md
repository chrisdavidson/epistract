# fda-483 relation types

Generated from domain.yaml. Direction is Source → Target.

| Relation | Source | Target | Category | Review | Description |
|---|---|---|---|---|---|
| OWNS | FIRM | ESTABLISHMENT | organizational |  | A FIRM owns or operates an ESTABLISHMENT. |
| HAS_INSPECTION | ESTABLISHMENT | INSPECTION | regulatory |  | An ESTABLISHMENT was inspected in an INSPECTION. |
| INSPECTS | PERSON | INSPECTION | regulatory | yes | A PERSON (FDA investigator) conducted the INSPECTION. |
| RECEIVES_REPORT | PERSON | INSPECTION | regulatory | yes | A PERSON (firm official) is the individual the 483 was issued to for the INSPECTION. |
| EMPLOYS | ESTABLISHMENT, FIRM | PERSON | organizational | yes | An ESTABLISHMENT or FIRM employs the named PERSON (firm official or clinical investigator). |
| RECORDS_OBSERVATION | INSPECTION | OBSERVATION | regulatory |  | An INSPECTION resulted in the OBSERVATION. |
| CITES_STANDARD_TEXT | OBSERVATION | CITATION_TEXT | structural |  | An OBSERVATION opens with the standardized CITATION_TEXT. |
| CITES | OBSERVATION | REGULATION | regulatory | yes | An OBSERVATION cites or maps to a REGULATION. Attribute basis = stated | inferred. |
| MAPS_TO | CITATION_TEXT | REGULATION | regulatory |  | A CITATION_TEXT is the standard wording of a REGULATION. |
| FALLS_UNDER | OBSERVATION | QUALITY_SYSTEM | structural |  | An OBSERVATION falls under one QUALITY_SYSTEM. |
| EXHIBITS_THEME | OBSERVATION | DEFICIENCY_THEME | association |  | An OBSERVATION exhibits a DEFICIENCY_THEME. |
| AFFECTS_PRODUCT | OBSERVATION | PRODUCT | causal | yes | An OBSERVATION names a PRODUCT made or held under the cited condition. |
| AFFECTS_LOT | OBSERVATION | LOT | causal | yes | An OBSERVATION names a LOT made or held under the cited condition. |
| LOT_OF | LOT | PRODUCT | structural |  | A LOT is a batch of a PRODUCT. |
| MANUFACTURES | ESTABLISHMENT | PRODUCT | organizational |  | An ESTABLISHMENT makes, compounds, tests or holds a PRODUCT. |
| OBSERVED_AT | OBSERVATION | LOCATION_AREA | association |  | An OBSERVATION was made at a LOCATION_AREA. |
| INVOLVES_RECORD | OBSERVATION | SYSTEM_OR_RECORD | association |  | An OBSERVATION involves a SYSTEM_OR_RECORD (a deficient SOP, record, program or computerized system). |
| REFERENCES | OBSERVATION | OBSERVATION | structural |  | An OBSERVATION refers to another OBSERVATION ('see Observation 7C'). |
| REPEATS | OBSERVATION | OBSERVATION | association |  | An OBSERVATION repeats an earlier OBSERVATION at the same FEI (stated as 'repeat observation', or computed after build by the repeat_observations rule). |
| SUPERSEDES | OBSERVATION | OBSERVATION | provenance |  | An OBSERVATION from an Amended 483 supersedes the original OBSERVATION. |
| ADDRESSES | CORRECTIVE_ACTION | OBSERVATION | regulatory |  | A CORRECTIVE_ACTION addresses an OBSERVATION (from a 483 annotation, 483 Response or EIR). |
| DISPUTES | ESTABLISHMENT, FIRM | OBSERVATION | regulatory | yes | An ESTABLISHMENT or FIRM disputes an OBSERVATION in its response. |
| ASSOCIATED_WITH | any | any | association |  | Fallback relation when no other type applies. More than 10% of relations falling back means the schema needs work. |

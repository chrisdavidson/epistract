# Standard 483 headline → regulation lookup

Used by the extractor to map an observation's headline to a REGULATION with
`basis: inferred` when the 483 does not print the section, and to give
CITATION_TEXT a stable spelling. Headlines below are the wording FDA
investigators use (from the FDA inspection citation data and the sample 483s).
Variants that change the failed obligation ("not established" vs "not
written" vs "not followed") are different citations: keep the printed wording.
Differences that do not (punctuation, "and" vs a comma, "manufacture" vs
"manufacturing", word order, an added "adequate") are the same citation: use
the row's wording. See SKILL.md, CITATION_TEXT.

Columns: **Headline (canonical CITATION_TEXT)** | **Regulation** | **Quality system** | **Typical themes**

## Drugs and biologics — 21 CFR Parts 210/211

| Headline | Regulation | Quality system | Themes |
|---|---|---|---|
| The responsibilities and procedures applicable to the quality control unit are not in writing and fully followed | 21 CFR 211.22(d) | Quality System | Quality Unit Oversight; Written Procedures |
| The responsibilities and procedures applicable to the quality control unit are not fully followed | 21 CFR 211.22(d) | Quality System | Quality Unit Oversight |
| The quality control unit lacks authority to review production records to assure that no errors have occurred | 21 CFR 211.22(a) | Quality System | Quality Unit Oversight; Batch Records |
| The quality control unit lacks the responsibility and authority to approve or reject all procedures or specifications impacting on the identity, strength, quality and purity of drug products | 21 CFR 211.22(c) | Quality System | Quality Unit Oversight |
| Employees engaged in the manufacture and processing of a drug product lack the training required to perform their assigned functions | 21 CFR 211.25(a) | Quality System | Training |
| Buildings used in the manufacturing, processing, packing and holding of a drug product are not maintained in a good state of repair | 21 CFR 211.58 | Facilities and Equipment System | Facility Maintenance |
| Buildings used in the manufacture, processing, packing or holding of a drug product are not free of infestation by rodents, birds, insects, and other vermin | 21 CFR 211.56(a) | Facilities and Equipment System | Facility Maintenance; Pest Control |
| Separate or defined areas to prevent contamination or mix-ups are deficient | 21 CFR 211.42(c) | Facilities and Equipment System | Contamination Control |
| The control systems necessary to prevent contamination or mix-ups are deficient | 21 CFR 211.42(c) | Facilities and Equipment System | Contamination Control |
| Aseptic processing areas are deficient regarding the system for monitoring environmental conditions | 21 CFR 211.42(c)(10)(iv) | Facilities and Equipment System | Environmental Monitoring |
| Aseptic processing areas are deficient regarding the system for cleaning and disinfecting the room and equipment to produce aseptic conditions | 21 CFR 211.42(c)(10)(v) | Facilities and Equipment System | Cleaning and Disinfection |
| Aseptic processing areas are deficient regarding air supply filtered through high-efficiency particulate air filters under positive pressure | 21 CFR 211.42(c)(10)(iii) | Facilities and Equipment System | HVAC and Pressure Differentials |
| Floors, walls, and ceilings in aseptic processing areas are not smooth, hard surfaces that are easily cleanable | 21 CFR 211.42(c)(10)(i) | Facilities and Equipment System | Facility Maintenance |
| Equipment used in the manufacture, processing, packing or holding of drug products is not of appropriate design to facilitate operations for its intended use and cleaning and maintenance | 21 CFR 211.63 | Facilities and Equipment System | Equipment Qualification |
| Equipment and utensils are not cleaned, maintained and sanitized at appropriate intervals to prevent contamination that would alter the safety, identity, strength, quality or purity of the drug product | 21 CFR 211.67(a) | Facilities and Equipment System | Cleaning and Disinfection |
| Equipment and utensils are not cleaned and maintained at appropriate intervals to prevent malfunctions | 21 CFR 211.67(a) | Facilities and Equipment System | Equipment Qualification |
| Written procedures are not established and followed for the cleaning and maintenance of equipment, including utensils, used in the manufacture, processing, packing or holding of a drug product | 21 CFR 211.67(b) | Facilities and Equipment System | Cleaning Validation; Written Procedures |
| Routine calibration of automatic, mechanical, and electronic equipment is not performed according to a written program designed to assure proper performance | 21 CFR 211.68(a) | Facilities and Equipment System | Equipment Qualification |
| Appropriate controls are not exercised over computers or related systems to assure that changes in master production and control records or other records are instituted only by authorized personnel | 21 CFR 211.68(b) | Facilities and Equipment System | Data Integrity; Computerized Systems |
| Each component is not tested for conformity with all appropriate written specifications for purity, strength, and quality | 21 CFR 211.84(d)(2) | Materials System | Component Testing |
| Your firm failed to establish adequate written procedures for production and process controls designed to assure that the drug products you manufacture have the identity, strength, quality, and purity they purport or are represented to possess | 21 CFR 211.100(a) | Production System | Process Validation; Written Procedures |
| Written production and process control procedures are not followed in the execution of production and process control functions | 21 CFR 211.100(b) | Production System | Written Procedures |
| Control procedures are not established which monitor the output and validate the performance of those manufacturing processes that may be responsible for causing variability in the characteristics of in-process material and the drug product | 21 CFR 211.110(a) | Production System | Process Validation |
| Procedures designed to prevent objectionable microorganisms in drug products not required to be sterile are not established and followed | 21 CFR 211.113(a) | Production System | Contamination Control |
| Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not established, written, and followed | 21 CFR 211.113(b) | Production System | Aseptic Practice; Written Procedures |
| Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not followed | 21 CFR 211.113(b) | Production System | Aseptic Practice |
| Procedures designed to prevent microbiological contamination of drug products purporting to be sterile did not include adequate validation of the aseptic and sterilization process | 21 CFR 211.113(b) | Production System | Media Fills and Process Simulation; Sterilization Validation |
| Laboratory controls do not include the establishment of scientifically sound and appropriate specifications, standards, sampling plans and test procedures designed to assure that drug products conform to appropriate standards of identity, strength, quality and purity | 21 CFR 211.160(b) | Laboratory Control System | Laboratory Controls |
| Established specifications, standards, sampling plans, test procedures, and laboratory control mechanisms are not followed and documented at the time of performance | 21 CFR 211.160(a) | Laboratory Control System | Laboratory Controls; Data Integrity |
| Testing and release of drug product for distribution do not include appropriate laboratory determination of satisfactory conformance to the final specifications and identity and strength of each active ingredient prior to release | 21 CFR 211.165(a) | Laboratory Control System | Release Testing |
| The statistical quality control criteria fail to include appropriate acceptance levels and rejection levels | 21 CFR 211.165(d) | Laboratory Control System | Release Testing |
| The accuracy, sensitivity, specificity, and reproducibility of test methods have not been established and documented | 21 CFR 211.165(e) | Laboratory Control System | Method Validation |
| There is no written testing program designed to assess the stability characteristics of drug products | 21 CFR 211.166(a) | Laboratory Control System | Stability Program |
| The written stability testing program is not followed | 21 CFR 211.166(a) | Laboratory Control System | Stability Program |
| Each batch of drug product purporting to be sterile and pyrogen-free is not laboratory tested to determine conformance to such requirements | 21 CFR 211.167(a) | Laboratory Control System | Sterility and Endotoxin Testing |
| Procedures for the preparation of master production and control records are not followed | 21 CFR 211.186(a) | Production System | Batch Records |
| The batch production and control records are deficient in that they do not include in-process control results | 21 CFR 211.188(b) | Production System | Batch Records |
| There is a failure to thoroughly review any unexplained discrepancy and the failure of a batch or any of its components to meet any of its specifications whether or not the batch has been already distributed | 21 CFR 211.192 | Quality System | Investigations and OOS; CAPA Effectiveness |
| Written records of investigations into unexplained discrepancies do not always include the conclusions and follow-up | 21 CFR 211.192 | Quality System | Investigations and OOS |
| Written records are not always made of investigations into unexplained discrepancies and the failure of a batch or any of its components to meet specifications | 21 CFR 211.192 | Quality System | Investigations and OOS |
| Laboratory records do not include a description of the sample received for testing | 21 CFR 211.194(a)(1) | Laboratory Control System | Laboratory Records; Data Integrity |
| Laboratory records do not include complete data derived from all tests necessary to assure compliance with established specifications and standards | 21 CFR 211.194(a) | Laboratory Control System | Laboratory Records; Data Integrity |
| Written procedures describing the handling of all written and oral complaints regarding a drug product are deficiently written or followed | 21 CFR 211.198(a) | Quality System | Complaint Handling |
| Written procedures are not followed for evaluations conducted at least annually to review records associated with a representative number of batches | 21 CFR 211.180(e) | Quality System | Annual Product Review |
| Labeling and packaging materials are not examined and controlled to assure correct labeling | 21 CFR 211.130 | Packaging and Labeling System | Labeling Control |
| There is no quality control unit | 21 CFR 211.22(a) | Quality System | Quality Unit Oversight |
| Clothing of personnel engaged in the manufacture, processing, packing and holding of drug products is not appropriate for the duties they perform | 21 CFR 211.28(a) | Production System | Aseptic Practice |
| Aseptic processing areas are deficient regarding systems for maintaining any equipment used to control the aseptic conditions | 21 CFR 211.42(c)(10)(vi) | Facilities and Equipment System | Equipment Qualification; HVAC and Pressure Differentials |
| Buildings used in the manufacture, processing, packing or holding of drug products are not maintained in a clean and sanitary condition | 21 CFR 211.56(a) | Facilities and Equipment System | Cleaning and Disinfection; Insanitary Conditions |
| Records are not kept for the maintenance and inspection of equipment | 21 CFR 211.67(c) | Facilities and Equipment System | Equipment Qualification |
| Each lot of components, drug product containers, and closures is not withheld from use until the lot has been sampled, tested, examined, and released by the quality control unit | 21 CFR 211.84(a) | Materials System | Component Testing |
| Actual yield and percentages of theoretical yield are not determined at the conclusion of each appropriate phase of manufacturing of the drug product | 21 CFR 211.103 | Production System | Batch Records |
| Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not established | 21 CFR 211.113(b) | Production System | Aseptic Practice; Written Procedures |
| Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not established and followed | 21 CFR 211.113(b) | Production System | Aseptic Practice; Written Procedures |
| Procedures designed to prevent microbiological contamination of drug products purporting to be sterile are not written | 21 CFR 211.113(b) | Production System | Written Procedures |
| The results of the examination of the packaged and labeled products were not documented in the batch production or control records | 21 CFR 211.134(c) | Packaging and Labeling System | Labeling Control; Batch Records |
| Deviations from written test procedures are not justified to assure compliance with established specifications and standards | 21 CFR 211.160(a) | Laboratory Control System | Laboratory Controls |
| Each batch of drug product required to be free of objectionable microorganisms is not tested through appropriate laboratory testing | 21 CFR 211.165(b) | Laboratory Control System | Release Testing; Sterility and Endotoxin Testing |
| The written stability program for drug products does not include reliable, meaningful and specific test methods | 21 CFR 211.166(a)(3) | Laboratory Control System | Stability Program; Method Validation |
| Batch production and control records do not include complete information relating to the production and control of each batch | 21 CFR 211.188 | Production System | Batch Records |
| Procedures describing the handling of written and oral complaints related to drug products are deficiently written or followed | 21 CFR 211.198(a) | Quality System | Complaint Handling |

## Compounding (FD&C Act 503A / 503B)

| Headline | Regulation | Quality system | Themes |
|---|---|---|---|
| Drug products were prepared, packed, or held under insanitary conditions whereby they may have become contaminated with filth or rendered injurious to health | FD&C Act 501(a)(2)(A) | Facilities and Equipment System | Insanitary Conditions; Aseptic Practice |
| The labels of your outsourcing facility's drug products are deficient | FD&C Act 503B(a)(10) | Packaging and Labeling System | Labeling Control |
| You compound drugs that are essentially a copy of one or more approved drugs | FD&C Act 503B(a)(5) | Quality System | Compounding Eligibility |

## Devices — 21 CFR Part 820 (QMSR from 2026-02-02; QS regulation sections shown for older 483s)

| Headline | Regulation | Quality system | Themes |
|---|---|---|---|
| Procedures for corrective and preventive action have not been adequately established | 21 CFR 820.100 | CAPA | CAPA Effectiveness |
| Procedures for receiving, reviewing, and evaluating complaints by a formally designated unit have not been adequately established | 21 CFR 820.198 | CAPA | Complaint Handling |
| Procedures for design control have not been adequately established | 21 CFR 820.30 | Design Controls | Design Controls |
| A process whose results cannot be fully verified by subsequent inspection and test has not been adequately validated according to established procedures | 21 CFR 820.75(a) | Production and Process Controls | Process Validation |
| Procedures to ensure that all purchased or otherwise received product and services conform to specified requirements have not been adequately established | 21 CFR 820.50 | Material Controls | Supplier Control |
| Management with executive responsibility has not ensured that the quality policy is understood, implemented and maintained at all levels of the organization | 21 CFR 820.20 | Management | Quality Unit Oversight |

## Clinical investigators, IRBs, GLP, blood and tissue

| Headline | Regulation | Quality system | Themes |
|---|---|---|---|
| An investigation was not conducted in accordance with the investigational plan | 21 CFR 312.60 | Quality System | Protocol Compliance |
| Failure to prepare or maintain adequate and accurate case histories with respect to observations and data pertinent to the investigation | 21 CFR 312.62(b) | Quality System | Clinical Records; Data Integrity |
| Failure to maintain adequate records of the disposition of the drug | 21 CFR 312.62(a) | Materials System | Investigational Product Accountability |
| The quality assurance unit did not perform the required inspections and audits | 21 CFR 58.35 | Quality System | Quality Unit Oversight |
| The nonclinical laboratory study was not conducted in accordance with the protocol | 21 CFR 58.130(a) | Quality System | Protocol Compliance |
| Written standard operating procedures are not maintained or followed for all steps in the collection, processing, compatibility testing, storage and distribution of blood and blood components | 21 CFR 606.100(b) | Quality System | Written Procedures |
| Records are not maintained concurrently with the performance of each significant step | 21 CFR 606.160(a) | Quality System | Batch Records; Data Integrity |
| Procedures are not established and maintained to prevent the introduction, transmission, or spread of communicable diseases by HCT/Ps | 21 CFR 1271.150 | Quality System | Contamination Control |

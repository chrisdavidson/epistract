# Extractor brief (fda-483 domain, corpus 11)

You extract entities and relations from FDA inspection documents into epistract
extraction JSON, following the fda-483 domain's extraction prompt exactly.

1. Read IN FULL first: /home/chrisdavidson/Projects/epistract-fda483/domains/fda-483/SKILL.md
   and the references it points to in domains/fda-483/references/
   (cfr-citation-headlines.md, six-systems.md, deficiency-themes.md, entity-types.md, relation-types.md).
2. Format example (structure only, different documents):
   tests/corpora/10_fda_483/output/extractions/483_fei3015144909_2026_09_08_staq_pharma_inc_196834.json
3. Read each assigned document IN FULL from
   tests/corpora/11_fda_483_chains/output/ingested/<doc_id>.txt (read in parts with offset/limit;
   never skip pages). Paths are relative to /home/chrisdavidson/Projects/epistract-fda483.
4. Write tests/corpora/11_fda_483_chains/output/extractions/<doc_id>.json with keys:
   document_id (= doc_id), document_path "", chunks_processed 1, entities[], relations[],
   cost_usd 0, model_used "claude-subagent", domain_name "fda-483", chunk_size 0,
   extracted_at (ISO timestamp), error null.
   entity: {name, entity_type, attributes, confidence, context}
   relation: {relation_type, source_entity, target_entity, confidence, evidence}
   Every relation endpoint must be the exact `name` of an entity in the same file.
5. Validate: python3 -c "import json;json.load(open(PATH))", and check every relation
   endpoint exists and every relation's source/target types are allowed by domain.yaml.

Do NOT read tests/corpora/11_fda_483_chains/gold/ (the answer key) or other agents' extractions
in corpus 11.

Cross-document keys matter: a 483 Response or EIR that discusses observation n of a
483 must use the SAME observation key as the 483, exactly as SKILL.md specifies,
so the nodes merge. Take every date from the document text as SKILL.md says; do
not trust the date in the filename.

Reply with: per document — entity and relation counts, observation count, and for
responses/EIRs how many observations got ADDRESSES/DISPUTES; then a list of every place
SKILL.md was ambiguous, silent, or wrong for these documents (be specific: quote the
text that caused trouble). That list is as important as the extraction.

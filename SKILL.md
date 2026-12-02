---
name: verifiable-literature-translation
description: "Translate scientific papers or requested passage ranges with paragraph-level bilingual alignment, locked terminology, cross-page/cross-column continuity, protected numbers, units, equations and citations, source locations, and quality checks. Use for literature translation, long-document continuation, glossary-driven translation, bilingual parallel text, or translation verification (文献翻译、长文续译、双语对照、术语一致性、译文核验). Do not use for summaries, reading QA without translation, or computational paper reproduction."
---

# Verifiable literature translation

Produce a complete, traceable translation, not a summary or polished rewrite. Keep the requested language, scope, terminology, and output_contract authoritative. Resolve all supporting paths from the directory containing this SKILL.md (`SKILL_DIR`), never from the current working directory.

## 1. Establish the contract and save early

1. In the official Harness, read `/input/case.json` and `/input/task.md` first; inspect the actual files under `/input/` and read `environment/resources.yaml` for declared tools. Otherwise use the user's source files, requested range, target language, glossary, and output directory.
2. Record the exact `case_id`, requested source range, target language, and every original `output_contract` field with its nesting and type. Read the real PDF/material; never infer content from a title, label, or domain tag.
3. Work under `/app/work` and write final artifacts under `/app/output` in the Harness. Create directories as needed. Start a monotonic timer and track model requests, including retries. As soon as the contract is known, save a type-correct `/app/output/result.json` with `status: "partial"`, the exact `case_id`, every original contract field, and concrete pending uncertainty. After every accepted translation batch, refresh the contract-bound main result, counts, and uncertainty so the latest usable work survives interruption. Use type-correct empty values where possible; use `null` for an unknown scalar rather than inventing `0`, `false`, or text.
4. Build `/app/work/source_segments.jsonl` before translating. Each line is one source unit with a stable `segment_id`, exact extracted `source`, and `source_location` (`page_start`, `page_end`, `section`, `role`, and sentence range when available). See `references/format-and-example.md`. Initialize `/app/output/translation.jsonl` in exactly the same order with every source ID, unchanged source/location, empty target, `status: "untranslated"`, and a pending reason; later replace those records by ID without changing order.

### Budget and recovery

The official limits are 900 seconds and 64 model requests. Prioritize a complete usable draft over auxiliary prose or exhaustive terminology extraction.

- Limit reconnaissance and seed terminology to 8 requests. Start translation once the requested source inventory is usable.
- Use batches of roughly 400–700 words at paragraph boundaries. Request only new JSONL records, without narrative or repeated context records. If output is malformed or truncated, retry once and then split the batch; never repeatedly regenerate accepted IDs.
- At 600 seconds or 48 requests, enter completion-only mode: fill missing units and original contract fields, stop glossary expansion and style polishing, and defer optional review until every requested unit has a usable status.
- Stop new model calls by 820 seconds and reserve the remaining time for deterministic audit/render and final result reconciliation. Resume an interrupted run from the first incomplete ID rather than starting over.

## 2. Parse and segment the actual source

- Prefer the declared PDF text tool or `pdftotext -layout`; preserve page breaks. Check page count, empty/garbled pages, reading order, and repeated headers/footers. Render relevant pages when columns, equations, tables, or captions are ambiguous. If no usable text layer exists, use the declared OCR tool and inspect the rendered page; never treat OCR output as certain without checking.
- Segment at semantic paragraph boundaries in reading order. Join a paragraph across pages/columns only when syntax and layout show continuation; retain the full page range under the first segment ID. Do not merge across a heading, caption, list boundary, or a new paragraph. Exclude only confirmed running headers/footers, and log each exclusion with page and exact text in `change_records`. Reconcile extracted page count with the PDF and inspect pages with unexpectedly little text before declaring coverage complete.
- Cover every requested title, abstract, heading, body paragraph, list item, footnote, figure/table caption, table header and cell, displayed/inline equation and equation number, in-text citation marker, and any pagination/other running text not explicitly excluded. If the task says to exclude only a repeated running header, retain page numbers as `pagination` records. Do not deduplicate repeated scientific statements. For a full-document request, inventory bibliography entries even when preserving them untranslated; follow the task if it explicitly requires their translation.
- If a page or object remains unreadable, retain its segment with empty or faithfully transcribed source, `status: "unreadable"`, a precise location, and an uncertainty entry. Do not silently skip it.

## 3. Lock terminology before translation

1. Extract user-supplied, recurring, abbreviation-bearing, and meaning-bearing terms from the requested scope; do not delay the first translation to glossary every quantity or symbol. Prefer the user's glossary, then consistent usage supported by the source; do not import unsupported domain facts.
2. Write `/app/output/glossary.tsv` with base columns `term_id`, `source_term`, `target_term`, `source_segment_id`, `note`. When needed, add `source_aliases` and `retired_target_terms`; separate multiple values with ` || `. Give each concept one stable target translation, record abbreviation expansion on first use and aliases when later occurrences use them, and keep symbols unchanged. Before replacing an established translation during backfill, add the old wording to `retired_target_terms` so residual variants—including strings containing the new term—are detectable.
3. During every batch, carry forward only relevant locked rows. Apply the glossary in the title, abstract, body, captions, tables, and conclusion, and declare the corresponding term ID on every translated record whose source contains a locked term or alias. After the first complete draft, perform one bounded global consistency pass: find all affected segments by glossary ID and source-term occurrence, revise only inconsistent targets, and backfill earlier segments. Record old/new terms, affected IDs, and reason in `change_records`; do not regenerate unaffected text. Freeze terminology after this pass except for a demonstrated error.

## 4. Translate incrementally with alignment

- Translate in source order using the budgeted batches at paragraph boundaries. Include the previous sentence and locked terms only as context; never emit the context twice. Replace the corresponding preallocated records in `/app/output/translation.jsonl` immediately after each accepted batch, preserving source order and all untouched IDs.
- Each final record contains `segment_id`, unchanged `source`, `target`, the same `source_location`, `glossary_ids`, `translation_note`, and `status` (`translated`, `preserved`, `untranslated`, or `unreadable`). Keep routine notes short, for example `直译；无已识别歧义。` For a genuine risk—pronoun, negation, exception, modality, comparison, causality, or concession—inspect the exact source/target phrases and state the verified relation or ambiguity concisely. For a cross-segment pronoun, identify the antecedent segment ID in the note. Do not add repetitive commentary to inflate evidence.
- Preserve meaning rather than merely fluency: resolve pronouns from the actual antecedent; retain negation, modality, comparison, causality, concession, scope, and qualifiers such as “only”, “approximately”, and “not significant”. Do not strengthen or weaken a claim.
- Preserve numbers, signs, decimal precision, ranges, units, equation content/numbers, figure/table labels, and citation markers exactly unless the task explicitly specifies a notation conversion. Translate surrounding prose, not mathematical symbols. Keep DOI/URLs intact. Do not invent LaTeX for an unreadable equation image.
- Preserve table row/column correspondence and translate captions, headers, and cells. Preserve bibliographic entries in their original language unless translation is requested. Use `preserved` only for deliberately untranslated equations, symbols, or bibliography records, with the reason in the note.

## 5. Render, audit, repair

Run the standard-library script when Python is available (`python3`, or `python` after checking):

```bash
python3 "$SKILL_DIR/scripts/audit_translation.py" \
  --source /app/work/source_segments.jsonl \
  --translation /app/output/translation.jsonl \
  --glossary /app/output/glossary.tsv \
  --report /app/output/qa_report.json \
  --render /app/output/bilingual.md
```

The script validates the source inventory, reconciles source/final IDs, source text and locations, rejects out-of-order records, checks that every translated occurrence of a locked term or alias carries its term ID and target translation, detects retired target terms after backfill, and compares numbers, units, bracket citations, and inline/display math. It also flags empty preserved targets and apparently verbatim translated prose, emits conservative review warnings when English negation, approximation, modality, causality, concession, or comparison cues lack a common Chinese counterpart, summarizes page/role coverage, records input hashes, and renders the bilingual file in source order. Audit findings are evidence for repair, not a quality score. Repair missing/duplicate/out-of-order IDs, unchanged-source/location mismatches, unfinished requested units, and glossary/protected-token errors before optional polishing. Backfill affected terminology and rerun until no error remains. Inspect every relation warning against the exact source and target spans; retain a correct nonstandard rendering with a concise note, but repair any weakened or omitted relation. Inspect other warnings against the source rather than changing correct notation blindly. If the script is unavailable, manually perform the same checks and write both outputs; do not abandon the translation.

Only after a complete usable draft exists, perform a bounded semantic review of risk-bearing and flagged segments. Finally verify: no requested source ID is missing, duplicated, or out of source order; every final target is aligned to its unchanged source and page/section/sentence location; all requested roles are covered; terminology is consistent across sections; and all unresolved items appear in `uncertainty` with a segment ID, specific reason, and manual takeover point.

## 6. Final result and honest status

Make the final revision of `/app/output/result.json` after reconciliation; this does not conflict with the early checkpoint. Preserve the exact `case_id` and every original `output_contract` field at its required location and type. Put actual requested translated content in those fields rather than replacing the contract with a generic schema or supplying only filenames. Add or populate `status`, `sources`, `uncertainty`, and `change_records` using existing contract names when present. Reference the complete `bilingual.md`, `translation.jsonl`, `glossary.tsv`, and `qa_report.json` from main-result fields with output-relative filenames where the contract permits, not author- or machine-specific absolute paths, and include counts that match the files. Change records cover running-matter exclusions, terminology backfills, and material repairs.

- `success`: all requested units are translated or deliberately preserved, source alignment and required fields are complete, and no unresolved material gap remains.
- `partial`: a usable translation exists but requested units are missing/unreadable, verification is incomplete, or a material ambiguity remains. Name the exact range and manual takeover point.
- `unable_to_judge`: the material does not support a requested interpretation or decision; distinguish this from missing files and tool failures.
- `failed`: execution/tool failure prevented a usable main result. Keep any honest partial artifacts and the readable error.

Do not call a file complete merely because it exists. The final response should identify the status, output paths, segment counts, and concrete uncertainties without reproducing the whole translation.

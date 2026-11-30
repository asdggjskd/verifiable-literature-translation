---
name: verifiable-literature-translation
description: "Translate scientific papers or requested passage ranges with paragraph-level bilingual alignment, locked terminology, cross-page/cross-column continuity, protected numbers, units, equations and citations, source locations, and quality checks. Use for literature translation, long-document continuation, glossary-driven translation, bilingual parallel text, or translation verification (文献翻译、长文续译、双语对照、术语一致性、译文核验). Do not use for summaries, reading QA without translation, or computational paper reproduction."
---

# Verifiable literature translation

Produce a complete, traceable translation, not a summary or polished rewrite. Keep the requested language, scope, terminology, and output_contract authoritative. Resolve all supporting paths from the directory containing this SKILL.md (`SKILL_DIR`), never from the current working directory.

## 1. Establish the contract and save early

1. In the official Harness, read `/input/case.json` and `/input/task.md` first; inspect the actual files under `/input/` and read `environment/resources.yaml` for declared tools. Otherwise use the user's source files, requested range, target language, glossary, and output directory.
2. Record the exact `case_id`, requested source range, target language, and every original `output_contract` field with its nesting and type. Read the real PDF/material; never infer content from a title, label, or domain tag.
3. Work under `/app/work` and write final artifacts under `/app/output` in the Harness. Create directories as needed. Save an honest `result.json` with `status: "partial"` as soon as the contract is known, then replace it incrementally. Use type-correct empty values where possible; use `null` for an unknown scalar rather than inventing `0`, `false`, or text.
4. Build `/app/work/source_segments.jsonl` before translating. Each line is one source unit with a stable `segment_id`, exact extracted `source`, and `source_location` (`page_start`, `page_end`, `section`, `role`, and sentence range when available). See `references/format-and-example.md`.

## 2. Parse and segment the actual source

- Prefer the declared PDF text tool or `pdftotext -layout`; preserve page breaks. Check page count, empty/garbled pages, reading order, and repeated headers/footers. Render relevant pages when columns, equations, tables, or captions are ambiguous. If no usable text layer exists, use the declared OCR tool and inspect the rendered page; never treat OCR output as certain without checking.
- Segment at semantic paragraph boundaries in reading order. Join a paragraph across pages/columns only when syntax and layout show continuation; retain the full page range under the first segment ID. Do not merge across a heading, caption, list boundary, or a new paragraph. Exclude only confirmed running headers/footers, and log that exclusion.
- Cover every requested title, abstract, heading, body paragraph, list item, footnote, figure/table caption, table header and cell, displayed/inline equation and equation number, and in-text citation marker. Do not deduplicate repeated scientific statements. For a full-document request, inventory bibliography entries even when preserving them untranslated; follow the task if it explicitly requires their translation.
- If a page or object remains unreadable, retain its segment with empty or faithfully transcribed source, `status: "unreadable"`, a precise location, and an uncertainty entry. Do not silently skip it.

## 3. Lock terminology before translation

1. Extract recurring and meaning-bearing terms, abbreviations, symbols, named methods, materials, organisms, and quantities from the requested scope. Prefer the user's glossary, then consistent usage supported by the source; do not import unsupported domain facts.
2. Write `/app/output/glossary.tsv` with columns `term_id`, `source_term`, `target_term`, `source_segment_id`, `note`. Give each concept one stable target translation, record abbreviation expansion on first use, and keep symbols unchanged.
3. During every batch, carry forward the relevant locked rows. Apply the glossary in the title, abstract, body, captions, tables, and conclusion. If a later context forces a change, revise the glossary and backfill earlier segments; record the changed IDs and reason in `change_records`.

## 4. Translate incrementally with alignment

- Translate in source order, in batches of roughly 500–1000 words at paragraph boundaries. Include the previous sentence and locked terms only as context; never emit the context twice. Write each completed batch immediately to `/app/output/translation.jsonl`, initialized from the source inventory.
- Each final record contains `segment_id`, unchanged `source`, `target`, the same `source_location`, `glossary_ids`, `translation_note`, and `status` (`translated`, `preserved`, `untranslated`, or `unreadable`). Give every segment a concise translation note naming applied term IDs and any structural or semantic decision; for routine text, state that it is a direct translation with no identified ambiguity.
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

The script reconciles source/final IDs and source text, detects duplicates and empty targets, checks declared glossary mappings, and compares numbers, units, bracket citations, and inline/display math; it also renders the readable bilingual file. Audit findings are evidence for repair, not a quality score. Repair all material errors, backfill affected terminology, and rerun. If the script is unavailable, manually perform the same checks and write both outputs; do not abandon the translation.

Finally verify: no requested source ID is missing or duplicated; every final target is aligned to its unchanged source and page/section/sentence location; all requested roles are covered; terminology is consistent across sections; and all unresolved items appear in `uncertainty` with a segment ID and specific reason.

## 6. Final result and honest status

Write `/app/output/result.json` last. Preserve the exact `case_id` and every original `output_contract` field at its required location and type; put the requested translated content in those fields rather than replacing the contract with a generic schema. Add or populate `status`, `sources`, `uncertainty`, and `change_records` using existing contract names when present. Reference the complete `bilingual.md`, `translation.jsonl`, `glossary.tsv`, and `qa_report.json` from the main-result fields with output-relative filenames, not author- or machine-specific absolute paths, and include counts that match the files.

- `success`: all requested units are translated or deliberately preserved, source alignment and required fields are complete, and no unresolved material gap remains.
- `partial`: a usable translation exists but requested units are missing/unreadable, verification is incomplete, or a material ambiguity remains. Name the exact range and manual takeover point.
- `unable_to_judge`: the material does not support a requested interpretation or decision; distinguish this from missing files and tool failures.
- `failed`: execution/tool failure prevented a usable main result. Keep any honest partial artifacts and the readable error.

Do not call a file complete merely because it exists. The final response should identify the status, output paths, segment counts, and concrete uncertainties without reproducing the whole translation.

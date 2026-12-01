---
name: verifiable-literature-translation
description: "Translate scientific papers or requested passage ranges with paragraph-level bilingual alignment, locked terminology and backfill, cross-page/cross-column continuity, protected numbers, units, equations and citations, source locations, and quality checks. Use for literature translation, long-document continuation, glossary-driven translation, bilingual parallel text, or translation verification (文献翻译、长文续译、双语对照、术语一致性、译文核验). For mixed reading/QA and translation tasks, satisfy every requested field and apply this workflow to the translated portions. Do not use for summary-only requests, reading QA without a translation component, or computational paper reproduction."
---

# Verifiable literature translation

Produce a complete, traceable translation, not a summary or polished rewrite. Keep the task, requested language/scope, supplied terminology, and `output_contract` authoritative. Resolve supporting paths from the directory containing this `SKILL.md` (`SKILL_DIR`), never from the current working directory. A usable main result has priority over auxiliary prose, exhaustive glossaries, and repeated polishing.

## 1. Establish the contract, timer, and recoverable outputs

1. In the official Harness, read `/input/case.json` and `/input/task.md` first; inspect actual `/input/` files and `environment/resources.yaml`. Otherwise use the user's source files, requested range, target language, glossary, and output directory. For mixed tasks, perform the requested parsing/QA/extraction as well; never replace a required answer with an unsolicited full translation.
2. Record the exact `case_id`, requested range, target language, and every original `output_contract` field with its nesting and type. Read the real PDF/material; never infer content from a title, label, or domain tag.
3. Work under `/app/work` and write final artifacts under `/app/output` in the Harness. Start a monotonic timer and count every model request, including retries. As soon as the contract is known, write a type-correct `/app/output/result.json` skeleton with the exact `case_id`, every contract field, `status: "partial"`, and concrete pending uncertainty. Use `null` for an unknown scalar rather than inventing a value.
4. Initialize `glossary.tsv` and, after source inventory, initialize `translation.jsonl` in source order with every segment ID, unchanged source/location, empty target, `status: "untranslated"`, and a pending reason. After every accepted batch, replace only those IDs, refresh counts and the contract-bound main result in `result.json`, and retain accepted work. “Write `result.json` last” below means its final revision, not its first write.
5. Keep checkpoints valid UTF-8 and parseable. Never regenerate already accepted IDs merely to change style. If interrupted, resume from the first `untranslated`/`unreadable` ID or unresolved material error rather than starting over.

### Runtime guardrails

The official limits are 900 seconds and 64 model requests. These thresholds are conservative operating rules, not claimed score optima:

- Use at most 8 requests for reconnaissance and seed terminology; begin translation as soon as the requested source inventory is usable.
- Start with batches of 400–600 words or 4,000 source characters, whichever comes first, at semantic paragraph boundaries. Increase only after valid, untruncated responses with sufficient time margin. Request only new batch JSONL records, without narrative, Markdown fences, or repeated context records.
- On malformed or truncated output, retry at most once at the same size, then split the batch in half. Do not repeatedly retranslate valid segments.
- At 600 seconds or 52 requests, whichever comes first, enter **completion-only mode**: finish missing requested units and contract fields; stop glossary expansion, optional page rendering, style polishing, and broad semantic review.
- Stop new semantic review at 780 seconds and stop model calls by 800 seconds. Reserve deterministic audit/rendering and final contract reconciliation by 840 seconds. If time remains after a complete valid draft, use it for targeted material repairs rather than another full rewrite.

## 2. Parse and reconcile the actual source

- Prefer the declared PDF text tool or `pdftotext -layout`; preserve page breaks. Check page count, empty/garbled pages, reading order, and repeated headers/footers. Render relevant pages when columns, equations, tables, or captions are ambiguous. If no usable text layer exists, use the declared OCR tool and inspect the rendered page; never treat OCR as certain without checking.
- Segment at semantic paragraph boundaries in reading order. Join a paragraph across pages/columns only when syntax and layout show continuation; retain the full page range under the first segment ID. Do not merge across a heading, caption, list boundary, or new paragraph. Exclude only confirmed running headers/footers and log each exclusion with page and exact text in `change_records`.
- Cover every requested title, abstract, heading, body paragraph, list item, footnote, figure/table caption, table header and cell, displayed/inline equation and equation number, and in-text citation marker. Do not deduplicate repeated scientific statements. For a full-document request, inventory bibliography entries even when preserving them untranslated; follow the task if it explicitly requires their translation.
- Write `/app/work/source_segments.jsonl` with stable `segment_id`, exact extracted `source`, and `source_location` (`page_start`, `page_end`, `section`, `role`, and `sentence_range` when available). See `references/format-and-example.md`. The audit reconciles this inventory but cannot prove that text omitted during PDF extraction was present in the PDF; inspect extraction coverage separately.
- If a page or object remains unreadable, retain its segment with empty or faithfully transcribed source, `status: "unreadable"`, a precise location, and an uncertainty entry. Do not silently skip it.

## 3. Lock terminology and backfill transactionally

1. Prefer the user's glossary. Seed only user-supplied, recurring, abbreviation-bearing, and ambiguity-prone concepts; do not delay drafting to glossary every quantity or symbol. Write `/app/output/glossary.tsv` with required columns `term_id`, `source_term`, `target_term`, `source_segment_id`, `note`. Optional `source_aliases` and `retired_target_terms` support occurrence matching and backfill checks.
2. Give each concept one stable target translation, record abbreviation expansion on first use, and keep symbols unchanged. During each batch carry only relevant locked rows. Apply them in title, abstract, body, captions, tables, and conclusion.
3. After the first complete draft, perform at most one global terminology backfill unless a demonstrated error requires another. For a changed concept: preserve its previous row in a checkpoint; update the glossary; select affected records by term ID plus source-term/alias occurrence; revise only those targets; add the old target to `retired_target_terms`; and record old/new values, affected IDs, and reason in `change_records`. Do not regenerate unaffected segments or silently change the source.
4. Freeze terminology after backfill except for demonstrated errors. A term's presence in the glossary does not prove application; inspect and audit every affected occurrence.

## 4. Translate incrementally with alignment and relation evidence

- Write each completed batch immediately into the preallocated records in `/app/output/translation.jsonl`. Include the previous sentence and relevant locked terms only as context; never emit context twice. Each final record contains `segment_id`, unchanged `source`, `target`, the same `source_location`, `glossary_ids`, `translation_note`, and `status` (`translated`, `preserved`, `untranslated`, or `unreadable`).
- Keep routine notes short, for example `直译；无已识别歧义。` Use the note to name a genuine structural/semantic decision or ambiguity; do not write repetitive commentary. Use `preserved` only for deliberately retained equations, symbols, or bibliography records, with a nonempty target and reason. Untranslated prose must not be labelled `translated`.
- Preserve meaning rather than merely fluency: resolve pronouns from the actual antecedent; retain negation, modality, comparison, causality, concession, scope, and qualifiers such as “only”, “approximately”, and “not significant”. Do not strengthen or weaken a claim.
- Preserve numbers, signs, decimal precision, ranges, units, equation content/numbers, figure/table labels, and citation markers exactly unless notation conversion is requested. Translate surrounding prose, not mathematical symbols. Keep DOI/URLs intact. Do not invent LaTeX for an unreadable equation image. Preserve table row/column correspondence and translate captions, headers, and cells. Preserve bibliographic entries unless translation is requested.
- On a risk-bearing record where misreading would change scientific meaning, add optional `fidelity_checks` for identified negation, exception, modality, comparison, causality/concession, or pronoun relations. Each check has `type`, exact `source_span`, exact `target_span`, and `status` (`verified` or `uncertain`); a pronoun check also has `antecedent_segment_id`. Do not add checks to routine text merely to inflate counts. Every uncertain check needs a corresponding `uncertainty` entry and manual takeover action. These checks support review; they do not prove semantic equivalence.

## 5. Audit and repair by priority

Run the standard-library script when Python is available (`python3`, or `python` after checking):

```bash
python3 "$SKILL_DIR/scripts/audit_translation.py" \
  --source /app/work/source_segments.jsonl \
  --translation /app/output/translation.jsonl \
  --glossary /app/output/glossary.tsv \
  --report /app/output/qa_report.json \
  --render /app/output/bilingual.md
```

The script validates source and translation records, ordered one-to-one IDs, unchanged source/location, duplicate and empty records, glossary mappings and retired translations, numbers, quantity-linked units, bracket citations, math spans, optional fidelity-check spans, and page/role coverage; it renders `bilingual.md` in source order and records input SHA-256 hashes. Its findings are repair evidence, not a quality score or proof of PDF extraction completeness.

Repair in this order: missing/reordered IDs and unchanged-source mismatches; empty or unfinished requested units; missing numbers/math/citations/units; glossary conflicts and old-translation residue; then source-inspected relationship warnings. Backfill all affected IDs and rerun. Do not alter correct notation merely to silence a warning. If the script is unavailable, manually perform the same checks and write both outputs; do not abandon the translation.

Only after a complete usable draft exists, perform a bounded semantic review of flagged and risk-bearing segments. Finally verify requested-role coverage, source order, terminology consistency, exact locations, and all unresolved items in `uncertainty` with segment ID, reason, and manual takeover point.

## 6. Final result and honest status

Make the final revision of `/app/output/result.json` after reconciliation. Preserve the exact `case_id` and every original `output_contract` field at its required location and type. Put actual requested content in those fields: a translation/glossary array contains the complete records, and a translated-text field contains the text itself, not merely filenames. Reference `bilingual.md`, `translation.jsonl`, `glossary.tsv`, and `qa_report.json` with output-relative filenames where the contract permits; include counts that match the files.

Populate `sources`, `uncertainty`, and `change_records` using the contract's existing names and the schemas in the reference. Sources locate pages/segments/figures used; uncertainty states what is missing or ambiguous and how to take over; change records cover source exclusions, terminology backfills, and material repairs.

- `success`: every requested unit is translated or deliberately preserved, source order/alignment and required fields are complete, no audit error remains, and no unresolved material gap remains.
- `partial`: a usable translation exists but requested units are missing/unreadable, verification is incomplete, or material ambiguity remains. Name the exact range and manual takeover point.
- `unable_to_judge`: the material does not support a requested interpretation or decision; distinguish this from missing files and tool failures.
- `failed`: execution/tool failure prevented a usable main result. Keep honest partial artifacts and a readable error.

Do not call a file complete merely because it exists. The final response identifies status, output paths, segment counts, and concrete uncertainties without reproducing the whole translation.

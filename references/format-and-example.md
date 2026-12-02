# Formats and minimal synthetic example

This reference defines the reusable interchange formats. The example below is synthetic and is not an official case or a prepared answer.

## Source and translation JSONL

Use UTF-8 JSON Lines with one object per line. `source_segments.jsonl` and `translation.jsonl` share the same `segment_id`, `source`, and `source_location`; the final file adds the translation fields.

Required fields:

| Field | Type | Meaning |
|---|---|---|
| `segment_id` | string | Stable reading-order ID, for example `p0002-b003`; a cross-page segment keeps its first ID. |
| `source` | string | Exact extracted source text for this unit, without translation-driven rewriting. |
| `target` | string | Complete target-language text; empty only for an honestly marked incomplete unit. |
| `source_location` | object | `page_start` and `page_end` (1-based integers), `section`, `role`, and `sentence_range` when available. |
| `glossary_ids` | array of strings | Locked glossary rows applied to this segment. |
| `translation_note` | string | Concise basis: applied terms plus structural/semantic decision or identified ambiguity. |
| `status` | string | `translated`, `preserved`, `untranslated`, or `unreadable` in the final file. |

Typical roles are `title`, `abstract`, `heading`, `body`, `list`, `caption`, `table`, `equation`, `footnote`, `bibliography`, and `pagination`. A table may contain newlines in `source` and `target`; preserve its row and column order. Sentence ranges refer to the source segment, for example `s1-s3`.

## Glossary TSV

The five base columns are:

```text
term_id	source_term	target_term	source_segment_id	note
```

When needed, append `source_aliases` and `retired_target_terms`; separate multiple values within either field with ` || `. Use one row per concept and one preferred target translation. Keep an abbreviation with its expansion on first use when the source does so. `source_segment_id` points to the segment supporting the chosen translation; `note` records a user-supplied choice, abbreviation, or genuine alternative. Aliases allow abbreviation or variant matching. Before backfilling a changed translation, list the superseded wording under `retired_target_terms` so residual variants are errors even when they contain the preferred wording as a substring. Do not populate the glossary from imagination.

## Audit and rendering

From any working directory, resolve `SKILL_DIR` to this Skill's installation directory and run:

```bash
python3 "$SKILL_DIR/scripts/audit_translation.py" \
  --source /path/to/source_segments.jsonl \
  --translation /path/to/translation.jsonl \
  --glossary /path/to/glossary.tsv \
  --report /path/to/qa_report.json \
  --render /path/to/bilingual.md
```

Only the Python standard library is required. `--source` and `--glossary` are optional for small standalone checks, but the official long-document workflow uses both. The command writes a JSON issue report and a source-ordered Markdown bilingual document. Checks include source-inventory validity, exact ID/source/location reconciliation, source order, global glossary ID/target application, retired terms, protected numeric/unit/citation/math tokens, empty preserved targets, conservative English-to-Chinese relation-cue review warnings, and page/role coverage summaries. Malformed input or I/O failure returns nonzero. Audit findings do not automatically mean tool failure; inspect `summary.error_count` and `issues`, repair the translation, and rerun. Relation warnings require source/target inspection, not mechanical substitution. Use `--strict` when a nonzero exit on error-severity findings is useful in local automation.

## Minimal synthetic input

User request:

> Translate the following synthetic excerpt into Chinese with paragraph-level bilingual alignment. Keep the glossary term `interfacial thermal conductance` = `界面热导`, and preserve all numbers, units, equations, and citations.

`source_segments.jsonl`:

```jsonl
{"segment_id":"p0001-b001","source":"Interfacial thermal conductance did not exceed 12.5 W m^-1 K^-1, except when the interlayer was thinner than 2 nm [12].","source_location":{"page_start":1,"page_end":1,"section":"Results","role":"body","sentence_range":"s1"}}
{"segment_id":"p0001-b002","source":"The conductance is defined as $G = q / \\Delta T$ (1).","source_location":{"page_start":1,"page_end":1,"section":"Results","role":"equation","sentence_range":"s1"}}
```

`glossary.tsv`:

```text
term_id	source_term	target_term	source_segment_id	note
T001	interfacial thermal conductance	界面热导	p0001-b001	Synthetic user-specified terminology
```

Expected kind of `translation.jsonl` (illustrative, not a benchmark answer):

```jsonl
{"segment_id":"p0001-b001","source":"Interfacial thermal conductance did not exceed 12.5 W m^-1 K^-1, except when the interlayer was thinner than 2 nm [12].","target":"界面热导并未超过 12.5 W m^-1 K^-1，除非中间层厚度小于 2 nm [12]。","source_location":{"page_start":1,"page_end":1,"section":"Results","role":"body","sentence_range":"s1"},"glossary_ids":["T001"],"translation_note":"T001；保留否定与 except 所限定的例外条件。","status":"translated"}
{"segment_id":"p0001-b002","source":"The conductance is defined as $G = q / \\Delta T$ (1).","target":"热导定义为 $G = q / \\Delta T$ (1)。","source_location":{"page_start":1,"page_end":1,"section":"Results","role":"equation","sentence_range":"s1"},"glossary_ids":[],"translation_note":"直译定义句；公式与编号原样保留。","status":"translated"}
```

The audit should reconcile two source and two translation IDs, retain `12.5`, `2`, `12`, `1`, both units, citation `[12]`, and the exact math span, and render both aligned records. A real run additionally needs `result.json` with the input's original `case_id` and `output_contract` fields, honest status, sources, uncertainties, and change records.

## Checkpoints, repairs, and comparison

After source inventory, preallocate every translation record in source order with unchanged source/location, empty target, `status: "untranslated"`, and a pending reason. Replace only completed IDs and refresh `result.json` after each accepted batch. On resume, preserve accepted records and continue from the first incomplete ID or material audit error.

Unless the original contract specifies another schema, a terminology or repair change record should identify `code`, `affected_segment_ids`, `before`, `after`, and `reason`. A running-header/footer exclusion should instead record the page, exact excluded text, and `running_matter_excluded` as the code. Never use that code for scientific content.

For a fair baseline/Skill comparison, use the same paper, requested range, target language, supplied glossary, model, and budget. Compare requested-ID completeness, locked-term consistency, protected-token accuracy, source/location alignment, elapsed time, and model requests. Use native telemetry when available; otherwise mark it unavailable. Do not infer numerical gains from the synthetic example or deterministic audit alone.

## Limitations and maintenance

Automated token comparison cannot prove semantic equivalence, pronoun resolution, or correct OCR. Warnings require source inspection; do not “fix” a warning by changing correct scientific notation blindly. Scanned equations and tables may require manual transcription. Maintain terminology by editing the TSV and backfilling every affected segment, then rerun the audit. No network service, private path, external glossary, or package installation is required.

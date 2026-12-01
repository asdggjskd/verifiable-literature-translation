# Formats, evidence records, and minimal synthetic example

This reference defines reusable interchange formats. All examples below are synthetic rule demonstrations, not official cases, prepared answers, whiteboards, or measured benchmark results.

## Source and translation JSONL

Use UTF-8 JSON Lines with one object per line. `source_segments.jsonl` and `translation.jsonl` share the same ordered `segment_id`, `source`, and `source_location` values.

Source-inventory fields:

| Field | Type | Meaning |
|---|---|---|
| `segment_id` | string | Stable reading-order ID, for example `p0002-b003`; a cross-page segment keeps its first ID. |
| `source` | string | Exact extracted source text, without translation-driven rewriting. |
| `source_location` | object | `page_start` and `page_end` (1-based integers), non-empty `section` and `role`, plus `sentence_range` when available. |
| `status` | string when needed | Use `unreadable` for an unreadable source object and explain its location; ordinary inventory rows need no status. |

The final translation adds:

| Field | Type | Meaning |
|---|---|---|
| `target` | string | Complete target-language text; empty only for an honestly incomplete unit. `preserved` also requires a nonempty target. |
| `glossary_ids` | array of strings | Locked glossary concepts applied to this segment. |
| `translation_note` | string | Concise translation basis, genuine structural/semantic decision, or specific incomplete reason. |
| `status` | string | `translated`, `preserved`, `untranslated`, or `unreadable`. |
| `fidelity_checks` | optional array | Exact-span evidence for risk-bearing relations; never required on routine text. |

Typical roles are `title`, `abstract`, `heading`, `body`, `list`, `caption`, `table`, `equation`, `footnote`, and `bibliography`. A table may contain newlines in `source` and `target`; preserve row and column order. Sentence ranges refer to the source segment, for example `s1-s3`. Legitimate repeated statements retain distinct IDs.

### Fidelity-check objects

Use only where misreading a relation would change scientific meaning:

```json
{"type":"exception","source_span":"except when","target_span":"除非","status":"verified"}
```

- `type`: `negation`, `exception`, `modality`, `comparison`, `causality`, `concession`, `pronoun`, or `other`.
- `source_span` and `target_span`: exact nonempty substrings of their respective record texts.
- `status`: `verified` or `uncertain`.
- `antecedent_segment_id`: required for `pronoun`, and must identify another existing segment.
- Every `uncertain` check also produces an `uncertainty` entry. These objects document inspection; they do not establish semantic equivalence automatically.

## Glossary TSV

The five required columns are:

```text
term_id	source_term	target_term	source_segment_id	note
```

Two optional columns may follow them:

```text
source_aliases	retired_target_terms
```

Separate multiple aliases or retired terms with ` || `. `source_aliases` supports abbreviations and source variants; `retired_target_terms` records translations that must no longer remain after a backfill. Use one row per concept and one preferred current target translation. `source_segment_id` points to evidence for the chosen translation; `note` records a user choice, abbreviation, or genuine alternative. Do not populate the glossary from imagination.

A terminology change is a transaction: checkpoint the old row, update the concept, select affected records by term ID and source-term/alias occurrence, revise only those targets, retire the old target, and log every affected ID. Then rerun the audit.

## Uncertainty and change records

Unless the original `output_contract` specifies a different schema, use:

```json
{"segment_id":"p0002-b003","location":{"page_start":2,"page_end":3},"code":"equation_image_unreadable","reason":"The displayed denominator cannot be resolved from the supplied page.","manual_action":"Inspect page 3 at higher resolution and replace only this equation segment."}
```

```json
{"code":"terminology_backfill","affected_segment_ids":["p0001-b001","p0004-b002"],"before":"旧译名","after":"锁定译名","reason":"Later context and the user glossary established the preferred concept translation."}
```

For running-header/footer exclusion, use a `change_records` entry with `code: "running_matter_excluded"`, page, exact excluded text, and reason. Do not silently remove scientific content under this label.

## Checkpoints and resume

After source inventory, preallocate every translation record in source order with unchanged source/location, empty target, `status: "untranslated"`, and a pending reason. Replace only completed IDs. Refresh `result.json` after each accepted batch so its original contract fields reflect the best current main result. On resume, reuse valid completed records and begin with missing/incomplete IDs or material audit errors. A final `success` status requires no `untranslated` or unresolved `unreadable` requested units.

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

Only the Python standard library is required. `--source` and `--glossary` are optional for small standalone checks, but the official long-document workflow uses both. The command writes a JSON report and source-ordered bilingual Markdown. Malformed input or I/O failure returns nonzero. Use `--strict` when error-severity findings should return exit 2 in local automation.

The report includes input SHA-256 hashes, ordered-ID reconciliation, page/role coverage, status counts, and fidelity-check counts. Coverage is relative to the supplied source inventory; it cannot detect text omitted before that inventory was created. Automated checks do not prove semantic equivalence, pronoun correctness, OCR accuracy, or table-structure fidelity. Inspect warnings against the source rather than changing correct scientific notation blindly.

## Reusable comparison worksheet

For a fair baseline/Skill comparison, run the same material, requested range, target language, supplied glossary, model, and budget. Record actual outputs rather than descriptive claims. A reusable worksheet is:

| Measure | Operational count | Evidence |
|---|---|---|
| Segment completeness | Requested source IDs translated or deliberately preserved / all requested source IDs | Ordered IDs plus page/role coverage |
| Terminology consistency | Occurrences using the locked current target / all matched source-term and alias occurrences | Glossary IDs, retired-term findings, inspected contexts |
| Relation and factual fidelity | Verified risk-bearing relations and exact protected tokens / all identified checks | `fidelity_checks`, issue dispositions, source inspection |
| Verifiability | Target segments with unchanged source and precise location / all target segments | JSONL and bilingual rendering |
| Efficiency | Elapsed time, model requests, and manual repair count under the same budget | Native runtime telemetry when available; otherwise mark unavailable |

No numerical comparative result is supplied here. Local synthetic tests establish rule behavior only.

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
{"segment_id":"p0001-b001","source":"Interfacial thermal conductance did not exceed 12.5 W m^-1 K^-1, except when the interlayer was thinner than 2 nm [12].","target":"界面热导并未超过 12.5 W m^-1 K^-1，除非中间层厚度小于 2 nm [12]。","source_location":{"page_start":1,"page_end":1,"section":"Results","role":"body","sentence_range":"s1"},"glossary_ids":["T001"],"translation_note":"保留否定与 except 所限定的例外条件。","status":"translated","fidelity_checks":[{"type":"negation","source_span":"did not exceed","target_span":"并未超过","status":"verified"},{"type":"exception","source_span":"except when","target_span":"除非","status":"verified"}]}
{"segment_id":"p0001-b002","source":"The conductance is defined as $G = q / \\Delta T$ (1).","target":"热导定义为 $G = q / \\Delta T$ (1)。","source_location":{"page_start":1,"page_end":1,"section":"Results","role":"equation","sentence_range":"s1"},"glossary_ids":[],"translation_note":"直译定义句；公式与编号原样保留。","status":"translated"}
```

The audit should reconcile two ordered source and translation IDs, retain `12.5`, `2`, `12`, `1`, both units, citation `[12]` and the exact math span, validate both exact-span fidelity checks, and render both aligned records. A real run additionally needs `result.json` with the input's original `case_id` and all `output_contract` fields, actual contract-bound content, honest status, sources, uncertainties, and change records.

## Limitations and maintenance

Scanned equations and tables may require manual transcription. No network service, private path, external glossary, or package installation is required. Maintain terminology by editing the TSV and backfilling every affected segment, then rerun the audit. Preserve unresolved warnings and uncertainties honestly rather than manufacturing a clean report.

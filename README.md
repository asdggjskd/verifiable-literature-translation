# Verifiable Literature Translation

A reusable Agent Skill for scientific literature translation with paragraph-level bilingual alignment, enforceable locked terminology, cross-page/cross-column continuity, and deterministic quality checks.

## Current rollback

This public revision restores the exact scored **v4** Skill, audit script, and format reference after the minimal v5 relation-review candidate scored lower. V4 attempt `137021` reached a formal **69.3333/100** with `state=final`, `execStatus=completed`, and `scoreIsFinal=true`. V5 attempt `138232` scored **65.6667** and was rejected. The original scored v4 source commit is `49e0f26f14860f7a2d9465ebf26c71c0d166f716`; this rollback uses a new fast-forward commit and does not rewrite history.

## Contents

- `SKILL.md`: trigger conditions, completion-first workflow, runtime budget, recoverable checkpoints, exception handling, status semantics, and output-contract preservation.
- `scripts/audit_translation.py`: standard-library source/order/location reconciliation, global glossary enforcement, retired-term detection, protected-token checks, coverage summaries, input hashes, and a source-ordered bilingual Markdown renderer.
- `references/format-and-example.md`: JSONL/TSV formats, optional aliases and retired-term columns, checkpoint/change-record conventions, a fair-comparison protocol, invocation, limitations, and an explicitly synthetic minimal example.
- `GITHUB_URL.txt`: public source pointer included in the formal resource package.

## Quick start

Install the directory as an Agent Skill, then ask the Agent to translate a scientific PDF or a specified passage range into the requested target language. The Skill establishes the original result contract, saves an early partial result, preallocates source-ordered translation records, locks terminology, translates incrementally, and writes aligned JSONL, a glossary TSV, a bilingual Markdown document, an audit report, and a contract-preserving `result.json`. Main contract fields contain the actual requested content rather than only file references.

```bash
python3 scripts/audit_translation.py \
  --source /path/to/source_segments.jsonl \
  --translation /path/to/translation.jsonl \
  --glossary /path/to/glossary.tsv \
  --report /path/to/qa_report.json \
  --render /path/to/bilingual.md
```

Only the Python standard library is required. PDF extraction/OCR uses tools declared by the actual runtime.

## Validation scope

The v4 fresh-context synthetic two-page PDF trial produced 10 ordered source and translation records, including two page-number records and one cross-page body segment. Independent validation passed 22/22 checks; strict audit returned zero errors and zero warnings. Negative fixtures detected reordered IDs, undeclared locked terms, retired translations, and empty preserved targets. Original good/bad fixtures retained expected behavior, and the unpacked archive ran from an unrelated working directory. These are synthetic engineering checks, not official scores or proof of semantic equivalence. No native time or model-request telemetry was available.

No credentials, official test cases, pre-generated formal outputs, or private local files are included.

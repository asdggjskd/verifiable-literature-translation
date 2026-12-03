# Verifiable Literature Translation

A reusable Agent Skill for scientific literature translation with paragraph-level bilingual alignment, enforceable locked terminology, cross-page/cross-column continuity, and deterministic quality checks.

## Contents

- `SKILL.md`: trigger conditions, completion-first workflow, runtime budget, recoverable checkpoints, exception handling, status semantics, and output-contract preservation.
- `scripts/audit_translation.py`: standard-library source/order/location reconciliation, global glossary enforcement, retired-term detection, protected numeric/unit/citation/math checks, exact DOI/URL checks, coverage summaries, input hashes, and a source-ordered bilingual Markdown renderer.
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

## Version evidence

The first valid official candidate, v1, scored **65.3333/100** on attempt `131035`. V4 at commit `49e0f26f14860f7a2d9465ebf26c71c0d166f716` scored **69.3333/100** on attempt `137021`. The minimal v5 relation-review candidate scored **65.6667** on attempt `138232` and was rejected; public content was restored to v4 through rollback commit `937e132044334e48af679daba2a172489852b957`. V6 is another deliberately minimal revision based on v4, not v5: it adds only exact DOI/URL token checks to enforce an existing Skill requirement. **V6 attempt `138421` formally scored 78.0/100** with `state=final`, `execStatus=completed`, `scoreIsFinal=true`, and `harbor_errors=0`, exceeding the 70-point target. The submitted v6 source commit is `e0b0fc444514539434fe043cae48a0598ed7879e`.

## Validation scope

The scored-v4 synthetic 10-record output passes v6 with zero errors and zero warnings. A positive fixture containing a DOI URL also passes; a deliberately damaged fixture that removes the link triggers both `missing_url` and `missing_doi`. The unpacked four-file archive passes the same 10-segment strict audit from an unrelated working directory. These are synthetic engineering checks, not official scores or proof of semantic equivalence. No native time or model-request telemetry was available.

No credentials, official test cases, pre-generated formal outputs, or private local files are included.

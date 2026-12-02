# Verifiable Literature Translation

A reusable Agent Skill for scientific literature translation with paragraph-level bilingual alignment, enforceable locked terminology, cross-page/cross-column continuity, and deterministic quality checks.

## Contents

- `SKILL.md`: trigger conditions, completion-first workflow, runtime budget, recoverable checkpoints, exception handling, status semantics, and output-contract preservation.
- `scripts/audit_translation.py`: standard-library source/order/location reconciliation, global glossary enforcement, retired-term detection, protected-token checks, coverage summaries, input hashes, and a source-ordered bilingual Markdown renderer.
- `references/format-and-example.md`: JSONL/TSV formats, optional aliases and retired-term columns, checkpoint/change-record conventions, a fair-comparison protocol, invocation, limitations, and an explicitly synthetic minimal example.
- `GITHUB_URL.txt`: public source pointer included in the formal resource package.

## Quick start

Install the directory as an Agent Skill, then ask the Agent to translate a scientific PDF or a specified passage range into the requested target language. The Skill establishes the original result contract, saves an early partial result, preallocates source-ordered translation records, locks terminology, translates incrementally, and writes aligned JSONL, a glossary TSV, a bilingual Markdown document, an audit report, and a contract-preserving `result.json`. Main contract fields contain the actual requested content rather than only file references.

Run the deterministic audit directly:

```bash
python3 scripts/audit_translation.py \
  --source /path/to/source_segments.jsonl \
  --translation /path/to/translation.jsonl \
  --glossary /path/to/glossary.tsv \
  --report /path/to/qa_report.json \
  --render /path/to/bilingual.md
```

Only the Python standard library is required. PDF extraction/OCR uses tools declared by the actual runtime; the Skill provides inspection and fallback rules rather than assuming a private installation.

## Version evidence

The first valid official candidate, v1 at commit `61e301d0e9c190fc51a1a8ea237589854a4b6ae3`, scored **65.3333/100** on attempt `131035`. V2 received no formal score because of evaluation/infrastructure failures. V3 was submitted as attempt `134028` but remained queued when v4 was frozen. V4 retains v3's completion and recovery workflow and adds only focused deterministic enforcement: source-order errors, source-inventory validation, mandatory glossary IDs/targets on matching translated records, optional aliases and retired-target detection, empty-preserved-target errors, page/role coverage, and source-ordered rendering. No official improvement is claimed before a final v4 score exists.

## Validation scope

The fresh-context v4 synthetic two-page PDF trial produced 10 ordered source and translation records, including two page-number records and one cross-page body segment. Only the repeated running header on each page was excluded and logged. Independent contract/content/coverage validation passed 22/22 checks; strict audit returned zero errors and zero warnings. Negative fixtures confirmed detection of reordered IDs, undeclared locked terms, retired translations, and empty preserved targets. Original good/bad fixtures retained expected behavior, and the unpacked four-file archive passed the 10-segment audit from an unrelated working directory. These are synthetic engineering checks, not official scores or proof of semantic equivalence. No native time or model-request telemetry was available.

## License and third-party content

No license is asserted for third-party papers. The included example is synthetic and contains no formal benchmark answers. No credentials, official test cases, pre-generated formal outputs, or private local files are included.

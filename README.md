# Verifiable Literature Translation

A reusable Agent Skill for scientific literature translation with paragraph-level bilingual alignment, terminology locking and backfill, cross-page/cross-column continuity, and deterministic quality checks.

## Contents

- `SKILL.md`: trigger conditions, completion-first workflow, runtime budget, recoverable checkpoints, exception handling, status semantics, and output-contract preservation.
- `scripts/audit_translation.py`: the known-runnable standard-library validator and bilingual Markdown renderer, byte-identical to the scored v1 script.
- `references/format-and-example.md`: JSONL/TSV formats, checkpoint/change-record conventions, a fair-comparison protocol, invocation, limitations, and an explicitly synthetic minimal example.
- `GITHUB_URL.txt`: public source pointer included in the formal resource package.

## Quick start

Install the directory as an Agent Skill, then ask the Agent to translate a scientific PDF or a specified passage range into the requested target language. The Skill establishes the original result contract, saves an early partial result, preallocates source-ordered translation records, locks terminology, translates incrementally, and writes aligned JSONL, a glossary TSV, a bilingual Markdown document, an audit report, and a contract-preserving `result.json`. Main contract fields contain the actual requested content rather than only file references.

Run the deterministic audit directly when needed:

```bash
python3 scripts/audit_translation.py \
  --source /path/to/source_segments.jsonl \
  --translation /path/to/translation.jsonl \
  --glossary /path/to/glossary.tsv \
  --report /path/to/qa_report.json \
  --render /path/to/bilingual.md
```

Only the Python standard library is required for the audit. PDF extraction/OCR uses tools declared by the actual runtime; the Skill provides inspection and fallback rules rather than assuming a private installation.

## Version evidence

The first valid official candidate, v1 at commit `61e301d0e9c190fc51a1a8ea237589854a4b6ae3`, scored **65.3333/100** on attempt `131035`. A more extensive v2 received no formal score because of evaluation/infrastructure failures. V3 therefore restores the exact scored v1 audit script and record schemas while changing only completion budgeting, recoverable checkpoints, source-coverage instructions, bounded terminology backfill, and repair priority. No official improvement is claimed before the v3 run finishes.

## Validation scope

The final v3 fresh-context synthetic two-page PDF trial produced 10 ordered source segments and 10 complete aligned records, including separate page-number records and a cross-page body segment. Only the repeated running header on each page was excluded and logged. Independent coverage/contract validation passed 119/119 checks; the unchanged audit script returned zero errors and zero warnings from an unrelated working directory. Original good/bad fixtures also retained their expected exit behavior. These are synthetic engineering checks, not official case scores or proof of semantic equivalence. No native time or model-request telemetry was available.

## License and third-party content

No license is asserted for third-party papers. The included example is synthetic and contains no formal benchmark answers. No credentials, official test cases, pre-generated formal outputs, or private local files are included.

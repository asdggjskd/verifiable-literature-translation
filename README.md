# Verifiable Literature Translation

A reusable Agent Skill for scientific literature translation with paragraph-level bilingual alignment, terminology locking and auditable backfill, cross-page/cross-column continuity, relation evidence, and deterministic quality checks.

## Contents

- `SKILL.md`: trigger conditions, completion-first workflow, runtime guardrails, exception handling, status semantics, and output-contract preservation.
- `scripts/audit_translation.py`: standard-library validator and source-ordered bilingual Markdown renderer.
- `references/format-and-example.md`: JSONL/TSV formats, fidelity/uncertainty/change records, a reusable comparison worksheet, invocation, limitations, and an explicitly synthetic minimal example.
- `GITHUB_URL.txt`: public source pointer included in the formal resource package.

## Quick start

Install the directory as an Agent Skill, then ask the Agent to translate a scientific PDF or a specified passage range into the requested target language. The Skill establishes the original result contract, creates recoverable checkpoints, locks terminology, translates incrementally, and writes aligned JSONL, a glossary TSV, a bilingual Markdown document, an audit report, and a contract-preserving `result.json`. Contract fields contain the actual requested content, not only file references.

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

## v2 method changes

The v2 candidate adds explicit 900-second/64-request operating guardrails, continuously refreshed contract-bound results, resumable preallocated segment records, transactional terminology backfill with retired-term detection, ordered source/translation reconciliation, page/role coverage, exact-span relation evidence, DOI/URL checks, and input hashes. These are method changes whose official comparative effect must be measured by a new run; no improvement is inferred from local tests.

The first valid official candidate, using public commit `61e301d0e9c190fc51a1a8ea237589854a4b6ae3`, scored **65.3333/100** on attempt `131035`. Case-level logs were not available to the contestant, so this aggregate score does not identify the causal contribution of any feature.

## Validation scope

The v2 candidate passed 15 targeted synthetic audit regression checks plus the original good/bad/malformed fixtures. An independent fresh-context two-page synthetic PDF trial produced 10 ordered source segments, 10 complete translations, 2 locked glossary terms, and 6 verified fidelity checks, with zero deterministic audit errors or warnings. The contract-bound translation and glossary exactly matched the JSONL/TSV files, and the unpacked resource archive ran from an unrelated working directory. These are local engineering checks, not official case scores or proof of semantic equivalence. No native time or token telemetry was available for the synthetic trial.

## License and third-party content

No license is asserted for third-party papers. The included example is synthetic and contains no formal benchmark answers. No credentials, official test cases, pre-generated formal outputs, or private local files are included.

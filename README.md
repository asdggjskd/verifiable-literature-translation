# Verifiable Literature Translation

A reusable Agent Skill for scientific literature translation with paragraph-level bilingual alignment, terminology locking, cross-page/cross-column continuity, and deterministic quality checks.

## Contents

- `SKILL.md`: trigger conditions, end-to-end workflow, exception handling, status semantics, and output-contract preservation.
- `scripts/audit_translation.py`: standard-library validator and bilingual Markdown renderer.
- `references/format-and-example.md`: JSONL/TSV formats, invocation, limitations, and an explicitly synthetic minimal example.
- `GITHUB_URL.txt`: public source pointer included in the formal resource package.

## Quick start

Install the directory as an Agent Skill, then ask the Agent to translate a scientific PDF or a specified passage range into the requested target language. The Skill creates a source inventory, locks terminology, translates incrementally, and writes aligned JSONL, a glossary TSV, a bilingual Markdown document, an audit report, and a contract-preserving `result.json`.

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

## Validation scope

The submitted version was checked locally with synthetic fixtures and an independently executed synthetic two-page PDF trial: 10 source segments, 10 aligned translations, 10 glossary entries, and no deterministic audit errors or warnings. Additional checks covered missing/unreadable material, insufficient information, a nearby non-trigger request, output-relative paths, unrelated working directories, frontmatter/resource integrity, and byte-deterministic repeated audits. These are local engineering checks, not official case scores or proof of semantic equivalence.

## License and third-party content

No license is asserted for third-party papers. The included example is synthetic and contains no formal benchmark answers. No credentials, official test cases, pre-generated formal outputs, or private local files are included.

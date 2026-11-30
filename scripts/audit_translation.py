#!/usr/bin/env python3
"""Audit aligned scientific translations and render a bilingual Markdown file.

Standard library only. Audit findings are not a benchmark or quality score.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys
from typing import Any


REQUIRED_FIELDS = {
    "segment_id",
    "source",
    "target",
    "source_location",
    "glossary_ids",
    "translation_note",
    "status",
}
FINAL_STATUSES = {"translated", "preserved", "untranslated", "unreadable"}
INPUT_ERROR_CODES = {
    "invalid_json",
    "invalid_record",
    "missing_field",
    "invalid_field_type",
    "invalid_location",
    "empty_translation_file",
}
NUMBER_PATTERN = r"[+±-]?(?:\d+(?:,\d{3})*|\d*\.\d+)(?:[eE][+-]?\d+)?%?"
NUMBER_RE = re.compile(NUMBER_PATTERN)
CITATION_RE = re.compile(
    r"[\[［]\s*\d+(?:\s*(?:,|;|[-–—])\s*\d+)*\s*[\]］]"
)
MATH_RE = re.compile(
    r"\$\$.+?\$\$|(?<!\$)\$(?!\$).+?(?<!\$)\$|\\\(.+?\\\)|\\\[.+?\\\]",
    re.DOTALL,
)
UNIT_TOKENS = sorted(
    {
        "mmol", "µmol", "μmol", "nmol", "mol", "mM", "µM", "μM", "nM", "M",
        "GPa", "MPa", "kPa", "Pa", "meV", "keV", "eV", "THz", "GHz", "MHz",
        "kHz", "Hz", "mbar", "bar", "atm", "rpm", "°C", "℃", "K", "nm",
        "µm", "μm", "um", "mm", "cm", "km", "kg", "mg", "µg", "μg", "ug",
        "g", "ms", "µs", "μs", "us", "ns", "ps", "fs", "min", "mL", "µL",
        "μL", "uL", "kW", "MW", "mA", "mV", "kJ", "W", "A", "V", "J", "L",
        "h", "m", "s",
    },
    key=len,
    reverse=True,
)
UNIT_PATTERN = "|".join(re.escape(unit) for unit in UNIT_TOKENS)
UNIT_RE = re.compile(
    r"(?<![A-Za-zµμ])(" + UNIT_PATTERN + r")(?![A-Za-zµμ])"
)
UNIT_ATOM = r"(?:" + UNIT_PATTERN + r")(?:\s*\^\s*[-+]?\d+)?"
QUANTITY_RE = re.compile(
    NUMBER_PATTERN
    + r"\s*(?P<units>"
    + UNIT_ATOM
    + r"(?:(?:\s*(?:/|·)\s*|\s+)"
    + UNIT_ATOM
    + r")*)"
)


class AuditInputError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Source-inventory JSONL")
    parser.add_argument("--translation", type=Path, required=True, help="Aligned translation JSONL")
    parser.add_argument("--glossary", type=Path, help="Terminology TSV")
    parser.add_argument("--report", type=Path, required=True, help="Output QA JSON")
    parser.add_argument("--render", type=Path, required=True, help="Output bilingual Markdown")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return exit 2 when error-severity audit findings remain",
    )
    return parser.parse_args()


def add_issue(
    issues: list[dict[str, Any]],
    severity: str,
    code: str,
    message: str,
    segment_id: str | None = None,
    **details: Any,
) -> None:
    issue: dict[str, Any] = {"severity": severity, "code": code, "message": message}
    if segment_id:
        issue["segment_id"] = segment_id
    issue.update(details)
    issues.append(issue)


def load_jsonl(
    path: Path, label: str, issues: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        raise AuditInputError(f"cannot read {label} {path}: {exc}") from exc
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            add_issue(
                issues,
                "error",
                "invalid_json",
                f"{label} line {line_number}: {exc.msg} at column {exc.colno}",
                line=line_number,
                file=str(path),
            )
            continue
        if not isinstance(record, dict):
            add_issue(
                issues,
                "error",
                "invalid_record",
                f"{label} line {line_number} is not a JSON object",
                line=line_number,
                file=str(path),
            )
            continue
        records.append(record)
    return records


def unique_record_map(
    records: list[dict[str, Any]], label: str, issues: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    ids = [r.get("segment_id") for r in records if isinstance(r.get("segment_id"), str)]
    counts = Counter(ids)
    for segment_id, count in sorted(counts.items()):
        if count > 1:
            add_issue(
                issues,
                "error",
                "duplicate_segment_id",
                f"{label} contains {count} records with this ID",
                segment_id,
            )
    result: dict[str, dict[str, Any]] = {}
    for record in records:
        segment_id = record.get("segment_id")
        if isinstance(segment_id, str) and segment_id and segment_id not in result:
            result[segment_id] = record
    return result


def validate_record(record: dict[str, Any], issues: list[dict[str, Any]]) -> None:
    segment_id = record.get("segment_id") if isinstance(record.get("segment_id"), str) else None
    missing = sorted(field for field in REQUIRED_FIELDS if field not in record)
    for field in missing:
        add_issue(issues, "error", "missing_field", f"missing required field {field}", segment_id)
    if not segment_id:
        add_issue(issues, "error", "invalid_field_type", "segment_id must be a non-empty string")
    for field in ("source", "target", "translation_note", "status"):
        if field in record and not isinstance(record[field], str):
            add_issue(issues, "error", "invalid_field_type", f"{field} must be a string", segment_id)
    if "glossary_ids" in record and (
        not isinstance(record["glossary_ids"], list)
        or any(not isinstance(item, str) for item in record["glossary_ids"])
    ):
        add_issue(issues, "error", "invalid_field_type", "glossary_ids must be an array of strings", segment_id)
    location = record.get("source_location")
    if not isinstance(location, dict):
        add_issue(issues, "error", "invalid_location", "source_location must be an object", segment_id)
        return
    for field in ("page_start", "page_end"):
        value = location.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            add_issue(issues, "error", "invalid_location", f"{field} must be a positive integer", segment_id)
    for field in ("section", "role"):
        if not isinstance(location.get(field), str) or not location.get(field):
            add_issue(issues, "error", "invalid_location", f"{field} must be a non-empty string", segment_id)
    if (
        isinstance(location.get("page_start"), int)
        and isinstance(location.get("page_end"), int)
        and location["page_end"] < location["page_start"]
    ):
        add_issue(issues, "error", "invalid_location", "page_end precedes page_start", segment_id)


def canonical_number(token: str) -> str:
    return token.replace(",", "").replace("−", "-").replace("–", "-").replace("—", "-")


def canonical_citation(token: str) -> str:
    return re.sub(r"\s+", "", token).replace("［", "[").replace("］", "]").replace("–", "-").replace("—", "-")


def counter_difference(left: Counter[str], right: Counter[str]) -> dict[str, int]:
    return dict(sorted((left - right).items()))


def quantity_units(text: str) -> list[str]:
    """Return units only when attached to a numeric quantity.

    This avoids interpreting an ordinary sentence-initial "A" as amperes.
    """
    units: list[str] = []
    for quantity in QUANTITY_RE.finditer(text):
        units.extend(match.group(0) for match in UNIT_RE.finditer(quantity.group("units")))
    return units


def compare_tokens(
    record: dict[str, Any], issues: list[dict[str, Any]]
) -> None:
    segment_id = record.get("segment_id")
    source = record.get("source", "")
    target = record.get("target", "")
    status = record.get("status", "")
    if not isinstance(source, str) or not isinstance(target, str):
        return
    if status in {"untranslated", "unreadable"} or not target.strip():
        return

    checks = (
        ("number", lambda text: [match.group(0) for match in NUMBER_RE.finditer(text)], canonical_number),
        ("unit", quantity_units, lambda value: value),
        ("bracket_citation", lambda text: [match.group(0) for match in CITATION_RE.finditer(text)], canonical_citation),
        ("math", lambda text: [match.group(0) for match in MATH_RE.finditer(text)], lambda value: value),
    )
    for label, extractor, canonical in checks:
        source_tokens = Counter(canonical(token) for token in extractor(source))
        target_tokens = Counter(canonical(token) for token in extractor(target))
        missing = counter_difference(source_tokens, target_tokens)
        extra = counter_difference(target_tokens, source_tokens)
        if missing:
            add_issue(
                issues,
                "error",
                f"missing_{label}",
                f"target is missing {label} tokens present in source",
                segment_id,
                missing=missing,
            )
        if extra:
            add_issue(
                issues,
                "warning",
                f"extra_{label}",
                f"target contains additional {label} tokens; inspect before changing notation",
                segment_id,
                extra=extra,
            )


def load_glossary(
    path: Path | None, issues: list[dict[str, Any]]
) -> tuple[list[dict[str, str]], dict[str, dict[str, str]]]:
    if path is None:
        return [], {}
    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise AuditInputError(f"cannot read glossary {path}: {exc}") from exc
    with handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = ["term_id", "source_term", "target_term", "source_segment_id", "note"]
        if reader.fieldnames is None or any(field not in reader.fieldnames for field in required):
            raise AuditInputError("glossary header must contain: " + "\t".join(required))
        rows: list[dict[str, str]] = []
        for line_number, row in enumerate(reader, start=2):
            clean = {field: (row.get(field) or "").strip() for field in required}
            if not clean["term_id"] or not clean["source_term"] or not clean["target_term"]:
                add_issue(
                    issues,
                    "error",
                    "invalid_glossary_row",
                    "term_id, source_term and target_term are required",
                    line=line_number,
                )
                continue
            rows.append(clean)
    by_id: dict[str, dict[str, str]] = {}
    source_mappings: dict[str, set[str]] = {}
    for row in rows:
        term_id = row["term_id"]
        if term_id in by_id:
            add_issue(issues, "error", "duplicate_term_id", "glossary term_id is duplicated", term_id)
        by_id.setdefault(term_id, row)
        source_mappings.setdefault(row["source_term"].casefold(), set()).add(row["target_term"])
    for source_term, targets in sorted(source_mappings.items()):
        if len(targets) > 1:
            add_issue(
                issues,
                "error",
                "conflicting_glossary_mapping",
                "one source term has multiple target translations",
                source_term=source_term,
                target_terms=sorted(targets),
            )
    return rows, by_id


def audit_glossary(
    records: list[dict[str, Any]],
    rows: list[dict[str, str]],
    by_id: dict[str, dict[str, str]],
    issues: list[dict[str, Any]],
) -> None:
    for record in records:
        segment_id = record.get("segment_id")
        source = record.get("source", "")
        target = record.get("target", "")
        declared = record.get("glossary_ids", [])
        if not isinstance(source, str) or not isinstance(target, str) or not isinstance(declared, list):
            continue
        for term_id in declared:
            if term_id not in by_id:
                add_issue(issues, "error", "unknown_glossary_id", "declared glossary ID is absent from TSV", segment_id, term_id=term_id)
                continue
            row = by_id[term_id]
            if target.strip() and row["target_term"] not in target:
                add_issue(
                    issues,
                    "error",
                    "declared_term_not_applied",
                    "declared target term is absent from target",
                    segment_id,
                    term_id=term_id,
                    expected=row["target_term"],
                )
        for row in rows:
            if row["term_id"] in declared:
                continue
            if (
                row["source_term"].casefold() in source.casefold()
                and target.strip()
                and row["target_term"] not in target
            ):
                add_issue(
                    issues,
                    "warning",
                    "glossary_target_missing",
                    "source contains a locked term but target lacks its locked translation",
                    segment_id,
                    term_id=row["term_id"],
                    expected=row["target_term"],
                )


def markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_markdown(
    records: list[dict[str, Any]], glossary: list[dict[str, str]], output: Path
) -> None:
    lines = [
        "# Bilingual scientific translation",
        "",
        "Each segment is aligned to the source inventory by its stable ID and location.",
        "",
    ]
    for record in records:
        segment_id = record.get("segment_id", "[missing segment_id]")
        location = record.get("source_location") if isinstance(record.get("source_location"), dict) else {}
        page_start = location.get("page_start", "?")
        page_end = location.get("page_end", "?")
        page_text = f"p. {page_start}" if page_start == page_end else f"pp. {page_start}–{page_end}"
        lines.extend(
            [
                f"## {segment_id}",
                "",
                f"**Location:** {page_text}; section: {location.get('section', '?')}; role: {location.get('role', '?')}; sentences: {location.get('sentence_range', 'not segmented')}",
                "",
                f"**Status:** {record.get('status', '?')}",
                "",
                "**Source**",
                "",
                str(record.get("source", "")),
                "",
                "**Target**",
                "",
                str(record.get("target", "")),
                "",
                f"**Glossary IDs:** {', '.join(record.get('glossary_ids', [])) if isinstance(record.get('glossary_ids'), list) and record.get('glossary_ids') else 'none'}",
                "",
                f"**Translation note:** {record.get('translation_note', '')}",
                "",
            ]
        )
    if glossary:
        lines.extend(
            [
                "# Locked glossary",
                "",
                "| Term ID | Source term | Target term | Source segment | Note |",
                "|---|---|---|---|---|",
            ]
        )
        for row in glossary:
            lines.append(
                "| "
                + " | ".join(
                    markdown_cell(row[field])
                    for field in ("term_id", "source_term", "target_term", "source_segment_id", "note")
                )
                + " |"
            )
        lines.append("")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    except OSError as exc:
        raise AuditInputError(f"cannot write rendered Markdown {output}: {exc}") from exc


def main() -> int:
    args = parse_args()
    issues: list[dict[str, Any]] = []
    input_paths = [path for path in (args.source, args.translation, args.glossary) if path is not None]
    for output in (args.report, args.render):
        if any(output.resolve() == path.resolve() for path in input_paths):
            print(f"audit_translation: output must not overwrite input: {output}", file=sys.stderr)
            return 1

    translation = load_jsonl(args.translation, "translation", issues)
    source = load_jsonl(args.source, "source", issues) if args.source is not None else []
    glossary, glossary_by_id = load_glossary(args.glossary, issues)
    if not translation:
        add_issue(issues, "error", "empty_translation_file", "translation contains no JSON records")

    translation_map = unique_record_map(translation, "translation", issues)
    source_map = unique_record_map(source, "source", issues)
    for record in translation:
        validate_record(record, issues)
        segment_id = record.get("segment_id")
        status = record.get("status")
        source_text = record.get("source")
        target = record.get("target")
        note = record.get("translation_note")
        if isinstance(status, str) and status not in FINAL_STATUSES:
            add_issue(issues, "error", "invalid_or_unfinished_status", "status must be translated, preserved, untranslated, or unreadable", segment_id, observed=status)
        if status == "translated" and isinstance(target, str) and not target.strip():
            add_issue(issues, "error", "empty_target", "translated segment has an empty target", segment_id)
        if status in {"untranslated", "unreadable"} and (not isinstance(note, str) or not note.strip()):
            add_issue(issues, "error", "missing_incomplete_reason", "incomplete segment needs a specific translation_note", segment_id)
        if isinstance(note, str) and not note.strip():
            add_issue(issues, "error", "missing_translation_note", "every segment needs a concise translation basis", segment_id)
        if isinstance(source_text, str) and source_text.strip() and isinstance(target, str) and target.strip():
            if status == "translated" and re.search(r"\b(?:TODO|TBD)\b|\[未译\]|待译", target, flags=re.IGNORECASE):
                add_issue(issues, "error", "placeholder_target", "translated target contains an unfinished placeholder", segment_id)
        compare_tokens(record, issues)

    missing_ids = sorted(set(source_map) - set(translation_map))
    extra_ids = sorted(set(translation_map) - set(source_map))
    for segment_id in missing_ids:
        add_issue(issues, "error", "missing_segment", "source segment is absent from translation", segment_id)
    for segment_id in extra_ids:
        add_issue(issues, "error", "extra_segment", "translation segment is absent from source inventory", segment_id)
    if source_map:
        for segment_id in sorted(set(source_map) & set(translation_map)):
            if source_map[segment_id].get("source") != translation_map[segment_id].get("source"):
                add_issue(issues, "error", "source_text_mismatch", "translation source differs from source inventory", segment_id)
            if source_map[segment_id].get("source_location") != translation_map[segment_id].get("source_location"):
                add_issue(issues, "error", "source_location_mismatch", "translation location differs from source inventory", segment_id)

    if glossary_by_id:
        known_segments = set(source_map) | set(translation_map)
        for row in glossary:
            source_segment_id = row["source_segment_id"]
            if source_segment_id and known_segments and source_segment_id not in known_segments:
                add_issue(issues, "warning", "glossary_source_segment_missing", "glossary source_segment_id is not in the aligned files", source_segment_id, term_id=row["term_id"])
    audit_glossary(translation, glossary, glossary_by_id, issues)

    error_count = sum(issue["severity"] == "error" for issue in issues)
    warning_count = sum(issue["severity"] == "warning" for issue in issues)
    complete_count = sum(record.get("status") in {"translated", "preserved"} for record in translation)
    incomplete_count = sum(record.get("status") in {"untranslated", "unreadable"} for record in translation)
    report = {
        "audit_status": "issues_found" if issues else "no_issues_detected",
        "summary": {
            "source_segments": len(source),
            "translation_segments": len(translation),
            "glossary_terms": len(glossary),
            "complete_segments": complete_count,
            "incomplete_segments": incomplete_count,
            "missing_segment_ids": missing_ids,
            "extra_segment_ids": extra_ids,
            "error_count": error_count,
            "warning_count": warning_count,
            "issue_counts_by_code": dict(sorted(Counter(issue["code"] for issue in issues).items())),
        },
        "issues": issues,
        "note": "Deterministic alignment and token checks only; not a semantic-equivalence or benchmark score.",
    }
    try:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"audit_translation: cannot write report {args.report}: {exc}", file=sys.stderr)
        return 1
    try:
        render_markdown(translation, glossary, args.render)
    except AuditInputError as exc:
        print(f"audit_translation: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "audit_status": report["audit_status"],
                "translation_segments": len(translation),
                "error_count": error_count,
                "warning_count": warning_count,
                "report": str(args.report),
                "render": str(args.render),
            },
            ensure_ascii=False,
        )
    )
    has_input_errors = any(issue["code"] in INPUT_ERROR_CODES for issue in issues)
    if has_input_errors or (args.strict and error_count):
        return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AuditInputError as exc:
        print(f"audit_translation: {exc}", file=sys.stderr)
        raise SystemExit(1)

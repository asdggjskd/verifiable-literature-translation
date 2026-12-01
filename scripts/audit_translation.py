#!/usr/bin/env python3
"""Audit aligned scientific translations and render a bilingual Markdown file.

Standard library only. Audit findings are not a benchmark or quality score.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any


AUDIT_VERSION = "2.0.0"
SOURCE_REQUIRED_FIELDS = {"segment_id", "source", "source_location"}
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
FIDELITY_TYPES = {"negation", "exception", "modality", "comparison", "causality", "concession", "pronoun", "other"}
FIDELITY_STATUSES = {"verified", "uncertain"}
INPUT_ERROR_CODES = {
    "invalid_json",
    "invalid_record",
    "missing_field",
    "invalid_field_type",
    "invalid_location",
    "empty_translation_file",
}
NUMBER_PATTERN = r"[+±−-]?(?:\d*\.\d+|\d+(?:,\d{3})*(?:\.\d+)?)(?:[eE][+-]?\d+)?%?"
NUMBER_RE = re.compile(NUMBER_PATTERN)
URL_RE = re.compile(r"https?://[^\s<>\[\]{}\"']+", re.IGNORECASE)
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s<>\[\]{}\"']+", re.IGNORECASE)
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
RELATION_CUES = {
    "negation": (
        re.compile(r"\b(?:not|never|neither|nor|no|without)\b", re.IGNORECASE),
        re.compile(r"不|未|无|没有|并非|缺少|缺乏"),
    ),
    "approximation": (
        re.compile(r"\b(?:approximately|about|around|nearly)\b", re.IGNORECASE),
        re.compile(r"约|大约|近|左右|差不多"),
    ),
    "modality": (
        re.compile(r"\b(?:may|might|could|suggest|suggests|suggested)\b", re.IGNORECASE),
        re.compile(r"可能|可|能|或许|提示|有望"),
    ),
    "causality": (
        re.compile(r"\b(?:because|therefore|thus|because of|due to|caused by|leads to|results? in)\b", re.IGNORECASE),
        re.compile(r"因为|因此|由于|导致|引起|从而|所以|故|使"),
    ),
    "concession": (
        re.compile(r"\b(?:although|though|despite|whereas|even if|even though|however)\b", re.IGNORECASE),
        re.compile(r"尽管|虽然|即使|即便|然而|但是|但|而"),
    ),
    "comparison": (
        re.compile(r"\b(?:higher than|lower than|more than|less than|exceeds?|at least|at most|up to)\b", re.IGNORECASE),
        re.compile(r"高于|低于|超过|多于|少于|至少|至多|最多|不超过|高达|≥|≤|>|<"),
    ),
}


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


def validate_location(record: dict[str, Any], issues: list[dict[str, Any]]) -> None:
    segment_id = record.get("segment_id") if isinstance(record.get("segment_id"), str) else None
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
        and not isinstance(location.get("page_start"), bool)
        and isinstance(location.get("page_end"), int)
        and not isinstance(location.get("page_end"), bool)
        and location["page_end"] < location["page_start"]
    ):
        add_issue(issues, "error", "invalid_location", "page_end precedes page_start", segment_id)


def validate_source_record(record: dict[str, Any], issues: list[dict[str, Any]]) -> None:
    segment_id = record.get("segment_id") if isinstance(record.get("segment_id"), str) else None
    for field in sorted(SOURCE_REQUIRED_FIELDS - set(record)):
        add_issue(issues, "error", "missing_source_field", f"source inventory is missing {field}", segment_id)
    if not segment_id:
        add_issue(issues, "error", "invalid_field_type", "source segment_id must be a non-empty string")
    if "source" in record and not isinstance(record["source"], str):
        add_issue(issues, "error", "invalid_field_type", "source must be a string", segment_id)
    validate_location(record, issues)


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
    validate_location(record, issues)


def canonical_number(token: str) -> str:
    return token.replace(",", "").replace("−", "-").replace("–", "-").replace("—", "-")


def canonical_citation(token: str) -> str:
    return re.sub(r"\s+", "", token).replace("［", "[").replace("］", "]").replace("–", "-").replace("—", "-")


def canonical_link(token: str) -> str:
    return token.rstrip(".,;:")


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
        ("url", lambda text: [match.group(0) for match in URL_RE.finditer(text)], canonical_link),
        ("doi", lambda text: [match.group(0) for match in DOI_RE.finditer(text)], canonical_link),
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


def review_relation_cues(record: dict[str, Any], issues: list[dict[str, Any]]) -> None:
    """Emit conservative English-to-Chinese review warnings, never semantic verdicts."""
    if record.get("status") != "translated":
        return
    source = record.get("source", "")
    target = record.get("target", "")
    if not isinstance(source, str) or not isinstance(target, str) or not re.search(r"[\u4e00-\u9fff]", target):
        return
    for relation, (source_pattern, target_pattern) in RELATION_CUES.items():
        source_match = source_pattern.search(source)
        if source_match and not target_pattern.search(target):
            add_issue(
                issues,
                "warning",
                "relation_cue_review",
                "source relation cue has no common Chinese counterpart in target; inspect the exact context",
                record.get("segment_id"),
                relation=relation,
                source_cue=source_match.group(0),
            )


def split_multivalue(value: str) -> list[str]:
    return [item.strip() for item in value.split(" || ") if item.strip()]


def term_occurs(text: str, term: str) -> bool:
    if not term:
        return False
    if re.search(r"[A-Za-z0-9]", term):
        return re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", text, re.IGNORECASE) is not None
    return term.casefold() in text.casefold()


def audit_fidelity_checks(record: dict[str, Any], known_ids: set[str], issues: list[dict[str, Any]]) -> None:
    checks = record.get("fidelity_checks")
    if checks is None:
        return
    segment_id = record.get("segment_id")
    if not isinstance(checks, list):
        add_issue(issues, "error", "invalid_fidelity_checks", "fidelity_checks must be an array", segment_id)
        return
    source = record.get("source", "")
    target = record.get("target", "")
    for index, check in enumerate(checks):
        where = f"fidelity_checks[{index}]"
        if not isinstance(check, dict):
            add_issue(issues, "error", "invalid_fidelity_check", f"{where} must be an object", segment_id)
            continue
        for field in ("type", "source_span", "target_span", "status"):
            if not isinstance(check.get(field), str) or not check.get(field):
                add_issue(issues, "error", "invalid_fidelity_check", f"{where}.{field} must be a non-empty string", segment_id)
        if check.get("type") not in FIDELITY_TYPES:
            add_issue(issues, "error", "invalid_fidelity_type", "unsupported fidelity-check type", segment_id, observed=check.get("type"))
        if check.get("status") not in FIDELITY_STATUSES:
            add_issue(issues, "error", "invalid_fidelity_status", "status must be verified or uncertain", segment_id, observed=check.get("status"))
        source_span = check.get("source_span")
        target_span = check.get("target_span")
        if isinstance(source_span, str) and source_span and isinstance(source, str) and source_span not in source:
            add_issue(issues, "error", "fidelity_source_span_mismatch", "source_span is not an exact source substring", segment_id, check_index=index)
        if isinstance(target_span, str) and target_span and isinstance(target, str) and target_span not in target:
            add_issue(issues, "error", "fidelity_target_span_mismatch", "target_span is not an exact target substring", segment_id, check_index=index)
        if check.get("type") == "pronoun":
            antecedent = check.get("antecedent_segment_id")
            if not isinstance(antecedent, str) or antecedent not in known_ids or antecedent == segment_id:
                add_issue(issues, "error", "invalid_pronoun_antecedent", "pronoun check needs another existing antecedent_segment_id", segment_id, check_index=index, antecedent_segment_id=antecedent)
        if check.get("status") == "uncertain":
            add_issue(issues, "warning", "uncertain_fidelity_check", "uncertain relation requires a corresponding uncertainty and manual review", segment_id, check_index=index, relation=check.get("type"))


def sha256_input(path: Path) -> dict[str, Any]:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise AuditInputError(f"cannot hash input {path}: {exc}") from exc
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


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
        optional = ["source_aliases", "retired_target_terms"]
        if reader.fieldnames is None or any(field not in reader.fieldnames for field in required):
            raise AuditInputError("glossary header must contain: " + "\t".join(required))
        rows: list[dict[str, str]] = []
        for line_number, row in enumerate(reader, start=2):
            clean = {field: (row.get(field) or "").strip() for field in required + optional}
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
        for row in rows:
            term_id = row["term_id"]
            is_declared = term_id in declared
            source_forms = [row["source_term"], *split_multivalue(row.get("source_aliases", ""))]
            source_has_term = any(term_occurs(source, form) for form in source_forms)
            if is_declared and source.strip() and not source_has_term:
                add_issue(issues, "warning", "declared_term_not_in_source", "declared concept was not matched to source term or aliases; inspect whether the ID is appropriate", segment_id, term_id=term_id)
            if target.strip() and is_declared and row["target_term"] not in target:
                add_issue(
                    issues,
                    "error",
                    "declared_term_not_applied",
                    "declared target term is absent from target",
                    segment_id,
                    term_id=term_id,
                    expected=row["target_term"],
                )
            elif target.strip() and source_has_term and row["target_term"] not in target:
                add_issue(
                    issues,
                    "warning",
                    "glossary_target_missing",
                    "source contains a locked term or alias but target lacks its locked translation",
                    segment_id,
                    term_id=term_id,
                    expected=row["target_term"],
                )
            if target.strip() and (source_has_term or is_declared):
                for retired in split_multivalue(row.get("retired_target_terms", "")):
                    if retired in target:
                        add_issue(
                            issues,
                            "error",
                            "retired_target_term_present",
                            "retired translation remains after terminology backfill",
                            segment_id,
                            term_id=term_id,
                            retired=retired,
                            expected=row["target_term"],
                        )


def coverage_summary(source: list[dict[str, Any]], translation: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {"by_role": {}, "by_page": {}}

    def bucket(group: str, key: str) -> dict[str, int]:
        return summary[group].setdefault(key, {"source_segments": 0, "translation_segments": 0, "complete_segments": 0, "incomplete_segments": 0})

    def location(record: dict[str, Any]) -> dict[str, Any]:
        value = record.get("source_location")
        return value if isinstance(value, dict) else {}

    for record in source:
        loc = location(record)
        bucket("by_role", str(loc.get("role") or "[missing]"))["source_segments"] += 1
        start, end = loc.get("page_start"), loc.get("page_end")
        if isinstance(start, int) and not isinstance(start, bool) and isinstance(end, int) and not isinstance(end, bool) and 1 <= start <= end and end - start <= 2000:
            for page in range(start, end + 1):
                bucket("by_page", str(page))["source_segments"] += 1
    for record in translation:
        loc = location(record)
        target = record.get("target")
        complete = record.get("status") in {"translated", "preserved"} and isinstance(target, str) and bool(target.strip())
        for key in {str(loc.get("role") or "[missing]")}:
            counts = bucket("by_role", key)
            counts["translation_segments"] += 1
            counts["complete_segments" if complete else "incomplete_segments"] += 1
        start, end = loc.get("page_start"), loc.get("page_end")
        if isinstance(start, int) and not isinstance(start, bool) and isinstance(end, int) and not isinstance(end, bool) and 1 <= start <= end and end - start <= 2000:
            for page in range(start, end + 1):
                counts = bucket("by_page", str(page))
                counts["translation_segments"] += 1
                counts["complete_segments" if complete else "incomplete_segments"] += 1
    summary["by_role"] = dict(sorted(summary["by_role"].items()))
    summary["by_page"] = dict(sorted(summary["by_page"].items(), key=lambda item: int(item[0]) if item[0].isdigit() else item[0]))
    return summary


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
        glossary_fields = ["term_id", "source_term", "target_term", "source_segment_id", "note"]
        glossary_fields.extend(field for field in ("source_aliases", "retired_target_terms") if any(row.get(field) for row in glossary))
        headings = {
            "term_id": "Term ID", "source_term": "Source term", "target_term": "Target term",
            "source_segment_id": "Source segment", "note": "Note", "source_aliases": "Source aliases",
            "retired_target_terms": "Retired target terms",
        }
        lines.extend(
            [
                "# Locked glossary",
                "",
                "| " + " | ".join(headings[field] for field in glossary_fields) + " |",
                "|" + "|".join("---" for _ in glossary_fields) + "|",
            ]
        )
        for row in glossary:
            lines.append("| " + " | ".join(markdown_cell(row.get(field, "")) for field in glossary_fields) + " |")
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
    for record in source:
        validate_source_record(record, issues)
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
        if status == "preserved" and isinstance(target, str) and not target.strip():
            add_issue(issues, "error", "empty_preserved_target", "preserved segment must retain a nonempty target", segment_id)
        if status in {"untranslated", "unreadable"} and (not isinstance(note, str) or not note.strip()):
            add_issue(issues, "error", "missing_incomplete_reason", "incomplete segment needs a specific translation_note", segment_id)
        if isinstance(note, str) and not note.strip():
            add_issue(issues, "error", "missing_translation_note", "every segment needs a concise translation basis", segment_id)
        if isinstance(source_text, str) and source_text.strip() and isinstance(target, str) and target.strip():
            if status == "translated" and re.search(r"\b(?:TODO|TBD)\b|\[未译\]|待译", target, flags=re.IGNORECASE):
                add_issue(issues, "error", "placeholder_target", "translated target contains an unfinished placeholder", segment_id)
            role = record.get("source_location", {}).get("role") if isinstance(record.get("source_location"), dict) else None
            if status == "translated" and source_text.strip() == target.strip() and re.search(r"[A-Za-z]", source_text) and role not in {"equation", "bibliography"}:
                add_issue(issues, "warning", "verbatim_translated_prose", "translated prose is identical to source; inspect whether it was actually translated", segment_id)
        compare_tokens(record, issues)
        review_relation_cues(record, issues)

    missing_ids = sorted(set(source_map) - set(translation_map))
    extra_ids = sorted(set(translation_map) - set(source_map))
    for segment_id in missing_ids:
        add_issue(issues, "error", "missing_segment", "source segment is absent from translation", segment_id)
    for segment_id in extra_ids:
        add_issue(issues, "error", "extra_segment", "translation segment is absent from source inventory", segment_id)
    source_order = [record.get("segment_id") for record in source]
    translation_order = [record.get("segment_id") for record in translation]
    if source and translation and source_order != translation_order:
        first_mismatch = next((index for index, pair in enumerate(zip(source_order, translation_order)) if pair[0] != pair[1]), min(len(source_order), len(translation_order)))
        add_issue(issues, "error", "source_order_mismatch", "translation IDs do not follow source-inventory order", first_index=first_mismatch)
    known_ids = set(source_map) | set(translation_map)
    for record in translation:
        audit_fidelity_checks(record, known_ids, issues)
    if source_map:
        ordered_records = [translation_map[segment_id] for segment_id in source_map if segment_id in translation_map]
        ordered_records.extend(record for record in translation if record.get("segment_id") not in source_map)
    else:
        ordered_records = list(translation)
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
    complete_count = sum(
        record.get("status") in {"translated", "preserved"}
        and isinstance(record.get("target"), str)
        and bool(record.get("target", "").strip())
        for record in translation
    )
    incomplete_count = len(translation) - complete_count
    fidelity_values = [check for record in translation if isinstance(record.get("fidelity_checks"), list) for check in record["fidelity_checks"] if isinstance(check, dict)]
    input_files = {"translation": sha256_input(args.translation)}
    if args.source is not None:
        input_files["source"] = sha256_input(args.source)
    if args.glossary is not None:
        input_files["glossary"] = sha256_input(args.glossary)
    report = {
        "audit_version": AUDIT_VERSION,
        "audit_status": "issues_found" if issues else "no_issues_detected",
        "input_files": input_files,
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
            "fidelity_checks": len(fidelity_values),
            "verified_fidelity_checks": sum(check.get("status") == "verified" for check in fidelity_values),
            "uncertain_fidelity_checks": sum(check.get("status") == "uncertain" for check in fidelity_values),
            "coverage": coverage_summary(source, ordered_records),
        },
        "issues": issues,
        "note": "Deterministic alignment, token and evidence-span checks only; not semantic-equivalence proof, PDF-extraction completeness proof, or a benchmark score.",
    }
    try:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"audit_translation: cannot write report {args.report}: {exc}", file=sys.stderr)
        return 1
    try:
        render_markdown(ordered_records, glossary, args.render)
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

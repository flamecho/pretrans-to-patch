"""Read-only JSONL audit of frozen wording and explicit soft-break boundaries.

The caller must identify which separators are soft. This does not discover
click pages, measure native widths, judge grammar, or rewrite game resources.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

BREAKS = {"escaped-n": "\\n", "lf": "\n", "crlf": "\r\n"}
NUMBER = re.compile(r"[0-9０-９]+(?:[:：/／.．][0-9０-９]+)*(?:[%％])?")


def flatten_with_cuts(text, markers):
    if not isinstance(text, str) or not markers or any(not m for m in markers):
        raise ValueError("Expected text and explicitly declared nonempty soft separators")
    matcher = re.compile("|".join(re.escape(m) for m in sorted(set(markers), key=len, reverse=True)))
    parts, cuts, cursor, length = [], [], 0, 0
    for hit in matcher.finditer(text):
        part = text[cursor:hit.start()]
        parts.append(part)
        length += len(part)
        cuts.append(length)
        cursor = hit.end()
    parts.append(text[cursor:])
    return "".join(parts), cuts


def inspect_record(before, after, markers, *, terms=(), atomic_patterns=(), token_pattern=None, numbers=True):
    old, _ = flatten_with_cuts(before, markers)
    new, cuts = flatten_with_cuts(after, markers)
    issues = []
    if old != new:
        return [{"kind": "frozen_wording_or_inline_control_changed"}], 0
    spans = []
    if numbers:
        spans.extend((m.start(), m.end(), "number", m[0]) for m in NUMBER.finditer(old))
    for term in terms:
        if not term:
            raise ValueError("Protected terms must be nonempty")
        # Overlapping occurrences matter, e.g. repeated names or word runs.
        for match in re.finditer(f"(?={re.escape(term)})", old):
            spans.append((match.start(), match.start() + len(term), "term", term))
    for pattern in atomic_patterns:
        for match in re.finditer(pattern, old):
            if match.start() == match.end():
                raise ValueError("Atomic patterns must not match empty spans")
            spans.append((match.start(), match.end(), "atomic_pattern", match[0]))
    if token_pattern:
        pattern = re.compile(token_pattern)
        old_tokens = [m[0] for m in pattern.finditer(before)]
        new_tokens = [m[0] for m in pattern.finditer(after)]
        if any(not token for token in old_tokens + new_tokens):
            raise ValueError("Token pattern must not match empty spans")
        if old_tokens != new_tokens:
            issues.append({"kind": "token_stream_changed_or_token_split"})
        spans.extend((m.start(), m.end(), "token", m[0]) for m in pattern.finditer(old))
    for start, end, kind, value in spans:
        for cut in cuts:
            if start < cut < end:
                issues.append({"kind": "protected_span_split", "span_kind": kind,
                               "span": [start, end], "cut": cut, "value": value})
    return issues, len(spans)


def audit(records, markers, *, before_field="template", after_field="text", **options):
    counts, failures = Counter(), []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"Record {index} is not an object")
        issues, spans = inspect_record(record[before_field], record[after_field], markers, **options)
        counts["records"] += 1
        counts["protected_spans"] += spans
        counts["changed_layout_records"] += record[before_field] != record[after_field]
        if issues:
            failures.append({"record_index": index,
                             "selector": {k: record[k] for k in ("script", "id", "line", "offset", "operand") if k in record},
                             "issues": issues})
    if not counts["records"]:
        raise ValueError("Input contains no records")
    return {"status": "FAIL" if failures else "PASS", "counts": dict(counts), "failures": failures,
            "limits": "Checks frozen text and declared protected spans only; native width, hard boundaries and contextual grammar require a title-specific verifier."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, help="UTF-8 JSONL from an independently parsed candidate/frozen plan")
    parser.add_argument("--soft-break", choices=BREAKS, action="append", required=True)
    parser.add_argument("--before-field", default="template")
    parser.add_argument("--after-field", default="text")
    parser.add_argument("--term", action="append", default=[])
    parser.add_argument("--atomic-pattern", action="append", default=[])
    parser.add_argument("--token-pattern")
    parser.add_argument("--no-numbers", action="store_true")
    parser.add_argument("--output", type=Path, help="Optional new report; existing paths are refused")
    args = parser.parse_args()
    try:
        with args.records.open(encoding="utf-8-sig") as stream:
            records = (json.loads(line) for line in stream if line.strip())
            result = audit(records, [BREAKS[m] for m in args.soft_break], before_field=args.before_field,
                           after_field=args.after_field, terms=args.term, atomic_patterns=args.atomic_pattern,
                           token_pattern=args.token_pattern, numbers=not args.no_numbers)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    except (OSError, ValueError, KeyError, TypeError, re.error) as error:
        parser.exit(2, f"Frozen soft-break audit could not complete: {error}\n")
    print(json.dumps({k: v for k, v in result.items() if k != "failures"}, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Read-only comparison of parsed records after an explicitly defined annotation removal."""

import argparse
import json
import re
from pathlib import Path


def load_records(path):
    records = []
    with Path(path).open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    records.append(json.loads(line))
                except ValueError as error:
                    raise ValueError(f"{path}:{number}: invalid JSON") from error
    return records


def index_records(records):
    indexed = {}
    for row in records:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("text"), str):
            raise ValueError("Each record needs string id and text fields")
        if row["id"] in indexed:
            raise ValueError(f"Duplicate record id: {row['id']}")
        indexed[row["id"]] = row["text"]
    return indexed


def audit(before_records, after_records, annotation_pattern, expected_removed=None):
    before = index_records(before_records)
    after = index_records(after_records)
    if not before or set(before) != set(after):
        raise ValueError("Record identifiers differ, or input is empty")
    pattern = re.compile(annotation_pattern)
    removed = changed = 0
    for key, original in before.items():
        matches = list(pattern.finditer(original))
        if any(match.start() == match.end() or "\r" in match[0] or "\n" in match[0] for match in matches):
            raise ValueError(f"Annotation pattern matches an empty span or a line boundary: {key}")
        target = after[key]
        if target != pattern.sub("", original):
            raise ValueError(f"Text changed outside the declared annotation spans: {key}")
        if pattern.search(target):
            raise ValueError(f"Annotation remains or was formed by removal: {key}")
        removed += len(matches)
        changed += bool(matches)
    if expected_removed is not None and removed != expected_removed:
        raise ValueError(f"Removed {removed} annotations; expected {expected_removed}")
    return {"status": "PASS", "records": len(before), "removed_annotations": removed,
            "changed_records": changed, "remaining_annotations": 0,
            "exact_text_and_line_boundaries_outside_annotations_preserved": True,
            "native_resource_structure_checked": False, "runtime_tested": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", help="JSONL exported by a proven native reader: id,text")
    parser.add_argument("after")
    parser.add_argument("--annotation-pattern", required=True, help="Regex for only the annotation control, never its base text")
    parser.add_argument("--expected-removed", type=int)
    args = parser.parse_args()
    try:
        result = audit(load_records(args.before), load_records(args.after), args.annotation_pattern, args.expected_removed)
    except (OSError, ValueError, re.error) as error:
        parser.exit(1, f"FAIL: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

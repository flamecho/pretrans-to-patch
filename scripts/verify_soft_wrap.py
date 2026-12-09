"""Audit already parsed before/after soft-wrap records using standard Python."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path


def check(condition, label, message):
    if not condition:
        raise ValueError(f"{label}: {message}")


def width(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def verify(records):
    check(isinstance(records, list) and records, "input", "expected a nonempty record list")
    counts = Counter()
    seen = set()
    for record in records:
        key = record["id"]
        check(isinstance(key, str) and key and key not in seen, str(key), "missing or duplicate ID")
        seen.add(key)
        before = record["before"]
        after = record["after"]
        source_counts = record["source_line_counts"]
        limit = record["max_width"]
        check(width(limit) and limit > 0, key, "invalid width limit")
        check(record["before_hard_markers"] == record["after_hard_markers"], key, "hard controls changed")
        check(len(before) == len(after) == len(source_counts) > 0, key, "hard group count changed")
        left_markers = record["before_hard_markers"]
        check(isinstance(left_markers, list) and len(left_markers) == len(before) - 1,
              key, "expected one hard marker between adjacent groups")
        counts["records"] += 1
        changed = False
        for page, (old, new, source_lines) in enumerate(zip(before, after, source_counts), 1):
            label = f"{key}, group {page}"
            old_lines = old["lines"]
            new_lines = new["lines"]
            check(all(isinstance(lines, list) and lines and all(isinstance(line, str) for line in lines)
                      for lines in (old_lines, new_lines)), label, "invalid line array")
            plain = "".join(old_lines)
            check(plain == "".join(new_lines), label, "translated text or inline controls changed")
            check(type(source_lines) is int and source_lines > 0, label, "invalid source line count")
            # A group may carry a verified old overflow count in a scoped revision.
            expected = old.get("required_lines", source_lines)
            check(type(expected) is int and expected >= source_lines, label, "invalid required line count")
            if expected != source_lines:
                whole = old.get("unwrapped_width")
                check(width(whole) and whole > source_lines * limit and expected == len(old_lines),
                      label, "previous overflow count has no width evidence")
            check(len(new_lines) == expected, label, "required line count changed")
            advances = new["widths"]
            check(len(advances) == len(new_lines) and all(width(n) and n <= limit for n in advances),
                  label, "invalid width or line exceeds its limit")
            if old_lines != new_lines:
                changed = True
                check(old.get("editable", True) is True and expected > 1,
                      label, "edited a group outside the allowed scope")
                check(all(new_lines), label, "new blank line")
                spans = old.get("protected_spans", [])
                for start, end in spans:
                    check(type(start) is int and type(end) is int and 0 <= start < end <= len(plain),
                          label, "invalid protected span")
                offset = 0
                for line in new_lines[:-1]:
                    offset += len(line)
                    check(not any(start < offset < end for start, end in spans),
                          label, f"split protected span at character {offset}")
                counts["changed_groups"] += 1
            counts["groups"] += 1
            counts["source_lines"] += source_lines
            counts["output_lines"] += len(new_lines)
        counts["changed_records"] += changed
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, help="UTF-8 JSON array produced by a title-specific parser")
    args = parser.parse_args()
    try:
        result = verify(json.loads(args.records.read_text(encoding="utf-8-sig")))
    except (KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"soft-wrap audit failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

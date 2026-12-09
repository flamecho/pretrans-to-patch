"""Read-only checks for caller-proven native payload extents and alignment.

Input JSON: total_bytes, optional absolute_base_offset (default zero),
require_stream_order (explicit boolean), entries [{name, offset, size,
optional alignment (default one)}]. Offsets are relative to this container;
alignment applies to absolute_base_offset + offset. No game format is inferred.
"""
import argparse
import json
from pathlib import Path


def nonnegative_integer(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a nonnegative integer")
    return value


def audit(document):
    total = nonnegative_integer(document["total_bytes"], "total_bytes")
    base = nonnegative_integer(document.get("absolute_base_offset", 0), "absolute_base_offset")
    ordered = document["require_stream_order"]
    if type(ordered) is not bool:
        raise ValueError("require_stream_order must be an explicit boolean")
    entries = document["entries"]
    if not isinstance(entries, list):
        raise ValueError("entries must be a list in native directory order")
    names, rows, issues = set(), [], []
    for index, entry in enumerate(entries):
        name = entry["name"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError(f"Empty or duplicate entry name at index {index}")
        names.add(name)
        offset = nonnegative_integer(entry["offset"], f"{name}.offset")
        size = nonnegative_integer(entry["size"], f"{name}.size")
        alignment = nonnegative_integer(entry.get("alignment", 1), f"{name}.alignment")
        if alignment == 0 or alignment & (alignment - 1):
            raise ValueError(f"{name}.alignment must be a positive power of two")
        row = {"name": name, "index": index, "offset": offset, "end": offset + size,
               "size": size, "absolute_offset": base + offset, "alignment": alignment}
        rows.append(row)
        if row["end"] > total:
            issues.append({"reason": "extent_out_of_bounds", "name": name})
        if row["absolute_offset"] % alignment:
            issues.append({"reason": "absolute_alignment_violated", "name": name,
                           "absolute_offset": row["absolute_offset"], "alignment": alignment})
    occupied_end, occupied_name = 0, None
    for row in sorted((row for row in rows if row["size"]), key=lambda row: row["offset"]):
        if row["offset"] < occupied_end:
            issues.append({"reason": "payload_extents_overlap", "left": occupied_name, "right": row["name"]})
        if row["end"] > occupied_end:
            occupied_end, occupied_name = row["end"], row["name"]
    if ordered:
        for left, right in zip(rows, rows[1:]):
            if left["end"] > right["offset"]:
                issues.append({"reason": "native_stream_order_violated", "left": left["name"], "right": right["name"]})
    return {"passed": not issues, "entries": len(rows), "total_bytes": total,
            "absolute_base_offset": base, "require_stream_order": ordered, "issues": issues,
            "native_format_parsed": False, "runtime_tested": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    result = audit(json.loads(arguments.input.read_text(encoding="utf-8")))
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if arguments.output:
        with arguments.output.open("x", encoding="utf-8") as handle:
            handle.write(text)
    else:
        print(text, end="")
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()

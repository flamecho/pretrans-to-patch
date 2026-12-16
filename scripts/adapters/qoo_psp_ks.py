"""Bounded Qoo-style CP932 KS source inspection; not a native parser or click detector."""

import argparse
import hashlib
import json
import re
from pathlib import Path


ATTRIBUTE = re.compile(r'''(\w+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s\]]+))''')


def active(text):
    quote = None
    for index, character in enumerate(text):
        if character in "\"'":
            if quote == character:
                quote = None
            elif quote is None:
                quote = character
        elif character == ";" and quote is None:
            return text[:index].strip(" \t")
    return text.strip(" \t")


def tag_at(text):
    if not text.startswith("["):
        return None
    quote = None
    close = None
    for index, character in enumerate(text[1:], 1):
        if character in "\"'":
            if character == quote:
                quote = None
            elif quote is None:
                quote = character
        elif character == "]" and quote is None:
            close = index
            break
    if close is None:
        raise ValueError("Unterminated tag")
    match = re.fullmatch(r"(/?[A-Za-z0-9_]+)(.*)", text[1:close].strip(), re.S)
    if not match:
        raise ValueError("Invalid tag name")
    name, tail = match.groups()
    attributes = {}
    consumed = 0
    for attribute in ATTRIBUTE.finditer(tail):
        if tail[consumed:attribute.start()].strip():
            raise ValueError("Unconsumed attribute bytes")
        key, *values = attribute.groups()
        if key.lower() in attributes:
            raise ValueError("Duplicate attribute")
        attributes[key.lower()] = next(value for value in values if value is not None)
        consumed = attribute.end()
    if tail[consumed:].strip():
        raise ValueError("Unconsumed attribute tail")
    return name.upper(), attributes, close + 1


def validate_profile(profile):
    expected = {"schema", "blocks", "ignored_opening_tails", "ignored_inline", "name_values"}
    if set(profile) != expected or profile["schema"] != "qoo-ks-source/1":
        raise ValueError("Explicit qoo-ks-source/1 profile required")
    if profile["blocks"] != ["MESSAGE", "BACKLOG"]:
        raise ValueError("Only the reviewed MESSAGE/BACKLOG block dialect is supported")
    if not isinstance(profile["ignored_opening_tails"], dict):
        raise ValueError("Opening tail rules must be a dictionary")
    for name, values in profile["ignored_opening_tails"].items():
        if name not in profile["blocks"] or not isinstance(values, list):
            raise ValueError("Invalid opening tail rule")
        if any(not isinstance(value, str) or not value for value in values):
            raise ValueError("Opening tails must be nonempty exact strings")
    if not isinstance(profile["ignored_inline"], list):
        raise ValueError("Inline rules must be a list")
    if any(not isinstance(value, str) or not re.fullmatch(r"/?[A-Z0-9_]+", value)
           for value in profile["ignored_inline"]):
        raise ValueError("Inline rules must be uppercase command names")
    if "PRINT" in profile["ignored_inline"]:
        raise ValueError("PRINT cannot be silently ignored")
    names = profile["name_values"]
    if not isinstance(names, dict) or any(
        not isinstance(key, str) or key != key.lower() or not isinstance(value, str)
        or not value or any(character in value for character in "\r\n\0")
        for key, value in names.items()
    ):
        raise ValueError("Name values must be explicit lowercase keys and nonempty strings")
    return profile


def scan(data, profile):
    validate_profile(profile)
    text = data.decode("cp932", errors="strict")
    if text.encode("cp932") != data or "\0" in text:
        raise ValueError("Non-roundtripping CP932 or embedded NUL")
    lines = text.split("\n")
    records = []
    labels = []
    anomalies = []
    current = None
    offset = 0
    label = None
    for line_number, physical in enumerate(lines, 1):
        line_length = len(physical.encode("cp932")) + int(line_number < len(lines))
        line = active(physical.rstrip("\r")).rstrip("\x1a")
        parsed = tag_at(line)
        if current is not None:
            if parsed and parsed[0] == "/" + current["name"]:
                if line[parsed[2]:].strip():
                    raise ValueError("Trailing closing-tag data")
                current.update(byte_end=offset + line_length, end_line=line_number)
                records.append(current)
                current = None
            elif line:
                current["source_lines"].append({
                    "line": line_number, "physical_line_byte_offset": offset, "text": line,
                })
        elif not line:
            pass
        elif line.startswith("*"):
            label = line.split()[0]
            labels.append({
                "text": label, "byte_offset": offset, "line": line_number,
                "command_index": len(records),
            })
        elif parsed:
            name, attributes, length = parsed
            record = {
                "name": name, "attrs": attributes, "byte_offset": offset,
                "line": line_number, "label": label,
            }
            tail = line[length:]
            if tail:
                permitted = profile["ignored_opening_tails"].get(name, [])
                if tail not in permitted:
                    raise ValueError(f"Unproved opening-tag tail at line {line_number}")
                anomalies.append({"line": line_number, "byte_offset": offset, "tail": tail})
            if name in profile["blocks"]:
                current = record | {"source_lines": []}
            else:
                if name.startswith("/"):
                    raise ValueError("Unexpected closing tag")
                record.update(byte_end=offset + line_length, end_line=line_number)
                records.append(record)
        else:
            raise ValueError(f"Unknown top-level statement at line {line_number}")
        offset += line_length
    if current is not None or offset != len(data):
        raise ValueError("Unclosed block or source extent mismatch")
    return {
        "schema": "qoo-ks-source-records/1", "source_sha256": hashlib.sha256(data).hexdigest(),
        "source_bytes": len(data), "records": records, "labels": labels,
        "opening_tail_anomalies": anomalies,
        "native_parser_verified": False, "click_boundaries_verified": False,
    }


def project_record(record, profile):
    validate_profile(profile)
    if record["name"] not in profile["blocks"]:
        raise ValueError("Only block records have this text projection")
    output = []
    controls = []
    for source_line in record["source_lines"]:
        text = source_line["text"]
        while text:
            start = text.find("[")
            if start < 0:
                output.append(text)
                break
            output.append(text[:start])
            name, attributes, length = tag_at(text[start:])
            controls.append({"name": name, "attrs": attributes, "line": source_line["line"]})
            if name == "PRINT":
                if set(attributes) != {"value"}:
                    raise ValueError("Unreviewed PRINT attributes")
                key = attributes["value"].lower()
                if key not in profile["name_values"]:
                    raise ValueError("Unresolved PRINT variable: " + key)
                output.append(profile["name_values"][key])
            elif name not in profile["ignored_inline"]:
                raise ValueError("Unproved inline command: " + name)
            text = text[start + length:]
    return {"text": "".join(output), "controls": controls}


def inspect(source, profile, output):
    if output.exists() or output.resolve() == source.resolve():
        raise FileExistsError("A new output, distinct from input, is required")
    result = scan(source.read_bytes(), profile)
    result["profile_sha256"] = hashlib.sha256(
        json.dumps(profile, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    for record in result["records"]:
        if record["name"] in profile["blocks"]:
            record["projection"] = project_record(record, profile)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    result = inspect(args.source, profile, args.out)
    print(json.dumps({
        "records": len(result["records"]), "labels": len(result["labels"]),
        "native_parser_verified": False, "click_boundaries_verified": False,
    }))


if __name__ == "__main__":
    main()

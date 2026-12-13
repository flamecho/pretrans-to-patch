#!/usr/bin/env python3
"""Guarded CSR1.00 grouped-command reader and text-only label relocator.

The caller supplies a proved opcode profile. No title-specific widths, names,
text, paths or input fingerprints are bundled. This supports exactly two-byte
opcodes, fixed payloads, and NUL-terminated UTF-8 strings with fixed prefix/suffix
bytes. Header labels point to label-definition instructions; branches use label
IDs rather than code byte offsets. Other dialects are rejected or out of scope.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct


class FormatError(ValueError):
    """Input does not satisfy the supplied, bounded format contract."""


def require(condition, message):
    if not condition:
        raise FormatError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                      object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          FormatError(f"Nonfinite JSON value: {value}")))


def profile_hash(profile):
    return sha256(json.dumps(profile, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode("utf-8"))


def compile_profile(profile):
    require(isinstance(profile, dict) and type(profile.get("schema")) is int
            and profile["schema"] == 1, "Expected profile schema 1")
    require(set(profile) <= {"schema", "commands", "allowed_text_controls", "description"},
            "Unknown profile field")
    controls = profile.get("allowed_text_controls", [])
    require(isinstance(controls, list) and all(type(c) is int and 1 <= c < 32 for c in controls),
            "allowed_text_controls must contain C0 codepoints 1..31")
    require(len(set(controls)) == len(controls), "Duplicate allowed control")
    entries = profile.get("commands")
    require(isinstance(entries, list) and bool(entries), "Nonempty commands profile required")
    commands, label_commands = {}, 0
    for entry in entries:
        require(isinstance(entry, dict), "Invalid command profile")
        op = entry.get("op")
        require(isinstance(op, str) and len(op) == 4
                and all(c in "0123456789abcdefABCDEF" for c in op), "op must be four hex digits")
        opcode = bytes.fromhex(op)
        require(opcode not in commands, "Duplicate opcode in profile")
        kind = entry.get("kind")
        require(kind in {"fixed", "text"}, "Unknown command kind")
        allowed = ({"op", "kind", "bytes", "label_id_offset", "target_id_offset"}
                   if kind == "fixed" else
                   {"op", "kind", "prefix_bytes", "suffix_bytes", "target_id_offset"})
        require(set(entry) <= allowed, "Unknown command profile field")
        fields = ["bytes"] if kind == "fixed" else ["prefix_bytes", "suffix_bytes"]
        for field in fields:
            require(type(entry.get(field)) is int and 0 <= entry[field] <= 65535,
                    f"{field} must be an integer in 0..65535")
        ref_part_length = entry["bytes"] if kind == "fixed" else entry["suffix_bytes"]
        for field in ("label_id_offset", "target_id_offset"):
            if field in entry:
                require(type(entry[field]) is int and 0 <= entry[field]
                        and entry[field] + 4 <= ref_part_length, f"Invalid {field}")
        if "label_id_offset" in entry:
            require("target_id_offset" not in entry, "A label definition cannot also be a branch")
            label_commands += 1
        commands[opcode] = dict(entry)
    require(label_commands == 1, "Exactly one fixed label-definition opcode required")
    return commands, set(controls)


def _check_text(text, controls):
    require(isinstance(text, str) and "\0" not in text, "Text must be a string without NUL")
    require(not any(ord(c) < 32 and ord(c) not in controls for c in text),
            "Unproved text control")
    try:
        return text.encode("utf-8", "strict")
    except UnicodeError as error:
        raise FormatError("Text is not valid Unicode for UTF-8") from error


def parse(data, profile):
    commands, controls = compile_profile(profile)
    require(len(data) >= 12 and data[:8] == b"CSR1.00\0", "Invalid CSR1.00 header")
    header_size = struct.unpack_from("<I", data, 8)[0]
    require(12 <= header_size <= len(data) and (header_size - 12) % 8 == 0,
            "Invalid code offset/label table extent")
    pairs = [struct.unpack_from("<II", data, p) for p in range(12, header_size, 8)]
    require(len({key for key, _ in pairs}) == len(pairs), "Duplicate header label ID")
    records, pos = [], header_size
    while pos < len(data):
        start = pos
        require(pos + 2 <= len(data), f"Truncated opcode at {pos}")
        opcode = data[pos:pos + 2]
        spec = commands.get(opcode)
        require(spec is not None, f"Unknown opcode {opcode.hex()} at {pos}")
        pos += 2
        record = {"index": len(records), "offset": start, "relative": start - header_size,
                  "op": opcode.hex(), "kind": spec["kind"]}
        if spec["kind"] == "fixed":
            require(pos + spec["bytes"] <= len(data), f"Truncated fixed payload at {start}")
            payload = data[pos:pos + spec["bytes"]]
            record["payload_hex"] = payload.hex()
            pos += len(payload)
            if "label_id_offset" in spec:
                record["label_id"] = struct.unpack_from("<I", payload, spec["label_id_offset"])[0]
            ref_part = payload
        else:
            prefix_size, suffix_size = spec["prefix_bytes"], spec["suffix_bytes"]
            require(pos + prefix_size <= len(data), f"Truncated text prefix at {start}")
            record["prefix_hex"] = data[pos:pos + prefix_size].hex()
            pos += prefix_size
            end = data.find(b"\0", pos)
            require(end != -1, f"Unterminated text at {start}")
            try:
                text = data[pos:end].decode("utf-8", "strict")
            except UnicodeError as error:
                raise FormatError(f"Invalid UTF-8 at {start}") from error
            _check_text(text, controls)
            record.update(text=text, text_start=pos, text_end=end)
            pos = end + 1
            require(pos + suffix_size <= len(data), f"Truncated text suffix at {start}")
            ref_part = data[pos:pos + suffix_size]
            record["suffix_hex"] = ref_part.hex()
            pos += suffix_size
        if "target_id_offset" in spec:
            record["target_id"] = struct.unpack_from("<I", ref_part, spec["target_id_offset"])[0]
        record.update(end=pos, raw_hex=data[start:pos].hex())
        records.append(record)
    boundaries = {record["relative"]: record for record in records}
    definitions = [r for r in records if "label_id" in r]
    require(len({r["label_id"] for r in definitions}) == len(definitions), "Duplicate label definition")
    require(len(definitions) == len(pairs), "Header/definition count differs")
    for label, offset in pairs:
        record = boundaries.get(offset)
        require(record is not None and record.get("label_id") == label,
                f"Header label {label} does not point to its definition")
    known = {label for label, _ in pairs}
    for record in records:
        if "target_id" in record:
            require(record["target_id"] in known, f"Undefined target {record['target_id']}")
    return {"header_size": header_size, "labels": [{"id": k, "relative": o} for k, o in pairs],
            "records": records}


def _serialize(data, parsed, values):
    out = bytearray(data[:parsed["header_size"]])
    offsets = {}
    for record in parsed["records"]:
        offsets[record["relative"]] = len(out) - parsed["header_size"]
        if record["index"] in values:
            out.extend(data[record["offset"]:record["text_start"]])
            out.extend(values[record["index"]].encode("utf-8"))
            out.extend(data[record["text_end"]:record["end"]])
        else:
            out.extend(data[record["offset"]:record["end"]])
    for position in range(12, parsed["header_size"], 8):
        old = struct.unpack_from("<I", data, position + 4)[0]
        require(offsets[old] <= 0xffffffff, "Relocated offset exceeds uint32")
        struct.pack_into("<I", out, position + 4, offsets[old])
    return bytes(out)


def rewrite(data, profile, edits):
    parsed = parse(data, profile)
    require(isinstance(edits, dict) and edits.get("schema") == "csr-text-edits/1", "Invalid edits schema")
    require(set(edits) == {"schema", "source_sha256", "profile_sha256", "replacements"},
            "Edits must contain exactly schema, source/profile SHA256 and replacements")
    require(edits["source_sha256"] == sha256(data), "Source hash mismatch")
    require(edits["profile_sha256"] == profile_hash(profile), "Profile hash mismatch")
    replacements = edits["replacements"]
    require(isinstance(replacements, list), "replacements must be an array")
    _, controls = compile_profile(profile)
    values = {}
    for entry in replacements:
        require(isinstance(entry, dict) and set(entry) == {"index", "before", "after"},
                "A replacement needs index, before and after")
        index = entry["index"]
        require(type(index) is int and 0 <= index < len(parsed["records"]) and index not in values,
                "Invalid or duplicate replacement index")
        record = parsed["records"][index]
        require("text" in record and entry["before"] == record["text"], "Expected original text mismatch")
        _check_text(entry["after"], controls)
        values[index] = entry["after"]
    result = _serialize(data, parsed, values)
    reopened = parse(result, profile)
    require(len(parsed["records"]) == len(reopened["records"]), "Record count changed")
    require([r["id"] for r in parsed["labels"]] == [r["id"] for r in reopened["labels"]],
            "Label IDs/order changed")
    for before, after in zip(parsed["records"], reopened["records"]):
        require(before["op"] == after["op"], "Opcode changed")
        if "text" in before:
            require(after["text"] == values.get(before["index"], before["text"]), "Unexpected text")
            require(before["prefix_hex"] == after["prefix_hex"] and before["suffix_hex"] == after["suffix_hex"],
                    "Non-text string fields changed")
        else:
            require(before["raw_hex"] == after["raw_hex"], "Non-text instruction changed")
    originals = {r["index"]: r["text"] for r in parsed["records"] if "text" in r}
    require(_serialize(result, reopened, originals) == data, "Inverse reconstruction differs from source")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "rewrite"])
    parser.add_argument("input", type=Path)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new file; never overwrites")
    parser.add_argument("--edits", type=Path)
    args = parser.parse_args()
    try:
        data, profile = args.input.read_bytes(), load_json(args.profile)
        if args.action == "inspect":
            require(args.edits is None, "inspect does not accept edits")
            parsed = parse(data, profile)
            require(_serialize(data, parsed, {}) == data, "No-op reconstruction differs")
            result = json.dumps(dict(schema="csr-records/1", source_sha256=sha256(data),
                                     profile_sha256=profile_hash(profile), no_op_identical=True,
                                     **parsed), ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
        else:
            require(args.edits is not None, "rewrite requires --edits")
            result = rewrite(data, profile, load_json(args.edits))
        with args.out.open("xb") as stream:
            stream.write(result)
        print(json.dumps({"status": "PASS", "output_sha256": sha256(result), "bytes": len(result),
                          "scope": "supplied grouped CSR profile; no runtime or deployment test"}))
    except (ValueError, OSError, struct.error, UnicodeError) as error:
        parser.exit(1, f"CSR contract failed: {error}\n")


if __name__ == "__main__":
    main()

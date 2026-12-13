#!/usr/bin/env python3
"""Read a guarded CP932 blank-line-delimited message-token dialect.

Requires a caller-verified name mark, command registry and comment/macro prefixes.
Does not unpack archives, execute scripts, infer choices, or write native data.
Raw spans and source line roles remain separate from optional reading projection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re


class FormatError(ValueError):
    pass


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
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          FormatError(f"Nonfinite JSON value: {value}")))


def check_profile(profile):
    required = {"schema", "name_mark", "commands", "comment_prefixes", "macro_prefixes", "allow_assignments", "strip_body_indent"}
    require(isinstance(profile, dict) and set(profile) == required,
            "Profile requires schema, name_mark, commands, comment_prefixes, macro_prefixes, allow_assignments, strip_body_indent")
    require(type(profile["schema"]) is int and profile["schema"] == 1, "Expected profile schema 1")
    mark = profile["name_mark"]
    require(isinstance(mark, str) and len(mark) == 1 and not mark.isspace()
            and ord(mark) >= 32 and not re.match(r"[A-Za-z_:]", mark), "Invalid name mark")
    try:
        mark.encode("cp932", "strict")
    except UnicodeError as error:
        raise FormatError("Name mark must be representable in CP932") from error
    commands = profile["commands"]
    require(isinstance(commands, list) and all(isinstance(c, str) and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", c)
                                              for c in commands), "Invalid command registry")
    require(len({c.casefold() for c in commands}) == len(commands), "Duplicate command")
    prefixes = []
    for key in ("comment_prefixes", "macro_prefixes"):
        values = profile[key]
        require(isinstance(values, list) and all(isinstance(v, str) and bool(v)
                and not v[0].isspace() and not any(ord(c) < 32 for c in v) for v in values),
                f"Invalid {key}")
        prefixes.extend(values)
    require(len(prefixes) == len(set(prefixes)), "Duplicate statement prefix")
    require(not any(a.startswith(b) or b.startswith(a) for i, a in enumerate(prefixes)
                    for b in prefixes[i + 1:]), "Ambiguous statement prefixes")
    require(not any(mark.startswith(p) or p.startswith(mark) for p in prefixes),
            "Name mark conflicts with statement prefix")
    require(type(profile["allow_assignments"]) is bool, "allow_assignments must be Boolean")
    require(type(profile["strip_body_indent"]) is bool, "strip_body_indent must be Boolean")
    return {c.casefold() for c in commands}


def _physical_lines(data):
    """Only LF or CRLF terminates lines; reject bare CR/control separators."""
    start = 0
    while start < len(data):
        end = data.find(b"\n", start)
        end = len(data) if end < 0 else end + 1
        raw = data[start:end]
        body = raw[:-1] if raw.endswith(b"\n") else raw
        body = body[:-1] if body.endswith(b"\r") and raw.endswith(b"\n") else body
        require(b"\r" not in body, f"Bare CR at byte {start}")
        yield start, raw, body
        start = end


def parse(data, profile):
    commands = check_profile(profile)
    require(b"\0" not in data, "Embedded NUL is outside text-source contract")
    ledger, messages, token = [], [], []
    mark = profile["name_mark"]

    def flush():
        if not token:
            return
        first, last = token[0], token[-1]
        content = [line["text"].lstrip(" \t") if profile["strip_body_indent"] else line["text"] for line in token]
        speaker = voice = header = None
        if first["role"] == "speaker":
            header = first["text"].lstrip(" \t")
            content.pop(0)
            fields = header[len(mark):].split(",", 1)
            speaker = fields[0].strip(" \t")
            voice = fields[1].strip(" \t") if len(fields) == 2 else None
            require(bool(speaker), f"Empty speaker at line {first['number']}")
        require(bool(content) and sum(line["role"] == "speaker" for line in token) <= int(header is not None),
                f"Missing body or multiple speakers at line {first['number']}")
        end = last["offset"] + last["length"]
        messages.append({"offset": first["offset"], "length": end - first["offset"],
                         "line_start": first["number"], "line_end": last["number"],
                         "raw_sha256": sha256(data[first["offset"]:end]), "text_lines": content,
                         "speaker_key": speaker, "voice_key": voice, "speaker_header": header})
        token.clear()

    consumed = 0
    for number, (offset, raw, body) in enumerate(_physical_lines(data), 1):
        try:
            text = body.decode("cp932", "strict")
        except UnicodeError as error:
            raise FormatError(f"Invalid CP932 at line {number}") from error
        require(not any(ord(c) < 32 and c != "\t" for c in text), f"Unproved control at line {number}")
        stripped = text.lstrip(" \t")
        if not stripped:
            role = "blank"
        elif stripped.startswith(mark):
            role = "speaker"
        elif any(stripped.startswith(p) for p in profile["comment_prefixes"]):
            role = "comment"
        elif any(stripped.startswith(p) for p in profile["macro_prefixes"]):
            role = "macro_call"
        elif re.match(r"[A-Za-z_:]", stripped):
            identifier = re.match(r"[A-Za-z_][A-Za-z_0-9]*", stripped)
            require(identifier is not None, f"Unproved statement at line {number}")
            tail = stripped[identifier.end():].lstrip()
            assignment = bool(re.match(r"(?:\([^\r\n]*\))?\s*=", tail))
            require((assignment and profile["allow_assignments"]) or
                    (not assignment and identifier.group().casefold() in commands),
                    f"Unknown command/assignment at line {number}")
            role = "assignment" if assignment else "command"
        else:
            role = "body"
        line = {"number": number, "offset": offset, "length": len(raw), "raw_hex": raw.hex(),
                "raw_sha256": sha256(raw), "text": text, "role": role}
        ledger.append(line)
        consumed += len(raw)
        if role == "blank":
            flush()
        elif role in {"body", "speaker"}:
            token.append(line)
        elif token:
            raise FormatError(f"Statement inside native message token at line {number}")
    flush()
    require(consumed == len(data), "Incomplete source consumption")
    return {"schema": "message-tokens/1", "source_sha256": sha256(data), "source_bytes": len(data),
            "profile_sha256": sha256(json.dumps(profile, sort_keys=True, separators=(",", ":"),
                                                ensure_ascii=False).encode("utf-8")),
            "lines": ledger, "messages": messages,
            "scope": "supplied text members only; no archive/order/choice/runtime proof"}


def project_reading(document, policy):
    require(isinstance(policy, dict) and set(policy) == {"schema", "remove_sequences", "aliases"}
            and type(policy["schema"]) is int and policy["schema"] == 1, "Invalid reading policy")
    remove = policy["remove_sequences"]
    aliases = policy["aliases"]
    require(isinstance(remove, list) and all(isinstance(s, str) and bool(s) for s in remove),
            "remove_sequences must be explicit nonempty strings (or an empty array)")
    require(len(remove) == len(set(remove)), "Duplicate removal sequence")
    require(not any(a in b or b in a for i, a in enumerate(remove) for b in remove[i + 1:]),
            "Overlapping removal sequences are outside the projection contract")
    require(isinstance(aliases, dict) and all(isinstance(k, str) and bool(k) and isinstance(v, str)
                                             for k, v in aliases.items()), "Invalid display aliases")
    reading = []
    for index, message in enumerate(document["messages"]):
        body = "".join(message["text_lines"])
        for sequence in remove:
            body = body.replace(sequence, "")
        require(bool(body), f"Projection removed whole message {index}")
        speaker = aliases.get(message["speaker_key"], message["speaker_key"])
        text = (speaker or "") + body
        require(not any(c in text for c in "\r\n\0"), "Reading projection contains line/NUL control")
        reading.append({"message_index": index, "source_offset": message["offset"],
                        "source_length": message["length"], "text": text})
    return reading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new JSON file; never overwrites")
    parser.add_argument("--reading-policy", type=Path, help="explicit optional derived-view policy")
    args = parser.parse_args()
    try:
        result = parse(args.input.read_bytes(), load_json(args.profile))
        if args.reading_policy:
            policy = load_json(args.reading_policy)
            result["reading_policy"] = policy
            result["reading_rows"] = project_reading(result, policy)
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps({"status": "PASS", "lines": len(result["lines"]),
                          "messages": len(result["messages"]), "source_sha256": result["source_sha256"],
                          "scope": result["scope"]}))
    except (ValueError, OSError, UnicodeError) as error:
        parser.exit(1, f"Message contract failed: {error}\n")


if __name__ == "__main__":
    main()

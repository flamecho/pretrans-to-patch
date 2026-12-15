from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import json
import re
import zipfile
from pathlib import Path


INDEX_MEMBER = "game/6a2a431fe8b621037ea949531c28551d"
STORY_SCRIPTS = (
    "001.ks",
    "002.ks",
    "002b.ks",
    "003.ks",
    "004.ks",
    "005.ks",
    "006.ks",
    "007.ks",
    "end.ks",
)
CLICK_TAGS = {"c", "m", "l", "p", "waitclick"}
CLICK_EXPANSIONS = {
    "c": "macro c -> [p][er]",
    "m": "macro m -> [l][r]",
    "l": "native line-click wait",
    "p": "native page-click wait",
    "waitclick": "native click wait",
}
FLOW_TAGS = {"jump", "call", "if", "elsif", "else", "endif", "return"}
TAG_NAME_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_-]*)\b")
LABEL_RE = re.compile(r"^\s*\*([^\s|]+)")
ATTR_RE = re.compile(
    r"(?:^|\s)([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*(?:"
    r'"((?:\\.|[^"\\])*)"|'
    r"'((?:\\.|[^'\\])*)'|"
    r"([^\s]+))"
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_attrs(value: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for match in ATTR_RE.finditer(value):
        attrs[match.group(1).lower()] = next(
            item for item in match.groups()[1:] if item is not None
        )
    return attrs


def read_tag(text: str, start: int) -> tuple[str, int] | None:
    quote: str | None = None
    escaped = False
    for end in range(start + 1, len(text)):
        char = text[end]
        if quote is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ('"', "'"):
            quote = char
        elif char == "]":
            return text[start + 1 : end], end + 1
    return None


def get_attr(raw_tag: str, key: str) -> str | None:
    match = TAG_NAME_RE.match(raw_tag)
    if not match:
        return None
    attrs = parse_attrs(raw_tag[match.end() :])
    return attrs.get(key.lower())


def char_byte_offset(text: str, index: int) -> int:
    return len(text[:index].encode("utf-8"))


def parse_script(script_name: str, source_bytes: bytes) -> tuple[list[dict], dict]:
    source = source_bytes.decode("utf-8", errors="strict")
    records: list[dict] = []
    counters: collections.Counter[str] = collections.Counter()
    name_values: collections.Counter[str] = collections.Counter()
    issues: list[dict] = []
    pending_parts: list[str] = []
    pending_spans: list[dict] = []
    pending_names: list[dict] = []
    pending_softbreaks: list[dict] = []
    pending_controls: list[dict] = []
    current_label = "(file-start)"
    line_number = 0
    char_base = 0
    byte_base = 0
    click_index = 0

    def pending_text() -> str:
        return "".join(pending_parts)

    def flush(boundary: str, token_line: int, token_byte: int) -> None:
        nonlocal click_index, pending_parts, pending_spans, pending_names
        nonlocal pending_softbreaks, pending_controls
        click_index += 1
        body = pending_text()
        visible_names = [entry for entry in pending_names if entry["text"]]
        speaker = visible_names[0]["text"] if visible_names else ""
        if len(visible_names) > 1:
            issues.append(
                {
                    "kind": "multiple-speakers-before-one-click",
                    "script": script_name,
                    "line": token_line,
                    "names": [entry["text"] for entry in visible_names],
                }
            )
        if pending_names and pending_spans:
            first_text_byte = pending_spans[0]["byte_start"]
            if pending_names[0]["byte_start"] > first_text_byte:
                issues.append(
                    {
                        "kind": "speaker-event-after-text",
                        "script": script_name,
                        "line": pending_names[0]["line"],
                    }
                )
        if body.strip():
            if speaker:
                name_values[speaker] += 1
            records.append(
                {
                    "row": len(records) + 1,
                    "script": script_name,
                    "label": current_label,
                    "click_index_in_script": click_index,
                    "boundary": boundary,
                    "boundary_expansion": CLICK_EXPANSIONS[boundary],
                    "boundary_line": token_line,
                    "boundary_byte_offset": token_byte,
                    "speaker": speaker or None,
                    "name_sources": [
                        {
                            "line": entry["line"],
                            "byte_start": entry["byte_start"],
                            "byte_end": entry["byte_end"],
                            "value": entry["text"],
                        }
                        for entry in pending_names
                    ],
                    "softbreak_sources": pending_softbreaks,
                    "control_sources": pending_controls,
                    "source_spans": pending_spans,
                    "body": body,
                    "text": speaker + body,
                }
            )
        else:
            records.append(
                {
                    "row": None,
                    "script": script_name,
                    "label": current_label,
                    "click_index_in_script": click_index,
                    "boundary": boundary,
                    "boundary_expansion": CLICK_EXPANSIONS[boundary],
                    "boundary_line": token_line,
                    "boundary_byte_offset": token_byte,
                    "speaker": None,
                    "name_sources": [
                        {
                            "line": entry["line"],
                            "byte_start": entry["byte_start"],
                            "byte_end": entry["byte_end"],
                            "value": entry["text"],
                        }
                        for entry in pending_names
                    ],
                    "softbreak_sources": pending_softbreaks,
                    "control_sources": pending_controls,
                    "source_spans": [],
                    "body": "",
                    "text": "",
                    "empty_wait": True,
                }
            )
        pending_parts = []
        pending_spans = []
        pending_names = []
        pending_softbreaks = []
        pending_controls = []

    for line_number, line_with_ending in enumerate(source.splitlines(keepends=True), 1):
        line = line_with_ending.rstrip("\r\n")
        stripped = line.lstrip()
        if stripped.startswith("//"):
            char_base += len(line_with_ending)
            byte_base += len(line_with_ending.encode("utf-8"))
            continue
        label_match = LABEL_RE.match(line)
        if label_match and stripped.startswith("*"):
            if pending_text().strip():
                issues.append(
                    {
                        "kind": "text-crosses-label-without-click",
                        "script": script_name,
                        "line": line_number,
                        "label": label_match.group(1),
                    }
                )
            current_label = label_match.group(1)
            char_base += len(line_with_ending)
            byte_base += len(line_with_ending.encode("utf-8"))
            continue
        if stripped.startswith("@"):
            command = re.match(r"@\s*([A-Za-z_][A-Za-z0-9_-]*)", stripped)
            if command:
                counters["@" + command.group(1).lower()] += 1
            char_base += len(line_with_ending)
            byte_base += len(line_with_ending.encode("utf-8"))
            continue

        i = 0
        while i < len(line):
            char = line[i]
            if char == "[":
                parsed = read_tag(line, i)
                if parsed is None:
                    raise ValueError((script_name, line_number, i, "unclosed tag"))
                if parsed is not None:
                    raw_tag, end = parsed
                    name_match = TAG_NAME_RE.match(raw_tag)
                    tag_name = name_match.group(1).lower() if name_match else ""
                    counters[tag_name or "(unparsed)"] += 1
                    byte_start = byte_base + char_byte_offset(line, i)
                    byte_end = byte_base + char_byte_offset(line, end)
                    if tag_name == "name":
                        value = get_attr(raw_tag, "text")
                        if value is None:
                            issues.append(
                                {
                                    "kind": "name-without-text-attribute",
                                    "script": script_name,
                                    "line": line_number,
                                }
                            )
                            value = ""
                        pending_names.append(
                            {
                                "line": line_number,
                                "byte_start": byte_start,
                                "byte_end": byte_end,
                                "text": value,
                            }
                        )
                    elif tag_name in CLICK_TAGS:
                        flush(tag_name, line_number, byte_start)
                    elif tag_name in FLOW_TAGS and pending_text().strip():
                        pending_controls.append(
                            {
                                "tag": tag_name,
                                "raw": raw_tag,
                                "line": line_number,
                                "byte_start": byte_start,
                                "byte_end": byte_end,
                            }
                        )
                        issues.append(
                            {
                                "kind": "text-before-control-flow-without-click",
                                "script": script_name,
                                "line": line_number,
                                "tag": tag_name,
                                "text_prefix": pending_text()[:60],
                            }
                        )
                    elif tag_name == "s" and pending_text().strip():
                        pending_controls.append(
                            {
                                "tag": tag_name,
                                "raw": raw_tag,
                                "line": line_number,
                                "byte_start": byte_start,
                                "byte_end": byte_end,
                            }
                        )
                        issues.append(
                            {
                                "kind": "text-before-script-stop-without-click",
                                "script": script_name,
                                "line": line_number,
                                "text_prefix": pending_text()[:60],
                            }
                        )
                    elif tag_name == "r":
                        softbreak = {
                            "line": line_number,
                            "byte_start": byte_start,
                            "byte_end": byte_end,
                        }
                        pending_softbreaks.append(softbreak)
                        pending_controls.append(
                            {
                                "tag": tag_name,
                                "raw": raw_tag,
                                "line": line_number,
                                "byte_start": byte_start,
                                "byte_end": byte_end,
                            }
                        )
                    else:
                        pending_controls.append(
                            {
                                "tag": tag_name,
                                "raw": raw_tag,
                                "line": line_number,
                                "byte_start": byte_start,
                                "byte_end": byte_end,
                            }
                        )
                    i = end
                    continue
            start = i
            while i < len(line) and line[i] != "[":
                i += 1
            chunk = line[start:i]
            if chunk:
                pending_parts.append(chunk)
                pending_spans.append(
                    {
                        "line": line_number,
                        "char_start": start + 1,
                        "char_end_exclusive": i + 1,
                        "byte_start": byte_base + char_byte_offset(line, start),
                        "byte_end": byte_base + char_byte_offset(line, i),
                    }
                )
        char_base += len(line_with_ending)
        byte_base += len(line_with_ending.encode("utf-8"))

    if pending_text().strip():
        issues.append(
            {
                "kind": "unflushed-text-at-file-end",
                "script": script_name,
                "text_prefix": pending_text()[:100],
            }
        )
    if pending_names:
        issues.append(
            {
                "kind": "unconsumed-name-events-at-file-end",
                "script": script_name,
                "count": len(pending_names),
            }
        )

    summary = {
        "script": script_name,
        "line_count": len(source.splitlines()),
        "char_count": len(source),
        "byte_count": len(source_bytes),
        "sha256": sha256(source_bytes),
        "label_count": len(re.findall(r"(?m)^\s*\*([^\s|]+)", source)),
        "tag_counts": dict(sorted(counters.items())),
        "click_event_count": click_index,
        "empty_click_count": sum(1 for row in records if row.get("empty_wait")),
        "text_row_count": sum(1 for row in records if row.get("text")),
        "name_values": dict(sorted(name_values.items())),
    }
    return records, {"summary": summary, "issues": issues}


def simple_rebuild(script_name: str, source_bytes: bytes) -> list[str]:
    """Independent text-only reconstruction from the original script bytes."""
    source = source_bytes.decode("utf-8", errors="strict")
    output: list[str] = []
    body: list[str] = []
    speaker = ""
    for raw_line in source.splitlines():
        line = raw_line
        if line.lstrip().startswith("//") or LABEL_RE.match(line) or line.lstrip().startswith("@"):
            continue
        i = 0
        while i < len(line):
            if line[i] == "[":
                parsed = read_tag(line, i)
                if parsed is None:
                    raise ValueError((script_name, i, "unclosed tag"))
                if parsed is not None:
                    raw_tag, end = parsed
                    match = TAG_NAME_RE.match(raw_tag)
                    tag_name = match.group(1).lower() if match else ""
                    if tag_name == "name":
                        speaker = get_attr(raw_tag, "text") or ""
                    elif tag_name in CLICK_TAGS:
                        text = "".join(body)
                        if text.strip():
                            output.append(speaker + text)
                        body = []
                        speaker = ""
                    i = end
                    continue
            start = i
            while i < len(line) and line[i] != "[":
                i += 1
            body.append(line[start:i])
    return output


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="AlmightJS Past edition only. Writes candidate and evidence into a new directory.")
    parser.add_argument("--outer-exe", required=True, type=Path)
    parser.add_argument("--inner-exe", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    args = parser.parse_args()
    work_dir: Path = args.work_dir
    work_dir.mkdir(parents=True, exist_ok=False)

    outer_bytes = args.outer_exe.read_bytes()
    inner_bytes = args.inner_exe.read_bytes()
    outer_hash = sha256(outer_bytes)
    inner_hash = sha256(inner_bytes)
    if inner_hash != '427f702282c21f34dd39367b9e66450d96c3351795ecefa7b0f87c527c0217b9' or outer_hash != '4f9d51db112fd8782bc1fec7753aeae75a414412e025ede0cf84bae404d2ac0b':
        raise ValueError('Unexpected build')

    with zipfile.ZipFile(args.inner_exe) as archive:
        zip_names = set(archive.namelist())
        if INDEX_MEMBER not in zip_names:
            raise RuntimeError(f"Missing resource index: {INDEX_MEMBER}")
        index_bytes = archive.read(INDEX_MEMBER)
        index_data = json.loads(base64.b64decode(index_bytes))
        if len(index_data) != 1187:
            raise RuntimeError(f"Unexpected logical resource count: {len(index_data)}")
        missing = [name for name in STORY_SCRIPTS if name not in index_data]
        if missing:
            raise RuntimeError(f"Missing expected scripts: {missing}")
        script_bytes = {name: archive.read("game/" + index_data[name]) for name in STORY_SCRIPTS}
        other_ks = sorted(name for name in index_data if name.lower().endswith(".ks") and name not in STORY_SCRIPTS)
        all_ks = sorted(name for name in index_data if name.lower().endswith(".ks"))
        runtime_bytes = archive.read("lib/dest/almight.js")
        runtime_text = runtime_bytes.decode("utf-8", errors="strict")
        macro_bytes = archive.read("game/" + index_data["macro.ks"])
        macro_text = macro_bytes.decode("utf-8", errors="strict")
        map_bytes = archive.read("game/" + index_data["map.ks"])
        map_text = map_bytes.decode("utf-8", errors="strict")
        first_bytes = archive.read("game/" + index_data["first.ks"])
        first_text = first_bytes.decode("utf-8", errors="strict")
        package_bytes = archive.read("package.json")

        records: list[dict] = []
        script_summaries: list[dict] = []
        issues: list[dict] = []
        for name in STORY_SCRIPTS:
            parsed, result = parse_script(name, script_bytes[name])
            for record in parsed:
                if record["text"]:
                    record["row"] = len(records) + 1
                    records.append(record)
            script_summaries.append(result["summary"])
            issues.extend(result["issues"])

        candidate_text = "\n".join(row["text"] for row in records) + "\n"
        candidate_bytes = b"\xef\xbb\xbf" + candidate_text.encode("utf-8")
        candidate_path = work_dir / "candidate.txt"
        with candidate_path.open("wb") as handle:
            handle.write(candidate_bytes)

        rows_path = work_dir / "rows.jsonl"
        with rows_path.open("w", encoding="utf-8", newline="\n") as handle:
            for row in records:
                handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

        character_counts = collections.Counter(candidate_text)
        character_ledger = {
            "distinct_codepoints": len(character_counts),
            "characters": [
                {
                    "char": char,
                    "codepoint": f"U+{ord(char):04X}",
                    "count": count,
                }
                for char, count in sorted(character_counts.items(), key=lambda item: ord(item[0]))
            ],
        }
        write_json(work_dir / "character-ledger.json", character_ledger)

        speaker_counts = collections.Counter(
            row["speaker"] for row in records if row["speaker"]
        )
        names = re.findall(r'\[name\s+text="([^"]*)"\]', macro_text)
        call_names = collections.Counter()
        for name in STORY_SCRIPTS:
            call_names.update(re.findall(r'\[name\s+text="([^"]*)"\]', script_bytes[name].decode("utf-8")))
        name_ledger = {
            "name_macro_calls": sum(call_names.values()),
            "empty_name_calls": call_names.get("", 0),
            "fixed_values_and_occurrences": dict(sorted((k, v) for k, v in call_names.items() if k)),
            "rendered_prefix_counts": dict(sorted(speaker_counts.items())),
            "dynamic_expression_count": 0,
            "notes": [
                "All scenario [name text] call arguments are fixed literal strings; empty literals remain unnamed.",
                "No speaker is inherited across a click wait by the reading projection.",
            ],
        }
        write_json(work_dir / "character-ledger-names.json", name_ledger)

        independent_lines: list[str] = []
        for name in STORY_SCRIPTS:
            independent_lines.extend(simple_rebuild(name, script_bytes[name]))
        independent_bytes = b"\xef\xbb\xbf" + ("\n".join(independent_lines) + "\n").encode("utf-8")
        checks = {
            "inner_zip_member_count": len(zip_names),
            "logical_resource_count": len(index_data),
            "logical_ks_files": all_ks,
            "excluded_ks_files": ["first.ks", "macro.ks", "map.ks"],
            "included_ks_files": list(STORY_SCRIPTS),
            "rows": len(records),
            "rows_per_script": {summary["script"]: summary["text_row_count"] for summary in script_summaries},
            "script_summaries": script_summaries,
            "issue_count": len(issues),
            "issues": issues,
            "candidate_sha256": sha256(candidate_bytes),
            "candidate_bytes": len(candidate_bytes),
            "candidate_has_utf8_bom": candidate_bytes.startswith(b"\xef\xbb\xbf"),
            "candidate_lf_only": b"\r" not in candidate_bytes,
            "candidate_no_blank_lines": all(line for line in candidate_text.split("\n")[:-1]),
            "candidate_line_count": len(candidate_text.splitlines()),
            "candidate_line_text_hash": sha256(candidate_text.encode("utf-8")),
            "independent_rebuild_line_count": len(independent_lines),
            "independent_rebuild_sha256": sha256(independent_bytes),
            "independent_rebuild_matches": independent_bytes == candidate_bytes,
            "outer_sha256": outer_hash,
            "inner_sha256": inner_hash,
            "index_sha256": sha256(index_bytes),
            "runtime_sha256": sha256(runtime_bytes),
            "macro_sha256": sha256(macro_bytes),
            "map_sha256": sha256(map_bytes),
            "first_sha256": sha256(first_bytes),
            "package_json": json.loads(package_bytes),
            "selected_member_hashes": {
                name: {
                    "member": "game/" + index_data[name],
                    "size": len(script_bytes[name]),
                    "sha256": sha256(script_bytes[name]),
                }
                for name in STORY_SCRIPTS
            },
            "macro_c_signature": bool(re.search(r'\[macro\s+name="c"\][\s\S]*?\[p\]\[er\]', macro_text)),
            "macro_m_signature": bool(re.search(r'\[macro\s+name="m"\][\s\S]*?\[l\]\[r\]', macro_text)),
            "runtime_l_click_signature": "this._clickwait_('line')" in runtime_text,
            "runtime_p_click_signature": "this._clickwait_('page')" in runtime_text,
            "runtime_r_softbreak_signature": "append('<br/>'" in runtime_text,
            "first_has_story_text": bool(re.search(r'(?m)^\s*[^/@*\[\s][^\[]+', first_text)),
            "other_ks_files": other_ks,
        }
        write_json(work_dir / "checks.json", checks)
        write_json(work_dir / "issues.json", issues)
        write_json(
            work_dir / "source-manifest.json",
            {
                "outer_source": str(args.outer_exe),
                "outer_size": len(outer_bytes),
                "outer_sha256": outer_hash,
                "inner_exe": args.inner_exe.name,
                "zip_directory": [[entry.filename, entry.file_size, entry.CRC] for entry in archive.infolist()],
                "logical_members": index_data,
                "inner_size": len(inner_bytes),
                "inner_sha256": inner_hash,
                "zip_entries": len(zip_names),
                "logical_resource_count": len(index_data),
                "index_member": INDEX_MEMBER,
                "index_size": len(index_bytes),
                "index_sha256": sha256(index_bytes),
                "all_ks_files": all_ks,
                "included_scripts": checks["selected_member_hashes"],
                "runtime_member": {
                    "member": "lib/dest/almight.js",
                    "size": len(runtime_bytes),
                    "sha256": sha256(runtime_bytes),
                },
                "macro_member": {
                    "logical_name": "macro.ks",
                    "member": "game/" + index_data["macro.ks"],
                    "size": len(macro_bytes),
                    "sha256": sha256(macro_bytes),
                },
                "map_member": {
                    "logical_name": "map.ks",
                    "member": "game/" + index_data["map.ks"],
                    "size": len(map_bytes),
                    "sha256": sha256(map_bytes),
                },
                "package_json": json.loads(package_bytes),
            },
        )

    print(json.dumps(checks, ensure_ascii=False, indent=2))
    if issues:
        print("Static parser issues remain; inspect issues.json before delivery.")
        return 2
    if not checks["independent_rebuild_matches"]:
        print("Independent rebuild mismatch; do not deliver the candidate.")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

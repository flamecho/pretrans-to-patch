#!/usr/bin/env python3
"""Build a source-mapped Japanese reading view for Tsukigami's KAG scripts."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath


def tag_end(line: str, start: int) -> int:
    """Return the exclusive end of a bracket tag, honoring quoted attributes."""
    i = start + 1
    quote = ""
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == quote:
                quote = ""
        elif ch in ('"', "'") and line[start + 1:i].rstrip().endswith("="):
            quote = ch
        elif ch == "]":
            return i + 1
        i += 1
    raise ValueError(f"unterminated KAG tag: {line[start:]!r}")


def parse_attrs(content: str) -> tuple[str, dict[str, str]]:
    """Parse KAG attributes without splitting spaces inside unquoted text= values."""
    m = re.match(r"\s*([^\s=]+)", content)
    if not m:
        raise ValueError(f"missing KAG tag name: {content!r}")
    tag = m.group(1).lower()
    attrs: dict[str, str] = {}
    i = m.end()
    while i < len(content):
        while i < len(content) and content[i].isspace():
            i += 1
        if i >= len(content):
            break
        key_match = re.match(r"([^\s=]+)\s*=\s*", content[i:])
        if not key_match:
            # Some tags permit bare flags between attributes.
            flag = re.match(r"([^\s=]+)", content[i:])
            if not flag:
                break
            attrs.setdefault(flag.group(1).lower(), "")
            i += flag.end()
            continue
        key = key_match.group(1).lower()
        i += key_match.end()
        if i < len(content) and content[i] in ('"', "'"):
            quote = content[i]
            i += 1
            start = i
            while i < len(content) and content[i] != quote:
                i += 1
            if i >= len(content):
                raise ValueError(f"unterminated quoted attribute in {content!r}")
            value = content[start:i]
            i += 1
        else:
            start = i
            while i < len(content):
                if content[i].isspace() and re.match(r"\s+[A-Za-z_][A-Za-z0-9_]*\s*=", content[i:]):
                    break
                i += 1
            value = content[start:i].rstrip()
        attrs[key] = value
    return tag, attrs


def tokens_for_line(line: str):
    """Yield ('text', value) and ('tag', content) tokens for one KAG line."""
    i = 0
    while i < len(line):
        if line.startswith("[[", i):
            yield "text", "["
            i += 2
        elif line[i] == "[":
            end = tag_end(line, i)
            yield "tag", line[i + 1:end - 1]
            i = end
        else:
            start = i
            while i < len(line) and line[i] != "[":
                i += 1
            yield "text", line[start:i]


def visible_name_prefix(text: str) -> tuple[str | None, str]:
    """Project 【internal-name/display-name】 to an unbracketed display name."""
    if not text.startswith("【"):
        return None, text
    end = text.find("】", 1)
    if end < 0:
        return None, text
    raw_name = text[1:end]
    parts = raw_name.split("/", 1)
    display_name = parts[1] if len(parts) == 2 and parts[1] else parts[0]
    return display_name, display_name + text[end + 1:]


def file_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_script(rel: str, raw: bytes, route_index: int):
    text = raw.decode("cp932", "strict")
    raw_lines = raw.splitlines(keepends=True)
    lines = text.splitlines()
    if len(raw_lines) != len(lines):
        # splitlines() has special Unicode separators; KAG source files here
        # use only CR/LF bytes, so a mismatch is evidence of an unhandled line.
        if not raw.endswith((b"\n", b"\r")) or len(raw_lines) != len(lines) + 1:
            raise ValueError(f"raw/text line count mismatch in {rel}: {len(raw_lines)} != {len(lines)}")
        raw_lines = raw_lines[:len(lines)]

    rows = []
    tag_counts = Counter()
    pending_options: list[dict] = []
    select_group = 0
    in_script = False
    in_macro = False
    # Main entry sa1.ks expands the initscene macro before story text. Branch
    # members may comment out their own call and inherit this runtime state.
    line_mode_page = True
    byte_cursor = 0
    page = 1
    click = 1
    pending_speaker: str | None = None

    def add_row(kind: str, value: str, source_line: int, line_start: int, line_end: int,
                line_bytes: bytes, raw_visible: str | None = None, speaker: str | None = None,
                group: str | None = None, option_number: int | None = None):
        if value == "" or value.isspace():
            return
        rows.append({
            "route_index": route_index,
            "source_file": rel,
            "source_sha256": file_sha256(raw),
            "source_line": source_line,
            "source_line_byte_start": line_start,
            "source_line_byte_end": line_end,
            "source_line_bytes_hex": line_bytes.hex(),
            "kind": kind,
            "page": page if kind == "text" else None,
            "click_segment": click if kind == "text" else None,
            "selection_group": group,
            "option_number": option_number,
            "speaker": speaker,
            "raw_visible_text": raw_visible if raw_visible is not None else value,
            "text": value,
        })

    for line_no, line in enumerate(lines, 1):
        line_raw_with_eol = raw_lines[line_no - 1] if line_no - 1 < len(raw_lines) else line.encode("cp932")
        line_raw = line_raw_with_eol.rstrip(b"\r\n")
        start_byte = byte_cursor
        end_byte = start_byte + len(line_raw)
        byte_cursor += len(line_raw_with_eol)
        stripped = line.lstrip(" \t")
        if not stripped or stripped.startswith(";"):
            continue
        if stripped.startswith("*"):
            continue

        # Script/macro bodies are executable code, not visible message text.
        lower = stripped.lower()
        if in_script:
            if lower in ("@endscript", "[endscript]"):
                in_script = False
            continue
        if in_macro:
            if lower in ("@endmacro", "[endmacro]"):
                in_macro = False
            continue
        if stripped.startswith("@"):
            command = stripped[1:].split(None, 1)[0].lower() if stripped[1:].strip() else ""
            if command == "iscript":
                in_script = True
            elif command == "macro":
                in_macro = True
            elif command == "initscene":
                line_mode_page = True
            continue

        parts: list[str] = []
        line_had_visible = False
        line_had_page_text = False
        line_speaker: str | None = None
        if pending_speaker:
            line_speaker = pending_speaker
            pending_speaker = None

        def clean_text(value: str) -> str:
            nonlocal line_speaker
            if not value:
                return ""
            if line_speaker is None:
                name, projected = visible_name_prefix(value)
                if name is not None:
                    line_speaker = name
                    value = projected
            # Only actual KAG line/page controls split or disappear; ordinary
            # tag bodies are never copied into the reading view.
            return value

        def flush_segment():
            nonlocal parts, line_had_visible, line_had_page_text, line_speaker, pending_speaker
            visible = "".join(parts)
            parts = []
            if visible and not visible.isspace():
                name, projected = visible_name_prefix(visible)
                if name is not None:
                    line_speaker = name
                    visible = projected
                    if visible == name:
                        # craftername=true suppresses the line-end page when
                        # only a speaker marker was written; bind it to the
                        # next source line's message.
                        pending_speaker = name
                        return
                add_row("text", visible, line_no, start_byte, end_byte, line_raw,
                        raw_visible=visible, speaker=line_speaker)
                line_had_visible = True
                line_had_page_text = True

        def flush_option(tag_value: str):
            nonlocal pending_options
            name, attrs = parse_attrs(tag_value)
            if "text" not in attrs:
                return
            value = attrs["text"].strip()
            if not value:
                return
            row = {
                "route_index": route_index,
                "source_file": rel,
                "source_sha256": file_sha256(raw),
                "source_line": line_no,
                "source_line_byte_start": start_byte,
                "source_line_byte_end": end_byte,
                "source_line_bytes_hex": line_raw.hex(),
                "kind": "option",
                "page": None,
                "click_segment": None,
                "selection_group": None,
                "option_number": None,
                "speaker": None,
                "raw_visible_text": value,
                "text": value,
            }
            rows.append(row)
            pending_options.append(row)

        # A line that begins with a command is command-only in KAG syntax.
        i = 0
        while i < len(line):
            if line.startswith("[[", i):
                parts.append("[")
                line_had_visible = True
                i += 2
                continue
            if line[i] != "[":
                start = i
                while i < len(line) and line[i] != "[":
                    i += 1
                fragment = clean_text(line[start:i])
                parts.append(fragment)
                if fragment:
                    line_had_visible = True
                continue
            end = tag_end(line, i)
            content = line[i + 1:end - 1]
            tag, attrs = parse_attrs(content)
            tag_counts[tag] += 1
            if tag == "iscript":
                in_script = True
                i = end
                break
            if tag == "macro":
                in_macro = True
                i = end
                break
            if tag == "endscript":
                i = end
                continue
            if tag == "endmacro":
                i = end
                continue
            if tag == "initscene":
                line_mode_page = True
            elif tag == "seladd":
                # Preserve any text preceding a visible option on the same line.
                flush_segment()
                flush_option(content)
            elif tag == "select":
                select_group += 1
                group = f"{rel}:select-{select_group}"
                for number, row in enumerate(pending_options, 1):
                    row["selection_group"] = group
                    row["option_number"] = number
                pending_options = []
            elif tag == "l":
                pass
            elif tag == "p":
                flush_segment()
                page += 1
                click = 1
                line_had_page_text = False
                line_speaker = None
                pending_speaker = None
            elif tag == "r":
                # MainWindow.tjs handles [r] as a return without a click wait.
                # Keep the text in the same reading row.
                pass
            # Ruby tags and formatting/graphics commands carry no base prose;
            # their adjacent source text remains in parts.
            i = end
        flush_segment()

        # In the project's initscene macro, line mode is "page" and the
        # consumer inserts [p] at the end of each nonempty physical text line.
        if line_mode_page and line_had_page_text:
            page += 1
            click = 1
        elif line_had_visible and not line_mode_page:
            # All included scenario files enter through initscene; fail closed
            # if a non-page line emits content before that macro.
            raise ValueError(f"visible text before initscene/page mode: {rel}:{line_no}")

    if pending_options:
        raise ValueError(f"unclosed seladd group at end of {rel}")
    if in_script or in_macro:
        raise ValueError(f"unterminated script/macro body in {rel}")
    return rows, dict(tag_counts)


def parse_storage(args: str) -> str | None:
    _, attrs = parse_attrs("jump " + args)
    return attrs.get("storage")


def build_route_order(root: Path, scenario_entries: list[str]) -> tuple[list[str], dict[str, list[dict]]]:
    by_basename = {PurePosixPath(name).name: name for name in scenario_entries}
    graph: dict[str, list[dict]] = defaultdict(list)
    for rel in scenario_entries:
        raw = (root / rel).read_bytes()
        text = raw.decode("cp932", "strict")
        in_script = False
        in_macro = False
        for line_no, line in enumerate(text.splitlines(), 1):
            stripped = line.lstrip()
            if not stripped or stripped.startswith(";"):
                continue
            if stripped.startswith("@"):
                command = stripped[1:].split(None, 1)[0].lower() if stripped[1:].strip() else ""
                if command == "iscript":
                    in_script = True
                elif command == "endscript":
                    in_script = False
                elif command == "macro":
                    in_macro = True
                elif command == "endmacro":
                    in_macro = False
                continue
            for kind, content in tokens_for_line(line):
                if kind != "tag":
                    continue
                tag, attrs = parse_attrs(content)
                if in_script:
                    if tag == "endscript":
                        in_script = False
                    continue
                if in_macro:
                    if tag == "endmacro":
                        in_macro = False
                    continue
                if tag == "iscript":
                    in_script = True
                    continue
                if tag == "macro":
                    in_macro = True
                    continue
                if tag == "endscript" or tag == "endmacro":
                    continue
                if stripped.startswith("*"):
                    continue
                if tag not in {"call", "jump", "seladd"}:
                    continue
                target = attrs.get("storage", "").strip()
                if not target or target.startswith("&"):
                    continue
                if not target.lower().endswith(".ks"):
                    target += ".ks"
                dest = by_basename.get(PurePosixPath(target).name)
                if dest:
                    graph[rel].append({"source_file": rel, "source_line": line_no,
                                       "tag": tag, "storage": target, "target_file": dest})
    start = "scenario/sa1.ks"
    if start not in scenario_entries:
        raise ValueError("title entry scenario/sa1.ks missing")
    order: list[str] = []
    seen: set[str] = set()

    def visit(rel: str):
        if rel in seen:
            return
        seen.add(rel)
        order.append(rel)
        for edge in graph.get(rel, []):
            visit(edge["target_file"])

    visit(start)
    return order, graph


def self_test() -> None:
    assert list(tokens_for_line('A[l][font face="x]y"]B')) == [
        ("text", "A"), ("tag", "l"), ("tag", 'font face="x]y"'), ("text", "B")]
    assert parse_attrs("seladd text=試す  storage=sample.ks") == (
        "seladd", {"text": "試す", "storage": "sample.ks"})
    assert visible_name_prefix("【甲/乙】「例」") == ("乙", "乙「例」")
    assert visible_name_prefix("語り【文字】") == (None, "語り【文字】")
    script = "【甲/乙】「一[l]二[l]三[l]四」\n".encode("cp932")
    rows, _ = parse_script("scenario/self_test.ks", script, 1)
    assert [row["text"] for row in rows] == [
        "乙「一二三四」",
    ]
    assert [row["click_segment"] for row in rows] == [1]
    assert len({row["page"] for row in rows}) == 1


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--output", default="tsukigami_reading.txt")
    args = parser.parse_args()
    self_test()
    work = args.work.resolve()
    if Path(args.output).name != args.output or Path(args.output).suffix.lower() != ".txt":
        parser.error("--output must be a single .txt filename")
    input_root = work / "xp3_text_verified"
    output_stem = Path(args.output).stem
    if output_stem == "tsukigami_reading":
        mapping_name = "tsukigami_reading_records.jsonl"
        route_name = "tsukigami_route_audit.json"
        summary_name = "tsukigami_reading_summary.json"
    else:
        mapping_name = f"{output_stem}_records.jsonl"
        route_name = f"{output_stem}_route_audit.json"
        summary_name = f"{output_stem}_summary.json"
    inventory = json.loads((work / "xp3_inventory.json").read_text(encoding="utf-8"))
    if inventory["source_sha256"] != "672244bedd4b35901054e3b90614eb2c4a891ce0d153350fcdfa354652499499":
        raise ValueError("Unverified archive build for this title-specific projection")
    for output_name in (args.output, mapping_name, route_name, summary_name):
        if (work / output_name).exists():
            raise FileExistsError(work / output_name)
    for member in inventory["text_members"]:
        member_path = (input_root / member["output_relative_path"]).resolve()
        if not member_path.is_relative_to(input_root) or file_sha256(member_path.read_bytes()) != member["sha256"]:
            raise ValueError(f"Unverified extracted text member: {member['name']}")
    scenario_entries = [
        entry["name"] for entry in inventory["entries"]
        if entry["name"].lower().startswith("scenario/") and entry["name"].lower().endswith(".ks")
    ]
    all_scenario = set(scenario_entries)
    excluded = {
        "scenario/shaikei.ks": "背景切换测试脚本，不是剧情场景",
        "scenario/stachie.ks": "立ち絵/表情/背景素材展示测试脚本",
    }
    included_candidates = [name for name in scenario_entries if name not in excluded]
    route_order, graph = build_route_order(input_root, included_candidates)
    if set(route_order) != set(included_candidates):
        raise ValueError({"unreachable_story_candidates": sorted(set(included_candidates) - set(route_order))})
    rows = []
    tags = Counter()
    per_script = []
    for route_index, rel in enumerate(route_order, 1):
        raw = (input_root / rel).read_bytes()
        script_rows, script_tags = parse_script(rel, raw, route_index)
        rows.extend(script_rows)
        tags.update(script_tags)
        per_script.append({"source_file": rel, "route_index": route_index,
                           "sha256": file_sha256(raw), "bytes": len(raw),
                           "source_lines": len(raw.decode("cp932").splitlines()),
                           "reading_rows": len(script_rows),
                           "text_rows": sum(row["kind"] == "text" for row in script_rows),
                           "option_rows": sum(row["kind"] == "option" for row in script_rows),
                           "tag_counts": dict(sorted(script_tags.items()))})
    # The reader's row sequence is the canonical TXT sequence; every row keeps
    # the original source line bytes and member identity in JSONL.
    txt = work / args.output
    with txt.open("xb") as stream:
        stream.write(b"\xef\xbb\xbf")
        stream.write(("\n".join(row["text"] for row in rows) + "\n").encode("utf-8", "strict"))
    mapping = work / mapping_name
    with mapping.open("x", encoding="utf-8", newline="\n") as stream:
        for index, row in enumerate(rows, 1):
            row["reading_row"] = index
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    route = work / route_name
    route_data = {
        "entrypoint": {"source_file": "sysscn/title.ks", "source_label": "*gamestart", "target": "scenario/sa1.ks"},
        "selection_scope": "all statically linked branches, each scenario member once",
        "scenario_member_count": len(scenario_entries),
        "included_story_member_count": len(route_order),
        "excluded_scenario_members": excluded,
        "route_order": route_order,
        "edges": [edge for rel in route_order for edge in graph.get(rel, [])],
        "included_story_members_unreached": sorted(set(included_candidates) - set(route_order)),
        "other_scenario_members": sorted(all_scenario - set(included_candidates)),
        "limitations": ["Static member order covers branches but is not a single player route.",
                        "Image/video text and menu UI are outside the reading projection."],
    }
    with route.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(route_data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    summary = {
        "reading_txt": str(txt),
        "reading_sha256": file_sha256(txt.read_bytes()),
        "reading_bytes": txt.stat().st_size,
        "row_count": len(rows),
        "text_rows": sum(row["kind"] == "text" for row in rows),
        "option_rows": sum(row["kind"] == "option" for row in rows),
        "selection_groups": len({r["selection_group"] for r in rows if r["selection_group"]}),
        "included_story_files": len(route_order),
        "excluded_scenario_members": excluded,
        "tag_counts": dict(sorted(tags.items())),
        "per_script": per_script,
        "mapping": str(mapping),
        "route_audit": str(route),
    }
    summary_path = work / summary_name
    with summary_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(summary, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_script"}, ensure_ascii=False, indent=2))
    print(f"summary={summary_path}")


if __name__ == "__main__":
    main()

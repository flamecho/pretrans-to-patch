from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

import UnityPy

TITLE = "[NS-JP]MIX DUNK KING OF BASKETBALL"
EXPECTED_SCRIPTS = 276
EXPECTED_TALKS = 22559
EXPECTED_REWORDS = 610
REQUIRED_TABLES = {"storyFlow", "choiceList", "dictList", "playerName", "evTitle", "chapterList"}
RUBY = re.compile(r"#([^#]+)#\[([^\]]+)\]")
EMPHASIS = re.compile(r"\$([^$]+)\$")
COMMAND = re.compile(r"^(@?[A-Z][A-Z0-9_]*)\b")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_tables(romfs: Path) -> tuple[dict, dict]:
    path = romfs / "Data/StreamingAssets/aa/Switch/list_assets_all.bundle"
    raw = path.read_bytes()
    if digest(raw) != "fa7590687086dec260e1dc37a62c178f5dbf84ba2990ffd9e798f15c499fa7e6":
        raise ValueError("MIX DUNK list bundle differs from the verified edition")
    tables = {}
    sources = {}
    environment = UnityPy.load(raw)
    for obj in environment.objects:
        if obj.type.name != "TextAsset":
            continue
        asset = obj.read()
        name = asset.m_Name
        text = asset.m_Script
        if not isinstance(text, str):
            text = bytes(text).decode("utf-8-sig")
        text = text.lstrip("\ufeff")
        if name not in REQUIRED_TABLES:
            continue
        # This source playerName TextAsset has a trailing object comma.
        if name == "playerName":
            text = re.sub(r",\s*}", "\n}", text)
        tables[name] = json.loads(text)
        sources[name] = {"bundle": path.relative_to(romfs).as_posix(), "object_id": int(obj.path_id)}
    if set(tables) != REQUIRED_TABLES:
        raise ValueError("Required MIX DUNK tables were not found")
    sources["bundle_sha256"] = digest(raw)
    return tables, sources


def source_lines(path: Path):
    """Remove comments without joining physical records; preserve source line numbers."""
    text = path.read_text(encoding="utf-8-sig")
    block = False
    for number, physical in enumerate(text.splitlines(), 1):
        result = []
        quoted = False
        index = 0
        while index < len(physical):
            if block:
                end = physical.find("*/", index)
                if end == -1:
                    index = len(physical)
                    continue
                block = False
                index = end + 2
                continue
            char = physical[index]
            if not quoted and physical.startswith("//", index):
                break
            if not quoted and physical.startswith("/*", index):
                block = True
                index += 2
                continue
            if char == '"':
                quoted = not quoted
            result.append(char)
            index += 1
        line = "".join(result).strip()
        if line:
            yield number, line
    if block:
        raise ValueError(f"Unterminated source block comment: {path.name}")


def parameters(line: str) -> tuple[list[str], str]:
    # GETFunctionArguments uses a greedy (...) regex, then String.Split(',').
    # This title has no ASCII comma in any spoken/name literal.
    first, last = line.find("("), line.rfind(")")
    if first < 0 or last < first:
        raise ValueError(f"Missing parameter delimiters: {line[:80]}")
    return [part.strip() for part in line[first + 1:last].split(",")], line[last + 1:].strip()


def unquote(value: str) -> str:
    # TalkTextParser/CharaNameParser independently remove first/last ASCII quote.
    # Do not discard the source's one missing closing quote record.
    if value.startswith('"'):
        value = value[1:]
    if value.endswith('"'):
        value = value[:-1]
    return value


def render(raw: str, family: str, given: str, *, name=False) -> str:
    value = unquote(raw)
    value = value.replace("%", family).replace("&", given).replace("+", " ")
    if name:
        opening, closing = value.find("（"), value.find("）")
        if opening >= 0 and closing > opening:
            value = value[:opening] + value[closing + 1:]
        return value
    value = RUBY.sub(lambda match: match[1], value)
    value = EMPHASIS.sub(lambda match: match[1], value)
    # Only the full-width indentation directly following a layout break is structural.
    value = value.replace("\\\u3000", "").replace("\\", "")
    return value.replace("\r", "").replace("\n", "")


def extract(romfs: Path, output: Path, audit_path: Path) -> dict:
    tables, table_sources = read_tables(romfs)
    family, given = tables["playerName"]["name_0"], tables["playerName"]["name_1"]
    if (family, given) != ("志ノ原", "青空"):
        raise ValueError("Default name differs from the verified source")
    event_root = romfs / "Data/StreamingAssets/ExternalData/Event"
    scripts = {path.stem: path for path in event_root.glob("*.h")}
    if len(scripts) != EXPECTED_SCRIPTS:
        raise ValueError(f"Expected {EXPECTED_SCRIPTS} event files, got {len(scripts)}")
    order = []
    for row in tables["storyFlow"]:
        name = row["file_name"]
        if name in scripts and name not in order:
            order.append(name)
    if set(order) != set(scripts):
        raise ValueError("Story flow does not cover every supplied event script")

    choices = defaultdict(list)
    current = None
    for index, row in enumerate(tables["choiceList"]):
        if row["choice_name"]:
            current = row["choice_name"]
        if current is None:
            raise ValueError("Unkeyed first choice row")
        choices[current].append({**row, "source_row": index})
    used_choices = Counter()
    active_dict = {int(row["flagNo"]): row for row in tables["dictList"] if row["title"] and row["mainText"]}
    output_lines = []
    records = []
    rewords = []
    anomalies = []
    script_stats = []
    command_counts = Counter()
    kinds = Counter()
    seen_source = set()

    def emit(text: str, row: dict):
        if not text:
            kinds["empty_messages"] += 1
            return
        if any(char in text for char in ("\n", "\r", "\ufffd", "\0")):
            raise ValueError("Unexpected output control or replacement character")
        key = (row["source"], row["line"], row["kind"], row.get("choice_index", -1))
        if key in seen_source:
            raise ValueError("Source record consumed twice")
        seen_source.add(key)
        output_lines.append(text)
        records.append({**row, "output_line": len(output_lines), "text": text})
        kinds[row["kind"]] += 1

    for script in order:
        path = scripts[script]
        stats = Counter()
        rows = list(source_lines(path))
        labels = {line[1:].strip() for _, line in rows if line.startswith(":" )}
        previous_talk = None
        for physical_line, line in rows:
            if line.startswith(":" ):
                continue
            match = COMMAND.match(line)
            if not match:
                raise ValueError(f"Unparsed active source line: {script}:{physical_line}")
            command = match[1]
            command_counts[command] += 1
            stats[command] += 1
            if command in {"SET_TALK", "@REWORD"}:
                args, trailing = parameters(line)
                if len(args) != 5 or args[1] != "WIN":
                    raise ValueError(f"Unexpected talk shape: {script}:{physical_line}")
                if not args[2].startswith('"') or not args[4].startswith('"'):
                    raise ValueError("Unquoted source string")
                if trailing:
                    anomalies.append({"source": path.name, "line": physical_line, "kind": "outside_parameter_suffix", "suffix": trailing})
                if not args[4].endswith('"'):
                    anomalies.append({"source": path.name, "line": physical_line, "kind": "source_missing_final_ascii_quote", "raw": args[4]})
                if command == "@REWORD":
                    if previous_talk is None or physical_line - previous_talk["line"] > 4:
                        raise ValueError("Name variation is not attached to its preceding talk")
                    rewords.append({"source": path.name, "line": physical_line, "base_line": previous_talk["line"],
                                    "reason": "alternative selected only when PlayerName.IsDefaultName is false"})
                    continue
                who = render(args[2], family, given, name=True)
                body = render(args[4], family, given)
                if "#" in body or "$" in body or re.search(r"<[^>]+>|[%&]", body):
                    raise ValueError(f"Unresolved formatting or name macro: {script}:{physical_line}")
                row = {"source": path.name, "line": physical_line, "kind": "dialogue",
                       "actor": args[0], "speaker": who, "voice": args[3], "window": args[1],
                       "raw_speaker": args[2], "raw_body": args[4], "body": body,
                       "source_visual_rows": args[4].count("\\") + 1, "page_segments": 1}
                emit(who + body, row)
                previous_talk = row
            elif command == "CHOICE_JUMP":
                args, trailing = parameters(line)
                key = args[0]
                if key not in choices or trailing:
                    raise ValueError(f"Unknown choice group: {script}:{physical_line}")
                group = choices[key]
                targets = [arg for arg in args[1:] if arg != "NULL"]
                table_targets = [row["label"] for row in group]
                if len(targets) != len(table_targets) or set(targets) != set(table_targets) or not set(targets) <= labels:
                    raise ValueError(f"Choice targets do not match the source table: {script}:{physical_line}")
                used_choices[key] += 1
                for choice_index, row in enumerate(group):
                    text = render(row["choice_text"], family, given)
                    emit(text, {"source": path.name, "line": physical_line, "kind": "choice",
                                "choice_index": choice_index, "group": key, "label": row["label"],
                                "table_row": row["source_row"], "raw_body": row["choice_text"]})
            elif command == "DICT_ON":
                args, _ = parameters(line)
                if int(args[0]) not in active_dict:
                    raise ValueError(f"Unknown dictionary reference: {script}:{physical_line}")
        script_stats.append({"script": script, "sha256": digest(path.read_bytes()), "counts": dict(stats)})

    for index, row in enumerate(tables["dictList"]):
        if not row["title"] and not row["mainText"]:
            kinds["empty_dictionary_slots"] += 1
            continue
        if not row["title"] or not row["mainText"]:
            raise ValueError("Incomplete dictionary row")
        head = render(row["title"], family, given)
        body = render(row["mainText"], family, given)
        emit(f"【{head}】{body}", {"source": "dictList", "line": index + 1, "kind": "dictionary",
                                  "raw_body": row["mainText"], "title": row["title"], "flag": row["flagNo"]})
    if command_counts["SET_TALK"] != EXPECTED_TALKS or len(rewords) != EXPECTED_REWORDS:
        raise ValueError("Source dialogue/variation count differs from the verified edition")
    if len(used_choices) != 38 or set(used_choices.values()) != {1} or kinds["choice"] != 76:
        raise ValueError("Choice consumption differs from the 38 actual groups")
    unused_choices = sorted(set(choices) - set(used_choices))
    if unused_choices != ["dummy_1", "dummy_2", "dummy_3", "dummy_4"]:
        raise ValueError("Unexpected unconsumed choice group")
    if kinds["dictionary"] != 164 or kinds["empty_dictionary_slots"] != 18:
        raise ValueError("Unexpected dictionary coverage")
    if sum(kinds[key] for key in ("dialogue", "choice", "dictionary")) != len(output_lines):
        raise ValueError("Output accounting mismatch")
    raw = b"\xef\xbb\xbf" + ("\n".join(output_lines) + "\n").encode("utf-8")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    if output.read_bytes() != raw:
        raise ValueError("Final output readback differs")
    missing = [row for row in tables["storyFlow"] if row["file_name"].startswith("EV") and row["file_name"] not in scripts]
    summary = {
        "title": TITLE, "default_family": family, "default_given": given,
        "format": "single", "runtime_tested": False, "event_files": len(order),
        "output": str(output), "output_bytes": len(raw), "output_sha256": digest(raw),
        "output_rows": len(output_lines), "counts": dict(kinds), "source_commands": dict(command_counts),
        "source_layout_rows": dict(Counter(row["source_visual_rows"] for row in records if row["kind"] == "dialogue")),
        "tables": table_sources, "scripts": script_stats, "records": records,
        "excluded_name_alternatives": rewords,
        "unavailable_registered_events": missing,
        "excluded_unused_choice_groups": unused_choices,
        "source_syntax_anomalies": anomalies,
        "page_map": {"pages": [], "single_segment_pages": kinds["dialogue"]},
        "checks": {"all_supplied_events_consumed_once": True, "default_name_branch_confirmed": True,
                   "choice_group_and_label_coverage": True, "no_unknown_dictionary_reference": True,
                   "UTF8_BOM_LF_no_blank_lines": True, "runtime_tested": False},
    }
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key not in {"scripts", "records", "excluded_name_alternatives", "tables", "source_commands"}}, ensure_ascii=False, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description="Extract the verified MIX DUNK Japanese default-name story, choices and dictionary")
    parser.add_argument("--romfs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    extract(args.romfs, args.out, args.audit)


if __name__ == "__main__":
    main()

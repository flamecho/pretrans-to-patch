#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract the Nintendo Switch KUV/TATC story archive for 天獄ストラグル.

Input is the extracted ``common`` directory containing script.memfs,
script.membody and cusvo_serihu.rson. This title stores compiled ``_bytecode/*.tatc`` members while
filelist.json lists their source-side ``*.tat`` names. Outputs original Japanese
story/interaction text and a row/page source map; system UI, image text and audio
are out of scope. The source resource hashes guard this build's verified native
default-name and display policy. This adapter does not decrypt an NSP.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from _lib.tengoku_tatc import clean_text, parse_interactions, parse_kuv, select_default_variant
from archive_reader import archive

DEFAULT_NAME = "凜"
TEXT_COMMANDS = {"GuideMess", "NameMess"}
PAGE_END_COMMANDS = {"TitleReturn", "Return", "Jump", "JumpR", "JumpFileR", "GameMode"}
SOURCE_HASHES = {
    "script.memfs": "27b71008ddc586076e03defff5d53d52e85dd9671fa4cbde49719797a7db6057",
    "script.membody": "7bbfa2fe4e2bb9ff37a8bfecddd0ee9f5e431eafd8c72bae9008c59ac64a327b",
}
INTERACTIONS_HASH = "34184a2156eb6c04b5532d354a84a7a5c9aece3c1974b0ac8ab2f7cae593aa9a"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(4 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def load_tolerant_json(raw: bytes) -> object:
    text = raw.decode("utf-8-sig")
    # The shipped filelist uses JavaScript-style trailing commas. Remove only
    # commas outside quoted strings, immediately before a closing ] or }.
    out = []
    in_string = False
    escaped = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == ",":
            lookahead = index + 1
            while lookahead < len(text) and text[lookahead].isspace():
                lookahead += 1
            if lookahead < len(text) and text[lookahead] in "]}":
                index += 1
                continue
        out.append(char)
        index += 1
    return json.loads("".join(out))


def clean_display_text(text: str) -> str:
    return clean_text(text, DEFAULT_NAME)


class Extractor:
    def __init__(self) -> None:
        self.rows: list[str] = []
        self.mapping: list[dict] = []
        self.pages: list[dict] = []
        self.stats: Counter = Counter()
        self.current_click: list[dict] = []
        self.current_page: list[dict] = []
        self.pending_options: list[dict] = []

    def add_row(self, text: str, detail: dict) -> int:
        if not text:
            return 0
        if "\n" in text or "\r" in text:
            raise ValueError("output row contains a line break")
        self.rows.append(text)
        self.mapping.append({"line": len(self.rows), **detail})
        return len(self.rows)

    def flush_click(self, reason: str) -> None:
        if not self.current_click:
            self.stats[f"empty_{reason}"] += 1
            return
        text = "".join(part["text"] for part in self.current_click)
        details = self.current_click
        self.current_click = []
        if text:
            item = {
                "text": text,
                "sources": [part["source"] for part in details],
                "ending": reason,
            }
            self.current_page.append(item)
            self.stats["click_segments"] += 1
        else:
            self.stats["empty_click_segments"] += 1

    def finish_page(self, reason: str) -> None:
        self.flush_click(f"before_{reason}")
        if not self.current_page:
            return
        page_items = self.current_page
        self.current_page = []
        segment_lines = []
        for item in page_items:
            detail = {
                "kind": "segment",
                "sources": item["sources"],
                "ending": item["ending"],
            }
            segment_lines.append(self.add_row(item["text"], detail))
        merged_line = None
        if len(page_items) > 1:
            merged_text = "".join(item["text"] for item in page_items)
            merged_line = self.add_row(
                merged_text,
                {"kind": "merged_page", "segments": segment_lines, "ending": reason},
            )
            self.stats["merged_pages"] += 1
        self.pages.append({"segments": segment_lines, "merged": merged_line, "ending": reason})
        self.stats["pages"] += 1

    def append_message(self, source: dict, speaker: str, text: str) -> None:
        selected, has_variant = select_default_variant(text)
        self.stats["default_name_variant_messages"] += has_variant
        self.stats["name_macro_occurrences"] += selected.count("${FirstName}") + speaker.count("${FirstName}")
        visible_speaker = clean_display_text(speaker)
        chunks = selected.split("#KW")
        for index, chunk in enumerate(chunks):
            body = clean_display_text(chunk)
            if body:
                self.current_click.append({
                    "text": visible_speaker + body,
                    "source": {
                        **source, "raw_speaker": speaker, "raw_text": text,
                        "chunk": index, "visible_speaker": visible_speaker,
                        "variant_rule": "ordered T0+T1 default" if has_variant else "common",
                    },
                })
                self.stats["message_chunks"] += 1
            if index < len(chunks) - 1:
                self.stats["inline_kw"] += 1
                self.flush_click("inline_kw")

    def add_option(self, source: dict, text: str) -> None:
        # Native selection builder strips these exact three-character prefixes.
        stripped = text[:3] if text.startswith(("【正】", "【誤】")) else ""
        cleaned = clean_display_text(text[len(stripped):])
        if cleaned:
            self.pending_options.append({"source": {**source, "raw_text": text, "hidden_prefix": stripped}, "text": cleaned})
            self.stats["hidden_selection_prefixes"] += bool(stripped)

    def flush_options(self, source: dict) -> None:
        if not self.pending_options:
            raise ValueError(f"SltRun without SltAdd at {source}")
        self.finish_page("SltRun")
        for option in self.pending_options:
            self.add_row(option["text"], {"kind": "option", "source": option["source"]})
            self.stats["options"] += 1
        self.pending_options = []
        self.stats["selection_groups"] += 1


def extract(common: Path, output: Path, audit: Path, interactions: Path | None = None) -> dict:
    memfs = common / "script.memfs"
    membody = common / "script.membody"
    for name, expected in SOURCE_HASHES.items():
        if sha256(common / name) != expected:
            raise ValueError(f"Different source build; reverify native display policy: {name}")
    interactions = interactions or common / "cusvo_serihu.rson"
    if sha256(interactions) != INTERACTIONS_HASH:
        raise ValueError("Different interaction table build; reverify the typed schema")
    interaction_records = parse_interactions(interactions.read_bytes())
    files = archive(memfs, membody)
    filelist = next((value for name, value in files.items() if name.endswith("filelist.json")), None)
    if filelist is None:
        raise ValueError("RSON archive has no filelist.json")
    listing = load_tolerant_json(filelist)
    listed_paths = listing.get("filepaths") if isinstance(listing, dict) else None
    if not isinstance(listed_paths, list) or any(not isinstance(path, str) for path in listed_paths):
        raise ValueError("filelist.json has no string filepaths array")

    scripts: dict[str, bytes] = {}
    for name, raw in files.items():
        if not name.endswith(".tatc"):
            continue
        if raw[:8] != b"\xc1\xab\xde\xc0KUV ":
            raise ValueError(f"unexpected TATC/KUV signature: {name}")
        scripts[name] = raw

    expected_names = {"_bytecode/" + path[:-4] + ".tatc" for path in listed_paths if path.endswith(".tat")}
    actual_names = set(scripts)
    if actual_names - expected_names:
        raise ValueError(f"compiled scripts missing from filelist: {sorted(actual_names - expected_names)[:20]}")
    absent = sorted(expected_names - actual_names)
    unexpected_absent = [name for name in absent if not name.startswith("_bytecode/_test/")]
    if unexpected_absent:
        raise ValueError(f"filelist paths without compiled script beyond test area: {unexpected_absent[:20]}")

    extractor = Extractor()
    all_commands: Counter = Counter()
    all_opcodes: Counter = Counter()
    source_files = []
    parsed_script_count = 0
    for listed_path in listed_paths:
        if not listed_path.endswith(".tat"):
            continue
        archive_path = "_bytecode/" + listed_path[:-4] + ".tatc"
        raw = scripts.get(archive_path)
        if raw is None:
            extractor.stats["listed_test_scripts_without_compiled_member"] += 1
            continue
        pool, ops, opcode_counts = parse_kuv(raw)
        all_opcodes.update(opcode_counts)
        parsed_script_count += 1
        source_files.append({"path": archive_path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        options_before = extractor.stats["options"]
        for command_index, call in enumerate(ops):
            command, args = call["command"], call["arguments"]
            all_commands[command] += 1
            source = {"file": archive_path, "command_index": command_index, "offset": call["offset"]}

            def string_at(index: int, label: str) -> str:
                if index >= len(args):
                    raise ValueError(f"{label} argument is absent: {source}, {args}")
                return args[index]

            if command == "GuideMess":
                extractor.stats["guide_messages"] += 1
                extractor.append_message({**source, "kind": "GuideMess"}, "", string_at(0, "GuideMess"))
            elif command == "NameMess":
                extractor.stats["name_messages"] += 1
                speaker = string_at(0, "NameMess speaker")
                text = string_at(1, "NameMess text")
                extractor.append_message({**source, "kind": "NameMess"}, speaker, text)
            elif command == "SltAdd":
                extractor.stats["selection_add_records"] += 1
                extractor.add_option({**source, "kind": "SltAdd"}, string_at(2, "SltAdd display text"))
            elif command == "SltRun":
                extractor.flush_options(source)
            elif command == "SltDel":
                if extractor.pending_options:
                    extractor.stats["selection_records_cleared_before_run"] += len(extractor.pending_options)
                    extractor.pending_options = []
            elif command == "KW":
                extractor.stats["kw_opcodes"] += 1
                extractor.flush_click("KW")
            elif command == "WinClear":
                extractor.stats["winclear_opcodes"] += 1
                extractor.finish_page("WinClear")
            elif command in PAGE_END_COMMANDS:
                extractor.finish_page(command)

        if extractor.stats["options"] - options_before and extractor.stats["selection_groups"] == 0:
            raise AssertionError("option counter changed without a selection group")
        extractor.finish_page("script_end")
        if extractor.pending_options:
            raise ValueError(f"unflushed options at end of {archive_path}")

    if parsed_script_count != len(scripts):
        raise ValueError(f"parsed {parsed_script_count} of {len(scripts)} compiled scripts")

    for record in interaction_records:
        selected, had_variant = select_default_variant(record["台詞"])
        if had_variant or "#KW" in selected:
            raise ValueError("Interaction page boundaries need reinspection")
        extractor.add_row(clean_display_text(selected), {
            "kind": "interaction", "file": "common/cusvo_serihu.rson",
            "record": record["record"], "offset": record["offset"],
            "character_metadata": record["キャラ"], "raw_text": record["台詞"],
        })
        extractor.stats["interaction_rows"] += 1

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8-sig", newline="\n") as stream:
        stream.write("\n".join(extractor.rows) + "\n")
    audit.mkdir(parents=True, exist_ok=False)
    (audit / "rows.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in extractor.mapping),
        encoding="utf-8",
        newline="\n",
    )
    (audit / "layout.json").write_text(
        json.dumps({"pages": [page for page in extractor.pages if page["merged"] is not None]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (audit / "page-inventory.json").write_text(
        json.dumps({"pages": extractor.pages}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    summary = {
        "game": "天獄ストラグル -strayside-",
        "format": "Switch NSP / RomFS common/script.memfs + script.membody / RSON-RZ / compiled KUV TATC",
        "script_filelist_entries": len(listed_paths),
        "compiled_script_files": len(source_files),
        "compiled_scripts_missing_from_archive": absent,
        "missing_test_files_only": bool(absent) and all(name.startswith("_bytecode/_test/") for name in absent),
        "archive_members": len(files),
        "parsed_script_files": parsed_script_count,
        "message_calls": extractor.stats["guide_messages"] + extractor.stats["name_messages"],
        "guide_messages": extractor.stats["guide_messages"],
        "name_messages": extractor.stats["name_messages"],
        "external_kw_opcodes": extractor.stats["kw_opcodes"],
        "inline_kw_controls": extractor.stats["inline_kw"],
        "winclear_opcodes": extractor.stats["winclear_opcodes"],
        "story_pages": extractor.stats["pages"],
        "story_segments": extractor.stats["click_segments"],
        "merged_pages": extractor.stats["merged_pages"],
        "options": extractor.stats["options"],
        "selection_groups": extractor.stats["selection_groups"],
        "default_name": DEFAULT_NAME,
        "default_surname": "閻魔",
        "name_policy": "native default; T0/T1 selected in source order; T2 excluded",
        "default_name_variant_messages": extractor.stats["default_name_variant_messages"],
        "name_macro_occurrences": extractor.stats["name_macro_occurrences"],
        "hidden_selection_prefixes": extractor.stats["hidden_selection_prefixes"],
        "interaction_rows": extractor.stats["interaction_rows"],
        "strict_opcode_counts": dict(all_opcodes),
        "unknown_opcodes": 0,
        "code_consumed_to_eof": True,
        "statistics": dict(extractor.stats),
        "command_counts": dict(sorted(all_commands.items())),
        "output_rows": len(extractor.rows),
        "output_bytes": output.stat().st_size,
        "output_sha256": sha256(output),
        "source_memfs_sha256": sha256(memfs),
        "source_membody_sha256": sha256(membody),
        "source_interactions_sha256": sha256(interactions),
        "source_scripts": source_files,
        "system_ui_and_media": "Excluded under default extraction scope; no OCR/audio/video inspection",
        "runtime_tested": False,
    }
    if len(extractor.rows) != len(extractor.mapping):
        raise AssertionError("mapping and output row counts differ")
    if len(extractor.rows) != summary["story_segments"] + summary["merged_pages"] + summary["options"] + summary["interaction_rows"]:
        raise AssertionError("source-to-output row equation does not close")
    (audit / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key not in {"command_counts", "source_scripts", "statistics"}}, ensure_ascii=False, indent=2))
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("common", type=Path, help="Extracted RomFS common directory")
    parser.add_argument("--out", required=True, type=Path, help="UTF-8 BOM source text output")
    parser.add_argument("--audit", required=True, type=Path, help="Directory for row/page map and summary")
    parser.add_argument("--interactions", type=Path, help="cusvo_serihu.rson (defaults to common directory)")
    args = parser.parse_args(argv)
    from output_guard import prepare
    common, output, audit = prepare(args.common, args.out, args.audit)
    extract(common, output, audit, args.interactions)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

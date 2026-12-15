import argparse
import hashlib
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "pr_juliet" / "JULIET.dir"
ADAPTER = ROOT / "prepared_xmed_dsl" / "director_xmed_dsl.py"
TOKEN = re.compile(r"<[^<>\r\n]+>")
SCENE = re.compile(r"^SCENE\s+(\S+)$", re.I)
TALK = re.compile(r"^talk\s+(.+)$", re.I)
TITLE = re.compile(r"^title\s+(.+)$", re.I)
SELECT = re.compile(r"^select\s+(.+)$", re.I)
OPTION = re.compile(r"(.+?),(\d+)(?:,|$)")


def load_adapter():
    spec = importlib.util.spec_from_file_location("juliet_xmed_adapter", ADAPTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_text(module):
    data = SOURCE.read_bytes()
    chunks = []
    spans = []
    cursor = 0
    for kind, offset, length in module.mmap_le(data):
        if kind != "XMED":
            continue
        body_start = offset + 8
        body = data[body_start:body_start + length]
        texts = module.text_runs(body)
        begin = cursor
        for run_offset, text in texts:
            chunks.append(text)
            cursor += len(text)
        if cursor > begin:
            spans.append((begin, cursor, offset, length, len(texts)))
    return "".join(chunks), spans, hashlib.sha256(data).hexdigest()


def chunk_ids(spans, start, end):
    return [f"XMED@0x{offset:X}" for left, right, offset, _length, _runs in spans
            if left < end and right > start]


def normalize_text(value):
    physical = value.replace("\r", "\n").split("\n")
    lines = [line for line in physical if line.strip(" \t\u3000")]
    if not lines:
        return ""
    result = [lines[0]]
    for line in lines[1:]:
        result.append(line.lstrip("\u3000") if line.startswith("\u3000") else line)
    return "".join(result)


def parse_select(payload):
    found = []
    cursor = 0
    for match in OPTION.finditer(payload):
        if match.start() != cursor:
            return []
        found.append(match.groups())
        cursor = match.end()
    return found if cursor == len(payload) else []


def extract(text, spans):
    masked = []
    for line in text.splitlines(keepends=True):
        if line.startswith("//"):
            masked.append("\r" * len(line))
        else:
            masked.append(line)
    active = "".join(masked)
    records = []
    stats = Counter()
    names = Counter()
    excluded = []
    scene_id = ""
    speaker = None
    pending = []
    pending_start = None
    cursor = 0
    click_index = 0
    speaker_offset = None

    def emit(end):
        nonlocal pending, pending_start
        body = normalize_text("".join(pending))
        if body:
            label = "・".join(speaker) if speaker else None
            if label and body.startswith("　"):
                body = body[1:]
            source_chunks = chunk_ids(spans, pending_start, end)
            records.append({
                "kind": "dialogue" if label else "text",
                "scene": scene_id,
                "speaker": label,
                "text": body,
                "speaker_offset": speaker_offset,
                "char_start": pending_start,
                "char_end": end,
                "xmed": source_chunks,
                "display_boundary": text[end:end + 3],
                "click_index": click_index,
            })
            stats["dialogue" if label else "text"] += 1
        else:
            stats["empty_click_waits"] += 1
            excluded.append({"kind": "empty_wait", "scene": scene_id, "char_start": end,
                             "click_index": click_index})
        pending = []
        pending_start = None

    for match in TOKEN.finditer(active):
        fragment = active[cursor:match.start()]
        if fragment.strip():
            if pending_start is None:
                pending_start = cursor + re.match(r"(?:[ \t　]*[\r\n])+|", fragment).end()
            pending.append(fragment)
        raw = active[match.start() + 1:match.end() - 1].strip()
        low = raw.lower()
        scene_match = SCENE.match(raw)
        talk_match = TALK.match(raw)
        title_match = TITLE.match(raw)
        select_match = SELECT.match(raw)
        if pending and (scene_match or talk_match or title_match or select_match or low == "p"):
            raise ValueError(f"Text before {raw} without a wait at {match.start()}")
        if low == "w":
            click_index += 1
            stats[raw] += 1
            emit(match.start())
        if scene_match or low == "p":
            speaker = None
            speaker_offset = None
        if scene_match:
            scene_id = scene_match.group(1)
            stats["scenes_seen"] += 1
        elif talk_match:
            speaker = re.findall(r"【([^】]*)】", talk_match.group(1))
            speaker_offset = match.start()
            stats["talk"] += 1
            names.update(speaker)
        elif title_match:
            title = title_match.group(1).strip()
            excluded.append({"kind": "save_title", "scene": scene_id, "speaker": None,
                            "text": title, "char_start": match.start(), "char_end": match.end(),
                            "xmed": chunk_ids(spans, match.start(), match.end())})
            stats["excluded_titles"] += 1
        elif select_match:
            options = parse_select(select_match.group(1))
            if not options:
                raise ValueError(f"Bad select at {match.start()}")
            stats["select_groups"] += 1
            for ordinal, (option, target) in enumerate(options, 1):
                records.append({"kind": "option", "scene": scene_id, "speaker": None,
                                "ordinal": ordinal, "target": target,
                                "text": option, "char_start": match.start(), "char_end": match.end(),
                                "xmed": chunk_ids(spans, match.start(), match.end())})
                stats["option"] += 1
        elif low == "p":
            stats[raw] += 1
        cursor = match.end()
    if pending or active[cursor:].strip():
        raise ValueError("Text without a final wait")
    stats["click_waits"] = click_index
    stats["nonempty_click_segments"] = stats["dialogue"] + stats["text"]
    return records, stats, names, excluded


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--stats", type=Path, required=True)
    args = parser.parse_args()
    module = load_adapter()
    text, spans, source_hash = source_text(module)
    records, stats, names, excluded = extract(text, spans)
    if any(re.search(r"@|[{}]", (record["speaker"] or "") + record["text"]) for record in records):
        raise ValueError("Check dynamic text before exporting")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.records.parent.mkdir(parents=True, exist_ok=True)
    args.stats.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="\n") as handle:
        for record in records:
            body = record["text"]
            if record["speaker"]:
                body = record["speaker"] + body
            handle.write(body + "\n")
    with args.records.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    report = {
        "source": str(SOURCE),
        "source_sha256": source_hash,
        "xmed_count": len(spans),
        "xmed_text_characters": len(text),
        "scene_count": stats["scenes_seen"],
        "counts": dict(stats),
        "nameplates": dict(names),
        "dynamic_name_macros": [],
        "excluded": excluded,
        "txt_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
        "records_sha256": hashlib.sha256(args.records.read_bytes()).hexdigest(),
        "dynamic_name_unresolved": [],
        "route_flag_slots_observed": sorted(set(re.findall(r"@0?(\d{1,2})", text)), key=int),
        "records": len(records),
        "txt": str(args.out),
        "records_jsonl": str(args.records),
    }
    args.stats.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["counts"]))


if __name__ == "__main__":
    main()

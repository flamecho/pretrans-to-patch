"""Export verified SaiSys text-call and story-choice records for this image."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
from _lib.safeio import preflight_targets, write_new

DATA_SHA256 = "F78E4B0D744E384006A5A164A61332D861E7A77333EA7C26ECF3B443AD6B5BA4"
CODE_SHA256 = "17D425D258E01D40DFD312CFA36F2620B02A744C74EEDB80A4C2FAFEF8686688"
MESSAGE_OP = 0xAA01
CALL_END = 0x8000000C
OPTION_OP = 0xABF5
OPTION_GROUP_END = 0xAC1F
SCENE_MARKER = 0x80070007
SP_DATA = '5822A91DEEC24F04DFAC5D1FDE97E41410338179A6189834F436C2A900C8D6ED'
SP_CODE = '45CBA6E6E19AF50B50563B0893BA871CC77A6122EC59EF2E569DC6D0580612F2'


def sha256(data):
    return hashlib.sha256(data).hexdigest().upper()


def source_record(pool, key, label):
    if key not in pool:
        raise ValueError(f"{label} does not point to a Data.ssb record start: 0x{key:X}")
    return pool[key]


def load_pool(path, expected=DATA_SHA256):
    encrypted = path.read_bytes()
    if sha256(encrypted) != expected:
        raise ValueError("Unexpected Data.ssb hash")
    plain = encrypted.translate(bytes(value ^ 0xAA for value in range(256)))
    pool = {}
    for match in re.finditer(rb"[^\0]+", plain):
        if match.start() % 4:
            raise ValueError(f"Unaligned Data.ssb record at 0x{match.start():X}")
        raw = match.group()
        text = raw.decode("cp932", "strict")
        pool[match.start() // 4] = {"offset": match.start(), "raw": raw, "text": text}
    if not pool or plain[:min(record["offset"] for record in pool.values())].strip(b"\0"):
        raise ValueError("Invalid Data.ssb leading area")
    last_end = max(record["offset"] + len(record["raw"]) for record in pool.values())
    if plain[last_end:].strip(b"\0"):
        raise ValueError("Unexpected Data.ssb trailing bytes")
    return encrypted, pool


def read_script(path, expected=CODE_SHA256):
    raw = path.read_bytes()
    if sha256(raw) != expected:
        raise ValueError("Unexpected Code.ssb hash")
    if len(raw) % 4:
        raise ValueError("Code.ssb length is not u32-aligned")
    return raw, struct.unpack(f"<{len(raw) // 4}I", raw)


def source_view(record):
    return {"offset": record["offset"], "bytes": len(record["raw"]), "raw_hex": record["raw"].hex().upper(), "text": record["text"]}


def render_message(name, first, second, lines):
    if first != second or (name and not name.endswith('\r')):
        raise ValueError('Invalid message pair or speaker')
    if lines != 1 + first.count('\r') + bool(name):
        raise ValueError('Invalid line count')
    return name.removesuffix('\r') + re.sub(r'\r　?', '', first)


def select_body(special, index, identifier, first, second):
    if special and (index, identifier) == (74558, 'M672'):
        if (first['offset'], second['offset']) == (1972428, 1972488) and first['raw'].count(b'\t') == 1 and first['raw'].replace(b'\t', b'') == second['raw']:
            return second['text']
        raise ValueError('Unexpected M672 copy difference')
    if first['raw'] != second['raw']:
        raise ValueError(f'Message-body copies differ at word {index}')
    return first['text']


def extract(script_path, special=False):
    data_path = script_path / "SCRIPT__Data.ssb"
    code_path = script_path / "SCRIPT__Code.ssb"
    encrypted, pool = load_pool(data_path, SP_DATA if special else DATA_SHA256)
    code_raw, words = read_script(code_path, SP_CODE if special else CODE_SHA256)
    message_op, option_op, group_end = (0xA93B, 0xAB2F, 0xAB59) if special else (MESSAGE_OP, OPTION_OP, OPTION_GROUP_END)
    expected_messages, expected_choices, expected_groups = (815, 3, 1) if special else (9911, 54, 26)
    if set(pool).difference(words):
        raise ValueError("Some Data.ssb records have no exact Code.ssb pool-word reference")

    scene = None
    scene_markers = []
    messages = []
    all_message_ops = [index for index, value in enumerate(words) if value == message_op]
    for index, value in enumerate(words):
        if value == SCENE_MARKER and index and words[index - 1] in pool:
            scene = source_record(pool, words[index - 1], "scene marker")["text"]
            scene_markers.append((index, scene))
        if value != message_op:
            continue
        if index + 1 >= len(words) or words[index + 1] != CALL_END:
            raise ValueError(f"Unterminated message-call candidate at word {index}")
        if index < 7:
            raise ValueError(f"Truncated message-call prefix at word {index}")
        name_key = words[index - 7]
        name_record = source_record(pool, name_key, "speaker") if name_key else None
        body_first = source_record(pool, words[index - 4], "message body")
        body_copy = source_record(pool, words[index - 3], "message copy")
        message_id = source_record(pool, words[index - 1], "message id")
        if words[index - 6] != 0 or words[index - 2] != 0x11:
            raise ValueError(f"Unexpected message-call parameters at word {index}")
        body = select_body(special, index, message_id['text'], body_first, body_copy)
        if name_record and not name_record["text"].endswith("\r"):
            raise ValueError(f"Speaker record lacks CR terminator at word {index}")
        if not re.fullmatch(r"M[0-9]+", message_id["text"]):
            raise ValueError(f"Unexpected message ID at word {index}")
        soft_breaks = body_first["text"].count("\r")
        flag = words[index - 5]
        if flag != 1 + soft_breaks + bool(name_record):
            raise ValueError(f"Message line/name count mismatch at word {index}")
        speaker = name_record["text"][:-1] if name_record else ""
        display_text = render_message(name_record['text'] if name_record else '', body, body_copy['text'], flag)
        if "\n" in display_text or (special and re.search(r'[\x00-\x1f\x7f]', display_text)):
            raise ValueError(f"Unexpected hard LF inside message at word {index}")
        messages.append({
            "kind": "dialogue",
            "code_word": index,
            "scene": scene,
            "text": display_text,
            "speaker": speaker,
            "message_id": message_id["text"],
            "line_flag": flag,
            "soft_breaks": soft_breaks,
            "speaker_source": source_view(name_record) if name_record else None,
            "body_source": source_view(body_first),
            "body_copy_source": source_view(body_copy),
            "body_transform": ("use non-TAB copy; " if body_first['raw'] != body_copy['raw'] else '') + "remove CR and one immediately following U+3000 indentation space",
        })
    if len(all_message_ops) != len(messages) or len(messages) != expected_messages:
        raise ValueError(f"Message call count mismatch: {len(all_message_ops)} ops, {len(messages)} validated")
    ids = [row["message_id"] for row in messages]
    if len(set(ids)) != len(ids):
        raise ValueError("Message IDs are not unique")
    if any(row["scene"] is None for row in messages):
        raise ValueError("A message has no scene marker")

    option_calls = [index for index in range(len(words) - 1) if words[index] == option_op and words[index + 1] == CALL_END]
    story_options = []
    menu_text_count = 0
    no_text_option_calls = 0
    excluded_option_calls = []
    for index in option_calls:
        target = pool.get(words[index - 8]) if index >= 8 else None
        option = pool.get(words[index - 2]) if index >= 2 else None
        if target and target["text"].startswith("LSTORY"):
            if option is None or not re.fullmatch(r"LSTORY[0-9]+", target["text"]):
                raise ValueError(f"Malformed story option at word {index}")
            story_options.append({
                "kind": "choice",
                "code_word": index,
                "scene": None,
                "text": option["text"],
                "branch_target": target["text"],
                "target_source": source_view(target),
                "option_source": source_view(option),
            })
        elif option:
            menu_text_count += 1
            excluded_option_calls.append({
                "code_word": index,
                "kind": "scene-list/menu text",
                "text_source": source_view(option),
            })
        else:
            no_text_option_calls += 1
            excluded_option_calls.append({
                "code_word": index,
                "kind": "non-text option/control call",
                "text_source": None,
            })
    if len(option_calls) != expected_choices + 15 or len(story_options) != expected_choices or menu_text_count != 9 or no_text_option_calls != 6:
        raise ValueError("Option/menu candidate counts differ from the validated source")

    group_ends = [index for index, value in enumerate(words) if value == group_end]
    first_choice = story_options[0]["code_word"]
    last_choice = story_options[-1]["code_word"]
    story_ends = [index for index in group_ends if first_choice < index <= last_choice + 16]
    if len(story_ends) != expected_groups:
        raise ValueError(f"Story choice-group end count mismatch: {len(story_ends)}")
    scene_positions = [position for position, _ in scene_markers]
    group_sizes = Counter()
    for option in story_options:
        option["choice_group"] = 1 + sum(end < option["code_word"] for end in story_ends)
        prior_scenes = [position for position in scene_positions if position < option["code_word"]]
        option["scene"] = scene_markers[scene_positions.index(prior_scenes[-1])][1] if prior_scenes else None
        group_sizes[option["choice_group"]] += 1
    if special:
        routes = {'LSTORY01': 347, 'LSTORY02': 255, 'LSTORY03': 213}
        if Counter(row['scene'] for row in messages) != routes or [row['branch_target'] for row in story_options] != list(routes) or story_ends != [59844]:
            raise ValueError('Unexpected special edition branches')
    if len(group_sizes) != expected_groups or Counter(group_sizes.values()) != Counter({3: 1} if special else {2: 24, 3: 2}):
        raise ValueError(f"Story choice group sizes differ: {dict(Counter(group_sizes.values()))}")

    events = sorted(messages + story_options, key=lambda row: row["code_word"])
    if len(events) != expected_messages + expected_choices or any(not row["text"] for row in events):
        raise ValueError("Reading event count or empty-line check failed")
    texts = [row["text"] for row in events]
    soft_breaks = sum(row.get("soft_breaks", 0) for row in messages)
    manifest = {
        "sources": {
            "SCRIPT/Code.ssb": {"bytes": len(code_raw), "sha256": sha256(code_raw)},
            "SCRIPT/Data.ssb": {"bytes": len(encrypted), "sha256": sha256(encrypted)},
        },
        "decoding": "Data.ssb XOR 0xAA, NUL-separated strict CP932, 4-byte aligned records",
        "code_words": len(words),
        "data_records": len(pool),
        "scene_markers": len(scene_markers),
        "distinct_scene_labels": len(set(label for _, label in scene_markers)),
        "message_calls": len(messages),
        "message_call_range_words": [messages[0]["code_word"], messages[-1]["code_word"]],
        "unique_message_ids": len(set(ids)),
        "named_message_calls": sum(bool(row["speaker"]) for row in messages),
        "distinct_speakers": len(set(row["speaker"] for row in messages if row["speaker"])),
        "story_options": len(story_options),
        "story_choice_groups": len(group_sizes),
        "choice_group_size_distribution": dict(Counter(group_sizes.values())),
        "excluded_scene_menu_text_candidates": menu_text_count,
        "excluded_nontext_option_calls": no_text_option_calls,
        "excluded_option_candidates": excluded_option_calls,
        "soft_breaks_merged": soft_breaks,
        "output_lines": len(texts),
        "reading_format": "UTF-8 BOM, LF, no blank lines; code-word order; speaker joined directly to source body; options kept verbatim",
        "runtime_click_semantics": "not runtime-verified; one validated source message call per reading row",
    }
    return events, texts, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path, help="Folder containing selected Code.ssb and Data.ssb copies")
    parser.add_argument('--special', action='store_true', help='Use the hash-locked koiiroSP edition instead of the main game')
    parser.add_argument("--text", type=Path, required=True, help="New reading TXT output")
    parser.add_argument("--map", type=Path, required=True, help="New JSONL source map")
    parser.add_argument("--manifest", type=Path, required=True, help="New extraction manifest")
    args = parser.parse_args()
    outputs = preflight_targets([args.text, args.map, args.manifest])
    if len(set(outputs)) != len(outputs) or any(path.exists() or not path.parent.is_dir() for path in outputs):
        parser.error("Use three distinct new files in existing folders")
    events, texts, manifest = extract(args.script, args.special)
    text_data = ("\ufeff" + "\n".join(texts) + "\n").encode("utf-8")
    if args.special and sha256(text_data) != '31F0A64F09BB3428C39B7AD8318637EA3B1F5D3603DDE4D275FCA57AA1EA68AC':
        raise ValueError('Special edition reading digest mismatch')
    map_data = "".join(json.dumps({"line": index, **event}, ensure_ascii=False) + "\n" for index, event in enumerate(events, 1)).encode("utf-8")
    manifest["output"] = {"path": str(outputs[0]), "bytes": len(text_data), "sha256": sha256(text_data)}
    manifest_data = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    for path, data in zip(outputs, (text_data, map_data, manifest_data)):
        write_new(path, data)
    print(json.dumps({
        "lines": len(texts),
        "text_bytes": len(text_data),
        "text_sha256": sha256(text_data),
        "mapping_rows": len(events),
        "manifest": str(outputs[2]),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

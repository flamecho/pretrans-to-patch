"""Freeze original CMsg routing and v0.3.9 visible text separately."""

from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sys

import UnityPy


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "nameplate_voice_revision_20261205"
PAYLOAD = ROOT / "hardware_startup_audit_2026-12-05/payload"
PROGRESS = Path(r"INPUT_PATH")


def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    with PROGRESS.open("a", encoding="utf-8") as stream:
        stream.write(f"\n- {stamp}《sins of KALEIDO》名札/语音修订：{message}\n")
    print(message, flush=True)


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_script(data):
    environment = UnityPy.load(data)
    monos = [obj for obj in environment.objects if obj.type.name == "MonoBehaviour"]
    assert len(monos) == 1
    return environment, monos[0], monos[0].read_typetree()


def text_id(value):
    value = value.removeprefix("@")
    return value.removesuffix("z")


def expected_route(parts, custom, voice_ids):
    base_voice = parts[1].removeprefix("@")
    if not custom:
        return text_id(parts[1]), base_voice
    if len(parts) == 3:
        alternate = parts[2].removeprefix("@")
        return text_id(parts[2]), alternate if alternate in voice_ids else base_voice
    alternate = base_voice + "z"
    return text_id(parts[1]), alternate if alternate in voice_ids else base_voice


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    summary = json.loads((ROOT / "source_unpack/unpack_summary.json").read_text("utf-8"))
    voices = set(json.loads((WORK / "original_audio_catalog_inventory.json").read_text("utf-8"))["voice_ids"])
    assert len(voices) == 14895
    records, bundles, counts = [], [], Counter()
    for info in summary["script_bundles"]:
        source_path = ROOT / "source_unpack/verified_scripts" / info["path"]
        source = source_path.read_bytes()
        assert digest(source) == info["sha256"]
        current_path = PAYLOAD / info["romfs_path"]
        current = current_path.read_bytes() if current_path.exists() else source
        _, _, original_tree = load_script(source)
        _, _, current_tree = load_script(current)
        original_refs = {item["rid"]: item for item in original_tree["references"]["RefIds"]}
        current_refs = {item["rid"]: item for item in current_tree["references"]["RefIds"]}
        assert original_refs.keys() == current_refs.keys()
        changed = 0
        for rid, original_ref in original_refs.items():
            if original_ref["type"]["class"] != "CMsg":
                continue
            current_ref = current_refs[rid]
            original = original_ref["data"]["Text"]["value"]
            visible = current_ref["data"]["Text"]["value"]
            counts["all_cmsg"] += 1
            parts, current_parts = original.split(","), visible.split(",")
            counts[f"source_fields_{len(parts)}"] += 1
            counts[f"current_fields_{len(current_parts)}"] += 1
            if original == visible:
                counts["unchanged_cmsg"] += 1
                continue
            assert len(parts) in (2, 3), (info["path"], rid, original)
            assert len(parts) == len(current_parts), (info["path"], rid, visible)
            assert parts[0] == current_parts[0]
            assert parts[2:] == current_parts[2:]
            assert not current_ref["data"]["Text"]["dynamicValue"]["Expressions"]
            int(parts[0])
            # Keep original fields at indices 0..2. The original two-field
            # branch is selected by its explicit marker, not the padded size.
            new_parts = parts + ([""] if len(parts) == 2 else [])
            new_parts += [f"~KV{len(parts)}", text_id(current_parts[1]),
                          text_id(current_parts[2] if len(parts) == 3 else current_parts[1])]
            assert len(new_parts) == 6 and all("," not in value for value in new_parts)
            route_default = expected_route(parts, False, voices)
            route_custom = expected_route(parts, True, voices)
            row = {
                "bundle": info["path"], "script": original_tree["m_Name"],
                "rid": rid, "spot": original_ref["data"]["playbackSpot"],
                "original": original, "baseline": visible,
                "candidate": ",".join(new_parts), "source_fields": len(parts),
                "display_default": new_parts[4], "display_custom": new_parts[5],
                "original_text_default": route_default[0],
                "original_text_custom": route_custom[0],
                "voice_default": route_default[1], "voice_custom": route_custom[1],
                "default_audio_exists": route_default[1] in voices,
                "custom_audio_exists": route_custom[1] in voices,
            }
            records.append(row)
            changed += 1
            counts["changed_cmsg"] += 1
            counts[f"changed_fields_{len(parts)}"] += 1
            counts["default_audio_exists"] += row["default_audio_exists"]
            counts["custom_audio_exists"] += row["custom_audio_exists"]
            counts["different_custom_voice"] += route_default[1] != route_custom[1]
        bundles.append({**info, "baseline_path": str(current_path if current_path.exists() else source_path),
                        "baseline_sha256": digest(current), "changed_cmsg": changed})
        if len(bundles) % 5 == 0:
            progress(f"已核对{len(bundles)}/40个原始剧本包；累计定位{len(records)}条需恢复语音编号的对白。")
    assert counts["all_cmsg"] == 33777 and counts["changed_cmsg"] == 33776 and len(bundles) == 40, counts
    assert sum(item["changed_cmsg"] > 0 for item in bundles) == 39
    dump(WORK / "voice_route_frozen_plan.json", {"schema": "KV2/KV3 six-field routing v1", "counts": dict(counts), "bundles": bundles, "records": records})
    dump(WORK / "voice_route_plan_summary.json", {"counts": dict(counts), "bundles": len(bundles), "changed_bundles": 39, "ascii_comma_field_collisions": 0,
                                                 "runtime_tested": False, "user_report": "v0.3.9 starts; character voice silent"})
    progress(f"语音修订计划冻结：{dict(counts)}。未改动成品；中文正文、控制码、姓名宏与原始语音路由分别保留。")


if __name__ == "__main__":
    main()

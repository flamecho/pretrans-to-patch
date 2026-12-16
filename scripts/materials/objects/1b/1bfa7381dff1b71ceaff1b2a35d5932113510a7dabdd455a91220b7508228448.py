"""Read back the delivered ZIP independently of the writer and verify its native consumption."""
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from mes_format import parse
from native_consumer import NativeConsumer

WORK = Path(__file__).resolve().parents[1]
REPORT = Path(r"INPUT_PATH")
BASELINE = Path(r"INPUT_PATH]雅恋 ～MIYAKO～ 月詠の夢[20261203].zip")
GAME = Path(r"INPUT_PATH]雅恋～MIYAKO～月詠の夢")
EVIDENCE = Path(r"INPUT_PATH")
BODY = {0x4C, 0x4D, 0x4E}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unshift(raw):
    return bytes((byte + 32) % 256 for byte in raw)


def main():
    release = json.loads((WORK / "analysis/release.json").read_text(encoding="utf-8"))
    package = Path(release["path"])
    assert sha(package.read_bytes()) == release["sha256"]
    charset = json.loads((WORK / "analysis/charset.json").read_text(encoding="utf-8"))
    inverse = {bytes.fromhex(raw): text for text, raw in charset["mapping"].items()}
    inverse[bytes.fromhex("8272")] = "Ｓ"

    def decode(raw):
        result = []
        at = 0
        while at < len(raw):
            lead = raw[at]
            width = 2 if 0x81 <= lead < 0xA0 or 0xE0 <= lead < 0xF0 else 1
            result.append(inverse[raw[at:at + width]])
            at += width
        return "".join(result)

    changes = json.loads((WORK / "analysis/changes.json").read_text(encoding="utf-8"))
    ledger = {(row["member"], row["record_index"]): row for row in changes}
    assert len(ledger) == len(changes) == 52
    changed_files = {row["member"] for row in changes}
    native_checks = []
    native_previews = []
    statements = 0
    actual_changes = set()
    instruction_count = 0
    branch_count = 0
    runtime_count = 0
    unchanged_count = 0
    with zipfile.ZipFile(BASELINE) as old, zipfile.ZipFile(package) as new:
        assert old.testzip() is None and new.testzip() is None
        manifest = json.loads(new.read("manifest.json"))
        runtime_members = [info.filename for info in old.infolist() if not info.is_dir() and info.filename.startswith("补丁/")]
        assert set(runtime_members) == {info.filename for info in new.infolist() if not info.is_dir() and info.filename.startswith("补丁/")}
        native = NativeConsumer(new.read("补丁/MIYAKO_TSUKIYOMI.exe"))
        for member in runtime_members:
            before, after = old.read(member), new.read(member)
            runtime_count += 1
            installed = GAME / member[len("补丁/"):]
            assert installed.read_bytes() == before, "existing game unexpectedly changed"
            if before == after:
                unchanged_count += 1
                assert member not in changed_files
            else:
                assert member in changed_files
            if not member.endswith(".mes"):
                assert before == after
                continue
            a, b = parse(before), parse(after)
            assert len(a["records"]) == len(b["records"])
            assert a["tail"] == b["tail"] and a["header_size"] == b["header_size"]
            old_indices = {record["position"]: i for i, record in enumerate(a["records"])}
            new_indices = {record["position"]: i for i, record in enumerate(b["records"])}
            assert [old_indices[x] for x in a["offsets"]] == [new_indices[x] for x in b["offsets"]]
            branch_count += len(a["offsets"])
            for index, (source, target) in enumerate(zip(a["records"], b["records"])):
                instruction_count += 1
                key = (member, index)
                assert source["op"] == target["op"] and source["arg"] == target["arg"]
                old_bytes = before[source["offset"]:source["offset"] + source["size"]]
                new_bytes = after[target["offset"]:target["offset"] + target["size"]]
                if source["op"] in BODY:
                    statements += 1
                    candidate_text = decode(unshift(target["raw"]))
                    visible = re.sub(r"\$n|@[snml]", "", candidate_text).replace("\n", "").replace("\r", "")
                    assert all(ord(c) >= 128 for c in visible), (member, index)
                if key not in ledger:
                    assert old_bytes == new_bytes
                    continue
                actual_changes.add(key)
                assert source["op"] in BODY
                row = ledger[key]
                assert decode(unshift(source["raw"])) == row["before"]
                assert decode(unshift(target["raw"])) == row["after"]
                assert sha(target["raw"]) == row["after_raw_sha256"]
                normalized_before = row["before"].translate(str.maketrans({'"': '"', "“": '"', "”": '"', "：": ":", "Ｓ": "S"}))
                normalized_after = row["after"].translate(str.maketrans({"“": '"', "”": '"', "：": ":", "Ｓ": "S"}))
                assert re.sub(r"\n[　 ]*", "", normalized_before) == re.sub(r"\n[　 ]*", "", normalized_after)
                assert re.findall(r"(?:^|\n)[　 ]*", row["before"]) == re.findall(r"(?:^|\n)[　 ]*", row["after"])
                assert row["before"].count("\n") == row["after"].count("\n")
                raw = unshift(target["raw"])
                trace = native.render(raw)
                emitted = b"".join(bytes.fromhex(item["glyph"]) for item in trace["glyphs"])
                assert emitted == raw.replace(b"\n", b"") and trace["consumed_bytes"] == len(raw)
                assert max((item["x"] + 24 for item in trace["glyphs"]), default=0) <= 648
                native_checks.append({"member": member, "record_index": index,
                                      "passed": True, "source_hash": sha(raw),
                                      "consumed_bytes": trace["consumed_bytes"],
                                      "glyph_count": len(trace["glyphs"]),
                                      "line_count": row["line_count"]})
                if member.endswith("/s_00_pr02.mes") and index in (597, 1486, 1498):
                    native_previews.append((index, row["after"], trace))
        assert actual_changes == ledger.keys() and runtime_count == 330 and unchanged_count == 296
        glyph_checks = []
        for face in range(6):
            data = new.read(f"补丁/AdvData/GRP/font{face}.img")
            for char, rawhex in (("“", "8167"), ("”", "8168"), ("：", "8146"), ("Ｓ", "8272")):
                first, second = bytes.fromhex(rawhex)
                index = (first - (0x81 if first < 0xA0 else 0xC1)) * 188 + second - (0x40 if second < 0x7F else 0x41)
                raw = data[index * 338:(index + 1) * 338]
                assert len(raw) == 338 and any(raw)
                glyph_checks.append({"font": face, "character": char, "native_code": rawhex, "sha256": sha(raw)})
        palette_data = json.loads((EVIDENCE / "native-font-palettes.json").read_text(encoding="utf-8"))
        palette = [(entry[2], entry[1], entry[0], entry[3]) for entry in palette_data[0][112:128]]
        native_font = new.read("补丁/AdvData/GRP/font2.img")

    def glyph_image(raw):
        assert len(raw) == 2
        first, second = raw
        assert 0x81 <= first < 0xA0 or 0xE0 <= first < 0xF0
        assert 0x40 <= second <= 0xFC and second != 0x7F
        index = (first - (0x81 if first < 0xA0 else 0xC1)) * 188 + second - (0x40 if second < 0x7F else 0x41)
        cell = native_font[index * 338:(index + 1) * 338]
        image = Image.new("RGBA", (26, 26))
        image.putdata([palette[nibble] for value in cell for nibble in (value & 15, value >> 4)])
        return image

    preview = Image.new("RGB", (1650, 620), "#e9edf2")
    draw = ImageDraw.Draw(preview)
    label_font = ImageFont.truetype(r"INPUT_PATH", 22)
    small_font = ImageFont.truetype(r"INPUT_PATH", 16)
    draw.text((24, 15), "雅恋 月咏之梦｜引号修复 v1.5 · 最终补丁字库回读", fill="#203448", font=label_font)
    draw.text((24, 51), "CPU预览，非游戏截图。取包内FONT2原生26×26字格及原生追加坐标，右侧为2倍放大。", fill="#465b70", font=small_font)
    for ordinal, (index, text, trace) in enumerate(sorted(native_previews)):
        top = 98 + ordinal * 165
        draw.text((24, top), f"截图 {ordinal + 1} 对应句 · s_00_pr02 / 指令 {index}", fill="#203448", font=small_font)
        panel = Image.new("RGBA", (680, 100), "#414b5b")
        for item in trace["glyphs"]:
            panel.alpha_composite(glyph_image(bytes.fromhex(item["glyph"])), (12 + item["x"], 10 + item["y"]))
        preview.paste(panel.convert("RGB"), (24, top + 30))
        enlarged = panel.crop((0, 0, 450, 75)).resize((900, 150), Image.Resampling.NEAREST)
        preview.paste(enlarged.convert("RGB"), (726, top + 14))
    preview_path = REPORT / "三处问题句_最终补丁字库回读.png"
    preview.save(preview_path)
    result = {
        "passed": True, "release": str(package), "release_sha256": sha(package.read_bytes()),
        "baseline_sha256": sha(BASELINE.read_bytes()), "runtime_files": runtime_count,
        "changed_scripts": len(changed_files), "changed_fields": len(actual_changes),
        "unchanged_runtime_files": unchanged_count, "body_fields_scanned": statements,
        "instructions_compared": instruction_count, "seek_targets_compared": branch_count,
        "all_remaining_visible_body_characters_double_byte_compatible": True,
        "packaged_native_function_cases": native_checks, "font_glyph_checks": glyph_checks,
        "three_screenshot_records_verified": [row[0] for row in native_previews],
        "preview": str(preview_path), "preview_sha256": sha(preview_path.read_bytes()),
        "installed_game_matches_baseline": True, "game_directory_modified": False,
        "runtime_tested": False,
    }
    (REPORT / "最终ZIP独立核验.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key not in ("packaged_native_function_cases", "font_glyph_checks")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

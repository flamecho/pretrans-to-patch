from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

import build_static as resource


ROOT = Path(__file__).resolve().parent
DEFAULT_BUILD = ROOT / "build_release_light_full_20261202"
DEFAULT_OLD_BUILD = ROOT / "build_release_fixed_20261202"
DEFAULT_OUTPUT = ROOT / "audit_font_uniform_20261202"
SENTENCE = "请为主人公决定昵称。"
CELL_WIDTH = 22
CELL_HEIGHT = 21
GLYPH_BYTES = 231
GLYPH_COUNT = 8836


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_mapping(path: Path) -> dict:
    result = read_json(path)
    for char, entry in result.items():
        assert len(char) == 1
        assert len(entry) == 3
        assert entry[2] == resource.glyph_index_pair(*entry[:2])
        assert 0 <= entry[2] < GLYPH_COUNT
    assert len({tuple(entry[:2]) for entry in result.values()}) == len(result)
    assert len({entry[2] for entry in result.values()}) == len(result)
    return result


def glyph_payload(font: bytes, entry) -> bytes:
    index = entry[2]
    return font[index * GLYPH_BYTES : (index + 1) * GLYPH_BYTES]


def unpack(payload: bytes) -> np.ndarray:
    raw = np.frombuffer(payload, dtype=np.uint8)
    pixels = np.empty(raw.size * 2, dtype=np.uint8)
    pixels[0::2] = raw & 15
    pixels[1::2] = raw >> 4
    return pixels.reshape(CELL_HEIGHT, CELL_WIDTH)


def game_palette(elf: bytes) -> np.ndarray:
    alpha = elf[0xBE5D4 + 0x100 : 0xBE5D4 + 0x110]
    fill = elf[0xBE5E4 + 0x100 : 0xBE5E4 + 0x110]
    assert list(alpha) == [0, 4, 7, 10, 13, 12, 14, 15, 16, 6, 8, 10, 11, 12, 14, 16]
    assert list(fill) == [0] * 9 + list(range(10, 17))
    palette = np.zeros((16, 4), dtype=np.uint8)
    for index in range(16):
        palette[index, :3] = fill[index] * 255 // 16
        palette[index, 3] = alpha[index] * 255 // 16
    return palette


def render_sentence(
    font: bytes, mapping: dict, palette: np.ndarray, sentence: str
) -> Image.Image:
    image = Image.new("RGBA", (len(sentence) * CELL_WIDTH, CELL_HEIGHT))
    for index, char in enumerate(sentence):
        pixels = unpack(glyph_payload(font, mapping[char]))
        tile = Image.fromarray(palette[pixels])
        image.alpha_composite(tile, (index * CELL_WIDTH, 0))
    return image


def preview(
    output: Path,
    old_font: bytes,
    old_mapping: dict,
    new_font: bytes,
    new_mapping: dict,
    palette: np.ndarray,
    font_hash: str,
) -> dict:
    old = render_sentence(old_font, old_mapping, palette, SENTENCE)
    new = render_sentence(new_font, new_mapping, palette, SENTENCE)
    old_native = output / "同句_旧版_原字格.png"
    new_native = output / "同句_新版_原字格.png"
    old.save(old_native)
    new.save(new_native)
    width = max(880, len(SENTENCE) * CELL_WIDTH * 3 + 88)
    sheet = Image.new("RGB", (width, 405), "#eef0f3")
    draw = ImageDraw.Draw(sheet)
    heading = ImageFont.truetype("INPUT_PATH", 22)
    label = ImageFont.truetype("INPUT_PATH", 16)
    small = ImageFont.truetype("INPUT_PATH", 12)
    draw.text((24, 14), "同一句提示：旧版与统一 Light 字库对比", font=heading, fill="#202634")
    draw.text(
        (25, 50),
        "下面的中文逐字解码自实际 FONT0.IMG；未使用系统字体重新排字。",
        font=small,
        fill="#4d5666",
    )
    for title, image, top in (
        ("旧版：只替换 CP932 缺字，保留的原字形与 Light 混用", old, 80),
        ("新版：所有已映射字位统一为霞鹜文楷 Light", new, 220),
    ):
        draw.rounded_rectangle((16, top - 6, width - 16, top + 128), radius=9, fill="#ffffff")
        draw.text((28, top + 2), title, font=label, fill="#303848")
        draw.text((28, top + 34), "原字格 1×", font=small, fill="#677080")
        sheet.paste(image, (120, top + 32), image)
        draw.text((28, top + 70), "像素放大 3×", font=small, fill="#677080")
        scaled = image.resize(
            (image.width * 3, image.height * 3), Image.Resampling.NEAREST
        )
        sheet.paste(scaled, (120, top + 61), scaled)
    draw.text(
        (24, 365),
        f"字格 22×21，采用游戏自身 16 色调色与透明度；字体文件 SHA-256：{font_hash[:24]}…",
        font=small,
        fill="#4d5666",
    )
    combined = output / "同句_旧版与统一Light_实际字库对比.png"
    sheet.save(combined)
    return {
        "sentence": SENTENCE,
        "old_native_grid": str(old_native),
        "new_native_grid": str(new_native),
        "comparison_image": str(combined),
        "render_source": "actual FONT0.IMG glyph bytes through the game's palette",
        "sentence_character_count": len(SENTENCE),
        "native_sentence_size": list(old.size),
        "comparison_scale": [1, 3],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, default=DEFAULT_BUILD)
    parser.add_argument("--old-build", type=Path, default=DEFAULT_OLD_BUILD)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    build = args.build.resolve()
    old_build = args.old_build.resolve()
    output = args.output.resolve()
    # A completed build report proves the main builder has finished writing.
    build_report = read_json(build / "build_report.json")
    new_mapping = load_mapping(build / "glyph_map.json")
    old_mapping = load_mapping(old_build / "glyph_map.json")
    new_font = (build / "FONT0.IMG").read_bytes()
    old_font = (old_build / "FONT0.IMG").read_bytes()
    original_font = (ROOT / "FONT0.IMG").read_bytes()
    assert len(new_mapping) == 4228, len(new_mapping)
    assert len(new_font) == len(old_font) == len(original_font) == GLYPH_COUNT * GLYPH_BYTES
    assert digest(new_font) == build_report["resources"]["FONT0.IMG"]["sha256"]
    assert build_report["all_mapped_glyphs_baked_light"] == len(new_mapping)
    selected_font = resource.FONT_PATH.read_bytes()
    selected_font_hash = digest(selected_font)
    assert selected_font_hash == build_report["font_source_sha256"]
    with TTFont(str(resource.FONT_PATH)) as ttf:
        coverage = ttf.getBestCmap()
        missing = [char for char in new_mapping if ord(char) not in coverage]
        assert not missing, missing
        family_names = [
            entry.toUnicode()
            for entry in ttf["name"].names
            if entry.nameID in (1, 2, 16, 17)
        ]

    glyph_checks = []
    started = time.monotonic()
    for number, (char, entry) in enumerate(new_mapping.items(), 1):
        expected = resource.bake(char)
        actual = glyph_payload(new_font, entry)
        assert len(expected) == GLYPH_BYTES
        assert actual == expected, f"Mapped glyph does not match Light bake: {char} / {entry}"
        try:
            char.encode("cp932")
            native_cp932 = True
        except UnicodeEncodeError:
            native_cp932 = False
        glyph_checks.append(
            {
                "character": char,
                "unicode": f"U+{ord(char):04X}",
                "pair": bytes(entry[:2]).hex(),
                "index": entry[2],
                "native_cp932_character": native_cp932,
                "has_selected_ttf_glyph": True,
                "actual_sha256": digest(actual),
                "expected_light_sha256": digest(expected),
                "matches": True,
            }
        )
        if number % 500 == 0 or number == len(new_mapping):
            print(
                f"Light glyph comparison: {number}/{len(new_mapping)}, "
                f"{time.monotonic() - started:.1f}s",
                flush=True,
            )
    mapped_indices = {entry[2] for entry in new_mapping.values()}
    unused_indices = []
    for index in range(GLYPH_COUNT):
        if index in mapped_indices:
            continue
        start = index * GLYPH_BYTES
        end = start + GLYPH_BYTES
        assert new_font[start:end] == original_font[start:end], (
            "An unmapped original glyph changed",
            index,
        )
        unused_indices.append(index)
    original_elf = (ROOT / "EBOOT.ELF").read_bytes()
    ascii_payload = original_elf[0xBDB00:0xBDBBE]
    assert len(ascii_payload) == 95 * 2
    ascii_checks = []
    for index in range(95):
        pair = ascii_payload[index * 2 : index * 2 + 2]
        character = pair.decode("cp932")
        entry = new_mapping[character]
        assert bytes(entry[:2]) == pair
        ascii_checks.append(
            {
                "ascii": chr(index + 0x20),
                "ascii_code": index + 0x20,
                "mapped_character": character,
                "pair": pair.hex(),
                "glyph_index": entry[2],
                "included_in_unified_light_glyphs": True,
            }
        )
    assert set(SENTENCE) <= old_mapping.keys()
    assert set(SENTENCE) <= new_mapping.keys()
    palette = game_palette(original_elf)
    output.mkdir(exist_ok=True)
    previews = preview(
        output, old_font, old_mapping, new_font, new_mapping, palette, selected_font_hash
    )
    old_sentence = []
    for char in SENTENCE:
        old_entry = old_mapping[char]
        new_entry = new_mapping[char]
        old_payload = glyph_payload(old_font, old_entry)
        new_payload = glyph_payload(new_font, new_entry)
        old_sentence.append(
            {
                "character": char,
                "old_pair": bytes(old_entry[:2]).hex(),
                "new_pair": bytes(new_entry[:2]).hex(),
                "old_glyph_matches_original_font_at_its_index": old_payload
                == glyph_payload(original_font, old_entry),
                "old_glyph_equals_new_light_glyph": old_payload == new_payload,
                "new_glyph_matches_light": True,
            }
        )
    report = {
        "date": "2026-12-02",
        "build": str(build),
        "old_build": str(old_build),
        "selected_font": str(resource.FONT_PATH),
        "selected_font_sha256": selected_font_hash,
        "selected_font_family_names": sorted(set(family_names)),
        "baker_source": str(ROOT / "build_static.py"),
        "baker_source_sha256": digest((ROOT / "build_static.py").read_bytes()),
        "original_font_sha256": digest(original_font),
        "old_font_sha256": digest(old_font),
        "new_font_sha256": digest(new_font),
        "font_bytes": len(new_font),
        "glyph_slots": GLYPH_COUNT,
        "mapped_characters": len(new_mapping),
        "mapped_glyphs_compared_to_current_light_bake": len(glyph_checks),
        "mapped_glyphs_matching": len(glyph_checks),
        "native_cp932_characters_now_baked_light": sum(
            item["native_cp932_character"] for item in glyph_checks
        ),
        "non_cp932_characters_baked_light": sum(
            not item["native_cp932_character"] for item in glyph_checks
        ),
        "selected_ttf_missing_characters": missing,
        "unmapped_glyph_slots_checked_unchanged": len(unused_indices),
        "unmapped_glyph_indices": unused_indices,
        "ascii_conversion_entries_checked": len(ascii_checks),
        "all_ascii_target_glyphs_in_unified_map": True,
        "ascii_conversion_table_file_offset": "0xBDB00",
        "ascii_conversion_table_end_exclusive": "0xBDBBE",
        "all_ascii_uses_same_font0_after_conversion": True,
        "palette_source_virtual_addresses": ["0xBE5D4", "0xBE5E4"],
        "preview": previews,
        "sentence_glyph_comparison": old_sentence,
        "errors": 0,
        "runtime_scope": "This report verifies font bytes and previews; runtime testing is tracked separately.",
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
    write_json(output / "glyph_light_comparisons.json", glyph_checks)
    write_json(output / "ascii_font0_map.json", ascii_checks)
    write_json(output / "font_uniform_verification.json", report)
    print(
        json.dumps(
            {
                "mapped_light_glyphs_verified": len(glyph_checks),
                "unmapped_original_glyphs_unchanged": len(unused_indices),
                "ascii_entries_verified": len(ascii_checks),
                "selected_ttf_missing_characters": len(missing),
                "errors": 0,
                "verification_report": str(output / "font_uniform_verification.json"),
                "comparison_image": previews["comparison_image"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()

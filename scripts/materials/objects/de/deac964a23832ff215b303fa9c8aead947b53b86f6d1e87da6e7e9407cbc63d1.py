"""Fix single-byte visible characters only in the supplied PC patch's MES body fields."""
import hashlib
import json
import re
import struct
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mes_format import parse, encode as shift_encode
from native_consumer import NativeConsumer

WORK = Path(__file__).resolve().parents[1]
BASELINE = Path(r"INPUT_PATH]雅恋 ～MIYAKO～ 月詠の夢[20261203].zip")
EXPECTED_BASELINE = "bad09f6e3205889ca66ab88b07f25fc066661aaccb925f747bc81d6cef63f9db"
GAME = Path(r"INPUT_PATH]雅恋～MIYAKO～月詠の夢")
REPORT = Path(r"INPUT_PATH")
OUTPUT = BASELINE.parent / "雅恋～MIYAKO～月詠の夢 PC 简体中文补丁 v1.5_引号修复_20261209.zip"
DISPLAY_OPS = {0x4C, 0x4D, 0x4E}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class Codec:
    def __init__(self):
        table = json.loads((WORK / "analysis/charset.json").read_text(encoding="utf-8"))
        self.mapping = {c: bytes.fromhex(h) for c, h in table["mapping"].items()}
        # Already baked native fullwidth S, not a newly assigned proxy or font edit.
        assert table["glyphs"]["8272"] == "Ｓ"
        self.mapping["Ｓ"] = bytes.fromhex("8272")
        self.inverse = {raw: c for c, raw in self.mapping.items()}
        assert len(self.inverse) == len(self.mapping)

    def decode(self, raw):
        result, position = [], 0
        while position < len(raw):
            first = raw[position]
            count = 2 if 0x81 <= first <= 0x9F or 0xE0 <= first <= 0xEF else 1
            code = raw[position:position + count]
            result.append(self.inverse[code])
            position += count
        return "".join(result)

    def encode(self, text):
        return b"".join(self.mapping[c] for c in text)


def unshift(raw):
    return bytes((value + 0x20) & 255 for value in raw)


def corrected_text(text):
    count = text.count('"')
    if count:
        opening = True
        characters = []
        for index, character in enumerate(text):
            if character == '"':
                if count == 1 and not text[index + 1:].strip():
                    character = "”"  # Preserve an existing standalone trailing quote.
                else:
                    character = "“" if opening else "”"
                    opening = not opening
            characters.append(character)
        text = "".join(characters)
    text = text.replace("S", "Ｓ").replace(":", "：")
    # Five duplicated lines ended on an opening quote. Keep line count and indent.
    text = re.sub("“\n([　 ]*)", lambda match: "\n" + match[1] + "“", text)
    return text


def compatible_text(text):
    remaining = re.sub(r"\$n|@[snml]", "", text).replace("\n", "").replace("\r", "")
    assert all(ord(c) >= 128 for c in remaining), repr(text)


def inverse_text(text):
    return text.translate(str.maketrans({"“": '"', "”": '"', "Ｓ": "S", "：": ":"}))


def canonical_wording(text):
    # Leading fullwidth spaces belong to the existing line layout. Moving an
    # opening quote across a soft break keeps those indents on their own line.
    return re.sub(r"\n[　 ]*", "", inverse_text(text))


def rebuild(source, replacements):
    layout = parse(source)
    code = bytearray(source[layout["header_size"]:layout["header_size"] + 2])
    new_positions = {}
    for index, record in enumerate(layout["records"]):
        new_positions[record["position"]] = len(code)
        if index in replacements:
            assert record["op"] in DISPLAY_OPS
            code.append(record["op"])
            code.extend(replacements[index])
            code.append(0)
        else:
            code.extend(source[record["offset"]:record["offset"] + record["size"]])
    code.extend(layout["tail"])
    header = bytearray(source[:layout["header_size"]])
    for index, old in enumerate(layout["offsets"]):
        struct.pack_into("<I", header, 4 + index * 4, new_positions[old])
    return bytes(header + code)


def verify_pair(original, candidate, changes):
    old, new = parse(original), parse(candidate)
    assert len(old["records"]) == len(new["records"])
    old_indices = {row["position"]: index for index, row in enumerate(old["records"])}
    new_indices = {row["position"]: index for index, row in enumerate(new["records"])}
    assert [old_indices[offset] for offset in old["offsets"]] == [new_indices[offset] for offset in new["offsets"]]
    assert old["tail"] == new["tail"]
    for index, (before, after) in enumerate(zip(old["records"], new["records"])):
        assert before["op"] == after["op"] and before["arg"] == after["arg"]
        if index not in changes:
            assert original[before["offset"]:before["offset"] + before["size"]] == candidate[after["offset"]:after["offset"] + after["size"]]
    reverse = {index: old["records"][index]["raw"] for index in changes}
    assert rebuild(candidate, reverse) == original, "inverse reconstruction must recover every input byte"


def build():
    assert sha(BASELINE.read_bytes()) == EXPECTED_BASELINE
    assert not OUTPUT.exists(), "never overwrite a release"
    codec = Codec()
    REPORT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(BASELINE) as archive:
        assert archive.testzip() is None
        files = {info.filename: archive.read(info) for info in archive.infolist() if not info.is_dir()}
    runtime_files = {name: data for name, data in files.items() if name.startswith("补丁/")}
    assert len(runtime_files) == 330
    for name, data in runtime_files.items():
        actual = GAME / name[len("补丁/"):]
        assert actual.is_file() and actual.read_bytes() == data, str(actual)
    native = NativeConsumer(files["补丁/MIYAKO_TSUKIYOMI.exe"])
    entries, file_audits, native_checks = [], [], []
    counts = Counter()
    changed_members = {}
    for name, data in runtime_files.items():
        if not name.lower().endswith(".mes"):
            continue
        layout = parse(data)
        replacements = {}
        for index, record in enumerate(layout["records"]):
            if record["op"] not in DISPLAY_OPS:
                continue
            counts["body_fields_scanned"] += 1
            text = codec.decode(unshift(record["raw"]))
            fixed = corrected_text(text)
            compatible_text(fixed)
            if fixed == text:
                continue
            assert canonical_wording(fixed) == canonical_wording(text), (name, index)
            assert fixed.count("\n") == text.count("\n")
            assert re.findall(r"(?:^|\n)([　 ]*)", fixed) == re.findall(r"(?:^|\n)([　 ]*)", text)
            assert fixed.count("$n") == text.count("$n")
            assert re.findall(r"@[snml]", fixed) == re.findall(r"@[snml]", text)
            before_bytes, after_bytes = unshift(record["raw"]), codec.encode(fixed)
            replacements[index] = shift_encode(after_bytes)
            controls = re.findall(r"\$n|@[snml]", fixed)
            assert not controls, "changed-field native fixture expects no name/font macros"
            trace = native.render(after_bytes)
            emitted = b"".join(bytes.fromhex(glyph["glyph"]) for glyph in trace["glyphs"])
            assert emitted == after_bytes.replace(b"\n", b""), (name, index)
            assert trace["consumed_bytes"] == len(after_bytes)
            assert max((glyph["x"] + 24 for glyph in trace["glyphs"]), default=0) <= 27 * 24
            negative = native.render(before_bytes)
            old_emitted = b"".join(bytes.fromhex(glyph["glyph"]) for glyph in negative["glyphs"])
            assert (old_emitted != before_bytes.replace(b"\n", b"") or
                    negative["consumed_bytes"] != len(before_bytes)), (name, index, "negative control did not reproduce corruption")
            row = {"member": name, "record_index": index, "original_field": record["field"],
                   "opcode": record["op"], "before": text, "after": fixed,
                   "before_raw_sha256": sha(record["raw"]),
                   "after_raw_sha256": sha(replacements[index]),
                   "quotes_replaced": text.count('"'), "colons_replaced": text.count(":"),
                   "letters_fullwidth": text.count("S"),
                   "line_count": fixed.count("\n") + 1,
                   "opening_quote_moved_over_existing_break": '“\n' not in fixed and '"\n' in text}
            entries.append(row)
            native_checks.append({"member": name, "record_index": index,
                                  "baseline_failed_byte_alignment": True,
                                  "baseline": negative, "candidate": trace})
            counts["quotes"] += text.count('"')
            counts["colons"] += text.count(":")
            counts["letters"] += text.count("S")
        if replacements:
            candidate = rebuild(data, replacements)
            verify_pair(data, candidate, replacements)
            check = parse(candidate)
            for index, replacement in replacements.items():
                assert check["records"][index]["raw"] == replacement
            files[name] = candidate
            target = WORK / "build" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(candidate)
            changed_members[name] = candidate
            file_audits.append({"path": name, "before_sha256": sha(data), "sha256": sha(candidate),
                                "before_size": len(data), "size": len(candidate),
                                "changed_fields": len(replacements), "instructions": len(layout["records"]),
                                "seek_targets": len(layout["offsets"]), "inverse_byte_exact": True,
                                "non_display_instructions_unchanged": True})
    assert len(entries) == 52 and len(changed_members) == 34
    assert (counts["quotes"], counts["colons"], counts["letters"]) == (81, 11, 2)
    save(WORK / "analysis/changes.json", entries)
    save(WORK / "analysis/mes_structural_checks.json", file_audits)
    save(WORK / "analysis/native_function_checks.json", native_checks)
    instructions = r"""雅恋 ～MIYAKO～ 月詠の夢 PC 简体中文补丁 v1.5（引号乱码修复）
构建日期：2026-12-09

适用：本次提供的 [PC-JP]雅恋 ～MIYAKO～ 月詠の夢[20261203].zip 所对应的 PC 游戏。
这是完整覆盖补丁，保留当前字库、字号、程序和字体插件。

修复：正文中的半角双引号使原生双字节绘制错位，出现假名、杂字或跳过换行。
已修复39条带引号的对白（81个引号）；同时修复同一原因的11条半角冒号和2条字母S。
总计52条正文、34个MES脚本。引号改成“”，冒号改成：，S改成Ｓ。
5处行末开引号移至下一行文字前，保留原有行数。其余措辞、姓名变量、页界和语音引用保持。

安装：
1. 关闭游戏。备份游戏目录下 AdvData\MES 文件夹，备份放在游戏目录外。
2. 把本压缩包“补丁”文件夹内的全部内容，复制到 MIYAKO_TSUKIYOMI.exe 所在目录并覆盖。
   也可仅覆盖其中34个发生修改的MES；准确名单见“引号修复清单.json”。
3. 不要把“说明.txt”、清单和“许可证”文件夹放进游戏运行目录。
4. 从主菜单重新载入存档或重进场景，再检查此前三张截图中的对白。
   若某个即时存档保留了旧对白缓冲，可退回上一段后重进该句。

恢复：关闭游戏，将步骤1备份的 AdvData\MES 还原；其余文件在本版与提供的旧补丁一致。

验证：完整ZIP回读、MES跳转表/指令结构、逆向还原及52组原生CPU函数负反例对照通过。
CPU检查仅执行原生字形追加函数，无Windows游戏或图形运行；runtime_tested: false。
未启动游戏，实际场景、载入存档与声音仍请复测。译文沿用现有补丁，未作全量重新校对。
"""
    files["说明.txt"] = instructions.encode("utf-8-sig")
    files["引号修复清单.json"] = (json.dumps({"files": file_audits, "changes": entries}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    manifest = {
        "title": "雅恋～MIYAKO～月詠の夢", "version": "1.5", "platform": "native PC",
        "created_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "baseline": {"path": str(BASELINE), "sha256": EXPECTED_BASELINE},
        "runtime_tested": False, "deployment": "manual overlay: contents of 补丁/ into game root",
        "runtime_files": 330, "changed_runtime_files": 34, "changed_body_fields": 52,
        "counts": dict(counts), "native_function_cases": len(native_checks),
        "unchanged_runtime_files": len(runtime_files) - len(changed_members),
        "protected": "executable, DLL, six IMG fonts, private font, names and all unrelated resources byte-identical",
        "files": [{"path": name, "size": len(raw), "sha256": sha(raw)} for name, raw in sorted(files.items())],
    }
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with zipfile.ZipFile(OUTPUT, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            archive.writestr(name, raw)
    with zipfile.ZipFile(OUTPUT) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == len(files)
        for name, raw in files.items():
            assert archive.read(name) == raw
        # Reread the final bytes, proving structure and entire-resource inverse again.
        with zipfile.ZipFile(BASELINE) as baseline:
            for name in changed_members:
                changes = {row["record_index"] for row in entries if row["member"] == name}
                verify_pair(baseline.read(name), archive.read(name), changes)
            for name in runtime_files.keys() - changed_members.keys():
                assert archive.read(name) == baseline.read(name)
    result = {"path": str(OUTPUT), "sha256": sha(OUTPUT.read_bytes()), "bytes": OUTPUT.stat().st_size,
              "passed": True, "zip_files": len(files), "runtime_files": 330,
              "changed_scripts": len(changed_members), "changed_fields": len(entries),
              "counts": dict(counts), "native_cases": len(native_checks),
              "unchanged_runtime_files": 296, "installed_game_modified": False, "runtime_tested": False}
    OUTPUT.with_suffix(".zip.sha256").write_text(result["sha256"] + "  " + OUTPUT.name + "\n", encoding="utf-8")
    save(WORK / "analysis/release.json", result)
    for source in (WORK / "analysis").glob("*.json"):
        if source.name not in ("baseline_texts.json", "charset.json"):
            (REPORT / source.name).write_bytes(source.read_bytes())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build()

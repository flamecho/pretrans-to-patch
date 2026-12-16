"""Repair the six native FNT allocations; reproduce the old overwrite first."""

from __future__ import annotations

import json
from pathlib import Path
import struct
import subprocess

from hyakki_intake import WORK, REPORT, progress, save_json, sha256
from hyakki_native_cpu import NativeCPU
from hyakki_build_executable import SIGN, DECRYPT
import hyakki_font_preview as codec
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0,
    UC_MIPS_REG_V0, UC_MIPS_REG_PC, UC_MIPS_REG_RA,
)


ROOT = WORK / "build_v0_1_3"
SOURCE_ELF = WORK / "build/translated_EBOOT.elf"
TABLE = 0x150FA8
OLD_CAPACITIES = (491520, 563200, 512000, 819200, 1536000, 8192)
FONT_ROOT = WORK / "build_v0_1_2/font_members"


def read_json(path):
    return json.loads(Path(path).read_text("utf-8"))


def handle_for(name):
    if name == "font11.fnt":
        return 0
    if name == "font12.fnt":
        return 1
    return {11: 2, 14: 3, 21: 4, 28: 5}[int(name[4:-5])]


class RelocatedCPU(NativeCPU):
    """Map LOADs/BSS and actual A0 section relocations before isolated calls."""

    def __init__(self, elf, base):
        super().__init__(b"")
        self.base = base
        phoff = struct.unpack_from("<I", elf, 28)[0]
        phsize, phnum = struct.unpack_from("<HH", elf, 42)
        headers = [struct.unpack_from("<8I", elf, phoff + i * phsize) for i in range(phnum)]
        bases = [base + h[2] if h[0] == 1 else None for h in headers]
        for h, address in zip(headers, bases):
            if h[0] == 1:
                self.uc.mem_write(address, bytes(h[5]))
                self.uc.mem_write(address, elf[h[1]:h[1] + h[4]])
        shoff = struct.unpack_from("<I", elf, 32)[0]
        shsize, shnum = struct.unpack_from("<HH", elf, 46)
        self.relocation_count = 0
        for n in range(shnum):
            sec = struct.unpack_from("<10I", elf, shoff + n * shsize)
            if sec[1] != 0x700000A0:
                continue
            records = [struct.unpack_from("<II", elf, p) for p in range(sec[4], sec[4] + sec[5], 8)]
            words = [self.word(bases[info >> 8 & 255] + off) for off, info in records]
            for i, ((off, info), old) in enumerate(zip(records, words)):
                kind = info & 255
                at = bases[info >> 8 & 255] + off
                target = bases[info >> 16 & 255]
                if kind == 2:
                    new = old + target
                elif kind == 4:
                    new = (old & 0xFC000000) | (((old & 0x3FFFFFF) + (target >> 2)) & 0x3FFFFFF)
                elif kind == 5:
                    j = next(j for j in range(i + 1, len(records)) if records[j][1] & 255 in (1, 6))
                    low = words[j] & 65535
                    low = low - 65536 if low >= 32768 else low
                    value = ((old & 65535) << 16) + low + target
                    new = (old & 0xFFFF0000) | (((value + 0x8000) >> 16) & 65535)
                elif kind in (1, 6):
                    new = (old & 0xFFFF0000) | ((old + target) & 65535)
                elif kind in (0, 7):
                    continue
                else:
                    raise AssertionError((kind, hex(at)))
                self.write_word(at, new)
                self.relocation_count += 1
        for address in (0x1D5E8, 0x1D63C, 0x1D69C, 0x6E114, 0x6E148, 0x6E200,
                        0x6E25C, 0x6E294, 0x6E2C8, 0x6E30C, 0x6E330, 0x6E478, 0x1E6C8):
            self.uc.hook_add(UC_HOOK_CODE,
                             lambda uc, at, size, user: self.stub(uc, at - self.base, size, user),
                             begin=base + address, end=base + address)

    def call(self, address, *arguments, **kwargs):
        return super().call(self.base + address, *arguments, **kwargs)


def load_sequence(elf, fonts, base, expect_safe):
    cpu = RelocatedCPU(elf, base)
    manager = cpu.alloc(0x100)
    cpu.call(0x564EC, manager)
    capacities = struct.unpack_from("<6I", elf, 0xC0 + TABLE)
    buffers = [cpu.word(manager + 0x4C + i * 4) for i in range(6)]
    assert all(b - a == cap for a, b, cap in zip(buffers, buffers[1:], capacities))
    cpu.write_word(base + 0x14FF08, cpu.alloc(0x1800))
    current = {}
    copies = []

    def resource(uc, address, size, user):
        name = cpu.read_c(uc.reg_read(UC_MIPS_REG_A2)).decode("ascii").lower()
        dest = uc.reg_read(UC_MIPS_REG_A3)
        length_pointer = uc.reg_read(UC_MIPS_REG_T0)
        blob = fonts[name]
        handle = handle_for(name)
        assert dest == buffers[handle]
        if expect_safe:
            assert len(blob) <= capacities[handle]
        uc.mem_write(dest, blob)
        cpu.write_word(length_pointer, len(blob))
        current[handle] = (name, blob)
        copies.append({"name": name, "handle": handle, "capacity": capacities[handle],
                       "bytes": len(blob), "overflow": max(0, len(blob) - capacities[handle])})
        uc.reg_write(UC_MIPS_REG_V0, dest)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))

    cpu.uc.hook_add(UC_HOOK_CODE, resource, begin=base + 0x3EC04, end=base + 0x3EC04)
    for i in (0, 1, 2, 3):
        cpu.call(0x3D8A8, manager, i)
    before = bytes(cpu.uc.mem_read(buffers[3], len(fonts["font14a.fnt"])))
    assert before == fonts["font14a.fnt"]
    cpu.call(0x3D8A8, manager, 4)
    after = bytes(cpu.uc.mem_read(buffers[3], len(before)))
    before_glyph = codec.read_fnt(before)["glyphs"][ord("食")]
    after_glyph = codec.read_fnt(after)["glyphs"][ord("食")]
    overwrite = {"font14a_before_next_load_sha256": sha256(before),
                 "font14a_after_next_load_sha256": sha256(after),
                 "different_bytes": sum(a != b for a, b in zip(before, after)),
                 "food_bitmap_offset": before_glyph["offset"],
                 "food_bitmap_before_sha256": sha256(before_glyph["payload"]),
                 "food_bitmap_after_sha256": sha256(after_glyph["payload"])}
    assert (before == after) == expect_safe
    assert (before_glyph["payload"] == after_glyph["payload"]) == expect_safe
    cpu.call(0x3D8A8, manager, 5)
    checked = []
    if expect_safe:
        for face in range(4):
            if face:
                for handle in range(2, 6):
                    cpu.call(0x3D74C, manager, handle)
                cpu.write_word(manager + 0x48, face)
                for handle in range(2, 6):
                    cpu.call(0x3D8A8, manager, handle)
            for handle, (name, blob) in current.items():
                actual = bytes(cpu.uc.mem_read(buffers[handle], len(blob)))
                assert actual == blob, (face, name, "resource overwritten")
                parsed = codec.read_fnt(actual)
                engine = cpu.word(manager)
                obj = cpu.word(engine + 0x21000 + handle * 4)
                assert cpu.word(obj + 8) == buffers[handle]
                for cp, glyph in parsed["glyphs"].items():
                    pointer = cpu.call(0x1177C, obj, cp)
                    assert bytes(cpu.uc.mem_read(pointer, 10)) == glyph["record"]
                checked.append({"face": face, "handle": handle, "name": name,
                                "sha256": sha256(actual), "native_lookups": len(parsed["glyphs"])})
    return {"base": hex(base), "relocation_records": cpu.relocation_count,
            "native_constructor": "0x564EC -> 0x3D6A0", "native_loader": "0x3D8A8 -> 0x122D0",
            "stubs": "Allocator/libc; 0x3EC04 supplies verified already-decompressed FNT bytes at the caller's actual preallocated address.",
            "capacities": list(capacities), "resource_copies": copies,
            "overwrite_check": overwrite, "all_faces_and_glyph_lookups": checked,
            "runtime_tested": False}


def main():
    ROOT.mkdir(exist_ok=True)
    old = SOURCE_ELF.read_bytes()
    assert sha256(old) == "b789cd68d804497201928012675e18742e5d245be3209f0a1ff38af29d2ea5c4"
    assert struct.unpack_from("<6I", old, 0xC0 + TABLE) == OLD_CAPACITIES
    fonts = {p.name: p.read_bytes() for p in FONT_ROOT.glob("*/*.fnt")}
    assert len(fonts) == 18
    capacities = list(OLD_CAPACITIES)
    inventory = []
    for name, blob in sorted(fonts.items()):
        handle = handle_for(name)
        capacities[handle] = max(capacities[handle], (len(blob) + 31) & -32)
        inventory.append({"name": name, "handle": handle, "bytes": len(blob),
                          "sha256": sha256(blob), "old_capacity": OLD_CAPACITIES[handle],
                          "old_overflow_bytes": max(0, len(blob) - OLD_CAPACITIES[handle])})
    new = bytearray(old)
    struct.pack_into("<6I", new, 0xC0 + TABLE, *capacities)
    allowed = set(range(0xC0 + TABLE, 0xC0 + TABLE + 24))
    assert all(i in allowed for i, (a, b) in enumerate(zip(old, new)) if a != b)
    target_elf = ROOT / "translated_EBOOT.v0.1.3.elf"
    if target_elf.exists():
        assert target_elf.read_bytes() == new
    else:
        target_elf.write_bytes(new)
    negative = load_sequence(old, fonts, 0x100000, False)
    progress("原生连续加载负例复现：旧容量下加载21px字库会覆盖14px尾部，食字位图改变；开始验证扩大容量后的四样式全字形读取。")
    positives = []
    for base in (0x100000, 0x108000):
        positives.append(load_sequence(bytes(new), fonts, base, True))
        progress(f"修复后的字库分配/加载在基址{base:#x}通过：18字库四样式连续加载、缓冲区完整字节及全部原生字形索引均一致。")
    target = ROOT / "replacements/PSP_GAME/SYSDIR/EBOOT.BIN"
    target.parent.mkdir(parents=True, exist_ok=True)
    assert sha256(SIGN.read_bytes()) == "ca4363badc9474523813e3a7768164920a094adfc9ba78a5d34ca0121cbc5a18"
    if not target.exists():
        result = subprocess.run([str(SIGN), str(WORK / "game_code/SYSDIR_EBOOT.BIN"), str(target_elf), str(target)],
                                capture_output=True, check=True)
        (ROOT / "eboot_sign.log").write_bytes(result.stdout + result.stderr)
    decoded = ROOT / "signed_eboot_readback.elf"
    if not decoded.exists():
        subprocess.run([str(DECRYPT), "-o", str(decoded), str(target)], capture_output=True, check=True)
    assert decoded.read_bytes() == new
    signed, retail = target.read_bytes(), (WORK / "game_code/SYSDIR_EBOOT.BIN").read_bytes()
    assert len(signed) == len(retail) and signed[:0x80] == retail[:0x80] and signed[0xD0:0xD4] == retail[0xD0:0xD4]
    output = {"status": "PASS", "version": "0.1.3", "source_elf_sha256": sha256(old),
              "target_elf_sha256": sha256(new), "target_eboot_sha256": sha256(signed),
              "table_va": hex(TABLE), "old_capacities": list(OLD_CAPACITIES), "new_capacities": capacities,
              "additional_heap_bytes": sum(capacities) - sum(OLD_CAPACITIES),
              "fonts": inventory, "negative_control": negative, "relocated_positive_controls": positives,
              "only_six_capacity_values_changed": True, "elf_headers_code_and_relocations_preserved": True,
              "independent_signed_container_readback_exact": True, "fonts_rerasterized": False,
              "runtime_tested": False, "game_or_emulator_launched": False}
    save_json(ROOT / "font_capacity_proof_v0.1.3.json", output)
    save_json(REPORT / "font_capacity_proof_v0.1.3.json", output)
    print(json.dumps({k: output[k] for k in ("status", "new_capacities", "additional_heap_bytes", "target_eboot_sha256")}, indent=2))


if __name__ == "__main__":
    main()

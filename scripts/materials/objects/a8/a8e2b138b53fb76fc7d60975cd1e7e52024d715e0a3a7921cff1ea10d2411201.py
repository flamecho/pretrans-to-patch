"""Strict isolated CPU probe for the native literal-pool initialization defect."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import zipfile

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN
import lz4.block
from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
from unicorn import arm64_const as registers


ROOT = Path(r"INPUT_PATH")
WORK = ROOT / "hardware_startup_audit_2026-12-05"
PACKAGE = Path(r"INPUT_PATH")
SOURCE = ROOT / "reports/extraction_reaudit/main"
HELPER = 0x55FDF0
CAVE = 0x53DE800
CAVE_END = 0x53DF000
POOL_START, POOL_END = 0x6B63458, 0x6B64698
GUARD = POOL_END - 8
LOAD_SITE = 0x1D00E98
IPS_MEMBER = "atmosphere/exefs_patches/sins-of-kaleido-zh-cn/AEF1FB44A4223FBA3CC364199CE3AA67.ips"
METADATA_MEMBER = "atmosphere/contents/010090802801A000/romfs/Data/Managed/Metadata/global-metadata.dat"
KS = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def align(value, alignment=0x1000):
    return (value + alignment - 1) & -alignment


def parse_patch(data):
    assert data[:5] == b"IPS32"
    records, cursor = [], 5
    while data[cursor:cursor + 4] != b"EEOF":
        offset, size = struct.unpack_from(">IH", data, cursor)
        cursor += 6
        assert size and cursor + size <= len(data)
        records.append((offset - 0x100, data[cursor:cursor + size]))
        cursor += size
    assert cursor + 4 == len(data)
    return records


def apply_patch(image, records):
    patched = bytearray(image)
    for offset, data in records:
        assert 0 <= offset <= len(patched) - len(data)
        patched[offset:offset + len(data)] = data
    return patched


def original_image():
    raw = SOURCE.read_bytes()
    assert sha(raw) == "996d0db5520970108648dfd12177b6b10366e5f1d73388a58f6cf0c3b526e477"
    image = bytearray()
    for index, offset in enumerate((0x10, 0x20, 0x30)):
        file_offset, memory_offset, size = struct.unpack_from("<III", raw, offset)
        packed_size = struct.unpack_from("<I", raw, 0x60 + index * 4)[0]
        part = lz4.block.decompress(raw[file_offset:file_offset + packed_size], uncompressed_size=size)
        if len(image) < memory_offset + size:
            image.extend(bytes(memory_offset + size - len(image)))
        image[memory_offset:memory_offset + size] = part
    return raw, image


def relocation_targets(image):
    mod0 = struct.unpack_from("<I", image, 4)[0]
    assert image[mod0:mod0 + 4] == b"MOD0"
    dynamic = mod0 + struct.unpack_from("<i", image, mod0 + 4)[0]
    tags = {}
    for offset in range(dynamic, len(image), 16):
        tag, value = struct.unpack_from("<qQ", image, offset)
        if not tag:
            break
        tags[tag] = value
    targets, cursor = [], 0
    for offset in range(tags[36], tags[36] + tags[35], 8):
        encoded = struct.unpack_from("<Q", image, offset)[0]
        if encoded & 1:
            targets.extend(cursor + bit * 8 for bit in range(63) if (encoded >> (bit + 1)) & 1)
            cursor += 63 * 8
        else:
            targets.append(encoded)
            cursor = encoded + 8
    relative = []
    for start, size in [(tags[7], tags[8]), (tags[23], tags[2])]:
        for offset in range(start, start + size, 24):
            target, info, addend = struct.unpack_from("<QQq", image, offset)
            if (info & 0xFFFFFFFF) == 1027:
                relative.append((target, addend))
    return targets, relative


def assemble_fix(image):
    gate = json.loads((WORK / "literal_pool_reference_gate.json").read_text(encoding="utf-8"))
    assert gate["guard"] == GUARD and not gate["guard_referenced"]
    assert GUARD not in gate["addresses"]
    assert not any(image[CAVE:CAVE_END])
    assert image[GUARD:GUARD + 8] == bytes(8)
    original_instruction = bytes(image[HELPER:HELPER + 4])
    assert original_instruction == bytes.fromhex("fd7bbfa9")
    assembly = f"""
        adrp x9, {GUARD & ~0xFFF:#x}
        add x9, x9, {GUARD & 0xFFF:#x}
        ldar x10, [x9]
        cmp x10, #1
        b.eq original_entry
        stp x29, x30, [sp, #-64]!
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        str x0, [sp, #48]
        mov x29, sp
        mov x19, x9
        mrs x22, tpidrro_el0
    retry:
        ldar x9, [x19]
        cmp x9, #1
        b.eq original_after_restore
        cmp x9, x22
        b.eq original_after_restore
        cbnz x9, wait_owner
        ldaxr x9, [x19]
        cbnz x9, clear_retry
        stlxr w10, x22, [x19]
        cbnz w10, retry
        ldr x0, [sp, #48]
        bl original_entry
        str x0, [sp, #56]
        adrp x20, {POOL_START & ~0xFFF:#x}
        add x20, x20, {POOL_START & 0xFFF:#x}
        adrp x21, {GUARD & ~0xFFF:#x}
        add x21, x21, {GUARD & 0xFFF:#x}
    next_literal:
        ldr x9, [x20]
        tbz x9, #0, advance_literal
        mov x0, x20
        bl original_entry
    advance_literal:
        add x20, x20, #8
        cmp x20, x21
        b.lo next_literal
        mov x9, #1
        stlr x9, [x19]
        ldr x0, [sp, #56]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret
    clear_retry:
        clrex
        b retry
    wait_owner:
        yield
        b retry
    original_after_restore:
        ldr x0, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
    original_entry:
        stp x29, x30, [sp, #-16]!
        b {HELPER + 4:#x}
    """
    machine, count = KS.asm(assembly, addr=CAVE)
    code = bytes(machine)
    branch = bytes(KS.asm(f"b {CAVE:#x}", addr=HELPER)[0])
    assert len(branch) == 4 and CAVE + len(code) < CAVE_END
    fixed = bytearray(image)
    fixed[HELPER:HELPER + 4] = branch
    fixed[CAVE:CAVE + len(code)] = code
    (WORK / "literal_initializer_hook.S").write_text(assembly, encoding="utf-8")
    disassembler = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    (WORK / "literal_initializer_hook_disassembly.txt").write_text("\n".join(f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in disassembler.disasm(code, CAVE)) + "\n", encoding="utf-8")
    return fixed, code, branch, count


class Probe:
    def __init__(self, raw_nso, source, image, metadata, base=0x7100000000):
        self.base, self.metadata = base, metadata
        self.meta_base, self.cache_base = 0x8100000000, 0x8200000000
        self.heap_base, self.stack_base = 0x8300000000, 0x8400000000
        self.tls, self.stop = 0x8500000000, 0x8600000000
        self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        module = bytearray(image)
        relr, rela = relocation_targets(source)
        for target in relr:
            value = struct.unpack_from("<Q", module, target)[0]
            struct.pack_into("<Q", module, target, value + base)
        for target, addend in rela:
            struct.pack_into("<Q", module, target, addend + base)
        module_size = align(len(module) + struct.unpack_from("<I", raw_nso, 0x3C)[0])
        self.mu.mem_map(base, module_size)
        self.mu.mem_write(base, bytes(module))
        self.mu.mem_protect(base, CAVE_END, UC_PROT_READ | UC_PROT_EXEC)
        ro_start, ro_size = struct.unpack_from("<II", raw_nso, 0x24)
        self.mu.mem_protect(base + ro_start, align(ro_size), UC_PROT_READ)
        self.mu.mem_map(self.meta_base, align(len(metadata)))
        self.mu.mem_write(self.meta_base, metadata)
        header = struct.unpack_from("<8I", metadata)
        self.offsets = struct.unpack_from(f"<{header[4]}I", metadata, header[2])
        self.literal_data = header[5]
        self.literal_count = header[7]
        self.mu.mem_map(self.cache_base, align(self.literal_count * 8))
        self.mu.mem_map(self.heap_base, 16 * 1024 * 1024)
        self.mu.mem_map(self.stack_base, 1024 * 1024)
        self.mu.mem_map(self.stop, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        self.mu.mem_write(base + 0x73BBA88, struct.pack("<QQ", self.meta_base, self.meta_base))
        self.mu.mem_write(base + 0x73BBAB0, struct.pack("<Q", self.cache_base))
        self.mu.reg_write(registers.UC_ARM64_REG_TPIDRRO_EL0, self.tls)
        self.objects, self.calls, self.heap_offset = {}, [], 0x1000
        self.mu.hook_add(UC_HOOK_CODE, self.new_string, begin=base + 0x5A21A4, end=base + 0x5A21A4)
        self.mu.hook_add(UC_HOOK_CODE, self.write_barrier, begin=base + 0x5619A0, end=base + 0x5619A0)

    def qword(self, offset):
        return struct.unpack("<Q", self.mu.mem_read(self.base + offset, 8))[0]

    def text(self, index):
        assert 0 <= index < self.literal_count
        return self.metadata[self.literal_data + self.offsets[index]:self.literal_data + self.offsets[index + 1]].decode("utf-8")

    def new_string(self, mu, address, size, user_data):
        source = mu.reg_read(registers.UC_ARM64_REG_X0)
        length = mu.reg_read(registers.UC_ARM64_REG_W1)
        text = bytes(mu.mem_read(source, length)).decode("utf-8")
        encoded = text.encode("utf-16-le")
        pointer = self.heap_base + self.heap_offset
        content = struct.pack("<QQI", self.heap_base, 0, len(encoded) // 2) + encoded + b"\0\0"
        self.heap_offset += align(len(content), 8)
        mu.mem_write(pointer, content)
        self.objects[pointer] = text
        self.calls.append(text)
        mu.reg_write(registers.UC_ARM64_REG_X0, pointer)
        mu.reg_write(registers.UC_ARM64_REG_PC, mu.reg_read(registers.UC_ARM64_REG_X30))

    def write_barrier(self, mu, address, size, user_data):
        mu.reg_write(registers.UC_ARM64_REG_PC, mu.reg_read(registers.UC_ARM64_REG_X30))

    def initialize(self, slot):
        expected = {index: 0x5050000000000000 + index * 16 for index in range(19, 30)}
        for index, value in expected.items():
            self.mu.reg_write(getattr(registers, f"UC_ARM64_REG_X{index}"), value)
        stack = self.stack_base + 1024 * 1024 - 0x100
        self.mu.reg_write(registers.UC_ARM64_REG_SP, stack)
        self.mu.reg_write(registers.UC_ARM64_REG_X0, self.base + slot)
        self.mu.reg_write(registers.UC_ARM64_REG_X30, self.stop)
        self.mu.emu_start(self.base + HELPER, self.stop, count=2_000_000)
        assert self.mu.reg_read(registers.UC_ARM64_REG_PC) == self.stop
        assert self.mu.reg_read(registers.UC_ARM64_REG_SP) == stack
        for index, value in expected.items():
            assert self.mu.reg_read(getattr(registers, f"UC_ARM64_REG_X{index}")) == value, f"Callee-saved register x{index} changed"
        return self.mu.reg_read(registers.UC_ARM64_REG_X0)

    def load_actual_callsite(self):
        self.mu.reg_write(registers.UC_ARM64_REG_X8, self.base + 0x6F02000)
        self.mu.emu_start(self.base + LOAD_SITE, self.base + LOAD_SITE + 8, count=2)
        return self.mu.reg_read(registers.UC_ARM64_REG_X1)


def encode_overlay(records, additions):
    by_address = {}
    for address, data in records + additions:
        for index, value in enumerate(data):
            require_address = address + index
            assert require_address not in by_address or by_address[require_address] == value
            by_address[require_address] = value
    result = bytearray(b"IPS32")
    addresses = sorted(by_address)
    index = 0
    while index < len(addresses):
        start = addresses[index]
        values = bytearray([by_address[start]])
        index += 1
        while index < len(addresses) and addresses[index] == start + len(values) and len(values) < 65535:
            values.append(by_address[addresses[index]])
            index += 1
        result.extend(struct.pack(">IH", start + 0x100, len(values)))
        result.extend(values)
    result.extend(b"EEOF")
    return bytes(result)


def main():
    raw, source = original_image()
    with zipfile.ZipFile(PACKAGE) as package:
        old_ips = package.read(IPS_MEMBER)
        metadata = package.read(METADATA_MEMBER)
    assert sha(old_ips) == "eacc656b4cb83919de7af74cdcc3d81ea439368ac4528b719292ce5e12903806"
    records = parse_patch(old_ips)
    broken = apply_patch(source, records)
    slots = [(address, struct.unpack_from("<Q", broken, address)[0]) for address in range(POOL_START, GUARD, 8) if struct.unpack_from("<Q", broken, address)[0]]
    assert len(slots) == 474 and all(value & 1 and value >> 29 == 5 for _, value in slots)
    source_load = struct.unpack_from("<I", source, LOAD_SITE)[0]
    original_got = 0x6F02000 + ((source_load >> 10) & 4095) * 8
    original_slot = struct.unpack_from("<Q", source, original_got)[0]
    negative = Probe(raw, source, broken, metadata)
    original_token = negative.qword(original_slot)
    original_result = negative.initialize(original_slot)
    assert original_result in negative.objects
    negative.mu.mem_write(negative.base + LOAD_SITE, bytes(source[LOAD_SITE:LOAD_SITE + 8]))
    assert negative.load_actual_callsite() == original_result
    negative.mu.mem_write(negative.base + LOAD_SITE, bytes(broken[LOAD_SITE:LOAD_SITE + 8]))
    faulty_pointer = negative.load_actual_callsite()
    assert faulty_pointer & 1 and faulty_pointer >> 29 == 5
    try:
        negative.mu.mem_read(faulty_pointer, 1)
    except UcError:
        pass
    else:
        raise AssertionError("Negative control did not produce an unmapped token pointer")
    del negative
    fixed, code, branch, instruction_count = assemble_fix(broken)
    tests = [{"case": "original_initializer_and_original_load", "status": "PASS"}, {"case": "old_patch_negative_control", "status": "REPRODUCED_UNMAPPED_TOKEN_POINTER", "value": hex(faulty_pointer), "native_load_pc": hex(LOAD_SITE)}]
    for base in [0x7100000000, 0x7500000000]:
        probe = Probe(raw, source, fixed, metadata, base)
        original_pointer = probe.initialize(original_slot)
        assert original_pointer in probe.objects
        assert probe.qword(GUARD) == 1
        for address, token in slots:
            pointer = probe.qword(address)
            assert pointer in probe.objects and not pointer & 1
            assert probe.objects[pointer] == probe.text((token & 0x1FFFFFFF) >> 1)
        actual = probe.load_actual_callsite()
        assert actual in probe.objects and actual != faulty_pointer
        calls = len(probe.calls)
        assert probe.initialize(original_slot) == original_pointer
        assert len(probe.calls) == calls
        probe.mu.reg_write(registers.UC_ARM64_REG_TPIDRRO_EL0, probe.tls + 0x1000)
        assert probe.initialize(original_slot) == original_pointer
        assert probe.qword(GUARD) == 1
        tests.append({"case": "cold_init_all_474_slots_warm_repeat_and_second_thread", "load_base": hex(base), "status": "PASS", "resolved_pool_slots": len(slots), "string_allocation_stub_calls": calls, "callee_saved_registers_and_stack_preserved": True})
        # Simulate a nested initializer on the owner thread: it must resolve its own argument without recursively claiming the bulk pool.
        probe.mu.mem_write(base + GUARD, struct.pack("<Q", probe.tls + 0x1000))
        assert probe.initialize(original_slot) == original_pointer
        assert probe.qword(GUARD) == probe.tls + 0x1000
        tests.append({"case": "owner_thread_reentrant_initializer", "load_base": hex(base), "status": "PASS"})
        # A waiting thread sees the owner complete; the preinitialized pool stands in for the owner's completed work.
        probe.mu.mem_write(base + GUARD, struct.pack("<Q", probe.tls + 0x2000))
        count = [0]
        def release_owner(mu, address, size, user_data):
            count[0] += 1
            if count[0] == 8:
                mu.mem_write(base + GUARD, struct.pack("<Q", 1))
        yield_pc = next(instruction.address for instruction in Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm(code, CAVE) if instruction.mnemonic == "yield")
        hook = probe.mu.hook_add(UC_HOOK_CODE, release_owner, begin=base + yield_pc, end=base + yield_pc)
        assert probe.initialize(original_slot) == original_pointer
        assert probe.qword(GUARD) == 1
        assert count[0] == 8
        probe.mu.hook_del(hook)
        tests.append({"case": "different_owner_wait_until_release", "load_base": hex(base), "status": "PASS"})
        del probe
    new_ips = encode_overlay(records, [(HELPER, branch), (CAVE, code)])
    assert apply_patch(source, parse_patch(new_ips)) == fixed
    assert fixed[:HELPER] == broken[:HELPER]
    assert fixed[HELPER + 4:CAVE] == broken[HELPER + 4:CAVE]
    assert fixed[CAVE + len(code):] == broken[CAVE + len(code):]
    (WORK / "candidate_literal_initialization_fix.ips").write_bytes(new_ips)
    report = {
        "status": "PASS", "runtime_tested": False,
        "test_kind": "Isolated strict AArch64 CPU execution, not a game/emulator boot",
        "executed_native_code": ["Original metadata initializer at 0x55fdf0 -> 0x5da35c -> 0x5bbb60", "Original string-kind dispatch, UTF-8 table offsets, atomic cache and token replacement", "Actual patched array literal load at 0x1d00e98", "New initialization wrapper with acquire/release owner guard"],
        "stubbed_external_work": ["String allocation at 0x5a21a4: decode exact native-supplied UTF-8 and allocate a mapped UTF-16 Il2CppString-shaped object", "GC write barrier at 0x5619a0: no-op; allocator/collector integration is not tested"],
        "negative_control": "The real old initializer resolves the original slot, but the old patched load still returns an uninitialized 0xA... token instead of a mapped string pointer.",
        "tests": tests,
        "nonzero_literal_pool_slots": len(slots),
        "guard": hex(GUARD), "guard_initially_zero_and_not_a_recorded_literal_load": True,
        "hook_entry": hex(HELPER), "hook_bytes": len(branch),
        "code_cave": {"start": hex(CAVE), "size": len(code), "end_limit": hex(CAVE_END), "contract": "Zero padding inside the page-aligned RX text mapping, ending before original rodata. NSO headers and sizes remain unchanged."},
        "old_ips_sha256": sha(old_ips), "candidate_ips_sha256": sha(new_ips),
        "candidate_ips_bytes": len(new_ips), "candidate_record_count": len(parse_patch(new_ips)),
        "old_mapped_sha256": sha(broken), "candidate_mapped_sha256": sha(fixed),
        "allowed_changes_only": True, "all_existing_runtime_literal_tokens_and_selectors_preserved": True,
        "assembly_instruction_count": instruction_count,
        "source_original_token": hex(original_token),
        "remaining_limits": ["Actual Switch crash report and installed Build ID were not supplied.", "No Switch/game/emulator startup was tested.", "Texture memory growth and other target-specific runtime behavior remain separate possible issues."],
    }
    (WORK / "literal_initialization_cpu_probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ["executed_native_code", "stubbed_external_work"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

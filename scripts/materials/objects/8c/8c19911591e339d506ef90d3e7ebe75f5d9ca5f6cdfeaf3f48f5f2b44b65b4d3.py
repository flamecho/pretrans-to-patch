"""Two small title-specific hooks: retain native voice routing, select display copy."""

from pathlib import Path
import json
import struct
import zipfile

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN

from probe_and_fix_literal_initialization_20261205 import (
    original_image, parse_patch, apply_patch, encode_overlay, sha,
)

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "nameplate_voice_revision_20261205"
BASELINE = Path(r"INPUT_PATH")
IPS_MEMBER = "atmosphere/exefs_patches/sins-of-kaleido-zh-cn/AEF1FB44A4223FBA3CC364199CE3AA67.ips"
COUNT_SITE, COUNT_CAVE = 0x217E9D8, 0x53DEA00
DISPLAY_SITE, DISPLAY_CAVE = 0x217E6B4, 0x53DEB00


def build():
    raw, source = original_image()
    with zipfile.ZipFile(BASELINE) as archive:
        old_ips = archive.read(IPS_MEMBER)
    assert sha(old_ips) == "3d2cb21148e60cbd09dd2662da702818931020e8341f1c00f8bda3a32cc449a8"
    records = parse_patch(old_ips)
    baseline = apply_patch(source, records)
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    count_assembly = f"""
        cbz x8, legacy
        ldr w9, [x8, #0x18]
        cmp w9, #6
        b.ne legacy
        ldr x9, [x8, #0x38]
        cbz x9, legacy
        ldr w10, [x9, #0x10]
        cmp w10, #4
        b.ne legacy
        ldr x9, [x9, #0x14]
        movz x10, #0x7e
        movk x10, #0x4b, lsl #16
        movk x10, #0x56, lsl #32
        movk x10, #0x32, lsl #48
        cmp x9, x10
        b.ne legacy
        mov w9, #2
        cmp w9, #2
        b {COUNT_SITE + 4:#x}
    legacy:
        cmp w23, #2
        b {COUNT_SITE + 4:#x}
    """
    # x20 is the CMsg instance at this proven site. All original voice and
    # character-ID work finishes before this display-only hook runs.
    display_assembly = f"""
        stp x29, x30, [sp, #-96]!
        stp x0, x1, [sp, #16]
        stp x2, x3, [sp, #32]
        stp x4, x5, [sp, #48]
        stp x6, x7, [sp, #64]
        mov x29, sp
        ldr x8, [x20, #0x98]
        cbz x8, finish
        ldr w9, [x8, #0x18]
        cmp w9, #6
        b.ne finish
        ldr x9, [x8, #0x38]
        cbz x9, finish
        ldr w10, [x9, #0x10]
        cmp w10, #4
        b.ne finish
        ldr x9, [x9, #0x14]
        movz x10, #0x7e
        movk x10, #0x4b, lsl #16
        movk x10, #0x56, lsl #32
        movk x10, #0x32, lsl #48
        cmp x9, x10
        b.eq localized
        movk x10, #0x33, lsl #48
        cmp x9, x10
        b.ne finish
    localized:
        mov x0, xzr
        bl 0x2126f40
        ldr x8, [x20, #0x98]
        tbz w0, #0, custom
        ldr x1, [x8, #0x40]
        b assign
    custom:
        ldr x1, [x8, #0x48]
    assign:
        cbz x1, finish
        str x1, [x20, #0xb0]
        add x0, x20, #0xb0
        bl 0x55fd30
    finish:
        ldp x6, x7, [sp, #64]
        ldp x4, x5, [sp, #48]
        ldp x2, x3, [sp, #32]
        ldp x0, x1, [sp, #16]
        ldp x29, x30, [sp], #96
        adrp x8, 0x6f56000
        b {DISPLAY_SITE + 4:#x}
    """
    additions, spans, hooks = [], [], []
    for name, site, cave, assembly, original in [
        ("original_field_count", COUNT_SITE, COUNT_CAVE, count_assembly, "cmp w23, #2"),
        ("localized_display_only", DISPLAY_SITE, DISPLAY_CAVE, display_assembly, "adrp x8, 0x6f56000"),
    ]:
        expected = bytes(ks.asm(original, addr=site)[0])
        assert baseline[site:site + 4] == expected
        code = bytes(ks.asm(assembly, addr=cave)[0])
        assert cave + len(code) < (DISPLAY_CAVE if cave == COUNT_CAVE else 0x53DF000)
        assert not any(baseline[cave:cave + len(code)])
        branch = bytes(ks.asm(f"b {cave:#x}", addr=site)[0])
        assert len(branch) == 4
        additions += [(site, branch), (cave, code)]
        spans += [(site, site + 4), (cave, cave + len(code))]
        (WORK / f"{name}_hook.S").write_text(assembly, encoding="utf-8")
        disasm = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        (WORK / f"{name}_hook_disassembly.txt").write_text("\n".join(f"{i.address:#x}: {i.mnemonic} {i.op_str}" for i in disasm.disasm(code, cave)) + "\n", encoding="utf-8")
        hooks.append({"name": name, "site": site, "cave": cave, "bytes": len(code), "expected_original": expected.hex()})
    new_ips = encode_overlay(records, additions)
    candidate = apply_patch(source, parse_patch(new_ips))
    changed = [index for index, (left, right) in enumerate(zip(baseline, candidate)) if left != right]
    assert all(any(start <= index < end for start, end in spans) for index in changed)
    assert baseline[0x53DE800:0x53DE8D4] == candidate[0x53DE800:0x53DE8D4]
    assert baseline[0x55FDF0:0x55FDF4] == candidate[0x55FDF0:0x55FDF4]
    assert baseline[0x6B63458:0x6B64698] == candidate[0x6B63458:0x6B64698]
    (WORK / "voice_route_candidate.ips").write_bytes(new_ips)
    report = {"status": "BUILT_PENDING_CPU_CHECK", "hooks": hooks, "baseline_ips_sha256": sha(old_ips), "candidate_ips_sha256": sha(new_ips),
              "candidate_mapped_sha256": sha(candidate), "changed_bytes": len(changed), "startup_fix_preserved": True,
              "original_voice_parser_and_playback_code_preserved": True, "runtime_tested": False}
    (WORK / "voice_native_build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return raw, source, baseline, candidate, report


if __name__ == "__main__":
    print(json.dumps(build()[-1], indent=2))

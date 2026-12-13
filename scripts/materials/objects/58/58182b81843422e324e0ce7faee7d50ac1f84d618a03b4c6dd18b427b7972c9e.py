"""Two small title-specific hooks: retain native voice routing, select display copy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from pathlib import Path
import json
import struct
import zipfile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN
from probe_and_fix_literal_initialization_20261205 import original_image, parse_patch, apply_patch, encode_overlay, sha
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'nameplate_voice_revision_20261205'
BASELINE = Path(_ptp_config.value('input_c3ae8a666d'))
IPS_MEMBER = 'atmosphere/exefs_patches/sins-of-kaleido-zh-cn/AEF1FB44A4223FBA3CC364199CE3AA67.ips'
COUNT_SITE, COUNT_CAVE = (35121624, 87943680)
DISPLAY_SITE, DISPLAY_CAVE = (35120820, 87943936)

def build():
    raw, source = original_image()
    with zipfile.ZipFile(BASELINE) as archive:
        old_ips = archive.read(IPS_MEMBER)
    assert sha(old_ips) == '3d2cb21148e60cbd09dd2662da702818931020e8341f1c00f8bda3a32cc449a8'
    records = parse_patch(old_ips)
    baseline = apply_patch(source, records)
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    count_assembly = f'\n        cbz x8, legacy\n        ldr w9, [x8, #0x18]\n        cmp w9, #6\n        b.ne legacy\n        ldr x9, [x8, #0x38]\n        cbz x9, legacy\n        ldr w10, [x9, #0x10]\n        cmp w10, #4\n        b.ne legacy\n        ldr x9, [x9, #0x14]\n        movz x10, #0x7e\n        movk x10, #0x4b, lsl #16\n        movk x10, #0x56, lsl #32\n        movk x10, #0x32, lsl #48\n        cmp x9, x10\n        b.ne legacy\n        mov w9, #2\n        cmp w9, #2\n        b {COUNT_SITE + 4:#x}\n    legacy:\n        cmp w23, #2\n        b {COUNT_SITE + 4:#x}\n    '
    display_assembly = f'\n        stp x29, x30, [sp, #-96]!\n        stp x0, x1, [sp, #16]\n        stp x2, x3, [sp, #32]\n        stp x4, x5, [sp, #48]\n        stp x6, x7, [sp, #64]\n        mov x29, sp\n        ldr x8, [x20, #0x98]\n        cbz x8, finish\n        ldr w9, [x8, #0x18]\n        cmp w9, #6\n        b.ne finish\n        ldr x9, [x8, #0x38]\n        cbz x9, finish\n        ldr w10, [x9, #0x10]\n        cmp w10, #4\n        b.ne finish\n        ldr x9, [x9, #0x14]\n        movz x10, #0x7e\n        movk x10, #0x4b, lsl #16\n        movk x10, #0x56, lsl #32\n        movk x10, #0x32, lsl #48\n        cmp x9, x10\n        b.eq localized\n        movk x10, #0x33, lsl #48\n        cmp x9, x10\n        b.ne finish\n    localized:\n        mov x0, xzr\n        bl 0x2126f40\n        ldr x8, [x20, #0x98]\n        tbz w0, #0, custom\n        ldr x1, [x8, #0x40]\n        b assign\n    custom:\n        ldr x1, [x8, #0x48]\n    assign:\n        cbz x1, finish\n        str x1, [x20, #0xb0]\n        add x0, x20, #0xb0\n        bl 0x55fd30\n    finish:\n        ldp x6, x7, [sp, #64]\n        ldp x4, x5, [sp, #48]\n        ldp x2, x3, [sp, #32]\n        ldp x0, x1, [sp, #16]\n        ldp x29, x30, [sp], #96\n        adrp x8, 0x6f56000\n        b {DISPLAY_SITE + 4:#x}\n    '
    additions, spans, hooks = ([], [], [])
    for name, site, cave, assembly, original in [('original_field_count', COUNT_SITE, COUNT_CAVE, count_assembly, 'cmp w23, #2'), ('localized_display_only', DISPLAY_SITE, DISPLAY_CAVE, display_assembly, 'adrp x8, 0x6f56000')]:
        expected = bytes(ks.asm(original, addr=site)[0])
        assert baseline[site:site + 4] == expected
        code = bytes(ks.asm(assembly, addr=cave)[0])
        assert cave + len(code) < (DISPLAY_CAVE if cave == COUNT_CAVE else 87945216)
        assert not any(baseline[cave:cave + len(code)])
        branch = bytes(ks.asm(f'b {cave:#x}', addr=site)[0])
        assert len(branch) == 4
        additions += [(site, branch), (cave, code)]
        spans += [(site, site + 4), (cave, cave + len(code))]
        (WORK / f'{name}_hook.S').write_text(assembly, encoding='utf-8')
        disasm = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        (WORK / f'{name}_hook_disassembly.txt').write_text('\n'.join((f'{i.address:#x}: {i.mnemonic} {i.op_str}' for i in disasm.disasm(code, cave))) + '\n', encoding='utf-8')
        hooks.append({'name': name, 'site': site, 'cave': cave, 'bytes': len(code), 'expected_original': expected.hex()})
    new_ips = encode_overlay(records, additions)
    candidate = apply_patch(source, parse_patch(new_ips))
    changed = [index for index, (left, right) in enumerate(zip(baseline, candidate)) if left != right]
    assert all((any((start <= index < end for start, end in spans)) for index in changed))
    assert baseline[87943168:87943380] == candidate[87943168:87943380]
    assert baseline[5635568:5635572] == candidate[5635568:5635572]
    assert baseline[112604248:112608920] == candidate[112604248:112608920]
    (WORK / 'voice_route_candidate.ips').write_bytes(new_ips)
    report = {'status': 'BUILT_PENDING_CPU_CHECK', 'hooks': hooks, 'baseline_ips_sha256': sha(old_ips), 'candidate_ips_sha256': sha(new_ips), 'candidate_mapped_sha256': sha(candidate), 'changed_bytes': len(changed), 'startup_fix_preserved': True, 'original_voice_parser_and_playback_code_preserved': True, 'runtime_tested': False}
    (WORK / 'voice_native_build.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return (raw, source, baseline, candidate, report)
if __name__ == '__main__':
    print(json.dumps(build()[-1], indent=2))

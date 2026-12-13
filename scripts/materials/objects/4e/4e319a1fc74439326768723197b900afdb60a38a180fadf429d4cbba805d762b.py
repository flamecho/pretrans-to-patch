"""Title/build-locked v0.3.11 resource and IPS build; never touches a live install."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a9df80ea8b as _ptp_config
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile
import zlib
from native_choices import WORK, BASE, SNAPSHOT, load_native, image_tools
from inspect_choices import ASSETS, read_script
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
import spookyhash
ROOT = WORK.parent
STAGE = WORK / 'v0.3.11'
ROMFS = 'atmosphere/contents/010090802801A000/romfs/'
CAT = ROMFS + 'Data/StreamingAssets/aa/catalog.bin'
META = image_tools.METADATA_MEMBER
IPS = image_tools.IPS_MEMBER
MARK = '\ue000'
CHOICE_CAVE = 87944192
SITES = (35183616, 35179168)
LOG_SITE = 35108904
BASE_SHA = '4fdf11eaf3cb087899e1bd8b0689a985a611170bc387df98402c07b39ecd05b9'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(text):
    print(text, flush=True)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_d580047c43')).open('a', encoding='utf-8') as f:
        f.write(f'\n- {stamp}《sins of KALEIDO NS》v0.3.11：{text}\n')

def put(member, data):
    path = STAGE / member
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path

def frozen_plan():
    rows = json.loads((WORK / 'choices.json').read_text('utf-8'))
    result = []
    for row in rows:
        if row['kind'] not in ('CSelectSet', 'CSelectSightSet'):
            continue
        old, current = (row['before']['Param']['value'], row['shipped']['Param']['value'])
        key, display = (old[0]['value'], current[0]['value'])
        assert re.fullmatch('[A-Za-z0-9_]+', key)
        assert key != display and MARK not in key + display and (',' not in key + display)
        assert display and (not display.startswith('@'))
        reverse = deepcopy(row['shipped'])
        reverse['Param']['value'][0]['value'] = key
        assert reverse == row['before'], (row['script'], row['rid'])
        result.append({'bundle': row['bundle'], 'script': row['script'], 'rid': row['rid'], 'line': row['before']['playbackSpot']['lineIndex'], 'kind': row['kind'], 'key': key, 'display': display, 'candidate': key + MARK + display})
    assert len(result) == 347
    assert sum((r['kind'] == 'CSelectSet' for r in result)) == 296
    assert len({r['bundle'] for r in result}) == 30
    return result

def native_build(original, baseline, old_ips):
    ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    assembly = f'\n        stp x29, x30, [sp, #-64]!\n        stp x19, x20, [sp, #16]\n        stp x0, x2, [sp, #32]\n        mov x29, sp\n        mov x19, x1\n        cbz x19, legacy\n        ldr w8, [x19, #0x10]\n        cmp w8, #3\n        b.lt legacy\n        mov w20, wzr\n        add x9, x19, #0x14\n    scan:\n        ldrh w10, [x9, x20, lsl #1]\n        cmp w10, #0xe000\n        b.eq found\n        add w20, w20, #1\n        cmp w20, w8\n        b.lo scan\n        b legacy\n    found:\n        cbz w20, legacy\n        sub w8, w8, #1\n        cmp w20, w8\n        b.hs legacy\n        mov x0, x19\n        mov w1, wzr\n        mov w2, w20\n        mov x3, xzr\n        bl 0x42a5940\n        mov x25, x0\n        mov x0, x19\n        add w1, w20, #1\n        mov x2, xzr\n        bl 0x42a8600\n        ldp x19, x20, [sp, #16]\n        ldp x29, x30, [sp], #64\n        ret\n    legacy:\n        ldp x0, x2, [sp, #32]\n        mov x1, x19\n        mov x3, xzr\n        ldp x19, x20, [sp, #16]\n        ldp x29, x30, [sp], #64\n        b 0x1cfefe0\n    '
    code = bytes(ks.asm(assembly, addr=CHOICE_CAVE)[0])
    assert struct.unpack_from('<II', (WORK / 'original/main').read_bytes(), 20) == (0, 87943096)
    assert CHOICE_CAVE + len(code) <= 87945216
    assert not any(baseline[CHOICE_CAVE:87945216])
    additions = [(CHOICE_CAVE, code)]
    for site in SITES:
        assert baseline[site:site + 4] == bytes(ks.asm('bl 0x1cfefe0', addr=site)[0])
        additions.append((site, bytes(ks.asm(f'bl {CHOICE_CAVE:#x}', addr=site)[0])))
    expected = bytes(ks.asm('ldr x20, [x19, #0x28]', addr=LOG_SITE)[0])
    assert baseline[LOG_SITE:LOG_SITE + 4] == expected
    additions.append((LOG_SITE, bytes(ks.asm('ldr x20, [x24, #0xb8]', addr=LOG_SITE)[0])))
    output = image_tools.encode_overlay(image_tools.parse_patch(old_ips), additions)
    fixed = image_tools.apply_patch(original, image_tools.parse_patch(output))
    spans = [(a, a + len(b)) for a, b in additions]
    changed = [i for i, (a, b) in enumerate(zip(baseline, fixed)) if a != b]
    assert all((any((lo <= i < hi for lo, hi in spans)) for i in changed))
    assert baseline[87943168:CHOICE_CAVE] == fixed[87943168:CHOICE_CAVE]
    assert baseline[112604248:112608920] == fixed[112604248:112608920]
    (STAGE / 'choice_display_hook.S').write_text(assembly, encoding='utf-8')
    (STAGE / 'native_patch_disassembly.txt').write_text('\n'.join((f'{i.address:08x}: {i.mnemonic} {i.op_str}' for a, b in additions for i in Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm(b, a))) + '\n', encoding='utf-8')
    put(IPS, output)
    return {'code_cave': hex(CHOICE_CAVE), 'hook_bytes': len(code), 'choice_callsites': [hex(a) for a in SITES], 'log_site': hex(LOG_SITE), 'changed_native_bytes': len(changed), 'ips_sha256': sha(output), 'mapped_image_sha256': sha(fixed), 'old_startup_and_voice_hooks_preserved': True, 'runtime_tested': False}

def main():
    STAGE.mkdir(parents=True, exist_ok=True)
    with BASE.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == BASE_SHA
    plan = frozen_plan()
    dump(STAGE / 'choice_plan.json', plan)
    grouped = defaultdict(list)
    for row in plan:
        grouped[row['bundle']].append(row)
    resources = []
    with zipfile.ZipFile(BASE) as archive:
        catalog = bytearray(archive.read(CAT))
        original_catalog = bytes(catalog)
        allowed_catalog = set()
        for name, rows in sorted(grouped.items()):
            before = archive.read(ASSETS + name)
            env, mono, tree = read_script(before)
            baseline_tree = deepcopy(tree)
            before_objects = {(o.assets_file.name, o.path_id): bytes(o.get_raw_data()) for o in env.objects}
            refs = {r['rid']: r for r in tree['references']['RefIds']}
            for row in rows:
                assert refs[row['rid']]['data']['Param']['value'][0]['value'] == row['display']
                refs[row['rid']]['data']['Param']['value'][0]['value'] = row['candidate']
            mono.save_typetree(tree)
            after = env.file.save(packer='original')
            path = put(ASSETS + name, after)
            backenv, backmono, backtree = read_script(after)
            backrefs = {r['rid']: r for r in backtree['references']['RefIds']}
            for row in rows:
                assert backrefs[row['rid']]['data']['Param']['value'][0]['value'] == row['candidate']
                backrefs[row['rid']]['data']['Param']['value'][0]['value'] = row['display']
            assert backtree == baseline_tree
            assert {(o.assets_file.name, o.path_id) for o in backenv.objects} == set(before_objects)
            for o in backenv.objects:
                if o.path_id != backmono.path_id or o.assets_file.name != backmono.assets_file.name:
                    assert bytes(o.get_raw_data()) == before_objects[o.assets_file.name, o.path_id]
            payload, inner = load_unityfs_payload(path)
            crc = zlib.crc32(payload) & 4294967295
            matches = find_bundle_records(catalog, name)
            assert len(matches) == 1
            for record in matches:
                for pos, value in [(record['crc_field_offset'], crc), (record['bundle_size_field_offset'], len(after))]:
                    struct.pack_into('<I', catalog, pos, value)
                    allowed_catalog.update(range(pos, pos + 4))
            resources.append({'bundle': name, 'choices': len(rows), 'baseline_sha256': sha(before), 'sha256': sha(after), 'bytes': len(after), 'unityfs_crc32': crc, 'other_object_bytes_unchanged': True, 'other_typetree_values_unchanged': True})
            if len(resources) % 5 == 0:
                progress(f'已重建并回读{len(resources)}/30个选项剧本包；只改选项首参数，其他对象与文字保持。')
        assert all((i in allowed_catalog for i, (a, b) in enumerate(zip(original_catalog, catalog)) if a != b))
        put(CAT, bytes(catalog))
        put(CAT.replace('catalog.bin', 'catalog.hash'), spookyhash.hash128(catalog).to_bytes(16, 'little').hex().encode('ascii'))
        raw, original, baseline = load_native()
        native = native_build(original, baseline, archive.read(IPS))
    report = {'status': 'BUILT_PENDING_NATIVE_CPU_AND_FINAL_ZIP_CHECK', 'version': '0.3.11', 'baseline_sha256': BASE_SHA, 'choice_count': len(plan), 'story_bundles': resources, 'native': native, 'catalog_changes_only_crc_and_size': True, 'runtime_tested': False}
    dump(STAGE / 'build_report.json', report)
    progress('资源与原生修复已构建；347个选项的中文和原编号分别保留，开始隔离CPU回归。')
if __name__ == '__main__':
    main()

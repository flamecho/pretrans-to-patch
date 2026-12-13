"""Reflow complete Beasts story messages through the title's native glyph placement."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
import struct
import zipfile
from build_ghp_native_wrap import branch, compile_scattered
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from repair_beasts_display import OUT as BASE, PREFIX, ROOT, TITLE, WORK, progress, save, sha
from stcm_typed_rewrite import rewrite_soft, verify_soft
VERSION = '0.2.4'
OUT = WORK / ('repair_v' + VERSION)
PREVIOUS = WORK / 'repair_v0.2.3'
EXEFS = 'atmosphere/exefs_patches/Beasts_zh_024/'
ARCHIVE = OUT / f'猛獣たちとお姫様 for Nintendo Switch_简体中文修复测试补丁_v{VERSION}.zip'
BUILD_ID = '83A298C6E57520BBB7347CF7BCFB449DDBF3A4E5000000000000000000000000'
MARK_START, MARK_CONTINUE = ('~BP~', '~BC~')
BODY, LOG, NOVEL = (272132, 254656, 162124)
BODY_DRAW, BODY_ANCHOR, LOG_DRAW = (269532, 269392, 256216)
NAME_DRAW, NAME_TRANSITION_DRAW = (273632, 274396)
HOOKS = {1021824: (3506701311, 'beasts_text_entry', False), 1019440: (4229631978, 'beasts_place_entry', False), BODY_ANCHOR: (3108587112, 'beasts_body_anchor', False), BODY_DRAW: (2550124357, 'beasts_draw_body', True), LOG_DRAW: (2550127686, 'beasts_draw_log', True), NAME_DRAW: (3171437184, 'beasts_center_name', True), NAME_TRANSITION_DRAW: (3171437152, 'beasts_center_name_transition', True)}
NATIVE = dict(native_text_set_continue=1021828, native_place_continue=1019444, native_decode=1334428, native_size=1337440, native_newline=1018384, native_line_start=1018112, body_return=BODY + 4, native_draw=219632, native_strlen=2276320, native_bounds=1015392, log_return=LOG + 4, native_body_anchor_continue=BODY_ANCHOR + 4)

def read(path):
    return json.loads(path.read_text('utf-8'))

def native_patch():
    dest = OUT / 'native'
    dest.mkdir(exist_ok=True)
    nso = (WORK / 'main').read_bytes()
    image = (WORK / 'main.flat').read_bytes()
    assert nso[64:96].hex().upper() == BUILD_ID
    code_size, = struct.unpack_from('<I', nso, 24)
    patches, symbols, units = compile_scattered(image, code_size, assembly=ROOT / 'tools/beasts_native_wrap.S', output=dest, native_symbols=NATIVE, globals_=tuple((symbol for _, symbol, _ in HOOKS.values())))
    for address, (old, symbol, link) in HOOKS.items():
        assert struct.unpack_from('<I', image, address)[0] == old
        patches.append((address, branch(address, symbols[symbol], link)))
    result = bytearray(image)
    output = bytearray(b'PATCH')
    previous_end = 0
    for address, data in sorted(patches):
        assert previous_end <= address < len(image)
        previous_end = address + len(data)
        output.extend((address + 256).to_bytes(3, 'big') + len(data).to_bytes(2, 'big') + data)
        result[address:previous_end] = data
    output.extend(b'EOF')
    ips = dest / (BUILD_ID + '.ips')
    ips.write_bytes(output)
    (dest / 'main.patched.flat').write_bytes(result)
    return (ips, dict(build_id=BUILD_ID, symbols=symbols, original_sha256=sha(image), patched_sha256=sha(result), helper_instructions=len(units), ips_sha256=sha(output), placement_entry='0xF8E30', setter='0xF9780', ordinary_frame=[32, 928], ordinary_crest_inset=32, body_before_trim='896 - max(0, exported text origin x; type 6 uses x - 14)', backlog_width_before_trim=896, backlog_width_source='0x3B7BC', width_trim='3 pre-tracking Chinese glyph advances plus 1 current Chinese glyph advance, each trim rounded up', fixed_advance_trim_count=4, ordinary_log_text_x=181, ordinary_log_card=[60, 860], ordinary_log_safe_right=844, ordinary_log_width_max=663, ordinary_log_card_source='0x3E724 / 0x3E740', ordinary_log_text_x_source='0x3E568 / 0x3E800', script_line_count_anchor=2, normal_tracking_minimum=2, fixed_advance_unchanged=True, body_y_offset_up_to=8, safe_bottom=536, ordinary_log_vertical_budget=122, name_anchor='midpoint of [nameplate origin + 64, origin + native panel width - 16]', name_position_hooks=[hex(NAME_DRAW), hex(NAME_TRANSITION_DRAW)], screen_width=960, viewport_path='0x41AC0 / 0x359F0'))

def source_markers(groups):
    by_file = defaultdict(dict)
    for group in groups:
        if group['kind'] != 'B':
            continue
        fills = by_file[group['archive'], group['file']]
        for version in group['versions']:
            for index, field in enumerate(version['fields']):
                marker = MARK_CONTINUE if index else MARK_START
                assert fills.setdefault(field, marker) == marker
    return by_file

def compile_story(base, groups, supplements):
    plans, exceptions = (defaultdict(dict), defaultdict(list))
    for row in supplements:
        if row['archive'].startswith('STORY_'):
            plans[row['archive'], row['file']][row['field']] = row['target']
    for row in read(WORK / 'targets/proof.json')['additions']:
        exceptions[row['archive'], row['file']].append(row)
    markers = source_markers(groups)
    edited = Counter()
    for section in ('STORY_01', 'STORY_02'):
        for file in (WORK / 'targets' / section).rglob('*.json'):
            key = (section, file.relative_to(WORK / 'targets' / section).as_posix().removesuffix('.json'))
            source_targets = {int(field): value for field, value in read(file).items()}
            assert not plans[key].keys() & source_targets.keys()
            plans[key].update(source_targets)
    archive_files = defaultdict(dict)
    for (section, file), previous in sorted(plans.items()):
        before = (WORK / 'scripts' / section / file).read_bytes()
        old_patched = (BASE / 'scripts' / section / file).read_bytes()
        extras = exceptions[section, file]
        rewritten = dict(previous)
        for field, marker in markers[section, file].items():
            if previous[field]:
                assert MARK_START not in previous[field] and MARK_CONTINUE not in previous[field]
                rewritten[field] = marker + previous[field]
                edited[section] += 1
        if rewritten != previous:
            changed, _ = rewrite_soft(before, rewritten, extras)
            actual, _ = verify_soft(before, changed, rewritten, extras)
            assert actual == rewritten
            target = OUT / 'scripts' / section / file
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(changed)
        else:
            target = BASE / 'scripts' / section / file
        if file == 'SCRIPT/800.DAT' and section == 'STORY_01':
            actual, _ = verify_soft(before, old_patched, previous, extras)
            assert actual == previous and rewritten[345604].startswith(MARK_START)
        archive_files[section + '.CPK'][file] = target
    return (archive_files, plans, markers, dict(edited))

def main():
    OUT.mkdir(exist_ok=True)
    assert not ARCHIVE.exists()
    base = read(PREVIOUS / 'independent_verification.json')
    assert base['version'] == '0.2.3' and base['status'] == 'independent_readback_pass'
    assert file_sha(Path(base['archive'])) == base['archive_sha256']
    ips, native = native_patch()
    progress(f'《猛獣たちとお姫様》v{VERSION}：名札在左侧闪现，已找到未居中的第二条绘制路径，正在构建并验证两条路径。')
    manifest = {EXEFS + ips.name: file_sha(ips)}
    manifest.update({name: digest for name, digest in base['payloads'].items() if name.startswith(PREFIX)})
    assert len(manifest) == 4
    with zipfile.ZipFile(base['archive']) as previous, zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED) as package:
        for name in manifest:
            if name.startswith(PREFIX):
                with previous.open(name) as source, package.open(name, 'w') as target:
                    shutil.copyfileobj(source, target, 4 * 1024 * 1024)
        package.write(ips, EXEFS + ips.name)
        for name in ('补译记录.json', '霞鹜文楷_OFL.txt'):
            package.writestr(name, previous.read(name))
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣たちとお姫様 v{VERSION}\n标题ID：{TITLE}{_ptp_config.value('text_data_50900a3a55')}")
    readback_dir = OUT / 'readback'
    readback_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as package:
        assert package.testzip() is None
        for name, digest in manifest.items():
            target = readback_dir / Path(name).name
            with package.open(name) as stream, target.open('wb') as output:
                shutil.copyfileobj(stream, output, 4 * 1024 * 1024)
            assert file_sha(target) == digest
    report = dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, native=native, changed_body_fields=base['changed_body_fields'], complete_body_groups=base['complete_body_groups'], alternate_groups=base['alternate_groups'], romfs_unchanged=True, native_pages_preserved=True, runtime_tested=False)
    save(OUT / 'independent_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

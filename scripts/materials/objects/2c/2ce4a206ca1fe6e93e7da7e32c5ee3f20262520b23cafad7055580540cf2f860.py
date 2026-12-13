"""Build and deliver the Flower & Snow memo and dialogue-width update."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
import zipfile
from build_bws_patch import CPK
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from mouju_dialogue_reflow import PROFILE, load_groups, measure_factory, script_targets
from mouju_memo import TABLES, make_tables, verify_table
from repair_mouju_display import ARCHIVE as BASE_ARCHIVE, DATABASE, DELIVERY, EXEFS, IPS_NAME, LEGACY, NAMES, OUT as BASE, PREFIX, SOURCES, SYSTEM_TOKENS, TITLE, WORK, build_fonts, progress, readjson, save, translation_table
from stcm_typed_rewrite import rewrite, verify as verify_script
from verify_mouju_display import check_fonts
from verify_mouju_memo_native import verify_native as verify_native_memo
VERSION = '0.2.1'
OUT = WORK / 'repair_v0.2.1'
ARCHIVE = OUT / BASE_ARCHIVE.name.replace('v0.2.0', 'v' + VERSION)
EXEFS_PREFIX = EXEFS.replace('_020/', '_021/')
PATCH = IPS_NAME.replace(EXEFS, EXEFS_PREFIX)

def stage(archive, member, blob):
    destination = OUT / 'edits' / archive / member
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(blob)
    return destination

def original_script(archive, member):
    return (WORK / 'scripts' / Path(archive).stem / member).read_bytes()

def read_member(cpk, name):
    entry, = (entry for entry in cpk.entries if entry['name'] == name)
    return cpk.raw(entry)

def build(base_supplements, legacy_report):
    exact, _ = translation_table(next(DATABASE.glob('*猛獣使い*校对*.zip')))
    groups, additions = load_groups(WORK, legacy_report)
    measure = measure_factory([BASE / 'fonts' / name for name in ('advfont1.ffu', 'msgfont.ffu')])
    dialogue, examples, memo_rows, replacements, plans = (Counter(), [], [], defaultdict(dict), {})
    for archive, (titles, detail, _, _, _) in TABLES.items():
        cpk = CPK(str(BASE / 'cpk' / archive))
        try:
            assert all((read_member(cpk, name) == original_script(archive, name) for name in (titles, detail)))
            payloads, rows = make_tables(archive, original_script(archive, titles), original_script(archive, detail), exact)
            memo_rows.extend(rows)
            replacements[archive].update({name: stage(archive, name, data) for name, data in payloads.items()})
            for entry in cpk.entries:
                name = entry['name']
                key = (archive, name)
                if key not in groups:
                    continue
                data = cpk.raw(entry)
                targets, counts, captures = script_targets(original_script(*key), data, groups.pop(key), additions[key], measure)
                dialogue.update(counts)
                examples.extend(captures)
                if not targets:
                    continue
                edited, _ = rewrite(data, targets)
                replacements[archive][name] = stage(archive, name, edited)
                plans[key] = targets
        finally:
            cpk.f.close()
        print('Native tables and dialogue staged:', archive, flush=True)
    assert not groups and len(examples) == 1 and (sum(dialogue.values()) - dialogue['实际改排'] == 40046)
    required = set(legacy_report['targets']['required_characters'])
    required.update(''.join((SYSTEM_TOKENS.sub('', row['target']) for row in base_supplements + memo_rows)))
    required.update('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789')
    required.difference_update('\r\n\t')
    replacements['SYSTEM.cpk'], fonts = build_fonts(required, output_root=OUT)
    return (replacements, plans, memo_rows, dialogue, examples, fonts, required)

def readback(replacements, plans, memo_rows, manifest, fonts, required, base_patch):
    proof = defaultdict(Counter)
    native_memo = {}
    image = (WORK / 'main.flat').read_bytes()
    destination = OUT / 'readback'
    destination.mkdir(exist_ok=True)
    rows_by_file = defaultdict(list)
    for row in memo_rows:
        rows_by_file[row['archive'], row['file']].append(row)
    with zipfile.ZipFile(ARCHIVE) as package:
        assert {name for name in package.namelist() if name.startswith('atmosphere/')} == set(manifest)
        assert package.read(PATCH) == base_patch and package.testzip() is None
        assert package.read('辞典补译.json') == (OUT / '辞典补译.json').read_bytes()
        checks = dict((line.split('  ', 1)[::-1] for line in package.read('SHA256SUMS.txt').decode('ascii').splitlines()))
        assert manifest == checks and file_sha(OUT / 'base.ips') == manifest[PATCH]
        for name in NAMES:
            reconstructed = destination / name
            with package.open(PREFIX + name) as stream, reconstructed.open('wb') as output:
                shutil.copyfileobj(stream, output, 8 * 1024 * 1024)
            assert file_sha(reconstructed) == manifest[PREFIX + name]
            base = BASE / 'cpk' / name
            verify_cpk(base, reconstructed, replacements[name])
            if name == 'SYSTEM.cpk':
                font_proof = check_fonts(SOURCES / name, LEGACY / name, reconstructed, fonts, required)
                continue
            source, patched = (CPK(str(base)), CPK(str(reconstructed)))
            try:
                titles, details, _, _, _ = TABLES[name]
                native_memo[name] = verify_native_memo(image, name, read_member(patched, titles), read_member(patched, details))
                for before, after in zip(source.entries, patched.entries, strict=True):
                    key = (name, before['name'])
                    if key in rows_by_file:
                        original = source.raw(before)
                        assert original == original_script(*key)
                        verify_table(original, patched.raw(after), rows_by_file[key])
                        proof['memo'].update(tables=1, fields=len(rows_by_file[key]))
                    if key in plans:
                        values, checked = verify_script(source.raw(before), patched.raw(after), plans[key])
                        assert values == plans[key]
                        proof['dialogue'].update(scripts=1, fields=len(values), typed_references=checked['references'])
            finally:
                source.f.close()
                patched.f.close()
    assert proof['memo']['tables'] == 4 and proof['memo']['fields'] == len(memo_rows)
    return {key: dict(value) for key, value in proof.items()} | {'fonts': font_proof, 'native_memo': native_memo}

def main():
    OUT.mkdir(exist_ok=True)
    assert not ARCHIVE.exists()
    original = readjson(BASE / 'independent_verification.json')
    assert original['title_id'] == TITLE and original['status'] == 'independent_readback_pass'
    assert file_sha(BASE_ARCHIVE) == original['archive_sha256']
    with zipfile.ZipFile(BASE_ARCHIVE) as base:
        supplements = json.loads(base.read('补译记录.json'))
        inherited = {name: base.read(name) for name in ('文本与姓名适配来源.json', '补译记录.json', '霞鹜文楷_OFL.txt')}
        base_patch = base.read(IPS_NAME)
    (OUT / 'base.ips').write_bytes(base_patch)
    for name in NAMES:
        assert file_sha(BASE / 'cpk' / name) == original['payloads'][PREFIX + name]
    replacements, plans, memo, dialogue, examples, fonts, required = build(supplements, readjson(LEGACY / '校验报告.json'))
    progress(f"四份辞典表已修正，{dialogue['实际改排']:,} 组正文实际重排；保持剧情页界与控制码，开始封包和独立回读。")
    save(OUT / '辞典补译.json', memo)
    geometry = PROFILE | {'counts_including_name_variants': dict(dialogue), 'eden_sample': examples[0]}
    save(OUT / '对白宽度核对.json', geometry)
    (OUT / 'cpk').mkdir(exist_ok=True)
    manifest = {PATCH: file_sha(OUT / 'base.ips')}
    for name in NAMES:
        path = OUT / 'cpk' / name
        action = verify_cpk if path.exists() else repack
        manifest[PREFIX + name] = action(BASE / 'cpk' / name, path, replacements[name])['output_sha256']
        print('CPK repacked and checked:', name, flush=True)
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        package.write(OUT / 'base.ips', PATCH)
        for name in NAMES:
            package.write(OUT / 'cpk' / name, PREFIX + name)
        for name, data in inherited.items():
            package.writestr(name, data)
        for name in ('辞典补译.json', '对白宽度核对.json'):
            package.write(OUT / name, name)
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ v{VERSION}\n适用日文本体，标题 ID：{TITLE}{_ptp_config.value('text_data_cff32b3b22')}")
    checked = readback(replacements, plans, memo, manifest, fonts, required, base_patch)
    report = dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, base_archive_sha256=original['archive_sha256'], checked=checked, memo_entries={'flower': 61, 'snow': 18}, dialogue_geometry=geometry, runtime_tested=False)
    save(OUT / 'independent_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)

def deliver():
    from finish_ghp_log_install import eden_running
    import install_shini_eden as installer
    proof = OUT / 'independent_verification.json'
    data = readjson(proof)
    assert data['status'] == 'independent_readback_pass' and data['title_id'] == TITLE and (data['version'] == VERSION)
    destination = DELIVERY / ARCHIVE.name
    if not destination.exists():
        shutil.copy2(ARCHIVE, destination)
    assert file_sha(destination) == data['archive_sha256']
    if eden_running():
        progress(f'v{VERSION} 已交付，Eden 正在运行，未覆盖现有补丁。')
        return
    installer.TITLE = TITLE
    installer.MOD = 'ChineseFix_v' + VERSION
    installer.VERIFICATION_FILE = proof
    installer.EXPECTED_PAYLOADS = len(data['payloads'])
    installer.PATCH_VERSION = VERSION
    installer.REPORT_LABEL = 'MoujuMemoReflow'
    installer.EXEFS_PREFIX = EXEFS_PREFIX
    installer.main()
    progress(f'v{VERSION} 已交付并装入 Eden；四项载荷回读一致，未启动游戏。')
if __name__ == '__main__':
    import sys
    if sys.argv[1:] != ['--deliver']:
        main()
    deliver()

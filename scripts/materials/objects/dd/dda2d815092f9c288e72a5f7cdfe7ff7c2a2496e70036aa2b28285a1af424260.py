"""Package the Flower & Snow memo bounds and native popup centering repair."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import defaultdict
import shutil
import zipfile
import build_mouju_memo_reflow as baseline
from build_bws_patch import CPK
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from mouju_memo import TABLES, make_tables, verify_table
from mouju_memo_layout import EDEN_LEFT, EDEN_RIGHT_SAFE, FLOWER_CAPTURE, FONT_STEP, audit, layouts
from mouju_prompt_center import build_ips
from repair_mouju_display import DATABASE, DELIVERY, NAMES, PREFIX, TITLE, WORK, progress, readjson, save, translation_table
from verify_mouju_memo_native import verify_native
VERSION = '0.2.2'
OUT = WORK / 'repair_v0.2.2'
ARCHIVE = OUT / baseline.ARCHIVE.name.replace('v0.2.1', 'v' + VERSION)
EXEFS_PREFIX = baseline.EXEFS_PREFIX.replace('_021/', '_022/')
PATCH = baseline.PATCH.replace(baseline.EXEFS_PREFIX, EXEFS_PREFIX)

def main():
    from verify_mouju_prompt_center import verify_prompts
    OUT.mkdir(exist_ok=True)
    previous = readjson(baseline.OUT / 'independent_verification.json')
    assert previous['title_id'] == TITLE and previous['status'] == 'independent_readback_pass'
    assert file_sha(baseline.ARCHIVE) == previous['archive_sha256']
    for name in NAMES:
        assert file_sha(baseline.OUT / 'cpk' / name) == previous['payloads'][PREFIX + name]
    with zipfile.ZipFile(baseline.ARCHIVE) as package:
        old_patch = package.read(baseline.PATCH)
        inherited = {name: package.read(name) for name in ('文本与姓名适配来源.json', '补译记录.json', '霞鹜文楷_OFL.txt', '对白宽度核对.json')}
    image = (WORK / 'main.flat').read_bytes()
    native_dir = OUT / 'native'
    native_dir.mkdir(exist_ok=True)
    patch, patched, strings, prompts = build_ips(image, (WORK / 'main').read_bytes(), old_patch, native_dir)
    prompts['verification'] = verify_prompts(image, patched, strings, baseline.OUT / 'fonts')
    save(OUT / '系统提示居中核对.json', prompts)
    (OUT / 'system.ips').write_bytes(patch)
    geometry = layouts(baseline.OUT / 'fonts')
    exact, _ = translation_table(next(DATABASE.glob('*猛獣使い*校对*.zip')))
    layout_report = dict(eden_capture=FLOWER_CAPTURE, eden_text_left_px=EDEN_LEFT, eden_text_safe_right_px=EDEN_RIGHT_SAFE, native_canvas_width=960, full_width_advance=FONT_STEP, name_max_characters=6, snow_width_reserve=60, snow_text_scale=0.82, runtime_tested=False, archives={})
    cpk_dir = OUT / 'cpk'
    cpk_dir.mkdir(exist_ok=True)
    cpk_paths, members, memo_rows = ({}, {}, [])
    for name in NAMES:
        old = baseline.OUT / 'cpk' / name
        if name not in TABLES:
            cpk_paths[name] = old
            continue
        cpk_paths[name] = cpk_dir / name
        title, detail, _, _, _ = TABLES[name]
        originals = [baseline.original_script(name, member) for member in (title, detail)]
        tables, rows = make_tables(name, *originals, exact, geometry[name])
        memo_rows.extend(rows)
        original_cpk = CPK(str(old))
        try:
            assert baseline.read_member(original_cpk, title) == tables[title]
        finally:
            original_cpk.f.close()
        staged = OUT / 'edits' / name / detail
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(tables[detail])
        members[name] = {detail: staged}
        target = cpk_paths[name]
        action = verify_cpk if target.exists() else repack
        action(old, target, members[name])
        print('Repacked memo member:', name, detail, flush=True)
    save(OUT / '辞典补译.json', memo_rows)
    progress('本篇及 FD 的辞典布局、系统弹窗原生居中仿真通过；两份游戏 CPK 已重封，开始 ZIP 载荷独立回读。')
    manifest = {PATCH: file_sha(OUT / 'system.ips')}
    manifest.update({PREFIX + name: file_sha(path) for name, path in cpk_paths.items()})

    def verify_archive(package):
        assert package.read(PATCH) == patch
        assert {name for name in package.namelist() if name.startswith('atmosphere/')} == set(manifest)
        checks = dict((row.split('  ', 1)[::-1] for row in package.read('SHA256SUMS.txt').decode('ascii').splitlines()))
        assert checks == manifest
        rows_per_table = defaultdict(list)
        for row in memo_rows:
            rows_per_table[row['archive'], row['file']].append(row)
        readback = OUT / 'readback'
        readback.mkdir(exist_ok=True)
        native = {}
        for name in NAMES:
            path = readback / name
            with package.open(PREFIX + name) as source, path.open('wb') as target:
                shutil.copyfileobj(source, target, 8 * 1024 * 1024)
            assert file_sha(path) == manifest[PREFIX + name]
            if name not in members:
                assert file_sha(path) == previous['payloads'][PREFIX + name]
                continue
            verify_cpk(baseline.OUT / 'cpk' / name, path, members[name])
            title, detail, _, _, _ = TABLES[name]
            archive = CPK(str(path))
            try:
                titles, details = (baseline.read_member(archive, member) for member in (title, detail))
                for member, data in ((title, titles), (detail, details)):
                    verify_table(baseline.original_script(name, member), data, rows_per_table[name, member])
                native[name] = verify_native(patched, name, titles, details)
                layout_report['archives'][name] = audit(name, details, geometry[name])
            finally:
                archive.f.close()
        return native
    for name, replacement in members.items():
        detail, = replacement
        layout_report['archives'][name] = audit(name, replacement[detail].read_bytes(), geometry[name])
    save(OUT / '辞典窗口核对.json', layout_report)
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        package.write(OUT / 'system.ips', PATCH)
        for name, path in cpk_paths.items():
            package.write(path, PREFIX + name)
        for name, data in inherited.items():
            package.writestr(name, data)
        for name in ('辞典补译.json', '辞典窗口核对.json', '系统提示居中核对.json'):
            package.write(OUT / name, name)
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ v{VERSION}\n日文版 1.0.0，标题 ID：{TITLE}{_ptp_config.value('text_data_d07677899a')}")
    with zipfile.ZipFile(ARCHIVE) as package:
        native = verify_archive(package)
    save(OUT / 'independent_verification.json', dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, base_archive_sha256=previous['archive_sha256'], native_memo=native, memo_geometry=layout_report, prompt_centering=prompts, runtime_tested=False))

def deliver(*, output=OUT, version=VERSION, archive=ARCHIVE, exefs_prefix=EXEFS_PREFIX, report_label='MoujuWindowRepair'):
    from finish_ghp_log_install import eden_running
    import install_shini_eden as installer
    proof = output / 'independent_verification.json'
    data = readjson(proof)
    assert data['status'] == 'independent_readback_pass' and data['title_id'] == TITLE and (data['version'] == version)
    destination = DELIVERY / archive.name
    if not destination.exists():
        shutil.copy2(archive, destination)
    assert file_sha(destination) == data['archive_sha256']
    if eden_running():
        progress(f'v{version} 已交付，Eden 正在运行，未覆盖现有补丁。')
        return
    installer.TITLE = TITLE
    installer.MOD = 'ChineseFix_v' + version
    installer.VERIFICATION_FILE = proof
    installer.EXPECTED_PAYLOADS = len(data['payloads'])
    installer.PATCH_VERSION = version
    installer.REPORT_LABEL = report_label
    installer.EXEFS_PREFIX = exefs_prefix
    installer.main()
    progress(f'v{version} 已交付并装入 Eden，四项载荷回读一致；未启动或操控游戏，新版画面待回看。')
if __name__ == '__main__':
    import sys
    if sys.argv[1:] != ['--deliver']:
        main()
    deliver()

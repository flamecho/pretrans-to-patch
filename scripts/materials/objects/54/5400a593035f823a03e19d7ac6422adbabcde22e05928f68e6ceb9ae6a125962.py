"""Build the Snow Bride text coverage update on top of the window repair."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import shutil
import sys
import zipfile
import build_mouju_window_repair as baseline
from build_bws_patch import CPK
from build_mouju_memo_reflow import read_member
from bws_ffu_font import read_uf, utf8key
from cpk_stream_repack import file_sha, repack, verify as verify_cpk
from mouju_dialogue_reflow import load_groups, measure_factory
from mouju_snow_coverage import CAPTURE, LEFT, LIMIT, RIGHT, targets
from mouju_targets import MARK
from repair_mouju_display import DATABASE, NAMES, PREFIX, TITLE, WORK, progress, readjson, save, translation_table
from stcm_typed_rewrite import rewrite, verify
from verify_mouju_display import FontCPU
VERSION = '0.2.4'
OUT = WORK / f'repair_v{VERSION}'
ARCHIVE = OUT / baseline.ARCHIVE.name.replace('v0.2.2', 'v' + VERSION)
EXEFS_PREFIX = baseline.EXEFS_PREFIX.replace('_022/', f"_{VERSION.replace('.', '')}/")
PATCH = baseline.PATCH.replace(baseline.EXEFS_PREFIX, EXEFS_PREFIX)
FD = 'GAME_02.cpk'

def verify_fonts(font_folder, text):
    cpu = FontCPU((WORK / 'main.flat').read_bytes())
    visible = set(MARK.sub('', text))
    for basename in ('advfont1.ffu', 'msgfont.ffu', 'sysfont.ffu'):
        blob = (font_folder / basename).read_bytes()
        font = read_uf(blob)
        cpu.load(blob)
        for char in visible:
            cpu.decode(char)
            assert cpu.lookup(utf8key(char)) == font.mapping[utf8key(char)], (basename, char)
    return len(visible)

def prepare(base):
    _, insertions = load_groups(WORK, readjson(WORK / 'legacy/校验报告.json'))
    font_folder = WORK / 'repair_v0.2.1/fonts'
    measure = measure_factory([font_folder / name for name in ('advfont1.ffu', 'msgfont.ffu')])
    ordered = sorted(DATABASE.glob('*猛獣使い*.zip'), key=lambda path: ('校对' not in path.name, path.name))
    assert len(ordered) == 2
    databases = [(path.name + ' / SQLite rengong', *translation_table(path)) for path in ordered]
    originals = WORK / 'scripts/GAME_02'
    native_input = CPK(str(base))
    edits, replacements, provenance, coverage = ({}, {}, [], Counter())
    try:
        for entry in native_input.entries:
            if entry['dir'] != 'SCRIPT':
                continue
            file = entry['name']
            current = native_input.raw(entry)
            if not current.startswith(b'STCM2L'):
                continue
            plan, rows, checked = targets(originals / file, current, insertions[FD, file], measure, databases)
            coverage.update(checked)
            if not plan:
                continue
            rebuilt, _ = rewrite(current, plan)
            repeated, _, after = targets(originals / file, rebuilt, insertions[FD, file], measure, databases)
            assert not repeated and after['scanned_message_variants'] == checked['scanned_message_variants']
            path = OUT / 'edits' / file
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(rebuilt)
            edits[file], replacements[file] = (plan, path)
            provenance.extend(rows)
    finally:
        native_input.f.close()
    assert coverage['supplemented_messages'] == len(provenance) == 424 and len(edits) == 30
    opening = [row for row in provenance if row['file'] == 'SCRIPT/100']
    assert len(opening) == 2 and opening[1]['native_page'] == '0x1e2f8'
    assert opening[1]['rendered'] == [opening[1]['target'], '', '']
    verified_glyphs = verify_fonts(font_folder, ''.join((part for plan in edits.values() for part in plan.values())))
    return (edits, replacements, provenance, dict(coverage, verified_glyphs_per_font=verified_glyphs, eden_opening=opening))

def readback(package, base_files, edits, replacements, manifest, ips):
    assert package.read(PATCH) == ips
    assert {name for name in package.namelist() if name.startswith('atmosphere/')} == set(manifest)
    assert dict((row.split('  ', 1)[::-1] for row in package.read('SHA256SUMS.txt').decode('ascii').splitlines())) == manifest
    folder = OUT / 'readback'
    folder.mkdir(exist_ok=True)
    for name in NAMES:
        path = folder / name
        with package.open(PREFIX + name) as source, path.open('wb') as target:
            shutil.copyfileobj(source, target, 8 * 1024 * 1024)
        assert file_sha(path) == manifest[PREFIX + name]
    verify_cpk(base_files[FD], folder / FD, replacements)
    before, after = (CPK(str(path)) for path in (base_files[FD], folder / FD))
    checked = Counter()
    try:
        for file, plan in edits.items():
            fields, stats = verify(read_member(before, file), read_member(after, file), plan)
            assert fields == plan
            checked.update(scripts=1, fields=len(fields), native_references=stats['references'])
        assert read_member(after, 'SCRIPT/15') == read_member(before, 'SCRIPT/15')
        assert read_member(after, 'SCRIPT/16') == read_member(before, 'SCRIPT/16')
    finally:
        before.f.close()
        after.f.close()
    return dict(checked)

def main():
    OUT.mkdir(exist_ok=True)
    previous = readjson(baseline.OUT / 'independent_verification.json')
    assert previous['title_id'] == TITLE and previous['status'] == 'independent_readback_pass'
    assert file_sha(baseline.ARCHIVE) == previous['archive_sha256']
    base_files = {name: baseline.OUT / 'readback' / name for name in NAMES}
    assert all((file_sha(path) == previous['payloads'][PREFIX + name] for name, path in base_files.items()))
    edits, replacements, rows, coverage = prepare(base_files[FD])
    save(OUT / 'FD补译记录.json', rows)
    progress(f"FD 已扫描 {coverage['scanned_message_variants']:,} 个原生消息和姓名分支，补齐 {len(rows)} 个显示页；开始打包回读。")
    cpk_dir = OUT / 'cpk'
    cpk_dir.mkdir(exist_ok=True)
    new_fd = cpk_dir / FD
    action = verify_cpk if new_fd.exists() else repack
    fd_digest = action(base_files[FD], new_fd, replacements)['output_sha256']
    manifest = {PREFIX + name: previous['payloads'][PREFIX + name] for name in NAMES}
    manifest.update({PREFIX + FD: fd_digest, PATCH: previous['payloads'][baseline.PATCH]})
    with zipfile.ZipFile(baseline.ARCHIVE) as source:
        inherited = {name: source.read(name) for name in source.namelist() if '/' not in name and name not in ('安装说明.txt', 'SHA256SUMS.txt')}
        ips = source.read(baseline.PATCH)
        assert (baseline.OUT / 'system.ips').read_bytes() == ips
        assert file_sha(baseline.OUT / 'system.ips') == manifest[PATCH]
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as package:
        for name, path in base_files.items():
            package.write(new_fd if name == FD else path, PREFIX + name)
        package.writestr(PATCH, ips)
        for name, data in inherited.items():
            package.writestr(name, data)
        package.write(OUT / 'FD补译记录.json', 'FD补译记录.json')
        package.writestr('SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in manifest.items())))
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ v{VERSION}\n适用日文版 1.0.0，标题 ID：{TITLE}{_ptp_config.value('text_data_63e1162c17')}")
    with zipfile.ZipFile(ARCHIVE) as package:
        checked = readback(package, base_files, edits, replacements, manifest, ips)
    save(OUT / 'independent_verification.json', dict(status='independent_readback_pass', archive=str(ARCHIVE), archive_sha256=file_sha(ARCHIVE), title_id=TITLE, version=VERSION, payloads=manifest, base_archive_sha256=previous['archive_sha256'], coverage=coverage, checked=checked, runtime_tested=False, eden_bounds=dict(capture=CAPTURE, text_left_px=LEFT, safe_right_px=RIGHT, full_width_steps=LIMIT)))
if __name__ == '__main__':
    if sys.argv[1:] != ['--deliver']:
        main()
    baseline.deliver(output=OUT, version=VERSION, archive=ARCHIVE, exefs_prefix=EXEFS_PREFIX, report_label='MoujuSnowCoverage')

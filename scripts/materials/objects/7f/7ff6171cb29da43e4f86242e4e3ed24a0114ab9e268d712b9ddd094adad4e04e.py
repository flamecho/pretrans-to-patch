"""Repackage the verified PSV payload for the user's exact Vita3K app tree.

Only reads the live installed game. Installation/restore checks use a scratch
directory and never launch Vita3K or the game.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import collections
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
sys.path.insert(0, _ptp_config.value('input_8aa474b5a5'))
from cpk_stream_repack import CPK, file_sha, verify as verify_cpk
from verify_patch_zip import verify as verify_zip
from verify_native import verify as verify_native
from build_scripts import verify_member
from build_ledger import source_text
from fontTools.ttLib import TTFont
from preview_fonts import render, OUT
from PIL import Image
DURABLE = Path(_ptp_config.value('input_8b79264d9d'))
APP = Path(_ptp_config.value('input_33aa2b9404'))
UX0 = APP.parent.parent
OUTPUT = Path(_ptp_config.value('input_fc30cadca8'))
NAME = '[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.1_Vita3K手动覆盖_静态验证版_20261205.zip'
RUNTIME = ['data.cpk', 'eboot.bin', 'zhfont.otf']

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', 'utf8')

def main():
    identity = json.loads((W / 'release_identity.json').read_text('utf8'))
    source_zip = Path(identity['path'])
    assert identity['final_zip_verified']
    assert file_sha(source_zip) == identity['sha256']
    baseline = json.loads((W / 'final_verification.json').read_text('utf8'))
    assert baseline['status'] == 'PASS_STATIC'
    assert baseline['archive_sha256'] == identity['sha256']
    inspection = json.loads((DURABLE / 'Vita3K已安装目录核查_20261205.json').read_text('utf8'))
    for row in inspection['files']:
        assert row['matches_source']
        assert file_sha(APP / row['file']) == row['installed_sha256']
    assert not (APP / 'zhfont.otf').exists()
    assert not (UX0 / 'patch/PCSG00745').exists()
    stage = W / 'vita3k_manual_20261205/stage'
    assert not stage.exists(), stage
    runtime_dir = stage / 'app/PCSG00745'
    runtime_dir.mkdir(parents=True)
    docs = stage / '说明与许可'
    docs.mkdir()
    with zipfile.ZipFile(source_zip) as z:
        source_manifest = json.loads(z.read('manifest.json'))
        hashes = {r['path']: r['sha256'] for r in source_manifest['files']}
        for name in RUNTIME:
            source_name = 'rePatch/PCSG00745/' + name
            with z.open(source_name) as a, (runtime_dir / name).open('xb') as b:
                shutil.copyfileobj(a, b, 8 * 1024 * 1024)
            assert file_sha(runtime_dir / name) == hashes[source_name]
        retained_docs = ['译库原许可_CC-BY-NC-ND-4.0.txt', '译库原始说明.txt', '字体许可_OFL-1.1.txt', '系统奖杯中文参考_未应用.json', '已确认的十字字体预览.png', '字体来源.json', '字库最终覆盖与样字一致性.json', '排版依据.txt']
        for name in retained_docs:
            (docs / name).write_bytes(z.read('说明与许可/' + name))
    dump(docs / '安装目录只读核查.json', inspection)
    summary = {'game': 'スカーレッドライダーゼクス Rev', 'title_id': 'PCSG00745', 'patch_version': '0.1.1', 'deployment': 'Vita3K manual ux0 app overlay', 'copy_zip_folder': 'app', 'copy_destination': str(UX0), 'exact_installed_app_directory': str(APP), 'supported_source_version': inspection['metadata'], 'supported_original_files': inspection['files'], 'payload_identity': 'Exactly the three verified v0.1.1 hardware payloads, unchanged bytes.', 'prior_payload_verification_zip_sha256': identity['sha256'], 'translated_records': 25199, 'changed_scripts': 406, 'font_required_characters': 2864, 'font_missing_characters': [], 'signed_system_trophy_metadata_unchanged': True, 'image_text_excluded': True, 'donor_prose_fully_proofread': False, 'runtime_tested': False, 'bootability_verified': False, 'installed_game_modified_by_agent': False, 'emulator_launched_by_agent': False, 'limits': ['Static verification only. No boot, font native rasterizer, peak memory or route runtime validation.', 'EBOOT is clear/compressed unsigned C0 SELF. Structure is checked; launch acceptance remains untested.', 'Only supplied APP_VER01.00 / VERSION01.01 base. A future official update requires new checks.', 'Images and separately signed OS trophy metadata retain their source language.', 'Supplied donor explicitly identifies unproofread machine translation; no full human proofreading.']}
    dump(docs / '适用版本与检查范围.json', summary)
    readme = f"{_ptp_config.value('text_data_21d24b8f41')}{APP}{_ptp_config.value('text_data_545690cc8a')}{UX0}\n\n复制后，以下三个文件应直接位于你的游戏目录内：\n{APP / 'data.cpk'}\n{APP / 'eboot.bin'}\n{APP / 'zhfont.otf'}{_ptp_config.value('text_data_57fc162f3e')}"
    (stage / '使用说明.txt').write_text(readme, 'utf8')
    files = [dict(path=p.relative_to(stage).as_posix(), size=p.stat().st_size, sha256=file_sha(p)) for p in sorted(stage.rglob('*')) if p.is_file()]
    manifest = dict(summary, runtime_file_whitelist=['app/PCSG00745/' + n for n in RUNTIME], files=files)
    dump(stage / 'manifest.json', manifest)
    archive = OUTPUT / NAME
    assert not archive.exists(), archive
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(stage).as_posix())
    generic = verify_zip(archive, 'manifest.json', [])
    readback = W / 'vita3k_manual_20261205/readback'
    readback.mkdir()
    with zipfile.ZipFile(archive) as z:
        actual = {n for n in z.namelist() if n.startswith('app/')}
        assert actual == set(manifest['runtime_file_whitelist'])
        assert not any((n.startswith(('patch/', 'rePatch/')) for n in z.namelist()))
        for name in RUNTIME:
            with z.open('app/PCSG00745/' + name) as a, (readback / name).open('xb') as b:
                shutil.copyfileobj(a, b, 8 * 1024 * 1024)
            assert file_sha(readback / name) == hashes['rePatch/PCSG00745/' + name]
    scripts = json.loads((W / 'script_report.json').read_text('utf8'))
    replacements = {r['member']: W / 'translated' / r['member'] for r in scripts['changes']}
    resource = verify_cpk(APP / 'data.cpk', readback / 'data.cpk', replacements)
    ledger = json.loads((W / 'translation_ledger_frozen.json').read_text('utf8'))
    groups = collections.defaultdict(list)
    for r in ledger:
        groups[r['member']].append(r)
    layout = {r['key']: r for r in json.loads((W / 'layout_records.json').read_text('utf8'))}
    a = CPK(str(readback / 'data.cpk'))
    verified = 0
    for e in a.entries:
        member = e['name']
        if member in replacements:
            text = a.raw(e).decode('utf-8-sig')
            verified += verify_member(source_text(W / 'source' / member), text, member, groups[member], layout)
    a.f.close()
    assert verified == 25199
    native = verify_native(readback / 'eboot.bin')
    font = TTFont(readback / 'zhfont.otf')
    cm = font.getBestCmap()
    chars = set((W / 'font/required_final_characters.txt').read_text('utf8'))
    assert not {c for c in chars if ord(c) not in cm}
    assert font['OS/2'].usWeightClass == 400
    font.close()
    for size in (16, 18):
        pixels, _ = render(readback / 'zhfont.otf', size)
        sample = Image.open(OUT / f'regular_{size}pt_mask.png')
        assert pixels.size == sample.size and pixels.tobytes() == sample.tobytes()
    scratch = W / 'vita3k_manual_20261205/deployment_check'
    assert not scratch.exists()
    scratch_app = scratch / 'ux0/app/PCSG00745'
    backup = scratch / 'original_backup'
    scratch_app.mkdir(parents=True)
    backup.mkdir()
    for name in ('data.cpk', 'eboot.bin'):
        shutil.copyfile(APP / name, scratch_app / name)
        shutil.copyfile(scratch_app / name, backup / name)
    for name in RUNTIME:
        shutil.copyfile(readback / name, scratch_app / name)
        assert file_sha(scratch_app / name) == file_sha(readback / name)
    for name in ('data.cpk', 'eboot.bin'):
        shutil.copyfile(backup / name, scratch_app / name)
        assert file_sha(scratch_app / name) == file_sha(APP / name)
    disabled_font = scratch / 'disabled_zhfont.otf'
    assert (scratch_app / 'zhfont.otf').resolve().is_relative_to(scratch.resolve())
    (scratch_app / 'zhfont.otf').rename(disabled_font)
    assert not (scratch_app / 'zhfont.otf').exists()
    for row in inspection['files']:
        assert file_sha(APP / row['file']) == row['installed_sha256']
    assert not (APP / 'zhfont.otf').exists()
    result = dict(status='PASS_STATIC', archive=str(archive), archive_bytes=archive.stat().st_size, archive_sha256=file_sha(archive), deployment='Vita3K manual app overlay', installed_directory=str(APP), copy_destination=str(UX0), zip=generic, same_payload_as_hardware_v011=True, native=native, resource=resource, translated_records_readback=verified, font_required_characters=len(chars), font_missing_characters=[], approved_preview_pixels_identical=True, isolated_backup_overwrite_restore_passed=True, installed_files_unchanged=True, installed=False, runtime_tested=False, bootability_verified=False)
    dump(W / 'vita3k_manual_20261205/verification.json', result)
    dump(archive.with_suffix('.验收.json'), result)
    archive.with_suffix('.sha256.txt').write_text(result['archive_sha256'] + '  ' + archive.name + '\n', 'utf8')
    dump(DURABLE / 'Vita3K手动覆盖包_交付与回读_20261205.json', result)
    (DURABLE / 'Vita3K手动覆盖_使用说明_20261205.txt').write_text(readme, 'utf8')
    shutil.copyfile(Path(__file__), DURABLE / '本作构建与检查源码' / Path(__file__).name)
    print(json.dumps({k: result[k] for k in ['status', 'archive', 'archive_bytes', 'archive_sha256', 'translated_records_readback', 'installed_files_unchanged', 'runtime_tested']}, ensure_ascii=False))
if __name__ == '__main__':
    main()

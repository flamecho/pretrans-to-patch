"""Package the reviewed Hyakki PSP v0.1.1 image revision."""
from __future__ import annotations
import _ptp_source_config_cef921c101 as _ptp_config
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile
WORK = Path(_ptp_config.value('input_6e11a4ce4f'))
REPORT = Path(_ptp_config.value('input_c8686180bc'))
PROJECT = WORK / 'patcher_v0_1_1_growth'
BASELINE_ZIP = Path(_ptp_config.value('input_e6e9097871'))
FONT_ROOT = Path(_ptp_config.value('input_006fce94e7'))
DELIVERY = Path(_ptp_config.value('input_45ac41ee10'))
STAGE = WORK / 'release_v0_1_1'
RELEASE_NAME = '百鬼夜行_怪談ロマンス_PSP_简体中文补丁_v0.1.1_20261209'
ARCHIVE = DELIVERY / f'{RELEASE_NAME}.zip'
EVIDENCE = REPORT / '补丁器验证_v0.1.1_run2'
SKILL = Path(_ptp_config.value('input_7b860a61fb'))

def digest_file(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main() -> None:
    if STAGE.exists() or ARCHIVE.exists() or ARCHIVE.with_suffix(ARCHIVE.suffix + '.sha256').exists():
        raise FileExistsError('Keep existing candidates; use a fresh versioned release path')
    manifest = json.loads((PROJECT / 'manifest.json').read_text('utf-8'))
    assert manifest['version'] == '0.1.1' and manifest['disc_id'] == 'ULJM06184'
    assert len(manifest['files']) == 49
    changed = [row for row in manifest['files'] if 'operations' in row]
    assert len(changed) == 3
    old_proof = json.loads((REPORT / 'cpk_rebuild_proof.json').read_text('utf-8'))
    new_proof = json.loads((REPORT / 'cpk_rebuild_proof_v0.1.1.json').read_text('utf-8'))
    old_fonts = {row['name']: row['raw_sha256'] for row in old_proof['members'] if row['name'].lower().endswith('.fnt')}
    new_fonts = {row['name']: row['raw_sha256'] for row in new_proof['members'] if row['name'].lower().endswith('.fnt')}
    assert old_fonts and all((new_fonts.get(name) == value for name, value in old_fonts.items()))
    assert new_proof['story_option_images_changed'] == 114
    assert new_proof['all_replacement_members_independently_decompressed']
    assert new_proof['unchanged_packed_bytes_and_offsets_exact']
    image_manifest = json.loads((REPORT / '图片汉化_v0.1.1' / 'story_choice_redraw_manifest.json').read_text('utf-8'))
    assert len(image_manifest) == 114
    simplified = []
    for row in image_manifest:
        simplified.append({'member_id': row['id'], 'resource': row['name'], 'source_text': row['source_text'], 'translations': [label['text'] for label in row['labels']], 'source_sha256': row['source_sha256'], 'target_sha256': row['output_sha256'], 'scope': 'story_choice_image'})
    STAGE.mkdir(parents=True)
    exe = PROJECT / 'dist' / '百鬼夜行_简体中文补丁_v0.1.1.exe'
    (STAGE / exe.name).write_bytes(exe.read_bytes())
    write_json(STAGE / '原版内部文件清单.json', {'disc_id': 'ULJM06184', 'identity_rule': manifest['identity_rule'], 'whole_iso_sha256_audit_only': json.loads((REPORT / 'iso_inventory.json').read_text('utf-8'))['iso_sha256'], 'files': [{'path': row['path'], 'size': row['source_size'], 'sha256': row['source_sha256']} for row in manifest['files']]})
    write_json(STAGE / '目标内部文件清单.json', {'disc_id': 'ULJM06184', 'version': '0.1.1', 'files': [{'path': row['path'], 'size': row['target_size'], 'sha256': row['target_sha256'], 'changed': 'operations' in row} for row in manifest['files']]})
    write_json(STAGE / '剧情选项图片翻译清单.json', simplified)
    documentation = _ptp_config.value('text_data_3de7c63da5')
    (STAGE / '使用说明.txt').write_text(documentation, encoding='utf-8-sig')
    source_info = {'game': '百鬼夜行 ～怪談ロマンス～', 'platform': 'PSP', 'disc_id': 'ULJM06184', 'version': '0.1.1', 'date': '2026-12-09', 'baseline_release': 'v0.1.0_20261208_r1', 'scope': ['speaker_nameplates', 'script_story_choices', 'story_choice_images'], 'excluded': ['settings', 'system_prompts', 'non_story_selection_cards', 'logo', 'cg', 'cg_thumbnails', 'minigame_rules', 'other_images'], 'nameplate_occurrences_in_baseline': 8999, 'script_text_choices_in_baseline': 194, 'graphic_story_choice_references': 173, 'graphic_story_choice_resources': 137, 'redrawn_choice_images': 114, 'identical_simplified_glyph_images_retained': 23, 'modified_iso_files': [{'path': row['path'], 'source_sha256': row['source_sha256'], 'target_sha256': row['target_sha256'], 'source_size': row['source_size'], 'target_size': row['target_size']} for row in changed], 'font_family_reused': 'Approved v2 bitmap-font set; corresponding FNT raw hashes match v0.1.0', 'image_font_license': 'SIL Open Font License 1.1; source and license are included', 'template': 'PSP ISO file-copy/growth patch template', 'runtime_tested': False}
    write_json(STAGE / '制作来源与范围.json', source_info)
    (STAGE / '已确认字体_十字对比.png').write_bytes((REPORT / '字体预览_v2' / '00_用户修订_修改前后十字对比.png').read_bytes())
    with zipfile.ZipFile(BASELINE_ZIP) as prior:
        names = prior.namelist()
        for name in names:
            if name.startswith('LICENSE-') or '译库原始说明' in name or '译库原始许可证' in name:
                (STAGE / Path(name).name).write_bytes(prior.read(name))
        for name in names:
            if '字体批准记录.json' in name:
                write_json(STAGE / '字体批准记录.json', json.loads(prior.read(name).decode('utf-8-sig')))
            elif '字体来源与授权.json' in name:
                write_json(STAGE / '字体来源与授权.json', json.loads(prior.read(name).decode('utf-8-sig')))
    assert any((path.name.startswith('LICENSE-ResourceHanRounded') for path in STAGE.iterdir()))
    assert any(('译库原始说明' in path.name for path in STAGE.iterdir()))
    for license_name in ('LICENSE-LXGW975Yuan.txt', 'LICENSE-ResourceHanRounded.md', 'LICENSE-SourceHanSerif.txt'):
        assert license_name in {path.name for path in STAGE.iterdir()}
    code_archive = STAGE / '补丁器复现源码.zip'
    with zipfile.ZipFile(code_archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'payload.zip', 'pyinstaller_check_manifest.json', 'build_provenance.json'):
            bundle.write(PROJECT / name, name)
        bundle.writestr('requirements.txt', 'pyinstaller==6.22.3\n')
        bundle.writestr('复现说明.txt', 'Windows x64、Python 3.13.17（含 Tk/Tcl）和 PyInstaller 6.22.3。运行 python build_windows.py --name 百鬼夜行_简体中文补丁_v0.1.1。复现源码仅含差分载荷，不包含完整游戏。\n')
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{digest_file(path)}  {path.name}\n' for path in sorted(STAGE.iterdir()) if path.name != 'SHA256SUMS.txt')), encoding='utf-8')
    DELIVERY.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for path in sorted(STAGE.iterdir()):
            output.write(path, path.name)
    verifier_path = SKILL / 'scripts' / 'verify_release_bundle_zip.py'
    spec = importlib.util.spec_from_file_location('hyakki_verify_release_bundle', verifier_path)
    assert spec is not None and spec.loader is not None
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    zip_proof = verifier.verify_bundle(ARCHIVE, STAGE)
    with zipfile.ZipFile(ARCHIVE) as output:
        assert output.testzip() is None
        assert len(output.namelist()) == len(set(output.namelist()))
        embedded_exe = output.read(exe.name)
        assert hashlib.sha256(embedded_exe).hexdigest() == digest_file(exe)
    outer = {'archive': str(ARCHIVE), 'size': ARCHIVE.stat().st_size, 'sha256': digest_file(ARCHIVE), 'members': len(zip_proof['members']), 'exe_sha256': digest_file(exe), 'runtime_tested': False}
    ARCHIVE.with_suffix(ARCHIVE.suffix + '.sha256').write_text(f"{outer['sha256']}  {ARCHIVE.name}\n", encoding='utf-8')
    write_json(REPORT / 'final_zip_member_proof_v0.1.1.json', zip_proof)
    write_json(REPORT / 'final_delivery_v0.1.1.json', outer)
    print(json.dumps(outer, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

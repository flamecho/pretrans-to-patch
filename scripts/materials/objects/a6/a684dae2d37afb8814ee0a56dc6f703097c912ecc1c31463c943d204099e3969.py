"""Stage a new native NS delta package without overwriting the previous release."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
from intake import ROOT, REPORT, progress, save, identity
from build_text_revision import BASE, repack_scene
from _lib import bezel_voltage as B
OUTPUT = Path(_ptp_config.value('input_09398631fe'))
NAME = '[NS-JP]恋してしまった星の王子 ～制裁院編～_v1.0.2_简体中文补译排版_B浅色描边_v1.1.0_r2_20261207.zip'

def main():
    stage = ROOT / 'release_v1_1_0_r2'
    archive = OUTPUT / NAME
    assert not stage.exists() and (not archive.exists())
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    assert state['font_preview_approved']
    stage.mkdir()
    runtime = stage / 'atmosphere/contents/01008AF00EA12000/romfs/Archive'
    runtime.mkdir(parents=True)
    for source in BASE.glob('*.bea'):
        shutil.copyfile(source, runtime / source.name)
    for source in (ROOT / 'text_revision_v1').glob('*.bea'):
        shutil.copyfile(source, runtime / source.name)
    for folder in ['text_revision_v3_final', 'dynamic_prompt_revision_v1']:
        for source in (ROOT / folder).glob('*.bea'):
            shutil.copyfile(source, runtime / source.name)
    font_package = (BASE / 'font.nxonnx32.jaJP.bea').read_bytes()
    font_member, = B.members(font_package)
    (runtime / 'font.nxonnx32.jaJP.bea').write_bytes(repack_scene(font_package, {font_member[0]: (ROOT / 'font_full_v3r2/main.bffnt').read_bytes()}))
    payload = []
    for path in sorted(runtime.glob('*.bea')):
        original = ROOT / 'original_romfs/Archive' / path.name
        if not original.exists():
            original = ROOT / 'original_ui_romfs/Archive' / path.name
        assert original.is_file()
        payload.append({'path': path.relative_to(stage).as_posix(), 'bytes': path.stat().st_size, 'sha256': identity(path)['sha256'], 'source_sha256': identity(original)['sha256']})
    wrap = json.loads((ROOT / 'text_revision_v3_final/soft_wrap_ledger.json').read_text('utf-8'))
    readme = _ptp_config.value('text_data_36c3d2f0fa')
    (stage / '使用说明.txt').write_text(readme, 'utf-8-sig')
    license_folder = stage / '来源与许可'
    license_folder.mkdir()
    shutil.copyfile(ROOT / 'reference_sources/source-han-serif-LICENSE.txt', license_folder / '思源宋体_OFL.txt')
    for source in (ROOT / 'donor').glob('*'):
        if source.is_file() and (source.name == 'LICENSE' or source.suffix.lower() == '.txt'):
            shutil.copyfile(source, license_folder / ('译库_' + source.name))
    shutil.copyfile(REPORT / '候选字体来源核验.json', license_folder / '字体来源核验.json')
    manifest = {'game': '恋してしまった星の王子 ～制裁院編～', 'platform': 'Nintendo Switch', 'title_id': '01008AF00EA12000', 'game_version': '1.0.2', 'content_version': 131072, 'patch_version': '1.1.0-r2', 'payload_files': payload, 'body_records': 72105, 'choice_records': 1038, 'supplemented_literal_fields': 70, 'dynamic_role_display_names': 6, 'wrapped_body_records': len(wrap), 'body_soft_lf': sum((x['wrapped'].count('\n') for x in wrap)), 'dialog_wrap_fields': 5, 'font_preview': 'v3 / approved', 'runtime_tested': False}
    manifest.update({'selected_scripts': 342, 'name_records': 43114, 'supplement_breakdown': {'UI': 19, 'Lua': 9, 'dynamic_name_macro': 9, 'Japanese_terms': 17, 'simplified_characters': 16}, 'font_mapping_count': 10730, 'source_integrity': 'Exact official-update Program CNMT hash and exported merged-IVFC chains; base XCI ciphertext differs from its CNMT and is recorded separately', 'nonprinting_glyph': 'U+200B retains baseline blank bitmap and one-pixel advance; visible glyphs unchanged', 'name_entry_compatibility': 'Existing packaged callback bypasses legacy Japanese-only conversion; actual input/display remains untested on hardware'})
    save(stage / '发布清单.json', manifest)
    (stage / 'SHA256SUMS.txt').write_text(''.join((p['sha256'] + '  ' + p['path'] + '\n' for p in payload)), 'utf-8')
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                package.write(path, path.relative_to(stage).as_posix())
    release = {**identity(archive), 'staging': str(stage), 'payload_files': len(payload), 'verification_pending': True, 'runtime_tested': False}
    save(REPORT / '成品待核验.json', release)
    state.update({'updated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'phase': 'final_package_independent_readback', 'patch_production_started': True, 'all_screen_text_inventory_complete': True, 'translation_supplement_complete': True, 'native_width_verification_complete': True, 'release': str(archive)})
    save(REPORT / '当前阶段.json', state)
    progress('新版本补丁已写入指定NS输出目录，旧成品保留；当前进行最终ZIP的独立结构、冻结文字、动态显示支路、宽度与字形回读，完成前不标记交付通过。')
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

"""Prepare user documentation, license notices, durable evidence and ZIP."""
import _ptp_source_config_af7950bb33 as _ptp_config
import collections
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
W = Path(__file__).resolve().parent
DURABLE = Path(_ptp_config.value('input_f169126236'))
OUTPUT = Path(_ptp_config.value('input_dc56343d60'))
VERSION = '0.1.1'
NAME = f'[PSV-JP]スカーレッドライダーゼクス Rev_v{VERSION}_简体中文_静态验证版_20261204.zip'

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')

def main():
    stage = W / 'stage'
    stage.mkdir(exist_ok=True)
    docs = stage / '说明与许可'
    docs.mkdir(exist_ok=True)
    summary = json.loads((W / 'translation_summary.json').read_text('utf8'))
    resource = json.loads((W / 'resource_report.json').read_text('utf8'))
    font = json.loads((W / 'font/font_report.json').read_text('utf8'))
    native = json.loads((W / 'native/independent_native_report.json').read_text('utf8'))
    sfo = json.loads((W / 'source_sfo.json').read_text('utf8'))
    layout = json.loads((W / 'layout_records.json').read_text('utf8'))
    layout_summary = {}
    for kind in sorted({r['layout'] for r in layout}):
        rows = [r for r in layout if r['layout'] == kind]
        layout_summary[kind] = dict(records=len(rows), max_rows=max((r['rows'] for r in rows)), max_width_name5=max([v for r in rows for v in r.get('row_widths_name5', [])], default=None))
    report = dict(title='スカーレッドライダーゼクス Rev', title_id='PCSG00745', platform='PSV', version=VERSION, release_status='static-verified candidate; runtime untested', source_metadata=sfo, source_cpk_sha256=resource['source_cpk_sha256'], source_pkg_sha256='19c218cecf057916864ae82ac467c97a6ef33a7a92288aacd7c79133316dda11', source_eboot_sha256='853df7212792b7c4d8a62d77c34503ee4a4c6eb89dce06c8176f96264c1a0651', official_update_support='Only supplied base package, APP_VER01.00/VERSION01.01; no additional update verified.', translations=summary, font=font, resource=resource, layout=layout_summary, runtime_tested=False, bootability_verified=False, native_container='C0 unsigned clear/compressed SELF; matching original layout, original retail signature not valid', compiler_check='Bundled luac could not start: missing MSVCR120D.dll (0xC0000135). All changed Lua literals and non-target lexical tokens independently read back; added display adapter manually checked.', image_text_translated=False, signed_system_trophies_translated=False, system_ime_and_launcher='OS-owned keyboard/buttons/launcher follow the installed PSV system; no firmware or system font replacement.', translation_source='Supplied SQLite machineTrans.rengong, archive explicitly says DeepSeek-V4.1-Flash machine translation, unproofread; direct supplements authored in this conversation.', donor_rows=23449, dialogue_pages=23620, choice_groups=608, choice_strings=1386, translated_records=summary['records'], non_target_members_preserved=resource['unchanged_packed_members'], soft_wrap_only_after_freeze=True, macro_order_and_count_preserved=True, original_click_boundaries_preserved=True, all_non_target_script_tokens_preserved=True, known_limits=['No game, emulator or hardware launched; render/GPU behavior, peak font memory and bootability unverified.', 'Independent signed PSV trophy metadata kept original; 36 trophies remain Japanese in OS trophy screens/notifications.', 'Image-contained text excluded, including image menus/character database/titles where carried by textures.', 'Donor prose is not fully human-proofread.', 'GB2312 and retained kana/Latin/symbols supported for custom names; arbitrary Unicode names not guaranteed.'])
    dump(docs / '检查摘要.json', report)
    readme = f"《スカーレッドライダーゼクス Rev》简体中文补丁 v{VERSION}{_ptp_config.value('text_data_659ae26e35')}{font['output_bytes']:,}{_ptp_config.value('text_data_21f6a1c023')}"
    (stage / '使用说明.txt').write_text(readme, 'utf8')
    shutil.copyfile(W / 'database/LICENSE', docs / '译库原许可_CC-BY-NC-ND-4.0.txt')
    shutil.copyfile(W / 'database/说明.txt', docs / '译库原始说明.txt')
    shutil.copyfile(Path(_ptp_config.value('input_c3a1f88471')), docs / '字体许可_OFL-1.1.txt')
    shutil.copyfile(W / 'trophy_reference.json', docs / '系统奖杯中文参考_未应用.json')
    preview = DURABLE / '字体预览'
    shutil.copyfile(preview / '原版与思源宋体_十字对比.png', docs / '已确认的十字字体预览.png')
    shutil.copyfile(preview / '中文字体来源.json', docs / '字体来源.json')
    dump(docs / '字库最终覆盖与样字一致性.json', font)
    dump(docs / '原生加载改动检查.json', native)
    (docs / '排版依据.txt').write_text(_ptp_config.value('text_data_ac6348c7a9'), 'utf8')
    DURABLE.mkdir(parents=True, exist_ok=True)
    dump(DURABLE / '制作与验证摘要.json', report)
    (DURABLE / '使用说明.txt').write_text(readme, 'utf8')
    audit = ['translation_ledger_frozen.json', 'translation_summary.json', 'layout_records.json', 'layout_needs_review.json', 'legacy_marker_reviewed.json', 'phrase_review_decisions.json', 'phrase_second_review.json', 'phrase_third_review.json', 'phrase_breaks.json', 'latin_phrase_review_41.json', 'latin_phrase_review_decisions.json', 'script_report.json', 'resource_report.json', 'source_sfo.json', 'trophy_reference.json', 'font/font_report.json', 'font/required_final_characters.txt', 'native/native_report.json', 'native/independent_native_report.json']
    with zipfile.ZipFile(DURABLE / '审计台账.zip', 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in audit:
            z.write(W / name, name)
    code = DURABLE / '本作构建与检查源码'
    code.mkdir(exist_ok=True)
    for p in W.glob('*.py'):
        shutil.copyfile(p, code / p.name)
    old = preview / 'SHA256_预览文件.json'
    history = preview / 'SHA256_预览文件_确认前.json'
    if old.exists() and (not history.exists()):
        shutil.copyfile(old, history)
    dump(old, {p.name: sha(p) for p in sorted(preview.iterdir()) if p.is_file() and p not in (old, history)})
    files = [dict(path=p.relative_to(stage).as_posix(), size=p.stat().st_size, sha256=sha(p)) for p in sorted(stage.rglob('*')) if p.is_file() and p.name != 'manifest.json']
    manifest = dict(game=report['title'], title_id='PCSG00745', platform='PSV', version=VERSION, runtime_tested=False, bootability_verified=False, source=report['source_metadata'], supported_source_cpk_sha256=resource['source_cpk_sha256'], supported_source_eboot_sha256=report['source_eboot_sha256'], runtime_file_whitelist=[r['path'] for r in resource['overlay_files']], files=files)
    dump(stage / 'manifest.json', manifest)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive = OUTPUT / NAME
    assert not archive.exists(), archive
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(stage).as_posix())
    result = dict(path=str(archive), size=archive.stat().st_size, sha256=sha(archive), final_zip_verified=False, runtime_tested=False, bootability_verified=False)
    dump(W / 'release_identity.json', result)
    print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()

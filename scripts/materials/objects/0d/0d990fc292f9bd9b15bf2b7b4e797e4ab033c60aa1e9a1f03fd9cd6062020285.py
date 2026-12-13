"""Create a new manual-copy Atmosphere release; never touch an older release."""
import _ptp_source_config_2e42e111e8 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import zipfile
HERE = Path(__file__).resolve().parent
OUTPUT = Path(_ptp_config.value('input_ad2b51151c'))
NAME = '[NS-JP]戦場の円舞曲_v1.1.0_简体中文补译排版补丁_20261206.zip'
TITLE = '01002080191CE000'
BUILD = '38C13C15E6EDEACD16615B3AACFB5EBCCBDF1C90000000000000000000000000'
IPS_FOLDER = 'Senjou_SC_v110_20261206'
FONTS = Path(_ptp_config.value('input_00a19eec6a'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    destination = OUTPUT / NAME
    assert OUTPUT.is_dir() and (not destination.exists()), destination
    doc = HERE / 'release_documents'
    doc.mkdir(exist_ok=True)
    containers = json.loads((HERE / 'reports/container_release_proof.json').read_text('utf-8'))
    source = json.loads((HERE / 'source_verification.json').read_text('utf-8'))
    script = json.loads((HERE / 'reports/script_rebuild_proof.json').read_text('utf-8'))['counts']
    layout = json.loads((HERE / 'reports/layout_plan_proof.json').read_text('utf-8'))
    fonts = json.loads((HERE / 'font_ready/proof.json').read_text('utf-8'))
    native = json.loads((HERE / 'reports/tables_native_proof.json').read_text('utf-8'))
    assert fonts['status'] == 'BAKED_STATIC_PASS'
    payload = {f'atmosphere/contents/{TITLE}/romfs/CONTENTS/GAME.cpk': HERE / 'cpk_release/GAME.cpk', f'atmosphere/contents/{TITLE}/romfs/CONTENTS/SYSTEM.cpk': HERE / 'cpk_release/SYSTEM.cpk', f'atmosphere/exefs_patches/{IPS_FOLDER}/{BUILD}.ips': HERE / 'native_patch' / (BUILD + '.ips')}
    payload_records = []
    for member, path in payload.items():
        digest = sha(path)
        expected = native['native']['ips_sha256'] if path.suffix == '.ips' else containers[path.name]['output_sha256']
        assert digest == expected
        payload_records.append({'member': member, 'bytes': path.stat().st_size, 'sha256': digest})
    manifest = {'game': '戦場の円舞曲 for Nintendo Switch', 'patch_version': '1.1.0', 'built_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'platform': 'Nintendo Switch / Atmosphere', 'deployment': 'manual-copy', 'title_id': TITLE, 'build_id': BUILD, 'cnmt_content_version': source['content_version'], 'supported_original_resource_hashes': source['resources'], 'supported_main_nso_sha256': source['main_sha256'], 'supported_main_mapped_sha256': source['main_flat_sha256'], 'payloads': payload_records, 'script_rebuild': script, 'frozen_groups': 94941, 'translated_table_fields': 1908, 'native_prompts': 14, 'ordinary_dialogue_content_width_ui': layout['body_limit_ui'], 'native_instruction_changes': 0, 'font_preview_approved': True, 'runtime_tested': False, 'limitations': ['No game/emulator/GPU/hardware session was launched. Static and bounded CPU checks only.', 'Image-contained text is excluded. Native selectable name-input kana/Latin/symbol repertoire remains selectable.', 'The supplied rengong field is declared unproofread DeepSeek-V4.1-Flash translation, not human proofreading.', 'New missing-text translations were authored directly; the existing story donor was not fully retranslated or fully proofread.', 'Three internal native diagnostic strings remain Japanese; date-format 年月日 and numeral literals are valid Chinese too.', 'Only the exact source resources and Build ID listed here are supported.']}
    (doc / 'patch_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    instructions = f"《戦場の円舞曲 for Nintendo Switch》简体中文补译与排版补丁 v1.1.0\n制作日期：2026年12月6日\n\n适用版本\n标题ID：{TITLE}\n程序Build ID：{BUILD}{_ptp_config.value('text_data_bfb4f88dd4')}{TITLE}/romfs/CONTENTS/GAME.cpk\natmosphere/contents/{TITLE}/romfs/CONTENTS/SYSTEM.cpk\natmosphere/exefs_patches/{IPS_FOLDER}/{BUILD}{_ptp_config.value('text_data_13a87ecd6e')}"
    (doc / '使用说明.txt').write_text(instructions, 'utf-8-sig')
    donor = json.loads((HERE / 'reports/donor_intake.json').read_text('utf-8'))
    (doc / '译库原说明.txt').write_text(donor['documents']['说明.txt'], 'utf-8-sig')
    with zipfile.ZipFile(donor['archive']) as archive:
        (doc / 'LICENSE-Translation-CC-BY-NC-ND-4.0.txt').write_bytes(archive.read('LICENSE'))
    provenance = json.loads((FONTS / 'FONT_PROVENANCE.json').read_text('utf-8'))
    sanitized = {'author_repositories': provenance['author_repositories'], 'fonts': []}
    for record in fonts['fonts']:
        path = FONTS / record['family']
        sanitized['fonts'].append({'filename': path.name, 'bytes': path.stat().st_size, 'sha256': sha(path), 'used_by': record['font'], 'raster_settings': record['settings']})
    (doc / 'FONT_SOURCES.json').write_text(json.dumps(sanitized, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    files = dict(payload)
    for path in doc.iterdir():
        files['licenses/' + path.name if path.name.startswith('LICENSE-') else path.name] = path
    for name in ('LICENSE-ChillRoundF.txt', 'LICENSE-SourceHanSerif.txt'):
        files['licenses/' + name] = FONTS / name
    hashes = {name: sha(path) for name, path in files.items()}
    sums = ''.join((f'{digest}  {name}\n' for name, digest in sorted(hashes.items())))
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, name)
            print('PACKED', name, flush=True)
        archive.writestr('SHA256SUMS.txt', sums)
    receipt = {'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination), 'payloads': payload_records, 'verified': False, 'runtime_tested': False}
    (HERE / 'reports/release_package.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(receipt, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()

"""Create a new manual Atmosphere delta package; never overwrite a release."""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
import hashlib
import json
from pathlib import Path
import zipfile
WORK = Path(__file__).resolve().parent
TITLE = '0100E6A027760000'
BUILD = 'CE44BA2153B9F59F48BB1FBDB41B353A1E6EDA9F000000000000000000000000'
VERSION = '1.1.1'
NAME = f'[NS-JP]ソラユメ_v{VERSION}_简体中文补丁_20261205.zip'
ROM = f'atmosphere/contents/{TITLE}/romfs/'
IPS = f'atmosphere/exefs_patches/Sorayume_ZH_v{VERSION}/{BUILD}.ips'
FONTS = Path(_ptp_config.value('input_755f412a0d'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def metadata(blob, role):
    return {'bytes': len(blob), 'sha256': sha(blob), 'role': role}

def main():
    approval = json.loads((WORK / 'FONT_APPROVAL_USER_RECORD.json').read_text('utf-8'))
    assert approval['approved_revision'] == 4 and approval['message'] == '行'
    source = json.loads((WORK / 'source_verification.json').read_text('utf-8'))
    layout = json.loads((WORK / 'layout_ready/proof.json').read_text('utf-8'))
    native = json.loads((WORK / 'native_ready/proof.json').read_text('utf-8'))
    files = [f'{s}.{e}' for s in ('SCRDATA', 'FONTDATA') for e in ('BIN', 'ARC')]
    files += [f'omake/{n:02d}st.dat' for n in range(1, 9)]
    payload = {ROM + name: (WORK / 'payload_ready' / name).read_bytes() for name in files}
    payload[IPS] = (WORK / 'native_ready' / f'{BUILD}.ips').read_bytes()
    assert len(payload) == 13
    provenance = json.loads((FONTS / 'FONT_PROVENANCE.json').read_text('utf-8'))
    provenance['selected_for'] = 'Sorayume Switch JP base v1.1.1 Chinese delta patch; approved v4 on 2026-12-05'
    provenance['approved_sample'] = '天地日月山川花草春秋'
    provenance['preview_revision'] = 4
    provenance['native_runtime_font_size_outline_and_line_pitch'] = 'unchanged'
    provenance['glyph_policy'] = 'Chinese Han replacement, original non-Han retained; logical ·/— retain wording and use original ・/― appearance'
    install = f"《ソラユメ》Nintendo Switch 简体中文补丁 v{VERSION}\n制作日期：2026-12-05\n\n适用范围\n日本版基础游戏，Title ID：{TITLE}\nCNMT ContentVersion：0（基础版；这不是补丁版本号）\nNSO Build ID：{BUILD}{_ptp_config.value('text_data_82a1688a6d')}{TITLE}/romfs/SCRDATA.BIN\n   SD卡:/{IPS}{_ptp_config.value('text_data_7f0ce98d89')}{VERSION}{_ptp_config.value('text_data_0b69f3c35a')}{TITLE}/romfs/）\n" + '\n'.join(files) + f"\n\n另有1个原生文字数据差分：{IPS}{_ptp_config.value('text_data_06157bc9ce')}"
    notes = f"补译与排版说明 · v{VERSION}{_ptp_config.value('text_data_2ea3bdde29')}{layout['counts']['pages_evaluated_above_15']}条主消息触发长度评估；{layout['counts']['records_with_new_soft_breaks']}{_ptp_config.value('text_data_20e44de734')}"
    docs = {'安装说明.txt': install.encode('utf-8'), '补译与验证说明.txt': notes.encode('utf-8'), 'licenses/ChillRoundF-OFL.txt': (FONTS / 'LICENSE.txt').read_bytes(), 'licenses/SourceHanSerif-OFL.txt': (FONTS / 'LICENSE-SourceHanSerif.txt').read_bytes(), 'licenses/FONT_PROVENANCE.json': (json.dumps(provenance, ensure_ascii=False, indent=2) + '\n').encode('utf-8')}
    docs['SHA256SUMS.txt'] = ('\n'.join((f'{sha(blob)}  {name}' for name, blob in sorted(payload.items()))) + '\n').encode('utf-8')
    manifest = {'game': 'ソラユメ', 'platform': 'Nintendo Switch / Atmosphère', 'patch_version': VERSION, 'date': '2026-12-05', 'title_id': TITLE, 'build_id': BUILD, 'content_version': 0, 'supported_original_program_nca_sha256': source['program_sha256'], 'supported_original_main_nso_sha256': source['main_sha256'], 'supported_original_romfs': source['romfs'], 'files': {name: metadata(blob, 'native_text_ips32' if name == IPS else 'romfs_override') for name, blob in sorted(payload.items())}, 'documentation_files': {name: metadata(blob, 'documentation_or_license') for name, blob in sorted(docs.items())}, 'approved_font_preview_revision': 4, 'runtime_tested': False, 'code_bytes_unchanged': native['code_bytes_unchanged'], 'images_excluded': True, 'translation_services_called': 0, 'deployment': 'manual exact-whitelist overlay; no installer', 'audit_input_sha256': {name: sha((WORK / name).read_bytes()) for name in ['text_plan/frozen_records.jsonl', 'layout_ready/records.jsonl', 'fonts_ready/proof.json', 'native_ready/proof.json', 'native_encoding_cpu_proof.json', 'native_loader_cpu_proof.json', 'native_layout_cpu_proof.json', 'final_script_coverage.json', 'romfs_carrier_coverage.json']}}
    docs['manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    destination = WORK / 'release_candidate' / NAME
    destination.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, blob in sorted({**payload, **docs}.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 12, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 33188 << 16
            z.writestr(info, blob, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    result = {'candidate': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'runtime_files': len(payload), 'requires_independent_final_readback': True, 'runtime_tested': False}
    (WORK / 'release_candidate_receipt.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()

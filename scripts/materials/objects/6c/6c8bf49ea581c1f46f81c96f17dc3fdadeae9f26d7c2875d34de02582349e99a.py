"""Versioned manual Switch overlay; do not overwrite any accepted release."""
import _ptp_source_config_af7950bb33 as _ptp_config
import json
import zipfile
from project import *
FILENAME = '[NS-JP]神凪ノ杜 五月雨綴り_v1.0.1_简体中文补丁_霞鹜文楷_20261206.zip'
DESTINATION = Path(_ptp_config.value('input_d7ea9acf82')) / FILENAME
CANDIDATE = WORK / 'release_candidate' / FILENAME
RUNTIME = ['Data/data.unity3d', 'Data/StreamingAssets/ab_switch/data', 'Data/StreamingAssets/ab_switch/script', 'Data/Managed/Metadata/global-metadata.dat']
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def main():
    intake = load(WORK / 'intake.json')
    assert file_sha(BASELINE) == intake['baseline']['sha256']
    assert load(REPORT / '字体预览确认记录.json')['build_authorized']
    payload = {PREFIX + rel: (WORK / 'stage' / (PREFIX + rel)).read_bytes() for rel in RUNTIME}
    font_dir = ROOT / 'resources/fonts/文鼎PL简报宋'
    candidates = ROOT / 'resources/fonts/Kannagi_candidates_20261205'
    for name in ('ARPHICPL_original_english.TXT', 'ARPHICPL_original_big5.TXT', 'ARPHICPL_original_gb.TXT', 'Debian_copyright_2.11-16.txt'):
        payload['licenses/arphic/' + name] = (font_dir / name).read_bytes()
    payload['licenses/SourceHanSerif_OFL_1.1.txt'] = (candidates / 'SourceHanSerif_LICENSE.txt').read_bytes()
    payload['licenses/translation_archive_LICENSE.txt'] = (WORK / 'baseline/LICENSE').read_bytes()
    sources = load(font_dir / '神凪_来源与授权_20261206.json')
    sources['fallback_proposal']['approved'] = True
    sources['fallback_proposal']['usage'] = 'Approved v7 preview; used only for codepoints absent from AR PL SungtiL GB'
    sources['approval_record'] = load(REPORT / '字体预览确认记录.json')
    payload['字体来源与授权.json'] = encoded(sources)
    payload['字体修改说明.txt'] = _ptp_config.value('text_data_fe055c30fc').encode('utf-8')
    scripts = load(WORK / 'scripts_audit.json')
    manifest = {'game': '神凪ノ杜 五月雨綴り', 'platform': 'Nintendo Switch', 'title_id': TITLE, 'supported_game_version': '1.0.0 (CNMT version 0)', 'patch_revision': '1.0.1', 'date': '2026-12-06', 'build_id': '11071212FE0B5070CCAA964C3200C78E00000000000000000000000000000000', 'source_nsp_sha256': intake['source']['sha256'], 'baseline_zip_sha256': intake['baseline']['sha256'], 'database_archive_sha256': intake['database']['sha256'], 'translation_source': 'Supplied SQLite: DeepSeek-V4.1-Flash machine translation, unreviewed as declared by archive; existing Chinese wording retained', 'direct_supplements': {'native_literals': 6, 'reusable_ui_strings': 4}, 'layout': {'dialogue': 36676, 'choices': 138, 'changed_dialogue': scripts['counts']['changed_dialogue'], 'frozen_body_wording_unchanged': True, 'body_font_size': 52, 'max_rows': 3, 'native_width': 1269.199951171875, 'native_height': 207.72003173828125, 'dynamic_name_maximum': 5, 'no_line_balancing_objective': True}, 'font': {'primary': '文鼎PL简报宋 / AR PL SungtiL GB v2.11', 'missing_glyphs': '思源宋体 SC Regular', 'glyphs': 11629, 'synthetic_bold_native_pixels': 0.25, 'approved_preview': 'v7_arpl_bold'}, 'chapter_lookup_name_corrections': 2, 'deployment': 'Manual Atmosphere LayeredFS overlay; copy only the atmosphere folder', 'exe_fs_modified': False, 'runtime_tested': False, 'known_limits': ['No hardware or emulator runtime test', 'Image-baked text excluded as requested', 'Existing machine-translated corpus is not represented as fully human proofread', 'Custom name coverage is native mapping plus GB repertoire, not arbitrary Unicode'], 'supported_original_payloads': [r for r in intake['resources'] if r['path'] in RUNTIME], 'payloads': [{'path': path, 'bytes': len(raw), 'sha256': digest(raw)} for path, raw in payload.items() if path.startswith('atmosphere/')]}
    payload['patch-manifest.json'] = encoded(manifest)
    payload['安装说明.txt'] = f"《神凪ノ杜 五月雨綴り》简体中文补丁 1.0.1（2026-12-06）\n\n适用：日版 Nintendo Switch，游戏本体1.0.0，Title ID {TITLE}{_ptp_config.value('text_data_b0efe147d9')}{TITLE}{_ptp_config.value('text_data_2b5b391af2')}".encode('utf-8')
    payload['SHA256SUMS.txt'] = ''.join((f'{digest(raw)}  {name}\n' for name, raw in sorted(payload.items()))).encode('utf-8')
    CANDIDATE.parent.mkdir(parents=True, exist_ok=True)
    assert not CANDIDATE.exists(), 'Use a new candidate filename rather than overwrite a ZIP'
    with zipfile.ZipFile(CANDIDATE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in sorted(payload.items()):
            z.writestr(name, raw)
    save(WORK / 'release_build.json', {'candidate': str(CANDIDATE), 'destination': str(DESTINATION), 'bytes': CANDIDATE.stat().st_size, 'sha256': file_sha(CANDIDATE), 'members': [{'path': name, 'bytes': len(raw), 'sha256': digest(raw)} for name, raw in sorted(payload.items())], 'status': 'candidate awaiting independent final-ZIP readback', 'runtime_tested': False})
    progress('已生成独立候选压缩包，准备从压缩包实际字节复核；校验通过后才复制到指定NS成品目录，旧版不覆盖。')
if __name__ == '__main__':
    main()

"""Audit original-file text-only UI candidate without installing it.

The user previously rejected a DLL route. This audit does not grant permission
to edit the installed game's existing managed assembly.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
from project import WORK, DURABLE, log, save, sha
ROOT = WORK / 'diagnostic_aot_v67_20261205'
sys.path.insert(0, str(ROOT))
from build_original_layout_strings import metadata_streams, decode_us

def main():
    reportdir = DURABLE / '辞典与描边修订_20261205'
    reportdir.mkdir(exist_ok=True)
    output = reportdir / '辞典原文件文本数据候选_只读核验.json'
    assert not output.exists()
    source_path = WORK / 'dec/Media/Managed/Assembly-CSharp.dll'
    candidate = ROOT / 'Media/Managed/Assembly-CSharp.dll'
    assert sha(source_path) == 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472'
    assert sha(candidate) == '3f8f53c2fa0a8f569348a16e6a8d1c89426b8d69fe9deaba24de1249601cca1f'
    source, target = (source_path.read_bytes(), candidate.read_bytes())
    assert len(source) == len(target)
    source_streams, target_streams = (metadata_streams(source), metadata_streams(target))
    assert source_streams == target_streams
    safe = json.loads((ROOT / 'safe_slot_ledger.json').read_text('utf-8'))
    long = json.loads((ROOT / 'native_long_strings_candidate/native_redirection_ledger.json').read_text('utf-8'))
    mask = bytearray(len(source))
    for row in safe:
        start, length = (row['file_offset'], row['allocated_bytes'])
        mask[start:start + length] = b'\x01' * length
        assert decode_us(target, start)[0] == row['target']
    different = [i for i, (a, b) in enumerate(zip(source, target)) if a != b]
    assert all((mask[i] for i in different)), 'Candidate changes outside original audited text slots.'
    ids = {field for row in safe for field in row['planned_fields']}
    long_ids = {field for row in long for field in row['planned_fields']}
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    tips = [r for r in plan if r.get('table', '').endswith('.tips')]
    assert len(tips) == 966
    remaining = [r for r in tips if r.get('id') not in ids]
    screenshot = [r for r in tips if r.get('row') in ({'Sqt.DC.tips': 86, 'Sqt.EVE.tips': 130, 'Sqt.HM.tips': 100, 'Sqt.SM.tips': 94}.get(r.get('table')),)]
    screenshot = [r for r in screenshot if r['column'] in ('word', 'explain')]
    assert len(screenshot) == 8
    assert all((r['id'] in ids for r in screenshot))
    report = {'status': 'existing_original_layout_text_only_candidate_readback_pass_not_installed', 'source_file': str(source_path), 'source_sha256': sha(source_path), 'candidate': str(candidate), 'candidate_sha256': sha(candidate), 'candidate_bytes': len(target), 'changed_bytes': len(different), 'changes_only_within_audited_original_us_string_allocations': True, 'all_other_bytes_including_methods_type_tables_mvid_metadata_headers_identical': True, 'new_methods_types_or_external_dll_added': False, 'glossary_visible_fields': 966, 'glossary_fields_covered_by_text_only_candidate': sum((r.get('id') in ids for r in tips)), 'glossary_fields_not_covered_by_text_only_candidate': len(remaining), 'other_uninstalled_long_string_prototype_coverage': sum((r.get('id') in ids | long_ids for r in tips)), 'all_8_screenshot_heading_definition_fields_present': True, 'screenshot_translations': screenshot, 'remaining_glossary_fields': remaining, 'requires_user_decision_before_installed_original_dll_is_modified': True, 'reason': 'Original glossary is compiled into the game-owned Assembly-CSharp.dll. User previously requested no DLL route; a resource-only font edit does not translate this table.', 'installed_game_changed': False, 'runtime_tested': False, 'full_ui_localization_complete': False}
    save(output, report)
    definitions = [r for r in screenshot if r['column'] == 'explain']
    text = '# 辞典漏翻定位与原文件文字数据方案\n\n'
    text += '2026-12-05。截图已确认游戏能推进到剧情及辞典；这不是本代理运行游戏的结果，也不代表全路线验收。\n\n'
    text += _ptp_config.value('text_data_fce9378583')
    text += '## 截图词条已核对的译文\n\n'
    text += '标题：山手BOYS。\n\n'
    text += '\n'.join(('- ' + r['table'] + '：' + r['target'].replace('<br>', ' / ') for r in definitions)) + '\n\n'
    text += '## 可审阅的现有原结构候选\n\n'
    text += f'候选位置：`{candidate}`。SHA256：`{sha(candidate)}`。\n\n'
    text += _ptp_config.value('text_data_2342d69d24')
    text += '## 当前决定边界\n\n'
    text += _ptp_config.value('text_data_a451523068')
    text += '描边可单独在字体纹理和游戏已有材质中调整，不要求修改DLL；本轮小字库预览亦未安装。\n'
    (reportdir / '辞典漏翻定位与候选说明.md').write_text(text, encoding='utf-8')
    log(_ptp_config.value('text_data_1118b353fe'))
    print(json.dumps({k: v for k, v in report.items() if k not in ['remaining_glossary_fields', 'screenshot_translations']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

"""Record acceptance, then establish the FD source and actual font metrics."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from copy import deepcopy
import json
import sys
import hashlib
from fd_common import ROOT, OLD, MAIN, DURABLE, MAIN_DOC, SKILL, load, save, sha, log
import UnityPy

def main():
    accepted_zip = Path(_ptp_config.value('input_102300f7d9'))
    assert sha(accepted_zip) == '265ab3f6359b6e42c4b989d7e626ec70015165274be749428f1f91a5b0b7de5a'
    acceptance = {'version': '0.2.2', 'user_accepted': True, 'user_message': '已验收。', 'scope': 'MAIN DISC v0.2.2; font family/style and independent-byte RGBA32 color path accepted by user.', 'package': str(accepted_zip), 'sha256': sha(accepted_zip), 'agent_runtime_tested': False, 'next_task': 'Take over linked idle FAN DISC task in this conversation; rebuild to MAIN standards using the same font.'}
    save(MAIN_DOC / '辞典与描边修订_20261205/v0.2.2_用户验收记录.json', acceptance)
    save(DURABLE / 'MAIN已验收基线.json', acceptance)
    sources = {'fd_original_dll': OLD / 'dec/Media/Managed/Assembly-CSharp.dll', 'fd_original_native_module': OLD / 'dec/Media/Modules/MonoAssembliesPSP2.suprx', 'fd_original_archive': OLD / 'dec/archive.psarc', 'fd_frozen_translations': OLD / 'translation/frozen_records.jsonl', 'fd_native_messages': OLD / 'translation/native_message_plan.json', 'fd_prior_patch': Path(load(OLD / 'release_record.json')['patch']), 'main_accepted_resources': MAIN / 'revision_ui_outline_20261205/outline_rgba32_v022/Media/resources.assets'}
    save(ROOT / 'input_lock.json', {name: {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)} for name, path in sources.items()})
    fd = UnityPy.load(str(OLD / 'extract/cache/psarc/Media/resources.assets'))
    md = UnityPy.load(str(sources['main_accepted_resources']))
    fo = {o.path_id: o for o in fd.objects}
    mo = {o.path_id: o for o in md.objects}
    fonts = {'fd': fo[5670].read_typetree(), 'main': mo[4384].read_typetree()}
    required = set()
    kinds = {}
    with (OLD / 'translation/frozen_records.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            required.update((ord(c) for c in row['target'] if c not in '\r\n\t\x00'))
            kinds[row['kind']] = kinds.get(row['kind'], 0) + 1
    for row in load(OLD / 'translation/native_message_plan.json'):
        required.update((ord(c) for c in row['target'] if c not in '\r\n\t\x00'))
    main_cps = {g['index'] for g in fonts['main']['m_CharacterRects']}
    fd_cps = {g['index'] for g in fonts['fd']['m_CharacterRects']}
    fields = ['m_Name', 'm_FontSize', 'm_LineSpacing', 'm_Ascent', 'm_DefaultStyle', 'm_PixelScale', 'm_Kerning', 'm_Material', 'm_Texture']
    comparison = {k: {field: v.get(field) for field in fields} for k, v in fonts.items()}
    shaders = []
    for pid, obj in fo.items():
        if obj.type.name == 'Shader':
            tree = obj.read_typetree()
            if tree['m_Name'] == mo[25].read_typetree()['m_Name']:
                shaders.append({'fd_path_id': pid, 'name': tree['m_Name'], 'raw_bytes_equal_to_accepted_main': obj.get_raw_data() == mo[25].get_raw_data()})
    report = {'fonts': comparison, 'original_fd_glyphs': len(fd_cps), 'accepted_main_glyphs': len(main_cps), 'required_text_codepoints': len(required), 'missing_from_accepted_main': sorted(required - main_cps), 'fd_original_mapping_missing_from_main': sorted(fd_cps - main_cps), 'fd_record_counts': kinds, 'matching_shader_candidates': shaders, 'source_objects': len(fo), 'runtime_tested': False}
    save(ROOT / 'intake_report.json', report)
    save(DURABLE / '接管与字体差异盘点.json', report)
    save(ROOT / 'plan.json', {'steps': [{'task': 'Source/native AOT and accepted-font compatibility audit', 'status': 'in_progress'}, {'task': 'Rebuild original-layout UI and remeasure semantic soft wraps', 'status': 'pending'}, {'task': 'Build matching font, native resources and PSV delta package', 'status': 'pending'}, {'task': 'Independently read final ZIP, native references and full corpus', 'status': 'pending'}], 'main_release_preserved': True, 'fd_old_release_preserved': True, 'game_or_emulator_launch_allowed': False, 'cleanup_authorized': False})
    log(_ptp_config.value('text_data_096f5277e3'))
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

"""Resolve direct-context gaps and speaker-prefix artifacts in candidate text."""
import _ptp_source_config_2defc25e90 as _ptp_config
from collections import Counter
from pathlib import Path
import json
import re
import sys
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import progress, save
VM_DIRECT = _ptp_config.value('vm_direct_6d617b6b1c')
STORY_DIRECT = {17105: {'translation_candidate_body': '那还用说吗……接下来才是重头戏！这可是给新手准备的「约会手册」哦★', 'review_note': 'Removed the donor speaker label that had been inserted into the dialogue.'}}

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text('utf8').splitlines()]

def main():
    report = next((p.parent for p in ROOT.glob('*/GrimmDC_PC_*/vm-surface-candidate-summary.json') if p.is_file()))
    vm_rows = read_jsonl(WORK / 'vm-surface-translation-candidates.jsonl')
    vm_by_offset = {row['offset']: row for row in vm_rows}
    for offset, target in VM_DIRECT.items():
        row = vm_by_offset[offset]
        assert row['role'] == 'unclassified_visible_vm_literal'
        row['translation_candidate'] = target
        row['provenance'] = 'direct_context_translation_of_runtime_string'
        row['review_status'] = 'reviewed_for_format_placeholders_and_newline'
    vm_counts = Counter((row['role'] for row in vm_rows))
    assert all((row.get('translation_candidate') for row in vm_rows))
    assert not any((re.search('[ぁ-ヿ]', row['translation_candidate']) for row in vm_rows))
    story_rows = read_jsonl(WORK / 'story-translation-candidates.jsonl')
    stripped_unknown = []
    for row in story_rows:
        if row.get('category') != 'story':
            continue
        if row.get('native_speaker_raw') == '？？？' and row.get('donor_source', '').startswith('？？？') and (row.get('translation_candidate_body') or '').startswith('？？？'):
            row['translation_candidate_body'] = row['translation_candidate_body'][3:]
            row['speaker_prefix_removed'] = True
            row['review_note'] = 'Removed the translated unknown-speaker label; the native nameplate remains separate.'
            stripped_unknown.append(row['index'])
        if row['index'] in STORY_DIRECT:
            row.update(STORY_DIRECT[row['index']])
            row['provenance'] = 'direct_context_correction_of_speaker_prefix_artifact'
    assert len(stripped_unknown) == 15, stripped_unknown
    assert not any((re.search('[ぁ-ヿ]', row.get('translation_candidate_body') or '') for row in story_rows if row.get('category') == 'story'))
    (WORK / 'vm-surface-translations-frozen.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in vm_rows)), encoding='utf8')
    (WORK / 'story-translations-frozen.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in story_rows)), encoding='utf8')
    save(report / 'surface-candidate-resolution.json', {'vm_records': len(vm_rows), 'vm_role_counts': dict(vm_counts), 'direct_vm_translations': len(VM_DIRECT), 'unresolved_vm': 0, 'story_rows': len(story_rows), 'unknown_speaker_prefixes_removed': len(stripped_unknown), 'speaker_prefix_correction': {'index': 17105, 'applied': True}, 'dynamic_name_macro_source_unchanged': True, 'database_inputs_modified': False, 'game_resource_modified': False, 'patch_built': False, 'runtime_tested': False})
    progress('已补译9条未分类脚本运行字串，并修正15条“？？？”名札重复及1条骷髅船长名前缀污染；动态姓名宏保留在原始载荷中，译库未改写。')
    print(json.dumps({'vm_records': len(vm_rows), 'vm_role_counts': dict(vm_counts), 'direct_vm_translations': len(VM_DIRECT), 'unknown_speaker_prefixes_removed': len(stripped_unknown), 'speaker_prefix_correction': 1}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

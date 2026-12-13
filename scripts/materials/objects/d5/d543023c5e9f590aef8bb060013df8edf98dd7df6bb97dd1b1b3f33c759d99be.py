"""Freeze wording separately from layout, preserving native names and IDs."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
from resume_intake import WORK, REPORT, save, progress
CONTROLS = re.compile('@(?:#[0-9a-fA-F]{6}|\\d{2}|[A-Z]{2})|%[sd]')

def main():
    rows = json.loads((REPORT / 'translation-intake.json').read_text(encoding='utf-8'))
    related_path = Path(_ptp_config.value('input_491a237a96'))
    related = json.loads(related_path.read_text(encoding='utf-8'))
    related_by_source = defaultdict(set)
    for row in related:
        if row['kind'] == 'nameplate':
            related_by_source[row['source']].add(row['target_frozen'])
    supplements = _ptp_config.value('supplements_f32bce0e58')
    name_targets = _ptp_config.value('name_targets_e461563e75')
    corrections = _ptp_config.value('corrections_a867137b2e')
    for row in rows:
        if row['kind'] == 'shared_visible_candidate':
            source = row['source']
            candidates = related_by_source.get(source, set())
            if source in name_targets:
                target = name_targets[source]
                provenance = 'Direct title-specific terminology alignment with Wind donor dialogue.'
            elif source in supplements:
                target = supplements[source]
                provenance = 'Direct supplement by current assistant, in game context.'
            else:
                assert len(candidates) == 1, (row['index'], source, candidates)
                target = next(iter(candidates))
                provenance = 'Reused reviewed same-source shared translation from Earth; exact Japanese source and controls checked, not indexed by row.'
            row.update(target_frozen=target, provenance=provenance)
            assert CONTROLS.findall(source) == CONTROLS.findall(target), row
        elif row['status'] == 'empty':
            row.update(target_frozen='', provenance='Original empty terminal slot preserved.')
        elif row['status'] == 'developer_test':
            source = row['source_flat']
            if 'を選んだ' in source:
                target = '选择了' + source.split('を')[0]
            elif '選択肢文' in source:
                target = source.replace('選択肢文', '选项文字')
            else:
                target = _ptp_config.value('text_mapping_4d70512bce').get(source, source)
            row.update(target_frozen=target, provenance='Direct retained developer/test-string supplement; no IDs removed.')
        else:
            target = row['target_candidate']
            assert target and '\x00' not in target
            if row['index'] in corrections:
                target, reason = corrections[row['index']]
                row['review_correction'] = {'before': row['target_candidate'], 'reason': reason}
            normalized = target.translate(str.maketrans({'種': '种', '術': '术', '這': '这', '臉': '脸'}))
            if normalized != target:
                row['simplified_character_correction'] = {'before': target, 'after': normalized, 'reason': 'Reviewed unambiguous traditional characters in otherwise simplified donor text.'}
                target = normalized
            count = row['source_flat'].count('『リリー』')
            assert target.count('莉莉') == count, row
            if count:
                target = target.replace('莉莉', '『莉莉』')
            assert target.count('『莉莉』') == count
            assert '\n' not in target and '\r' not in target
            row.update(target_frozen=target, provenance='Supplied artificialtrans.machineTrans.rengong; donor archive explicitly declares unproofread machine translation. Context/name-token matching checked; not claimed fully human proofread.')
    frozen = REPORT / 'translation-frozen.json'
    serialized = json.dumps(rows, ensure_ascii=False, indent=2)
    if frozen.exists() and frozen.read_text(encoding='utf-8') != serialized:
        history = REPORT / '措辞历史'
        history.mkdir(exist_ok=True)
        old = frozen.read_bytes()
        snapshot = history / ('translation-frozen-' + hashlib.sha256(old).hexdigest()[:12] + '.json')
        if not snapshot.exists():
            snapshot.write_bytes(old)
    frozen.write_text(serialized, encoding='utf-8')
    strings = [row['target_frozen'] for row in rows]
    required = set(''.join(strings))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    required.update(elf[581042:581555].decode('cp932').replace('\x00', ''))
    required.update('春花月天地心夢愛物語，。…―「」ＢＧＭＱｇｙ０１ABCxyz0123,.;!?')
    required.difference_update('\r\n\t\x00')
    assert all((ord(c) <= 65535 for c in required))
    (REPORT / 'final-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    audit = {'messages': sum((row['kind'] == 'message' for row in rows)), 'release_messages': sum((row['kind'] == 'message' and row['status'] not in ('empty', 'developer_test') for row in rows)), 'shared': sum((row['kind'] == 'shared_visible_candidate' for row in rows)), 'dynamic_name_rows': sum(('『莉莉』' in row['target_frozen'] for row in rows if row['kind'] == 'message')), 'dynamic_name_occurrences': sum((row['target_frozen'].count('『莉莉』') for row in rows if row['kind'] == 'message')), 'characters': len(required), 'fullwidth': sum((ord(c) > 127 for c in required)), 'translation_dataset_sha256': hashlib.sha256((REPORT / 'translation-frozen.json').read_bytes()).hexdigest(), 'related_shared_source': str(related_path), 'related_shared_sha256': hashlib.sha256(related_path.read_bytes()).hexdigest(), 'full_human_proofread': False, 'runtime_tested': False}
    save('translation-freeze-audit.json', audit)
    (WORK / 'shared_translations.tsv').write_text('\n'.join((str(r['index']) + '\t' + r['target_frozen'].replace('\n', '\\n') for r in rows if r['kind'] == 'shared_visible_candidate')) + '\n', encoding='utf-8')
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    progress(f"措辞已与换行分离冻结：{audit['release_messages']}条正式消息、192公共表项；{audit['dynamic_name_occurrences']}处姓名模板保留动态语义；所需{len(required)}字符，完整人工校对未声称。")
if __name__ == '__main__':
    main()

"""Water-specific reviewed wording, preserving message identities and macros."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from datetime import datetime
from pathlib import Path
import hashlib
import json
import re
WORK = Path(_ptp_config.value('input_8c641c0464'))
REPORT = Path(_ptp_config.value('input_4e42b2b1d9'))

def save(name, value):
    path = REPORT / name
    data = json.dumps(value, ensure_ascii=False, indent=2)
    if path.exists():
        old = path.read_text(encoding='utf-8')
        if old != data:
            backup = path.with_name(path.stem + '.before-r3' + path.suffix)
            if backup.exists():
                assert backup.read_text(encoding='utf-8') == old, ('Unexpected further wording drift', path)
            else:
                backup.write_text(old, encoding='utf-8')
            path.write_text(data, encoding='utf-8')
    else:
        path.write_text(data, encoding='utf-8')

def main():
    rows = json.loads((REPORT / 'translation-intake.json').read_text(encoding='utf-8'))
    specs = _ptp_config.value('specs_86dc143bc8')
    corrections_by_source = {}
    for index, (before, after, reason) in specs.items():
        assert rows[index]['index'] == index and rows[index]['target_candidate'] == before, index
        corrections_by_source[rows[index]['source_flat']] = (before, after, reason)
    direct = _ptp_config.value('direct_d3404dcb87')
    corrections = []
    supplements = []
    leftovers = []
    required = set()
    for row in rows:
        if row['status'] == 'empty':
            target = ''
            provenance = 'Original empty terminal slot retained.'
        elif row['status'] == 'developer_test':
            source = row['source_flat']
            if re.fullmatch('[０-９]+', source):
                target = source
                provenance = 'Original numeric display test retained character-for-character; its source line positions are layout-only.'
            else:
                target = direct[source]
                provenance = 'Direct supplement by the current assistant; potential display/debug text retained and translated, no external translation API.'
            supplements.append({'index': row['index'], 'source': source, 'target': target, 'provenance': provenance})
        else:
            target = row['target_candidate']
            assert target is not None
            provenance = 'Supplied machineTrans.rengong: donor declares unproofread DeepSeek machine translation. Exact/space/default-name-normalized source candidate checked for targeted anomalies; not full human proofreading. No external translation API.'
        if row['source_flat'] in corrections_by_source:
            before, after, reason = corrections_by_source[row['source_flat']]
            assert target == before
            corrections.append({'index': row['index'], 'source': row['source_flat'], 'before': before, 'after': after, 'reason': reason, 'provenance': 'Direct context correction by current assistant.'})
            target = after
        for before_word, after_word in (('魔術', '魔术'), ('生気', '生气'), ('生氣', '生气'), ('一隻', '一只')):
            if before_word in target:
                after = target.replace(before_word, after_word)
                corrections.append({'index': row['index'], 'source': row['source_flat'], 'before': target, 'after': after, 'reason': 'Unambiguous Simplified Chinese orthography ' + after_word + '.', 'provenance': 'Direct character-form correction by current assistant.'})
                target = after
        assert not any((c in target for c in '\n\r\x00'))
        count = row['source_flat'].count('『リリー』')
        assert target.count('莉莉') == count, row['index']
        dynamic = target.replace('莉莉', '『莉莉』') if count else target
        assert dynamic.count('『莉莉』') == count
        if re.search('[\\u3041-\\u3096\\u30a1-\\u30fa\\uff66-\\uff9d]|@(?:[A-Za-z#]|\\d)|%[sd]|[A-Za-z]{4,}', dynamic):
            leftovers.append({'index': row['index'], 'source': row['source_flat'], 'target': dynamic})
        row.update(target_reviewed_candidate=target, target_with_dynamic_tokens=dynamic, target_frozen=dynamic, provenance=provenance, review_status='Targeted source/context/orthography/name checks; not fully human proofread.')
        required.update(dynamic)
    assert not leftovers, leftovers
    save('translation-reviewed-candidates.json', rows)
    save('translation-messages-frozen.json', rows)
    save('reviewed-corrections.json', corrections)
    save('direct-supplements.json', supplements)
    terms = _ptp_config.value('terms_9792f40a89')
    consistency = []
    for jp, zh in terms.items():
        group = [r for r in rows if jp in r['source_flat']]
        missing = [r['index'] for r in group if zh not in r['target_frozen']]
        assert not missing, (jp, missing)
        consistency.append({'japanese': jp, 'chinese': zh, 'source_rows': len(group), 'missing_spelling_rows': missing})
    save('terminology-consistency.json', consistency)
    required.difference_update('\r\n\t\x00')
    (REPORT / 'candidate-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    audit = {'message_slots': len(rows), 'nonempty_messages': sum((bool(r['source_flat']) for r in rows)), 'frozen_messages_sha256': hashlib.sha256((REPORT / 'translation-messages-frozen.json').read_bytes()).hexdigest(), 'matched_donor_messages': sum((r['status'].endswith('candidate') for r in rows)), 'direct_supplement_slots': len(supplements), 'correction_records': len(corrections), 'dynamic_name_rows': sum((bool(r['dynamic_source_tokens']) for r in rows)), 'dynamic_name_occurrences': sum((r['target_frozen'].count('『莉莉』') for r in rows)), 'message_repertoire_characters': len(required), 'residual_kana_or_unexplained_controls': leftovers, 'full_human_proofread': False, 'no_external_translation_api': True, 'runtime_tested': False, 'layout_status': 'Pending Water-specific native display contract; source pages/identities preserved.'}
    save('candidate-review-summary.json', audit)
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} 水之章正文冻结：{len(rows)}槽、10238非空；10225译库匹配，13测试显示槽直接补齐/保留；{len(corrections)}修正记录；631动态名按原槽保留，假名/控制码扫描通过。等待水之章原生布局契约。\n"
    for path in (REPORT / 'progress.md', Path(_ptp_config.value('input_a185dc86bc'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

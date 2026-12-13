"""Freeze reviewed wording before the strictly lossless wrapping pass."""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import Counter
import re
from project import *
MACRO_CORRECTIONS = _ptp_config.value('macro_corrections_54a875fac9')

def main():
    records = json.loads((WORK / 'visible_script_records.json').read_text('utf8')) + json.loads((WORK / 'extra_visible_records.json').read_text('utf8'))
    supplements = {}
    for name in ['script_body_supplements.json', 'primary_field_supplements.json']:
        for r in json.loads((WORK / name).read_text('utf8')):
            supplements[r['role'], r['source']] = r
    correction_path = WORK / 'body_residual_corrections.json'
    residue = {r['id']: r for r in json.loads(correction_path.read_text('utf8'))} if correction_path.exists() else {}
    counts = Counter()
    missing = []
    corrections = []
    for r in records:
        sup = supplements.get((r['role'], r['source']))
        if sup:
            target = sup['target']
            provenance = sup.get('provenance', 'direct_context_review')
        elif 'candidate_translation' in r:
            target = r['candidate_translation']
            provenance = 'provided_sqlite_machine_translation_unproofread'
        else:
            missing.append({'id': r['id'], 'role': r['role'], 'source': r['source']})
            continue
        if r.get('db_id') in MACRO_CORRECTIONS and r['role'] == 'body':
            target = MACRO_CORRECTIONS[r['db_id']]
            provenance = 'database_wording_corrected_before_wrap_freeze'
            corrections.append({'id': r['id'], 'db_id': r['db_id'], 'source': r['source'], 'target': target})
        if r['id'] in residue:
            fix = residue[r['id']]
            assert fix['source'] == r['source']
            target = fix['target']
            provenance = fix['provenance']
        if '%name%' in r['source'] and '%name%' not in target:
            assert target.count('千寻') == r['source'].count('%name%'), r['id']
            target = target.replace('千寻', '%name%')
        assert target.count('%name%') == r['source'].count('%name%'), (r['id'], r['source'], target)
        assert '�' not in target, (r['id'], target)
        assert '\n' not in target and '\r' not in target and ('<br>' not in target), (r['id'], target)
        r['target'] = target
        r['provenance'] = provenance
        counts[r['role']] += 1
    save(WORK / 'script_translation_missing_final.json', missing)
    print('missing', len(missing), missing[:12], flush=True)
    assert not missing
    save(WORK / 'script_translation_frozen.json', records)
    save(DURABLE / '正文冻结前姓名与损坏译文修正.json', corrections)
    save(DURABLE / '剧本翻译覆盖.json', {'scripts': len({r['path_id'] for r in records}), 'records': len(records), 'roles': dict(counts), 'missing': 0, 'dynamic_macro_counts_verified': True, 'wording_frozen': True, 'runtime_tested': False})
    log(f"剧情及开场译文冻结完成：{len(records)}条显示字段、{len({r['path_id'] for r in records})}份脚本全部有译文。6处姓名重复/省略或损坏译文已在冻结前纠正；后续只增删软换行，逐条验证去换行正文一致。")
if __name__ == '__main__':
    main()

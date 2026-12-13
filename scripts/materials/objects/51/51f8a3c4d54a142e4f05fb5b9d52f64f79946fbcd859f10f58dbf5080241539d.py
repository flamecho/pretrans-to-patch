"""One-time, exact-text editorial review of the first layout candidate."""
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
WORK = Path(__file__).resolve().parent

def main():
    decisions = json.loads((WORK / 'wrap_decisions.json').read_text('utf-8'))
    phrases = [r for r in decisions if r['reason'] == 'word_boundary_needs_phrase_review']
    assert len(phrases) == 214
    revised = _ptp_config.value('revised_92bc772299')
    output = []
    for i, row in enumerate(phrases):
        left = revised.get(i, row['left'])
        assert row['text'].startswith(left), (i, left, row)
        assert 0 < len(left) <= len(row['left']), (i, left, row)
        output.append({'text': row['text'], 'left': left, 'reason': 'direct_semantic_phrase_review', 'first_pass_id': i})
    (WORK / 'phrase_wrap_overrides_v1.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), 'utf-8')
    path = WORK / 'translation_ledger.json'
    old = path.read_bytes()
    assert hashlib.sha256(old).hexdigest() == '266cc21cdea682f30526ca93a3ca266c318efc3a88db455dbb71748a9dfd8227'
    backup = WORK / 'translation_ledger_wording_v1.json'
    if not backup.exists():
        backup.write_bytes(old)
    obj = json.loads(old)
    changes = []
    for row in obj['records']:
        if row['file'].endswith('SRXFD_03_020_KAZUKI.SCE') and row['pool_offset'] == 2751:
            before = row['target_frozen']
            row['target_frozen'] = '林间树叶的沙沙声、风声、潺潺的水声，与大自然的音乐交织在一起，听着真美妙。@I@P'
            changes.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'source': row['source_raw'], 'before': before, 'after': row['target_frozen'], 'reason': 'Separate wording review: remove redundant literal phrasing while retaining all source sound images; wrapping itself remains wording-preserving'})
    assert len(changes) == 1
    obj['editorial_revision'] = 'v2_one_redundant_literal_retranslation'
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), 'utf-8')
    (WORK / 'wording_revision_v2.json').write_text(json.dumps(changes, ensure_ascii=False, indent=2), 'utf-8')
    print('Reviewed phrase decisions', len(output), 'Separate wording revisions', len(changes))
if __name__ == '__main__':
    main()

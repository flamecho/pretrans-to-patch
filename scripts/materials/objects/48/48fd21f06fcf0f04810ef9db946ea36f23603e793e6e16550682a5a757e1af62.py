"""Candidate matching against the hash-verified reading export; never patch it."""
from pathlib import Path
from collections import defaultdict, Counter
import hashlib
import json
import re
import sqlite3
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress

def normalized(text):
    return re.sub('[\\s\\u3000]+', '', text)

def main():
    source = WORK / 'historical-reading-reproduction.txt'
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '1e3a41f7a285d912ff837c5f7183595049a81d1f053c02736f63645c8a8af3a9'
    originals = raw.decode('utf-8-sig').splitlines()
    assert len(originals) == 25518
    selectors = [json.loads(line) for line in (WORK / 'historical-reading-audit/sources.jsonl').read_text('utf8').splitlines()]
    assert len(selectors) == len(originals)
    database = next((WORK / 'donor').glob('*.sqlite'))
    con = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
    exact = defaultdict(list)
    stripped = defaultdict(list)
    donor_characters = set()
    for row_id, source, machine, origin in con.execute('SELECT id,source,machineTrans,origin FROM artificialtrans'):
        translation = json.loads(machine or '{}').get('rengong')
        if not isinstance(translation, str) or not translation.strip():
            continue
        entry = {'donor_id': row_id, 'source': source, 'translation': translation}
        exact[source].append(entry)
        stripped[normalized(source)].append(entry)
        donor_characters.update(translation)
    counts = Counter()
    rows = []
    unmatched = []
    for index, text in enumerate(originals, 1):
        candidates = exact.get(text)
        mode = 'exact'
        if not candidates:
            candidates = stripped.get(normalized(text))
            mode = 'whitespace_only'
        if not candidates:
            status = 'missing'
            candidates = []
            unmatched.append({'line': index, 'source': text, 'previous': originals[index - 2] if index > 1 else None, 'next': originals[index] if index < len(originals) else None})
        elif len({c['translation'] for c in candidates}) != 1:
            status = 'ambiguous_' + mode
        else:
            status = 'candidate_' + mode
        counts[status] += 1
        rows.append({'line': index, 'source': text, 'native_selector': selectors[index - 1], 'matching_source_only': True, 'status': status, 'candidates': candidates})
    (REPORT / 'story-donor-candidates.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf8')
    save(REPORT / 'story-donor-unmatched.json', unmatched)
    save(REPORT / 'story-donor-summary.json', {'extraction_lines': len(originals), 'donor_rows': con.execute('SELECT count(*) FROM artificialtrans').fetchone()[0], 'counts': dict(counts), 'reviewed': False, 'provenance': 'Supplied archive declares unproofread machine translation.'})
    (REPORT / 'donor-required-characters.txt').write_text(''.join(sorted(donor_characters)), encoding='utf8')
    print(json.dumps({'rows': len(originals), 'counts': dict(counts), 'donor_characters': len(donor_characters)}, ensure_ascii=False, indent=2))
    print('UNMATCHED_SAMPLE', json.dumps(unmatched[:10], ensure_ascii=False))
    progress(f'完整资源重新生成的阅读稿25518行与历史哈希一致；译库精确/空白归一化候选统计{dict(counts)}。候选绑定原生记录标识并待语境核验；实际回写以含控制码的原始资源为准。')
if __name__ == '__main__':
    main()

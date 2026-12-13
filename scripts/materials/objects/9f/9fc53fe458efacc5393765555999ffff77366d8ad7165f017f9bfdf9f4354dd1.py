from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import collections
import datetime
import hashlib
import json
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent
PRIOR = Path(_ptp_config.value('input_7ad73834a1'))

def key(text):
    import unicodedata
    return ''.join(unicodedata.normalize('NFKC', text.replace('<br>', '')).split())

def main():
    sources = ['managed_translation_plan.json', 'primary_field_supplements.json', 'script_body_supplements.json']
    pool = collections.defaultdict(list)
    table_words = {}
    hashes = {}
    for name in sources:
        path = PRIOR / name
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        for item in data:
            source, target = (item.get('source'), item.get('target'))
            if not source or not isinstance(target, str):
                continue
            target = target.replace('<br>', '').replace('\r', '').replace('\n', '').replace('总裁', '社长')
            pool[key(source)].append({'source': source, 'target': target, 'file': str(path), 'origin_provenance': item.get('provenance'), 'role': item.get('role', item.get('column'))})
            if item.get('table', '').endswith('.tips') and item.get('column') in {'word', 'explain'}:
                table_words.setdefault((item['table'], item['row']), {})[item['column']] = (source, target)
    for identity, fields in table_words.items():
        if 'word' in fields and 'explain' in fields:
            source = '【' + fields['word'][0] + '】' + fields['explain'][0]
            target = '【' + fields['word'][1] + '】' + fields['explain'][1]
            pool[key(source)].append({'source': source, 'target': target, 'file': str(PRIOR / sources[0]), 'origin_provenance': 'same Japanese glossary title/explanation pair, local prior work', 'role': 'dictionary'})
    missing = json.loads((ROOT / 'extract/missing_translation_candidates.json').read_text(encoding='utf-8'))
    reused, identity, review, conflicts = ([], [], [], [])
    for record in missing:
        source = record['source']
        options = pool.get(key(source), [])
        values = {o['target'] for o in options}
        if len(values) == 1:
            reused.append({'id': record['id'], 'source': source, 'target': next(iter(values)), 'provenance': 'local_prior_translation_exact_nfkc_whitespace_source_candidate', 'donor_files': sorted({o['file'] for o in options}), 'kinds': record['kinds']})
        elif re.fullmatch('[A-Za-z0-9_ .!?（）()【】「」～〜―…、，。：:;；☆★♪♡♥＋+&－−-]+', source):
            identity.append({'id': record['id'], 'source': source, 'target': source, 'provenance': 'unchanged technical identifier / nonlinguistic symbols', 'kinds': record['kinds']})
        else:
            if len(values) > 1:
                conflicts.append({'id': record['id'], 'source': source, 'options': sorted(values)})
            review.append(record)
    folder = ROOT / 'translation'
    folder.mkdir(exist_ok=True)
    for name, data in [('reused_candidates.json', reused), ('unchanged_identifiers.json', identity), ('direct_supplement_todo.json', review), ('reuse_conflicts.json', conflicts), ('prior_source_hashes.json', hashes)]:
        (folder / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print('reuse', len(reused), 'identifiers', len(identity), 'direct remaining', len(review), 'conflicts', conflicts)
    print('direct kinds', collections.Counter((k for r in review for k in r['kinds'])))
    stamp = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    entry = f'\n- {stamp}：正在补齐独立显示字段；从同系列本地已有工作中找到{len(reused)}条原文完全对应（仅空白/NFKC差异）的译文候选，仅复用措辞与来源，不复用其他作品的字体批准、偏移或布局。{len(identity)}条确认为技术标识/符号原样保留；余{len(review)}条进入本任务直接补译/审校清单。\n'
    for path in [ROOT / 'progress.md', Path(_ptp_config.value('input_a03fda531f'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(entry)
if __name__ == '__main__':
    main()

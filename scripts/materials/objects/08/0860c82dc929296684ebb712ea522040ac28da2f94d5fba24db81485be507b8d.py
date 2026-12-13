raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from extract_project import invocation, strip_comments, SCRIPT_CALL, REWORD_CALL, reading_text, unquote, RECOVERED_TALK
import sqlite3

def main():
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen.jsonl').read_text(encoding='utf-8').splitlines()]
    mainrows = {(r['record_selector']['script'], r['record_selector']['source_line']): r for r in rows if r['kind'] in ('dialogue', 'novel_segment')}
    by_script = collections.defaultdict(list)
    rewords = []
    markup = collections.Counter()
    for path in sorted((SOURCE / 'Data/StreamingAssets/Script').glob('*.h')):
        for n, line in enumerate(strip_comments(path.read_text(encoding='utf-8-sig').splitlines()), 1):
            p = invocation(line, SCRIPT_CALL)
            if p:
                cmd, args = p
                by_script[path.stem].append((n, unquote(args[-1])))
            elif (path.stem, n) in RECOVERED_TALK:
                by_script[path.stem].append((n, RECOVERED_TALK[path.stem, n]['text']))
            p = invocation(line, REWORD_CALL)
            if p:
                rewords.append({'script': path.stem, 'line': n, 'args': p[1]})
    env = UnityPy.load(str(next(AA.glob('scenario_talk_data*.bundle'))))
    comparisons = collections.Counter()
    failures = []
    mapping = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        t = obj.read_typetree()
        if 'dataList' not in t:
            continue
        script = t['m_Name']
        src = by_script[script]
        if len(src) != len(t['dataList']):
            failures.append({'script': script, 'source_count': len(src), 'cache_count': len(t['dataList'])})
            continue
        for i, (n, text) in enumerate(src):
            cache = t['dataList'][i]
            expected = cache['text'].split('//')[0].rstrip()
            reason = 'exact' if text == cache['text'] else 'cache-comment' if text == expected else 'spaces' if text.replace(' ', '') == expected.replace(' ', '') else 'mismatch'
            comparisons[reason] += 1
            if reason == 'mismatch':
                failures.append({'script': script, 'line': n, 'index': i, 'source': text, 'cache': cache})
            mapping.append({'script': script, 'line': n, 'path_id': obj.path_id, 'cache_index': i, 'source_text': text, 'cache_text': cache['text'], 'basis': reason})
    for r in rows:
        for a, b in re.findall('#([^#]*?)#\\[([^]]*)\\]', r.get('source_text') or ''):
            markup['ruby', a, b] += 1
        for a in re.findall('\\$([^$]*)\\$', r.get('source_text') or ''):
            markup['dictionary', a, ''] += 1
    con = sqlite3.connect(f"file:{Path(_ptp_config.value('input_158c185e34')) / (GAME + '.sqlite')}?mode=ro", uri=True)
    donor = {s: json.loads(t).get('rengong', '') for s, t in con.execute('SELECT source,machineTrans FROM artificialtrans')}
    con.close()
    norm = {re.sub('\\s+', '', k): v for k, v in donor.items()}
    last = {}
    for r in rewords:
        source = unquote(r['args'][-1])
        speaker = unquote(r['args'][-3])
        reading = speaker.replace('&', 'サラ') + reading_text(source)
        r['reading'] = reading
        r['donor'] = donor.get(reading) or norm.get(re.sub('\\s+', '', reading))
        prev = [x for (sc, n), x in mainrows.items() if sc == r['script'] and n < r['line']]
        r['preceding'] = {k: prev[-1][k] for k in ('source_text', 'projected_body', 'projected_speaker')} if prev else None
    save_json(BUILD11 / 'cache_map.json', mapping)
    save_json(BUILD11 / 'cache_failures.json', failures)
    save_json(BUILD11 / 'reword_analysis.json', rewords)
    save_json(BUILD11 / 'markup_inventory.json', [{'type': k[0], 'base': k[1], 'reading': k[2], 'count': v} for k, v in markup.most_common()])
    print('CACHE', dict(comparisons), 'failures', len(failures), failures[:4])
    print('REWORDS', len(rewords), 'donor', sum((bool(x['donor']) for x in rewords)))
    print('MARKUP', len(markup), dict(collections.Counter({k[0]: sum((v for kk, v in markup.items() if kk[0] == k[0])) for k in markup})))
    print('MARKUP LIST', list(markup)[:160])
if __name__ == '__main__':
    main()

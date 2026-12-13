"""Current policy: omit ruby readings, retain dictionary spans and frozen wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import script_writer_v011 as writer
from continue_native_v011 import *
BUILD14 = WORK / 'build_v014_20261211'

def plan():
    BUILD14.mkdir(exist_ok=True)
    resolved = json.loads((BUILD11 / 'markup_resolved_v013.json').read_text(encoding='utf-8'))
    spans = json.loads((BUILD11 / 'markup_occurrences_v013.json').read_text(encoding='utf-8'))
    manual = json.loads((BUILD11 / 'markup_span_overrides_v013.json').read_text(encoding='utf-8'))
    byindex = {r['index']: r for r in resolved}
    dictionaries = collections.defaultdict(list)
    for i, r in enumerate(spans):
        if r['type'] != 'dictionary':
            continue
        p = manual.get(str(i), (byindex.get(i) or {}).get('target_base'))
        assert p is not None, (i, r)
        dictionaries[r['selector']['script'], r['selector']['source_line']].append((i, r, p))
    layout = {tuple(r['selector']): r for r in json.loads((BUILD11 / 'layout_overrides_v013.json').read_text(encoding='utf-8'))}
    extra = {('EV506-000', 241): '毕竟平井家的祖先，是与源赖光一同讨伐酒吞童子的男人，\\平井保昌――又名藤原保昌。', ('EV001-006', 36): '「&是对夜之眷属而言\\非常珍贵的高贵之血――蓝血的持有者」', ('EV407-006', 301): '「然后在我撑住的那段时间里……\\我想让你去完成一项非常重要的任务」'}
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen_v012.jsonl').read_text(encoding='utf-8').splitlines()]
    targets = {(r['record_selector']['script'], r['record_selector']['source_line']): r['projected_body'] for r in rows if r['kind'] in ('dialogue', 'novel_segment')}
    rw = json.loads((BUILD11 / 'reword_analysis.json').read_text(encoding='utf-8'))
    zs = []
    for start in (0, 100, 200, 300):
        zs.extend((BUILD11 / f'reword_zh_{start:03}.txt').read_text(encoding='utf-8').splitlines())
    targets.update({(r['script'], r['line']): t for r, t in zip(rw, zs)})
    result = {}
    audit = []
    ambiguous = []
    pending = []
    for key, t in targets.items():
        assert writer.remove_markup(t) == t, key
        if key in extra:
            plain = extra[key]
            assert writer.flat(plain) == t
        elif key in layout:
            plain = layout[key]['text']
            assert writer.flat(plain) == t
        else:
            plain = writer.wrap(t)
        intervals = []
        last = 0
        for i, r, p in sorted(dictionaries.get(key, []), key=lambda x: x[1]['start']):
            positions = [m.start() for m in re.finditer(re.escape(p), t)] if p else [last]
            forward = [a for a in positions if a >= last]
            if not forward:
                ambiguous.append({'index': i, 'selector': key, 'base': r['base'], 'target': p, 'text': t, 'reason': 'target ordering / overlap'})
                continue
            at = forward[0]
            last = at + len(p)
            intervals.append((at, last, i))
            audit.append({'index': i, 'selector': key, 'source': r['base'], 'target': p, 'range': [at, last]})
        breaks = []
        offset = 0
        for chunk in plain.split('\\')[:-1]:
            offset += len(chunk)
            pos = offset
            for a, b, _ in intervals:
                if a < pos < b:
                    pos = a
            if pos > 0:
                breaks.append(pos)
        markers = collections.defaultdict(list)
        for a, b, i in intervals:
            if a == b:
                markers[a].append((2, i, '$$'))
            else:
                markers[a].append((2, i, '$'))
                markers[b].append((0, i, '$'))
        for p in set(breaks):
            markers[p].append((1, 0, '\\'))
        text = ''
        for i in range(len(t) + 1):
            text += ''.join((v for _, _, v in sorted(markers[i])))
            if i < len(t):
                text += t[i]
        assert writer.flat(writer.remove_markup(text)) == t, key
        assert not writer.RUBY.search(text)
        result[f'{key[0]}:{key[1]}'] = text
        widths = [round(writer.width(x), 2) for x in text.split('\\')]
        if max(widths) > writer.MAXWIDTH or len(widths) > 3:
            pending.append({'selector': key, 'text': text, 'widths': widths, 'kind': 'reword' if key in {(r['script'], r['line']) for r in rw} else 'native'})
    save_json(BUILD14 / 'script_text_plan.json', result)
    save_json(BUILD14 / 'dictionary_span_audit.json', audit)
    save_json(BUILD14 / 'dictionary_placement_pending.json', ambiguous)
    save_json(BUILD14 / 'layout_pending.json', pending)
    save_json(BUILD14 / 'policy.json', {'ruby': 'removed; retain base wording only', 'dictionary': 'retain native $ spans and DICT_ON commands', 'user_instruction': '注音不用 直接删了', 'ruby_spans_removed': sum((r['type'] == 'ruby' for r in spans)), 'dictionary_spans': len(audit), 'ruby_not_restored': True, 'runtime_tested': False})
    print('Planned', len(result), 'ruby removed', sum((r['type'] == 'ruby' for r in spans)), 'dictionary', len(audit), 'placement pending', len(ambiguous), 'layout pending', len(pending))
    for r in ambiguous:
        print(json.dumps(r, ensure_ascii=False))
    for r in pending:
        print(json.dumps(r, ensure_ascii=False))

def build():
    texts = json.loads((BUILD14 / 'script_text_plan.json').read_text(encoding='utf-8'))
    assert not json.loads((BUILD14 / 'dictionary_placement_pending.json').read_text(encoding='utf-8'))
    writer.DELTA = BUILD14 / 'text_delta'
    writer.REPORT_ROOT = BUILD14
    writer.prepare_text = lambda key, t: texts[f'{key[0]}:{key[1]}']
    writer.main()
    report = json.loads((BUILD14 / 'script_writer_verification.json').read_text(encoding='utf-8'))
    report.update({'ruby_policy': 'removed; base text retained', 'dictionary_policy': 'preserved', 'dictionary_spans': len(json.loads((BUILD14 / 'dictionary_span_audit.json').read_text(encoding='utf-8'))), 'plan_sha256': sha((BUILD14 / 'script_text_plan.json').read_bytes())})
    save_json(BUILD14 / 'script_writer_verification.json', report)
if __name__ == '__main__':
    {'plan': plan, 'build': build}[sys.argv[1]]()

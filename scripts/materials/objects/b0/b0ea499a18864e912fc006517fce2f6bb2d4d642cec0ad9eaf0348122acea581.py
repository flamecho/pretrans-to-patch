"""Read-only semantic triage and native buffer constraints after line planning."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')

def visible(text):
    text = text.replace('#Name[1]', '片桐').replace('#Name[2]', '枫')
    return MACRO.sub('', text).replace('\t', '')

def expanded(text, stress=False):
    for part, default in ((1, '片桐'), (2, '枫')):
        text = text.replace(f'#Name[{part}]', '某' * 5 if stress else default)
    return text

def main():
    short, pause, four, failures = ({}, {}, {}, [])
    counters = Counter()
    maxima = {'field_bytes': 0, 'message_bytes': 0}
    frozen = (WORK / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    planned = (WORK / 'layout/pages.jsonl').open(encoding='utf-8')
    for original, line in zip(frozen, planned, strict=True):
        source, page = (json.loads(original), json.loads(line))
        assert (source['file'], source['group_index']) == (page['file'], page['group_index'])
        assert len(source['variants']) == len(page['variants'])
        for vi, (before, var) in enumerate(zip(source['variants'], page['variants'])):
            selector = f"{page['file']}:{page['group_index']}:{vi}"
            lines = var['lines']
            assert ''.join(lines) == before['text'] == var['text']
            assert ''.join((x.replace('#n', '') for x in var['field_values'])) == before['text']
            assert MACRO.findall(''.join(lines)) == MACRO.findall(before['text'])
            counters['variants'] += 1
            lengths = [len(visible(s).strip('「」『』（）“”‘’ \t\u3000')) for s in lines]
            key = '\n'.join(lines)
            item = {'selector': selector, 'lines': lines, 'visible_lengths': lengths, 'source': before['source'], 'widths': var['widths']}
            if len(lines) > 1 and (min(lengths) < 6 or max(lengths) > min(lengths) * 3.5):
                short.setdefault(key, item)
            if any((s.rstrip('」』）”’').endswith(('…', '‥', '—', '―')) for s in lines[:-1])):
                pause.setdefault(key, item)
            if len(lines) >= 4:
                four.setdefault(key, item)
            for stress in (False, True):
                parts = [expanded(x, stress) for x in var['field_values']]
                message = ''
                for part in parts:
                    maxima['field_bytes'] = max(maxima['field_bytes'], len(part.encode('utf-8')))
                    if len(part.encode('utf-8')) > 319:
                        failures.append({'selector': selector, 'reason': 'field buffer', 'stress': stress})
                    message = message + '#n' + part if message else part
                maxima['message_bytes'] = max(maxima['message_bytes'], len(message.encode('utf-8')))
                if len(message.encode('utf-8')) > 383:
                    failures.append({'selector': selector, 'reason': 'message buffer', 'stress': stress})
    report = {'counts': dict(counters), 'maximum_utf8_after_name_expansion': maxima, 'per_field_capacity_excluding_nul': 319, 'per_message_capacity_excluding_nul': 383, 'short_rows_unique': len(short), 'pause_cuts_unique': len(pause), 'four_rows_unique': len(four), 'failures': failures, 'runtime_tested': False, 'layout_sha256': sha((WORK / 'layout/pages.jsonl').read_bytes())}
    dump('layout/semantic_review_candidates.json', {'short_rows': list(short.values()), 'pause_cuts': list(pause.values()), 'four_rows': list(four.values())})
    dump('layout/audit.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    for kind, items in (('SHORT', short), ('PAUSE', pause), ('FOUR', four)):
        print('\n' + kind)
        for value in list(items.values())[:100]:
            print(value['selector'], value['visible_lengths'], ' / '.join(value['lines']))
    progress(f"修订换行完成：{counters['variants']}个分支正文一致，姓名展开后单字段最大{maxima['field_bytes']}字节、整页最大{maxima['message_bytes']}字节；待人工复核短行{len(short)}种、停顿断点{len(pause)}种、四行页{len(four)}种。")
if __name__ == '__main__':
    main()

# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Palais de Carnaval and its bundled Palais de Reine Omnibus stories."""
from pathlib import Path
import argparse, hashlib, json, re
from collections import Counter
from ayanomiya_extract import archive_members, parse_script, reachable_nodes, tokens

def wrap(speaker, body):
    if not speaker.strip():
        return body
    if not body.lstrip(' \t\u3000').startswith(('「', '『', '（', '(')):
        body = '「' + body + '」'
    return speaker + body

def extract_main(root):
    archive = root / 'carnaval/scenario.arc'
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == '58456ad3fefe14388f1fd083489a5eff39d26e305c00f8a6e8e364dc33d66254', 'Unverified Carnaval build'
    members = {n: b for n, b, info in archive_members(archive)}
    order = [s.strip() for s in members['dat/scr/script.def'].decode('cp932').splitlines() if s.strip()]
    assert len(order) == len(set(order))
    actual = {n for n in members if n.endswith('.txt')}
    assert actual <= set(order)
    missing = set(order) - actual
    assert missing == {'dat/scr/introduction.txt', 'dat/scr/call.txt'}, missing
    constants = {}
    for line in members['dat/scr/const.def'].decode('cp932').splitlines():
        if line.startswith('%C_') and ',' in line:
            k, v = line.split(',', 1)
            try:
                constants[k] = int(v)
            except ValueError:
                pass
    assert constants['%C_Debug'] == constants['%C_Trial'] == 0
    rows, ledger = ([], [])
    counts = Counter()
    faults, orphan_lines = ([], [])
    arg_suffix = re.compile('(?P<args>(?:[ \\t]+%[LAG]_[^ \\t]+)+)$')
    for name in order:
        if name not in members:
            continue
        functions, loose = parse_script(name, members[name])
        orphan_lines.extend(loose)
        for fn in functions:
            live, missing_targets = reachable_nodes(fn, constants)
            faults.extend((dict(file=name, function=fn['name'], **x) for x in missing_targets))
            for i, node in enumerate(fn['nodes']):
                if node['kind'] != 'command' or node['cmd'] not in ('@text', '@note', '@choose'):
                    continue
                cmd, payload = (node['cmd'], node['payload'])
                speaker = node['args'][0] if node['args'] else ''
                item = dict(source='carnaval', file=name, function=fn['name'], line=node['line'], command=cmd, speaker=speaker, payload=payload, output_lines=[])
                reason, values, format_args = (None, [], [])
                if name.endswith('80_test.txt'):
                    reason = 'debug-conversation'
                elif name.endswith('accident.txt'):
                    reason = 'recollection-test-confirmation'
                elif fn['name'] == 'ループ開始' and cmd == '@choose' and (i not in live):
                    reason = 'disabled-debug-choice'
                elif fn['name'] == 'ライブラリ':
                    reason = 'cg-gallery'
                elif name.endswith('14_orgy_of_the_dead.txt') and node['line'] in (1586, 1604, 1654):
                    reason = 'minigame-counter'
                elif cmd == '@choose':
                    values = []
                    excluded_options = []
                    for v in payload:
                        fields = tokens(v['text'])
                        assert len(fields) >= 2, (name, v)
                        if not fields[0].strip():
                            excluded_options.append(dict(line=v['line'], reason='invisible-choice'))
                        elif fields[1] in ('ページ１', 'ページ２', 'ページ３'):
                            excluded_options.append(dict(line=v['line'], reason='choice-pagination'))
                        else:
                            values.append(fields[0])
                    item['excluded_options'] = excluded_options
                    reason = 'choice' if values else 'image-choice'
                else:
                    parts = []
                    for value in payload:
                        text = value['text']
                        m = arg_suffix.search(text)
                        if m:
                            args = m['args'].split()
                            text = text[:m.start()]
                            assert text.count('%d') == len(args), (name, value, args)
                            format_args.append(dict(line=value['line'], args=args))
                        parts.append(text)
                    body = ''.join(parts)
                    assert not re.search('%[LAGC]_', body), (name, node['line'], body)
                    assert not re.search('%(?!d)', body), (name, node['line'], body)
                    if body.strip():
                        values = [wrap(speaker, body)]
                        reason = 'choice-prompt' if cmd == '@note' else 'dialogue' if speaker.strip() else 'narration'
                    else:
                        reason = 'empty-text'
                item.update(disposition=reason, format_args=format_args, local_graph_reachable=i in live)
                for value in values:
                    assert value.strip() and (not any((c in value for c in '\r\n')))
                    rows.append(value)
                    item['output_lines'].append(len(rows))
                counts[reason] += 1
                ledger.append(item)
    assert not orphan_lines, orphan_lines
    return (rows, ledger, dict(counts=counts, script_files=len(actual), archive_members=len(members), optional_missing_files=sorted(missing), source_faults=faults, text_commands=sum((x['command'] == '@text' for x in ledger)), choice_commands=sum((x['command'] == '@choose' for x in ledger)), retained_unreachable_text=sum((x['command'] == '@text' and bool(x['output_lines']) and (not x['local_graph_reachable']) for x in ledger))))

def run(args):
    root = Path(args.source)
    out, audit = (Path(args.out), Path(args.audit))
    main_rows, main_ledger, main_stats = extract_main(root)
    from _lib.kogado_omnibus import extract_omnibus
    extra_rows, extra_ledger, extra_stats = extract_omnibus(root / 'Omnibus2008/kenomnscr.dll', wrap)
    for item in extra_ledger:
        item['output_lines'] = [n + len(main_rows) for n in item['output_lines']]
    rows, ledger = (main_rows + extra_rows, main_ledger + extra_ledger)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    audit.mkdir(parents=True, exist_ok=True)
    with (audit / 'source_map.jsonl').open('w', encoding='utf8', newline='\n') as f:
        for item in ledger:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')
    dynamic = [rows[n - 1] for item in ledger for n in item['output_lines'] if '%d' in rows[n - 1]]
    titles = [rows[n - 1] for item in ledger if item.get('function') == '淑女のための演劇教室：練習／台本' for n in item['output_lines'] if rows[n - 1].startswith('【')]
    allow = out.parent.parent / __import__('os').environ.get('PRETRANS_PATH_D7C941625671', 'input/allow') / (out.stem + '.allow')
    allow.parent.mkdir(parents=True, exist_ok=True)
    allow.write_text('# 已授权保留源动态数值格式符；后台参数不进入正文。\n' + '\n'.join(dict.fromkeys(dynamic)) + '\n# 剧中演出台本的章节标题与正文，非名札包装。\n' + '\n'.join(titles) + '\n', encoding='utf8', newline='\n')
    hashes = {str(p.relative_to(root)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest() for p in [root / 'carnaval/scenario.arc', root / 'carnaval/adv.dll', root / 'carnaval/adv.ini', root / 'Omnibus2008/kenomnscr.dll', root / 'Omnibus2008/kenomn.ini']}
    summary = dict(rows=len(rows), main_rows=len(main_rows), omnibus_rows=len(extra_rows), main=main_stats, omnibus=extra_stats, dynamic_rows=len(dynamic), output_sha256=hashlib.sha256(out.read_bytes()).hexdigest(), source_sha256=hashes)
    (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({k: summary[k] for k in ('rows', 'main_rows', 'omnibus_rows', 'dynamic_rows')}, ensure_ascii=False))
    print('MAIN', json.dumps(dict(counts=main_stats['counts'], source_faults=len(main_stats['source_faults'])), ensure_ascii=False))
    print('OMNIBUS', json.dumps(dict(calls=extra_stats['calls'], counts=extra_stats['counts']), ensure_ascii=False))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', help='Directory containing carnaval and Omnibus2008')
    ap.add_argument('--out', default=__import__('os').environ.get('PRETRANS_PATH_A72745068294', 'input/[PC-JP]Palais de Carnaval.txt'))
    ap.add_argument('--audit', default=__import__('os').environ.get('PRETRANS_PATH_E1EDB0F3C3EC', 'work'))
    ap.add_argument('--dynamic', choices=['templates'], required=True, help='Preserve authorized source %%d templates and remove script operands')
    run(ap.parse_args())

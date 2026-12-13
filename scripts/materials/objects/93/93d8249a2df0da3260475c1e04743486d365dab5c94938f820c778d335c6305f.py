# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Strict source-gated LiveMaker inline-name/default-variable build extractor."""
from pathlib import Path
import argparse, json, re
from collections import Counter
import lm_vf117_plain_extract as base
VERIFIED = {'f7dc48e5349ee6c2e55c4aa8162a46f22dba344b4989908dac3c3d54b14546b9', '7312c860679cfc0452b4ed9583375b635292f87a35e2090697c5ce2fe04735ca', 'ef251175e8b80fcd5d6799619aac9ec509821e6a78e36aba20b68f1f3cf8f157'}
VERIFIED.add('6946d01833c71652ca9545a051439f04b56ac232cfb8161abe38da1671825203')
STAGE = base.STAGE | {'SAVELOADENABLE', 'SAVELOADDISABLE', 'FACE', 'CHGVOL'}

def pages(c, stats, defaults):
    b = c.args['Text']
    assert b.version == 102 and (not b.conditions) and (not b.links)
    assert str(c.args['Target']) == '"メッセージボックス"' and str(c.args['Wait']) == str(c.args['StopEvent']) == '0'
    buf = []
    segs = []
    layout = []
    pid = 0

    def seg():
        if buf:
            segs.append(''.join(buf))
            buf.clear()
    for j, g in enumerate(b.body):
        k = type(g).__name__
        assert g.condition is None
        if k in ('TWdChar', 'TWdOpeVar'):
            if k == 'TWdChar':
                text = g.ch
                stats['source_chars'] += len(text)
            else:
                assert g.var_name in defaults, g.var_name
                text = defaults[g.var_name]
                stats['variable_glyphs'] += 1
                stats['expanded_chars'] += len(text)
            assert all((ord(ch) >= 32 and ord(ch) != 127 for ch in text)), (c.LineNo, j, repr(text))
            buf.append(text)
            layout.append(text)
        elif k == 'TWdOpeReturn':
            t = int(g.break_type)
            stats['break_' + str(t)] += 1
            if t == 0:
                layout.append('\n')
            elif t == 1:
                seg()
                if segs:
                    yield (pid, segs.copy(), ''.join(layout))
                else:
                    stats['empty_pages'] += 1
                segs.clear()
                layout.clear()
                pid += 1
            else:
                raise ValueError(('return', t, c.LineNo, j))
        elif k == 'TWdOpeEvent':
            ps = g.event.split('\r\n')
            ev = ps[0].lstrip('\x01')
            stats['event_' + ev] += 1
            if ev == 'PAUSE':
                assert ps[1:] == ['']
                seg()
            elif ev == 'TEXTCLEAR':
                assert not buf and (not segs) and (j + 1 < len(b.body)) and (type(b.body[j + 1]).__name__ == 'TWdOpeReturn') and (int(b.body[j + 1].break_type) == 1)
            elif ev == 'WAIT':
                assert len(ps) == 4 and ps[1].isdecimal() and (int(ps[1]) > 0) and (ps[2] in ('NORMAL', 'CLICK')) and (ps[3] == 'SKIP'), ps
            elif ev not in STAGE:
                raise ValueError(('event', c.LineNo, j, ps))
        else:
            raise ValueError(('glyph', k, c.LineNo, j))
    seg()
    assert not segs, ('Text after final PAGE', c.LineNo)

def extract(exe, out, d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    scripts, p = base.read_scripts(exe)
    assert p['sha256'] in VERIFIED, ('unreviewed build', p['sha256'])
    assert not p['names'] and set(p['vars']) in ({'名前設定', 'ニックネーム設定'}, {'名前', 'ニックネーム'}, {'名前'})
    defaults = {}
    for c in scripts['変数初期化.lsb'].commands:
        if type(c).__name__ == 'VarNew' and str(c.args['Name']) in p['vars']:
            expr = str(c.args['InitVal'])
            assert expr.startswith('"') and expr.endswith('"')
            defaults[str(c.args['Name'])] = expr[1:-1]
    assert sorted(defaults.values()) in (sorted(['美琴', 'みーこ']), ['美琴']), defaults
    for n, s in scripts.items():
        for c in s.commands:
            if type(c).__name__ == 'Calc':
                for e in c.args['Calc'].entries:
                    assert e.name not in defaults, ('runtime name assignment', n, c.LineNo, str(c.args['Calc']))
    story = {n for n, s in scripts.items() if any((type(c).__name__ == 'TextIns' for c in s.commands))}
    expected = {(n, c.LineNo) for n in story for c in scripts[n].commands if type(c).__name__ == 'TextIns' and any((type(g).__name__ in ('TWdChar', 'TWdOpeVar') for g in c.args['Text'].body)) and (not c.Mute)}
    samples = {'7312c860679cfc0452b4ed9583375b635292f87a35e2090697c5ce2fe04735ca': {('00000037.lsb', 18), ('00000064.lsb', 14)}, 'ef251175e8b80fcd5d6799619aac9ec509821e6a78e36aba20b68f1f3cf8f157': {('0000000B.lsb', 28)}}.get(p['sha256'], set())
    assert samples <= expected
    expected -= samples
    choices = {n: base.choice_groups(scripts[n]) for n in story}
    excluded = [{'source': list(v), 'kind': 'unreachable name-only sample; no dialogue'} for v in sorted(samples)]
    if p['sha256'] == 'ef251175e8b80fcd5d6799619aac9ec509821e6a78e36aba20b68f1f3cf8f157':
        assert choices['0000008E.lsb'][35] == ['共通ルート１']
        excluded.append({'source': ['0000008E.lsb', 35], 'kind': 'unreachable developer route-start menu', 'text': choices['0000008E.lsb'].pop(35)})
    if p['sha256'] == '6946d01833c71652ca9545a051439f04b56ac232cfb8161abe38da1671825203':
        for n, num, first, count in [('00000001.lsb', 124, 'はじめから', 3), ('00000041.lsb', 216, 'わかにい\u3000６月４日', 5), ('0000019C.lsb', 33, 'わかにい\u3000６月１２日', 6)]:
            vals = choices[n].pop(num)
            assert len(vals) == count and vals[0] == first
            excluded.append({'source': [n, num], 'kind': 'developer chapter-start/replay menu', 'text': vals})
    for n, groups in choices.items():
        for num, vals in list(groups.items()):
            if vals == ['NEW GAME', 'CONTINUE', 'END']:
                excluded.append({'source': [n, num], 'kind': 'title menu', 'text': vals})
                del groups[num]
    assert sum((e['kind'] == 'title menu' for e in excluded)) == (1 if p['sha256'] == 'f7dc48e5349ee6c2e55c4aa8162a46f22dba344b4989908dac3c3d54b14546b9' else 0), excluded
    nodes = {n: {c.LineNo: c for c in s.commands} for n, s in scripts.items()}
    seen = set()
    schedule = []

    def visit(n, num):
        while (n, num) not in seen and n in nodes and (num in nodes[n]):
            seen.add((n, num))
            c = nodes[n][num]
            k = type(c).__name__
            if c.Mute:
                num += 1
                continue
            if (n, num) in expected:
                schedule.append(('text', n, num))
            if num in choices.get(n, {}):
                schedule.append(('choice', n, num))
            if k == 'Exit':
                return
            if k in ('Jump', 'Call'):
                fn, ln = str(c.args['Page']).rsplit(':', 1)
                if fn in story and ln.isdecimal():
                    visit(fn, int(ln))
                if k == 'Jump' and str(c.args['Calc']) == '1':
                    return
            num += 1
    entry = scripts['ゲームメイン.lsb'].commands[-1]
    fn, ln = str(entry.args['Page']).rsplit(':', 1)
    visit(fn, int(ln))
    extra_roots = [('0000019C.lsb', 313)] if p['sha256'] == '6946d01833c71652ca9545a051439f04b56ac232cfb8161abe38da1671825203' else []
    for fn, ln in extra_roots:
        visit(fn, ln)
    assert {(n, num) for kind, n, num in schedule if kind == 'text'} == expected, ('unreached', expected - {(n, num) for kind, n, num in schedule if kind == 'text'})
    missing_choice = {(n, num) for n, g in choices.items() for num in g} - {(n, num) for kind, n, num in schedule if kind == 'choice'}
    assert not missing_choice, [(n, num, choices[n][num]) for n, num in missing_choice]
    lines = []
    rows = []
    maps = []
    stats = Counter()
    maxlayout = (0, '')
    names = Counter()
    for kind, n, num in schedule:
        c = nodes[n][num]
        src = f'{n}:{num}'
        if kind == 'choice':
            for text in choices[n][num]:
                assert '\r' not in text and '\n' not in text
                lines.append(text)
                rows.append({'line': len(lines), 'source': src, 'kind': 'choice', 'text': text})
                stats['choices'] += 1
            stats['choice_groups'] += 1
            continue
        stats['text_blocks'] += 1
        for pid, segs, layout in pages(c, stats, defaults):
            stats['pages'] += 1
            if len(layout.splitlines()) > maxlayout[0]:
                maxlayout = (len(layout.splitlines()), src + ':' + str(pid))
            capacity = 5 if '名前設定' in defaults else 4
            if len(layout.splitlines()) > capacity:
                assert p['sha256'] == '6946d01833c71652ca9545a051439f04b56ac232cfb8161abe38da1671825203' and (not any(layout.splitlines()[:capacity])) and (len([v for v in layout.splitlines() if v]) == 1), ('unreviewed capacity', src, pid, layout)
                stats['leading_blank_overflow_pages'] += 1
            name = ''
            m = re.match('^【([^】]+)】\\n', layout)
            if m:
                name = m[1]
                names[name] += 1
                assert segs[0].startswith('【' + name + '】')
                segs[0] = segs[0][len(name) + 2:]
                stats['name_wrappers_removed'] += 1
            assert not any(('【' in s or '】' in s for s in segs)), ('unreviewed brackets', src, pid, segs)
            idx = []
            for text in segs:
                text = name + text if name else text
                lines.append(text)
                idx.append(len(lines))
                stats['segments'] += 1
                rows.append({'line': len(lines), 'source': src, 'page': pid, 'kind': 'segment', 'name': name, 'text': text})
            if len(segs) > 1:
                text = name + ''.join(segs)
                lines.append(text)
                stats['multi_pages'] += 1
                maps.append({'source': [n, num, pid], 'segments': idx, 'merged': len(lines), 'merged_text': text, 'name': name})
                rows.append({'line': len(lines), 'source': src, 'page': pid, 'kind': 'merged', 'name': name, 'text': text})
    assert len(lines) == stats['segments'] + stats['multi_pages'] + stats['choices']
    base.write(out, '\n'.join(lines) + '\n', 'utf-8-sig')
    base.save(d / 'rows.json', rows)
    base.save(d / 'layout_map.json', {'pages': maps})
    base.save(d / 'excluded.json', excluded)
    summary = {'source': p['sha256'], 'vf_version': p['vf_version'], 'members': p['members'], 'scripts': p['scripts'], 'script_versions': p['versions'], 'source_blocks': len(p['text_blocks']), 'stats': dict(stats), 'max_layout_lines': maxlayout, 'defaults': defaults, 'names': dict(names), 'excluded': excluded, 'extra_roots': extra_roots, 'rows': len(lines), 'sha256': base.sha(out)}
    base.save(d / 'summary.json', summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('names', 'excluded')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exe', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path, required=True)
    a = ap.parse_args()
    extract(a.exe, a.output, a.audit_dir)

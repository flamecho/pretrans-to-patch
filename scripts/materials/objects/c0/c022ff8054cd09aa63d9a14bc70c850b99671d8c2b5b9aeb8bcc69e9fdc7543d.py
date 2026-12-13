# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""人魚の秘薬は恋の呪文: verified nameplates, history exclusion and click pages."""
from pathlib import Path
import argparse, json, re, sys
from collections import Counter
import lm_vf117_plain_extract as base
sys.path.insert(1, str(Path(__file__).parent / '_lib'))
import lm_nameplate_display as display
SOURCE = '1f0b107bb45657b5e1fccd9767beef8cb82a0ebc32432490b41092f0b7e5c675'
KEYS = ['◆イレーヌ', '◆エディ', '◆ギルベルト', '◆ユージン', '◆リシア', '◆ロザリア', 'お婆ちゃん', 'ジェラルド', 'ユーリ', 'ルシア', '使用人Ａ', '使用人Ｂ', '使用人Ｃ', '国王', '娘Ａ', '娘Ｂ', '店員', '御者Ａ', '御者Ｂ', '御者Ｃ', '男', '親方', '？？？']
NAMES = {k: k[1:] if k.startswith('◆') else k for k in KEYS}

def extract(exe, out, d):
    assert base.sha(exe) == SOURCE, 'unreviewed source'
    scripts, p = base.read_scripts(exe)
    assert p['scripts'] == 96 and p['members'] == 1335
    story = {n for n, s in scripts.items() if any((type(c).__name__ == 'TextIns' for c in s.commands))}
    expected = {(n, c.LineNo) for n in story for c in scripts[n].commands if type(c).__name__ == 'TextIns' and any((type(g).__name__ == 'TWdChar' for g in c.args['Text'].body)) and (not c.Mute)}
    choices = {n: base.choice_groups(scripts[n]) for n in story}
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
    assert {(n, num) for kind, n, num in schedule if kind == 'text'} == expected, ('unreached story', expected - {(n, num) for kind, n, num in schedule if kind == 'text'})
    assert {(n, num) for kind, n, num in schedule if kind == 'choice'} == {(n, num) for n, g in choices.items() for num in g}
    stats = Counter()
    sourcechars = Counter()
    outchars = Counter()
    lines = []
    rows = []
    maps = []
    maxlayout = (0, '')
    for kind, n, num in schedule:
        c = nodes[n][num]
        src = f'{n}:{num}'
        if kind == 'choice':
            for text in choices[n][num]:
                assert '\n' not in text and '\r' not in text
                lines.append(text)
                rows.append({'line': len(lines), 'kind': 'choice', 'source': src, 'text': text})
                stats['choices'] += 1
            stats['choice_groups'] += 1
            continue
        stats['text_blocks'] += 1
        sourcechars.update((g.ch for g in c.args['Text'].body if type(g).__name__ == 'TWdChar'))
        for pid, segs in display.text_pages(c, stats, NAMES, base.STAGE):
            stats['pages'] += 1
            idx = []
            layout = ''.join((s['layout'] for s in segs))
            if len(layout.splitlines()) > maxlayout[0]:
                maxlayout = (len(layout.splitlines()), src + ':' + str(pid))
            assert len(layout.splitlines()) <= 5, ('capacity', src, pid, layout)
            for seg in segs:
                lines.append(seg['text'])
                idx.append(len(lines))
                stats['segments'] += 1
                outchars.update(seg['plain'])
                rows.append({'line': len(lines), 'source': src, 'page': pid, 'kind': 'segment', **seg})
            if len(segs) > 1:
                text = display.render([run for seg in segs for run in seg['runs']])
                lines.append(text)
                stats['multi_pages'] += 1
                maps.append({'source': [n, num, pid], 'segments': idx, 'merged': len(lines), 'merged_text': text})
                rows.append({'line': len(lines), 'source': src, 'page': pid, 'kind': 'merged', 'text': text})
    assert sourcechars == outchars
    assert len(lines) == stats['segments'] + stats['multi_pages'] + stats['choices']
    base.write(out, '\n'.join(lines) + '\n', 'utf-8-sig')
    d = Path(d)
    base.save(d / 'rows.json', rows)
    base.save(d / 'layout_map.json', {'pages': maps})
    summary = {'source': SOURCE, 'scripts': p['scripts'], 'members': p['members'], 'source_blocks': len(p['text_blocks']), 'source_chars': sum(sourcechars.values()), 'stats': dict(stats), 'names': NAMES, 'rows': len(lines), 'max_layout_lines': maxlayout, 'sha256': base.sha(out)}
    base.save(d / 'summary.json', summary)
    print(json.dumps({k: v for k, v in summary.items() if k != 'names'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exe', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path, required=True)
    a = ap.parse_args()
    extract(a.exe, a.output, a.audit_dir)

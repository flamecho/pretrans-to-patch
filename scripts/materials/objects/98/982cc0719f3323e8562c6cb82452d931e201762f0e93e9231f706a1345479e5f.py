# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Strict LiveMaker TpWord extraction for individually verified batch builds."""
from pathlib import Path
import argparse, hashlib, io, json, sys, zlib, contextlib
from livemaker.lsb import LMScript
from loguru import logger
logger.remove()
import livemaker_extract as vf

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda: f.read(4194304), b''):
            h.update(chunk)
    return h.hexdigest()

def write(p, text, encoding='utf-8'):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding=encoding, newline='\n') as f:
        f.write(text)

def save(p, obj):
    write(p, json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

def read_scripts(exe):
    arc = vf.load(str(exe))
    assert not arc.check(), arc.check()
    scripts = {}
    names = Counter()
    variables = Counter()
    blocks = []
    versions = Counter()
    for n in arc.names:
        if not n.lower().endswith('.lsb'):
            continue
        j = arc.index[n]
        assert zlib.crc32(arc.blob[arc.offsets[j]:arc.offsets[j + 1]]) == arc.checksums[j], n
        raw = arc.read(n)
        stream = io.BytesIO(raw)
        with contextlib.redirect_stdout(io.StringIO()):
            s = LMScript.from_file(stream, call_name=n)
        assert stream.tell() == len(raw) and s.to_lsb() == raw, n
        scripts[n] = s
        versions[s.version] += 1
        for c in s.commands:
            if type(c).__name__ != 'TextIns':
                continue
            blocks.append((n, c.LineNo))
            for g in c.args['Text'].body:
                k = type(g).__name__
                if k == 'TWdOpeEvent' and g.event.split('\r\n')[0].lstrip('\x01') == 'NAMELABEL':
                    names[g.event] += 1
                if k in ('TWdOpeVar', 'TWdOpeHistChar'):
                    variables[g.var_name] += 1
    return (scripts, {'sha256': sha(exe), 'errors': [], 'names': names, 'vars': variables, 'vf_version': arc.ver, 'members': arc.count, 'scripts': len(scripts), 'versions': dict(versions), 'text_blocks': blocks})
from collections import Counter
import pickle, re, math
from livemaker.lsb.core import OpeFuncType, ParamType
STAGE = {'', 'MESEND', 'MESOFF', 'MESON', 'PLAYSND', 'STOPSND', 'CHANGECG', 'CREATECG', 'DELETECG', 'MENUENABLED', 'MENUDISABLED', 'QUAKE', 'PLAYMOVIE', 'STOPMOVIE', 'WAITPLAY'}
INLINE_NAMES = {'47304bff06e2a9d39b8d876451a62f8d83d9bfddd22fb2b0008799f2e918888f': {'イスト', 'クラウド', 'エア', 'ウォルト', '？', 'ヴォルツ', '衛兵', '男'}}

def choice_groups(script):
    pending = []
    groups = {}
    for c in script.commands:
        if c.Mute:
            continue
        k = type(c).__name__
        if k == 'Calc':
            literals = {}
            for e in c.args['Calc'].entries:
                ops = e.operands
                if e.func is None and len(ops) == 1 and (ops[0].type == ParamType.Str):
                    literals[e.name] = ops[0].value
                elif e.func == OpeFuncType.AddArray:
                    if len(ops) != 2 or ops[0].value != '_tmp':
                        continue
                    val = ops[1].value if ops[1].type == ParamType.Str else literals.get(ops[1].value)
                    assert isinstance(val, str) and val, (c.LineNo, str(c.args['Calc']))
                    pending.append(val)
        elif k == 'Call' and str(c.args['Page']).startswith('ノベルシステム\\選択メニュー\\■選択実行.lsb:'):
            assert pending, c.LineNo
            groups[c.LineNo] = pending
            pending = []
    assert not pending, pending
    return groups

def pages(c, stats):
    b = c.args['Text']
    assert b.version == 102 and (not b.conditions) and (not b.links)
    assert str(c.args['Target']) == '"メッセージボックス"' and str(c.args['Wait']) == str(c.args['StopEvent']) == '0'
    buf = []
    segs = []
    layout = []
    pageid = 0

    def seg():
        if buf:
            segs.append(''.join(buf))
            buf.clear()
    for j, g in enumerate(b.body):
        k = type(g).__name__
        assert g.condition is None
        if k == 'TWdChar':
            assert ord(g.ch) >= 32 and ord(g.ch) != 127, (c.LineNo, j, repr(g.ch))
            buf.append(g.ch)
            layout.append(g.ch)
            stats['source_chars'] += 1
        elif k == 'TWdOpeReturn':
            t = int(g.break_type)
            stats['break_' + str(t)] += 1
            if t == 0:
                layout.append('\n')
            elif t == 1:
                seg()
                if segs:
                    yield (pageid, segs.copy(), ''.join(layout))
                else:
                    stats['empty_pages'] += 1
                segs.clear()
                layout.clear()
                pageid += 1
            else:
                raise ValueError(('return', t, c.LineNo, j))
        elif k == 'TWdOpeEvent':
            ps = g.event.split('\r\n')
            ev = ps[0].lstrip('\x01')
            stats['event_' + ev] += 1
            if ev == 'PAUSE':
                assert ps[1:] == ['']
                seg()
            elif ev == 'WAIT':
                assert len(ps) == 4 and ps[1].isdecimal() and (int(ps[1]) > 0) and (ps[2:] == ['NORMAL', 'SKIP']), ps
            elif ev not in STAGE:
                raise ValueError(('event', c.LineNo, j, ps))
        else:
            raise ValueError(('glyph', k, c.LineNo, j))
    seg()
    assert not segs, ('Text after final PAGE', c.LineNo)

def extract(exe, out, d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    scripts, p = read_scripts(exe)
    story = {n for n, s in scripts.items() if any((type(c).__name__ == 'TextIns' for c in s.commands))}
    expected = {(n, c.LineNo) for n in story for c in scripts[n].commands if type(c).__name__ == 'TextIns' and any((type(g).__name__ == 'TWdChar' for g in c.args['Text'].body)) and (not c.Mute)}
    assert not p['names'] and (not p['vars'])
    choices = {n: choice_groups(scripts[n]) for n in story}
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
                dest = str(c.args['Page'])
                fn, ln = dest.rsplit(':', 1)
                if fn in story and ln.isdecimal():
                    visit(fn, int(ln))
                if k == 'Jump' and str(c.args['Calc']) == '1':
                    return
            num += 1
    entrycmd = scripts['ゲームメイン.lsb'].commands[-1]
    fn, ln = str(entrycmd.args['Page']).rsplit(':', 1)
    assert fn in story
    visit(fn, int(ln))
    emitted = {(n, num) for kind, n, num in schedule if kind == 'text'}
    assert emitted == expected, ('unreachable narrative', expected - emitted)
    assert {(n, num) for kind, n, num in schedule if kind == 'choice'} == {(n, num) for n, g in choices.items() for num in g}
    lines = []
    maps = []
    rows = []
    stats = Counter()
    sourcechars = Counter()
    outchars = Counter()
    maxlayout = (0, '')
    for kind, n, num in schedule:
        c = nodes[n][num]
        src = f'{n}:{num}'
        if kind == 'choice':
            for text in choices[n][num]:
                assert '\r' not in text and '\n' not in text
                lines.append(text)
                stats['choices'] += 1
                rows.append({'line': len(lines), 'kind': 'choice', 'source': src, 'text': text})
            stats['choice_groups'] += 1
            continue
        stats['text_blocks'] += 1
        sourcechars.update((g.ch for g in c.args['Text'].body if type(g).__name__ == 'TWdChar'))
        for pid, segs, layout in pages(c, stats):
            stats['pages'] += 1
            idx = []
            if len(layout.splitlines()) > maxlayout[0]:
                maxlayout = (len(layout.splitlines()), src + ':' + str(pid))
            for text in segs:
                lines.append(text)
                idx.append(len(lines))
                stats['segments'] += 1
                outchars.update(text)
                rows.append({'line': len(lines), 'kind': 'segment', 'source': src, 'page': pid, 'text': text})
            if len(segs) > 1:
                merged = ''.join(segs)
                lines.append(merged)
                stats['multi_pages'] += 1
                maps.append({'source': [n, num, pid], 'segments': idx, 'merged': len(lines), 'merged_text': merged})
                rows.append({'line': len(lines), 'kind': 'merged', 'source': src, 'page': pid, 'text': merged})
    assert sourcechars == outchars
    assert len(lines) == stats['segments'] + stats['multi_pages'] + stats['choices']
    allowed = INLINE_NAMES.get(p['sha256'], set())

    def norm(text):
        return re.sub('【([^】]+)】(?=[「（『])', lambda m: m[1] if m[1] in allowed else m[0], text)
    stats['name_wrappers_removed'] = sum(((len(text) - len(norm(text))) // 2 for text in lines))
    lines = [norm(text) for text in lines]
    for row in rows:
        row['text'] = norm(row['text'])
    for page in maps:
        page['merged_text'] = norm(page['merged_text'])
    write(out, '\n'.join(lines) + '\n', 'utf-8-sig')
    save(d / 'layout_map.json', {'pages': maps})
    save(d / 'rows.json', rows)
    summary = {'source': p['sha256'], 'vf_version': p['vf_version'], 'members': p['members'], 'scripts': p['scripts'], 'script_versions': p['versions'], 'source_blocks': len(p['text_blocks']), 'stats': dict(stats), 'max_layout_lines': maxlayout, 'schedule': schedule, 'rows': len(lines), 'sha256': sha(out)}
    save(d / 'summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exe', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path, required=True)
    a = ap.parse_args()
    extract(a.exe, a.output, a.audit_dir)

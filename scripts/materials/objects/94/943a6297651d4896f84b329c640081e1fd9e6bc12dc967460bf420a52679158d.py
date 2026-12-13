# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Shared strict TpWord102 nameplate renderer; no archive/title assumptions."""
import re
HISTORY = re.compile('DBDirectGetStr\\("DB名前代替","画像","([^"]+)\\.gal",FALSE,FALSE,"文字列",""\\)')

def render(runs):
    out = []
    prev = None
    for name, text in runs:
        if name and name != prev:
            out.append(name)
        out.append(text)
        prev = name
    return ''.join(out)

def text_pages(cmd, stats, names, stage):
    body = cmd.args['Text']
    assert not cmd.Mute and body.version == 102 and (not body.conditions) and (not body.links)
    assert str(cmd.args['Target']) == '"メッセージボックス"' and str(cmd.args['Wait']) == str(cmd.args['StopEvent']) == '0'
    for deco in body.decorators:
        assert not any((getattr(deco, k) for k in ('unk4', 'unk5', 'unk6', 'unk8', 'ruby')))
        assert deco.unk2 in (4294967295, 12632256)
        assert all((getattr(deco, k) == 4294967295 for k in ('unk3', 'unk7', 'unk10', 'unk11')))
    page = 0
    key = ''
    name = ''
    runs = []
    segs = []
    layout = []

    def finish():
        if runs:
            segs.append({'text': render(runs), 'plain': ''.join((t for n, t in runs)), 'runs': [r.copy() for r in runs], 'layout': ''.join(layout)})
        runs.clear()
        layout.clear()
    for j, g in enumerate(body.body):
        assert g.condition is None
        k = type(g).__name__
        if k == 'TWdChar':
            assert len(g.ch) == 1 and ord(g.ch) >= 32 and (ord(g.ch) != 127)
            if runs and runs[-1][0] == name:
                runs[-1][1] += g.ch
            else:
                runs.append([name, g.ch])
            layout.append(g.ch)
        elif k == 'TWdOpeReturn':
            t = int(g.break_type)
            if t == 0:
                layout.append('\n')
                stats['layout_line_breaks'] += 1
                continue
            assert t == 1
            stats['page_markers'] += 1
            finish()
            if segs:
                yield (page, segs)
            else:
                stats['empty_pages'] += 1
            segs = []
            page += 1
        elif k == 'TWdOpeEvent':
            ps = g.event.split('\r\n')
            ev = ps[0].lstrip('\x01')
            if ev == 'NAMELABEL':
                assert len(ps) == 2
                key = ps[1]
                name = names[key] if key else ''
                stats['name_events'] += 1
            elif ev == 'PAUSE':
                assert ps[1:] == ['']
                stats['pause_events'] += 1
                finish()
            elif ev == 'WAIT':
                assert len(ps) == 4 and ps[1].isdecimal() and (int(ps[1]) > 0) and (ps[2:] == ['NORMAL', 'SKIP'])
                stats['timed_waits'] += 1
            else:
                assert ev in stage, (cmd.LineNo, j, ev)
        elif k == 'TWdOpeHistChar':
            m = HISTORY.fullmatch(g.var_name)
            assert m and m[1] == key and (key in names), (cmd.LineNo, j)
            stats['history_name_copies'] += 1
        else:
            raise ValueError(('unhandled glyph', k, cmd.LineNo, j))
    finish()
    assert not segs and (not name), ('uncommitted state', cmd.LineNo)

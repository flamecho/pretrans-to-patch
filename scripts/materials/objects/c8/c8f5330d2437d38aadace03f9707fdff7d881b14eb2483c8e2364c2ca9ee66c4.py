# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified RPG Maker MV novel builds with literal names and gallery controls.

This entry rejects unreviewed plugins, scripts, controls and page capacities.
Native command101 consumes consecutive401 into a four-row message window.
"""
import argparse, hashlib, json, re
from pathlib import Path
from collections import Counter
CONFIG = {'鴇色に萌ゆる心 茜色に燃ゆる記憶': {'maps': 122, 'exclude_maps': {2: 'old-project basic-event samples and numeric test messages; no incoming transfer', 92: 'gallery/save/help/PV controls'}, 'exclude_common': {11: 'old-project route/affection reference menu', 19: 'ending achievement-save notice'}, 'exclude_messages': {(s, j): 'save-screen/achievement-save notice' for s, j in [('M4:E1:P0', 247), ('M7:E1:P0', 136), ('M25:E1:P0', 155), ('M45:E4:P0', 83), ('M49:E1:P0', 390), ('M50:E1:P0', 212), ('M68:E1:P0', 192), ('M72:E1:P0', 99), ('M74:E1:P0', 31), ('M120:E1:P0', 8), ('M122:E1:P0', 2)]}, 'plugins': {'ScreenResolution', 'UTA_CommonSave', 'UTA_MessageSkip', 'SaveFileExtras', 'CustomizeMaxSaveFile'}}, 'Song of sheep gathering in Philia': {'maps': 84, 'exclude_maps': {2: 'basic-event sample map: sample still/stand images and numeric test messages; no incoming transfer', 3: 'gallery/save/help controls', 8: 'route/profile selection UI'}, 'exclude_common': {19: 'ending save notice', 20: 'bad-ending save notice'}, 'exclude_messages': {('M6:E1:P0', 561): 'save-screen notice', ('M7:E1:P0', 787): 'save-screen notice'}, 'plugins': {'YEP_CoreEngine', 'UTA_CommonSave', 'UTA_MessageSkip', 'CustomizeMaxSaveFile', 'SaveFileExtras'}}, '剣が花に沈むとき': {'maps': 61, 'exclude_maps': {92: 'gallery/save/help/replay controls'}, 'exclude_common': {12: 'ending achievement save notice'}, 'exclude_messages': {('M3:E1:P0', 328): 'save-screen notice', ('M4:E1:P0', 139): 'save-screen notice', ('M33:E2:P0', 241): 'achievement-save notice'}, 'plugins': {'ScreenResolution', 'UTA_CommonSave', 'UTA_MessageSkip', 'SaveFileExtras', 'CustomizeMaxSaveFile'}, 'include_troops': True}, 'Chain Of Eroticism': {'maps': 107, 'exclude_maps': {101: 'gallery/save/help menu conversation'}, 'exclude_common': {17: 'ending achievement save notice', 18: 'bad-ending achievement save notice'}, 'exclude_messages': {('M4:E6:P0', 292): 'save-screen notice', ('M5:E1:P0', 616): 'save-screen notice'}, 'plugins': {'ScreenResolution', 'UTA_CommonSave', 'UTA_MessageSkip', 'SaveFileExtras', 'CustomizeMaxSaveFile'}, 'ascii_names': True, 'large_font': {('M15:E1:P0', 201), ('M83:E1:P0', 139)}}}

def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def write(p, text, encoding='utf-8'):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding=encoding, newline='\n') as f:
        f.write(text)

def save(p, obj):
    write(p, json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

def clean(text):
    text = re.sub('\\\\C\\[\\d+\\]', '', text, flags=re.I)
    assert '\\' not in text and (not any((ord(c) < 32 for c in text))), text
    return text

def extract(www, output, audit):
    data = {p.name: load(p) for p in (www / 'data').glob('*.json')}
    sys = data['System.json']
    cfg = CONFIG[sys['gameTitle']]
    pj = (www / 'js/plugins.js').read_text(encoding='utf-8-sig')
    plugins = json.loads(pj.split('var $plugins =', 1)[1].strip().rstrip(';'))
    assert {p['name'] for p in plugins if p['status']} == cfg['plugins']
    infos = [v for v in data['MapInfos.json'] if v]
    actual = {int(n[3:-5]) for n in data if re.fullmatch('Map\\d+\\.json', n)}
    assert actual == {v['id'] for v in infos} and len(actual) == cfg['maps']
    assert not any((p['status'] and 'MessageCore' in p['name'] for p in plugins))
    windows = (www / 'js/rpg_windows.js').read_text(encoding='utf-8-sig')
    objects = (www / 'js/rpg_objects.js').read_text(encoding='utf-8-sig')
    assert 'Window_Message.prototype.numVisibleRows' in windows and 'return 4;' in windows
    assert 'Game_Interpreter.prototype.command101' in objects and 'this.nextEventCode() === 401' in objects
    stats = Counter()
    rows = []
    excluded = []
    sourcechars = Counter()
    seen_ui = set()
    seen_font = set()
    names = Counter()
    commandcodes = Counter()
    mapdisplay = []

    def emit(text, src, j, kind, name=''):
        text = clean(text)
        if not text.strip(' \u3000'):
            stats['empty_' + kind] += 1
            return
        rows.append({'line': len(rows) + 1, 'source': src, 'index': j, 'kind': kind, 'name': name, 'text': text})
        stats[kind] += 1

    def consume(ls, src, reason=None):
        j = 0
        while j < len(ls):
            c = ls[j]
            code = c['code']
            commandcodes[code] += 1
            if code in (105, 405, 355, 655, 356):
                raise ValueError(('unreviewed handler', src, j, code))
            if code == 281:
                mapdisplay.append((src, j, c['parameters']))
            if code == 101:
                rr = []
                k = j + 1
                while k < len(ls) and ls[k]['code'] == 401:
                    rr.append(ls[k]['parameters'][0])
                    k += 1
                assert 1 <= len(rr) <= 4, (src, j, len(rr))
                stats['source_messages'] += 1
                stats['source_rows'] += len(rr)
                why = reason or cfg['exclude_messages'].get((src, j))
                if (src, j) in cfg['exclude_messages']:
                    seen_ui.add((src, j))
                if why:
                    stats['excluded_messages'] += 1
                    excluded.append({'source': src, 'index': j, 'kind': 'message', 'reason': why, 'text': ''.join(rr)})
                else:
                    name = ''
                    match = re.fullmatch('\\\\C\\[1\\]［([^］]+)］\\\\C\\[0\\]', rr[0])
                    prefix = ''
                    suffix = ''
                    if cfg.get('ascii_names'):
                        m = re.fullmatch('([ \\u3000]*)\\\\C\\[1\\][\\[［]([^\\]］]+)[\\]］]([ \\u3000]*)\\\\C\\[0\\]', rr[0])
                        if m:
                            prefix = m[1]
                            suffix = m[3]
                            match = re.fullmatch('(.+)', m[2])
                    if match:
                        name = match[1]
                        rr = [prefix + name + suffix] + rr[1:]
                        names[name] += 1
                        stats['name_wrappers'] += 1
                    if (src, j) in cfg.get('large_font', set()):
                        assert sum((v.count('\\{') for v in rr)) == 1
                        rr = [v.replace('\\{', '') for v in rr]
                        seen_font.add((src, j))
                        stats['large_font'] += 1
                    emit(''.join(rr), src, j, 'message', name)
                j = k
                continue
            if code == 401:
                raise ValueError(('orphan message', src, j))
            if code == 102:
                ch = c['parameters'][0]
                stats['source_options'] += len(ch)
                stats['source_choice_groups'] += 1
                if reason:
                    stats['excluded_options'] += len(ch)
                    excluded.append({'source': src, 'index': j, 'kind': 'choice', 'reason': reason, 'text': ch})
                else:
                    stats['choice_groups'] += 1
                    for text in ch:
                        emit(text, src, j, 'choice')
            j += 1
    ordered = sorted(infos, key=lambda v: (v['id'] != sys['startMapId'], v['order']))
    for info in ordered:
        mid = info['id']
        m = data[f'Map{mid:03}.json']
        for e in m['events']:
            if e:
                for p, pg in enumerate(e['pages']):
                    consume(pg['list'], f"M{mid}:E{e['id']}:P{p}", cfg['exclude_maps'].get(mid))
    for e in data['CommonEvents.json']:
        if e:
            consume(e['list'], f"CE{e['id']}", cfg['exclude_common'].get(e['id']))
    for t in data['Troops.json']:
        if t:
            for p, pg in enumerate(t['pages']):
                if cfg.get('include_troops'):
                    consume(pg['list'], f"Troop{t['id']}:P{p}")
                else:
                    assert not any((c['code'] in (101, 102, 105, 355, 356) for c in pg['list'])), ('unreviewed troop narrative', t['id'], p)
    for key in ('empty_message', 'empty_choice', 'excluded_messages', 'excluded_options', 'name_wrappers', 'choice', 'choice_groups'):
        stats.setdefault(key, 0)
    assert stats['source_messages'] == stats['message'] + stats['empty_message'] + stats['excluded_messages']
    assert stats['source_options'] == stats['choice'] + stats['excluded_options'] + stats['empty_choice']
    assert seen_ui == cfg['exclude_messages'].keys()
    assert seen_font == cfg.get('large_font', set())
    assert all((x[2] == [1] for x in mapdisplay)), 'review visible map titles'
    write(output, '\n'.join((r['text'] for r in rows)) + '\n', 'utf-8-sig')
    summary = {'title': sys['gameTitle'], 'maps': len(actual), 'data_files': len(data), 'stats': dict(stats), 'names': dict(names), 'active_plugins': sorted(cfg['plugins']), 'rows': len(rows), 'sha256': sha(output), 'map_display_commands': mapdisplay, 'input_hashes': {p.relative_to(www).as_posix(): sha(p) for p in list((www / 'data').glob('*.json')) + [www / 'js/plugins.js']}, 'unresolved': 0}
    save(audit / 'summary.json', summary)
    save(audit / 'rows.json', rows)
    save(audit / 'excluded.json', excluded)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('input_hashes', 'names')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('www', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path, required=True)
    a = ap.parse_args()
    extract(a.www, a.output, a.audit_dir)

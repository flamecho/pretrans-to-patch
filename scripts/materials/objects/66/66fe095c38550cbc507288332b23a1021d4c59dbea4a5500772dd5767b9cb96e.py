#!/usr/bin/env python3
"""Extract Japanese scenario and narrative tables from the Unity Double Pack.

Requires UnityPy. Input: extracted romfs/Data. The companion unpack entry
selects scenario/json bundles, resources.assets, and the NameInput scene.
JSON Command/Text[0] is the Japanese source. Page behavior is configured by
macro/initscene: linemode mode=free craftername=true erafterpage=true.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re

import UnityPy

VERSION = '1.0'


def json_text(s):
    # These tables permit line comments; preserve // inside quoted strings.
    out, i, quoted, escaped = [], 0, False, False
    while i < len(s):
        c = s[i]
        if not quoted and s[i:i + 2] == '//':
            end = s.find('\n', i)
            i = len(s) if end < 0 else end
            continue
        out.append(c)
        if quoted:
            if escaped:
                escaped = False
            elif c == '\\':
                escaped = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        i += 1
    return json.loads(''.join(out).lstrip('\ufeff'))


def assets(path):
    env = UnityPy.load(str(path))
    out = []
    for o in env.objects:
        if o.type.name == 'TextAsset':
            d = o.read()
            out.append({'file': path.name, 'id': o.path_id, 'name': d.m_Name, 'data': json_text(d.m_Script)})
    return out


def command(s):
    return s.replace('\\n', '\n').strip()


def tag(s):
    m = re.match(r'\[([^\s\]]+)', s)
    return m.group(1) if m else ''


def attribute(s, key):
    # Matches both quoted and unquoted attributes; unrelated expression values
    # are not interpreted or treated as addresses.
    m = re.search(r'(?<!\S)' + re.escape(key) + r'=(?:"((?:\\.|[^"\\])*)"|([^\s\]]+))', s)
    return (m.group(1) if m.group(1) is not None else m.group(2)) if m else None


def default_intervals(records):
    cmds = [command(r['Command']) for r in records]
    labels = {}
    for i, c in enumerate(cmds):
        if c.startswith(('*', '#')):
            label = c.split('|', 1)[0]
            labels.setdefault(label, []).append(i)
    skip = set()
    intervals = []
    for i, c in enumerate(cmds):
        if c.startswith(';') or 'f.isDefaultName' not in c:
            continue
        assert tag(c) == 'next' and attribute(c, 'eval') == '!(f.isDefaultName)', c
        target = attribute(c, 'target')
        alt = next(j for j in labels[target] if j > i)
        assert i < alt, (i, alt)
        ends = [(j, attribute(cmds[j], 'target')) for j in range(i + 1, alt)
                if tag(cmds[j]) == 'next' and attribute(cmds[j], 'target') and not attribute(cmds[j], 'eval') and not attribute(cmds[j], 'storage')]
        assert len(ends) == 1, (i, ends)
        j, endlabel = ends[0]
        end = next(j for j in labels[endlabel] if j > alt)
        assert j < alt < end, (j, alt, end)
        intervals.append([i, alt, end])
        skip.update(range(alt, end))
    return skip, intervals


def normalize_text(s, protagonist):
    s = s.replace('[主人公]', protagonist)
    # The remaining bracket syntax is the source's base'ruby format.
    def ruby(m):
        base, reading = m.group(1), m.group(2)
        assert base and reading, m.group(0)
        return base
    s = re.sub(r"\[([^\[\]']+)'([^\[\]']+)\]", ruby, s)
    s = s.replace('\\n', '').replace('\\r', '').replace('\r', '').replace('\n', '')
    assert '\x00' not in s and '\ufeff' not in s, repr(s)
    assert not re.search(r'\[[^\]]*\]', s), s
    return s


def label_name(c, names, protagonist):
    m = re.match(r'【([^】]*)】(.*)$', c, re.S)
    assert m, c
    n, tail = m.groups()
    # The left side is the animation/voice character, the right is the visible
    # alias (e.g. 鬼ヶ島ひかる/男子学生). Never expose the hidden identity.
    n = n.rsplit('/', 1)[-1]
    if n == 'player':
        n = protagonist
    elif n == 'player?':
        n = protagonist + '？'
    elif n in names:
        n = names[n][0]
    return n + tail


def default_name(data):
    p = data / 'StreamingAssets/aa/Switch/scenes_scenes_scene_nameinput.bundle'
    found = []
    for o in UnityPy.load(str(p)).objects:
        if o.type.name == 'MonoBehaviour':
            try:
                d = o.read_typetree()
            except Exception:
                continue
            if '_initialLastName' in d:
                found.append(d['_initialLastName'])
    assert len(found) == 1 and found[0], found
    return found[0]


def extract(data, out, audit):
    b = data / 'StreamingAssets/aa/Switch'
    protagonist = default_name(data)
    rows, coverage, stats = [], [], collections.Counter()
    tables = {}
    for p in sorted(b.glob('json_assets_*')):
        got = assets(p)
        assert len(got) == 1, p
        tables[p.name] = got[0]
    resources = UnityPy.load(str(data / 'resources.assets'))
    macros = [o.read().m_Script for o in resources.objects if o.type.name == 'TextAsset' and o.read().m_Name == 'macro']
    assert len(macros) == 1 and '[linemode mode=free craftername=true erafterpage=true]' in macros[0]

    def add(kind, text, source, name=''):
        text = normalize_text(text, protagonist)
        if not text:
            stats['empty_output'] += 1
            return
        rows.append({'line': len(rows) + 1, 'kind': kind, 'text': name + text, 'source': source, 'name': name})
        stats[kind] += 1

    paths = sorted(b.glob('scenario_assets_*'))
    for p in paths:
        got = assets(p)
        assert len(got) == 1 and isinstance(got[0]['data'], list), p
        a = got[0]
        fd = p.name.endswith('_fd.bundle')
        names = tables['json_assets_json_names_fd.bundle' if fd else 'json_assets_json_names.bundle']['data']
        records = a['data']
        skip, intervals = default_intervals(records)
        stats['default_name_branches'] += len(intervals)
        pending = ''
        consumed = collections.Counter()
        for i, r in enumerate(records):
            assert set(r) == {'Command', 'Text'} and isinstance(r['Text'], list), (p, i)
            c, ts = command(r['Command']), r['Text']
            source = {'file': p.name, 'asset': a['id'], 'record': i}
            if ts:
                assert len(ts) == 2 and all(isinstance(s, str) for s in ts), (p, i)
                stats['source_text_records'] += 1
            if a['name'].lower() == 'kbotext_scenarioselect':
                # Script-authored route picker: named scenario buttons and
                # Previous/Next pages. It is a system menu, not a story choice.
                consumed['system_menu'] += 1
                if ts:
                    stats['system_menu_text_excluded'] += 1
                continue
            if i in skip:
                consumed['custom_name_branch'] += 1
                if ts:
                    stats['custom_name_text_excluded'] += 1
                continue
            if c.startswith(';'):
                consumed['comment'] += 1
                if ts:
                    stats['comment_text_excluded'] += 1
                continue
            if c.startswith('【'):
                n = label_name(c, names, protagonist)
                if ts:
                    add('fd_dialogue' if fd else 'base_dialogue', ts[0], source, n or pending)
                    pending = ''
                    consumed['dialogue'] += 1
                else:
                    pending = n
                    consumed['speaker'] += 1
            elif tag(c) in ('seladd', 'mapset') and ts:
                add('scenario_choice', ts[0], source)
                consumed['choice'] += 1
            elif ts:
                raise ValueError(f'Unclassified text {p.name}:{i}: {c}')
            else:
                consumed['control'] += 1
        assert sum(consumed.values()) == len(records)
        coverage.append({'file': p.name, 'asset': a['id'], 'records': len(records), 'consumed': dict(consumed), 'name_branches': intervals})
    stats['scenario_files'] = len(paths)
    stats['scenario_records'] = sum(c['records'] for c in coverage)

    # Typed speech fragments are four choices at each of three input stages.
    # Preserve each selectable text; do not invent 64 Cartesian result strings.
    for fn in ('json_assets_json_tanka.bundle', 'json_assets_json_tanka_fd.bundle'):
        a = tables[fn]
        d = a['data']
        combos = collections.Counter()
        for key, r in d.items():
            assert re.fullmatch(r'\d{2}_\d{2}_0[012]_0[0-3]', key), key
            assert set(r) == {'Text', 'Value'} and len(r['Text']) == 2
            combos[key.rsplit('_', 1)[0]] += 1
            add('tanka_choice', r['Text'][0], {'file': fn, 'asset': a['id'], 'key': key})
        assert set(combos.values()) == {4}
    for fn in ('json_assets_json_tankareaction.bundle', 'json_assets_json_tankareaction_fd.bundle'):
        a = tables[fn]
        for enemy, rs in a['data'].items():
            for i,r in enumerate(rs):
                assert len(r['Text']) == 2
                add('tanka_reaction', r['Text'][0], {'file': fn, 'asset': a['id'], 'enemy': enemy, 'record': i, 'voice': r['Command']})
    a = tables['json_assets_json_battlelosetalk.bundle']
    for i,r in enumerate(a['data']['TalkData']):
        for k in ('Mess', 'Mess1', 'Mess2'):
            if r.get(k):
                add('battle_loss_dialogue', r[k], {'file': a['file'], 'asset': a['id'], 'record': i, 'field': k, 'character': r['CharNo']})
    for fn, a in tables.items():
        if not a['name'].lower().endswith('_subtitle'):
            continue
        for i,r in enumerate(a['data']):
            assert set(r) == {'start', 'end', 'text'} and len(r['text']) == 2
            add('narrative_subtitle', r['text'][0], {'file': fn, 'asset': a['id'], 'record': i, 'start': r['start'], 'end': r['end']})

    out.parent.mkdir(parents=True, exist_ok=True)
    body = '\n'.join(r['text'] for r in rows) + '\n'
    out.write_text(body, encoding='utf-8-sig', newline='\n')
    summary = {'parser_version': VERSION, 'protagonist': protagonist, 'stats': dict(stats), 'rows': len(rows), 'chars': sum(len(r['text']) for r in rows), 'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'layout': 'single', 'unclassified_text': 0}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (audit / 'coverage.json').write_text(json.dumps(coverage, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', required=True, type=pathlib.Path, help='extracted romfs/Data')
    p.add_argument('--out', required=True, type=pathlib.Path)
    p.add_argument('--audit-dir', type=pathlib.Path)
    a = p.parse_args()
    extract(a.data, a.out, a.audit_dir)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Extract Japanese KAG-style TextAssets and visible battle text for 2nd Rumble.

Input: scenario01 Unity bundle and matching resources.assets. Requires UnityPy.
Messages end at blank lines or a following control tag (GetMainText); physical
line breaks are layout. Name labels apply once, aliases override internal IDs.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re

import UnityPy

from kenka_doublepack_extract import attribute, default_intervals, json_text, normalize_text

VERSION = '1.0'
METADATA = {'chara_info', 'face_info', '口データについて'}


def text_assets(path):
    result = {}
    for obj in UnityPy.load(str(path)).objects:
        if obj.type.name != 'TextAsset':
            continue
        d = obj.read()
        assert d.m_Name not in result, d.m_Name
        raw = d.m_Script.encode('utf-8', errors='surrogateescape')
        result[d.m_Name] = {'id': obj.path_id, 'raw': raw}
    return result


def control(s):
    return s.startswith(('[', '@')) and not (
        s.startswith('[') and any(k in s for k in ('[主人公]', '[主人公苗字]', '[主人公氏名]', "'")))


def visible_name(s, protagonist, surname):
    m = re.match(r'【([^】]*)】', s)
    assert m, s
    n = m[1]
    if 'player_firstname' in n:
        n = n.replace('player_firstname', protagonist)
    elif 'player_lastname' in n:
        n = n.replace('player_lastname', surname)
    else:
        n = n.replace('player', surname + protagonist)
    return n.split('/')[1] if '/' in n else n


def extract(bundle, resources, out, audit, protagonist='ひなこ', surname='中山'):
    scripts = text_assets(bundle)
    tables = text_assets(resources)
    rows, coverage, anomalies = [], [], []
    stats = collections.Counter()
    stats['bundle_text_assets'] = len(scripts)
    used_battles, enemies, links = set(), set(), []

    def add(kind, text, source, name=''):
        text = normalize_text(text, protagonist)
        if not text:
            stats['empty_output'] += 1
            return
        rows.append({'line': len(rows)+1, 'kind': kind, 'text': name+text, 'name': name, 'source': source})
        stats[kind] += 1

    for fn, a in sorted(scripts.items()):
        if fn in METADATA:
            coverage.append({'file': fn, 'asset': a['id'], 'excluded': 'character/face configuration or CP932 lip-data instructions'})
            stats['metadata_assets_excluded'] += 1
            continue
        text = a['raw'].decode('utf-8-sig')
        lines = text.splitlines()
        skip, intervals = default_intervals([{'Command': s} for s in lines])
        stats['default_name_branches'] += len(intervals)
        stats['script_assets'] += 1
        pending = ''
        consumed = collections.Counter()
        i = 0
        while i < len(lines):
            s = lines[i].lstrip(' \t')
            source = {'file': fn, 'asset': a['id'], 'source_line': i+1}
            if i in skip:
                consumed['custom_name_branch'] += 1
                i += 1
                continue
            if not s.strip():
                consumed['blank'] += 1
                i += 1
                continue
            if s.startswith(';'):
                consumed['comment'] += 1
                i += 1
                continue
            if s.startswith(('*', '#')):
                consumed['label'] += 1
                i += 1
                continue
            if s.startswith('【'):
                pending = visible_name(s, protagonist, surname)
                consumed['speaker'] += 1
                i += 1
                continue
            if control(s):
                if s.startswith('[seladd '):
                    choice = attribute(s, 'text')
                    if choice is not None:
                        add('scenario_choice', choice, source)
                        consumed['choice'] += 1
                    else:
                        consumed['empty_choice'] += 1
                else:
                    consumed['control'] += 1
                for m in re.finditer(r'storage="([^"]+)"', s):
                    links.append({'source': source, 'target': m[1]})
                if s.startswith('[battle '):
                    battle_no = attribute(s, 'battleNo')
                    assert battle_no is not None, source
                    used_battles.add(int(battle_no))
                    enemy = attribute(s, 'enemyname')
                    if enemy:
                        enemies.add(enemy)
                    else:
                        assert 'battleonly' in s, source
                        stats['battle_only_calls'] += 1
                    stats['battle_calls'] += 1
                i += 1
                continue
            parts = [lines[i]]
            consumed['message_physical_lines'] += 1
            i += 1
            while i < len(lines):
                nxt = lines[i]
                ns = nxt.lstrip(' \t')
                if i in skip or not ns.strip() or control(ns):
                    break
                if ns.startswith(';'):
                    consumed['comment'] += 1
                else:
                    # GetMainText consumes until blank/control; detect malformed
                    # blocks rather than silently treating embedded labels as UI.
                    assert not ns.startswith(('【', '*', '#', '@')), (source, i+1, ns)
                    parts.append(nxt)
                    consumed['message_physical_lines'] += 1
                i += 1
            add('scenario_message', ''.join(parts), source, pending)
            pending = ''
        assert sum(consumed.values()) == len(lines), (fn, consumed, len(lines))
        coverage.append({'file': fn, 'asset': a['id'], 'physical_lines': len(lines), 'consumed': dict(consumed), 'name_branches': intervals})
        stats['source_physical_lines'] += len(lines)
        stats['message_physical_lines'] += consumed['message_physical_lines']
        stats['custom_name_physical_lines_excluded'] += consumed['custom_name_branch']

    def table(n):
        return json_text(tables[n]['raw'].decode('utf-8-sig'))

    status = table('BattleStatus')['Battle']
    talks = table('BattleTalk')['battleTalkClassAll']
    groups = sorted({status[n]['Talk'] for n in used_battles if status[n]['Talk'] >= 0})
    for group in groups:
        for i,r in enumerate(talks[group]['TalkData']):
            if r.get('Mess'):
                # Name exists in the table but is never assigned to a UI field;
                # GameMaster shows the portrait and Mess only.
                add('battle_dialogue', r['Mess'], {'file': 'BattleTalk', 'asset': tables['BattleTalk']['id'], 'group': group, 'record': i})
    stats['battle_talk_groups'] = len(groups)
    stats['battle_talk_groups_excluded'] = len(talks)-len(groups)
    stats['used_battles'] = len(used_battles)

    d = table('tanka')
    assert len(d['list']) == 9 and all(len(qs)==20 for qs in d['list'])
    for typ, qs in enumerate(d['list']):
        for question, stages in enumerate(qs):
            assert len(stages) == 3 and all(len(stage)==4 for stage in stages)
            # BattleTankaTextShow displays the three correct fragments together
            # as a prompt. Preserve that displayed source plus each choice.
            source = {'file': 'tanka', 'asset': tables['tanka']['id'], 'type': typ, 'question': question}
            add('tanka_prompt', ''.join(stage[0][0] for stage in stages), source)
            for stage, options in enumerate(stages):
                for option, pair in enumerate(options):
                    assert len(pair)==2 and isinstance(pair[0],str) and pair[1] in (0,1,2)
                    add('tanka_choice', pair[0], {**source, 'stage': stage, 'option': option})
    reactions = table('tankareaction')
    assert enemies <= reactions.keys(), enemies-reactions.keys()
    for enemy, rs in reactions.items():
        for i,r in enumerate(rs):
            assert len(r)==4, (enemy,i,r)
            if enemy in enemies and i < 19:
                add('tanka_reaction', r[3], {'file': 'tankareaction', 'asset': tables['tankareaction']['id'], 'enemy': enemy, 'record': i})
            elif r[3]:
                stats['reaction_fields_excluded'] += 1

    # GameMaster reads BattleLoseTalk into a local variable but never displays
    # it. The accompanying voice plays; these are excluded from text scope.
    stats['voice_only_loss_fields_excluded'] = sum(bool(r.get(k)) for r in table('BattleLoseTalk')['TalkData'] for k in ('Mess','Mess1','Mess2'))
    lookup = {n.lower() for n in scripts}
    missing = [l for l in links if pathlib.PurePosixPath(l['target']).stem.lower() not in lookup]
    for link in missing:
        anomalies.append({'type': 'source_missing_storage', **link})
    stats['storage_calls'] = len(links)
    stats['missing_storage_calls'] = len(missing)
    stats['storage_targets'] = len({l['target'].lower() for l in links})
    body = '\n'.join(r['text'] for r in rows)+'\n'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding='utf-8-sig', newline='\n')
    summary = {'parser_version': VERSION, 'protagonist': protagonist, 'surname_default': surname,
               'stats': dict(stats), 'rows': len(rows), 'chars': sum(len(r['text']) for r in rows),
               'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'layout':'single',
               'unclassified_text':0, 'source_anomalies':anomalies}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        for name, value in (('summary',summary),('coverage',coverage)):
            (audit/f'{name}.json').write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
        with (audit/'rows.jsonl').open('w',encoding='utf-8',newline='\n') as f:
            for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',required=True,type=pathlib.Path)
    p.add_argument('--resources',required=True,type=pathlib.Path)
    p.add_argument('--out',required=True,type=pathlib.Path)
    p.add_argument('--audit-dir',type=pathlib.Path)
    p.add_argument('--protagonist',default='ひなこ')
    p.add_argument('--surname',default='中山',help='legacy GetNameText2 surname initializer')
    a=p.parse_args()
    extract(a.bundle,a.resources,a.out,a.audit_dir,a.protagonist,a.surname)


if __name__=='__main__':main()

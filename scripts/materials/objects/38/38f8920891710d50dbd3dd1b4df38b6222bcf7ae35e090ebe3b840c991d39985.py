"""Inspect the shipped dialogue geometry, glyph metrics and translated pages."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import re
import sys
import zipfile
import UnityPy
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_e63f200dd5')
PREFIX = 'atmosphere/contents/0100B1C01E09C000/romfs/'
BODIES = (-5356106797894986303, -2599164453571247021)

def main():
    with zipfile.ZipFile(WORK / 'repair_v0.7.0.zip') as z:
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
    printer = next((n for n in payload if 'naninovel-textprinters_' in n))
    env = UnityPy.load(payload[printer])
    objects = {o.path_id: o for o in env.objects}
    trees = {}
    for pid, obj in objects.items():
        try:
            trees[pid] = obj.read_typetree()
        except Exception:
            pass
    scripts = {pid: d.get('m_ClassName') for pid, d in trees.items() if objects[pid].type.name == 'MonoScript'}
    for pid in BODIES:
        d = trees[pid]
        go = d['m_GameObject']['m_PathID']
        print('BODY', pid, json.dumps(d, ensure_ascii=False))
        rect = next(((k, t) for k, t in trees.items() if objects[k].type.name == 'RectTransform' and t['m_GameObject']['m_PathID'] == go))
        current = rect[0]
        while current:
            t = trees[current]
            print('ANCESTOR', current, trees[t['m_GameObject']['m_PathID']]['m_Name'], json.dumps(t, ensure_ascii=False))
            current = t['m_Father']['m_PathID']
        panel = next(((k, t) for k, t in trees.items() if t.get('revealableText', {}).get('m_PathID') == pid))
        print('PANEL', panel[0], json.dumps(panel[1], ensure_ascii=False))
        for entry in panel[1]['fontChangeConfiguration']:
            print('FONT CONFIG', entry, trees.get(entry['FontSizes']['m_PathID']))
            for k, t in trees.items():
                if t.get('m_GameObject', {}).get('m_PathID') == entry['Object']['m_PathID'] and 'm_text' in t:
                    print('LABEL', k, json.dumps(t, ensure_ascii=False))
    for name, blob in payload.items():
        if not name.endswith('.bundle'):
            continue
        for obj in UnityPy.load(blob).objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            try:
                t = obj.read_typetree()
            except Exception:
                continue
            if 'm_CharacterTable' in t:
                print('FONT', name, obj.path_id, t['m_Name'], 'face', t.get('m_FaceInfo'), 'glyphs', len(t.get('m_GlyphTable', [])), 'keys', list(t))
                glyphs = {g['m_Index']: g for g in t['m_GlyphTable']}
                for ch in '汉国，。！？「」ABC ':
                    char = next((c for c in t['m_CharacterTable'] if c['m_Unicode'] == ord(ch)), None)
                    print('GLYPH', ch, char, glyphs.get(char['m_GlyphIndex']) if char else None)
    scripts_name = next((n for n in payload if 'naninovel-scripts_' in n))
    for obj in UnityPy.load(payload[scripts_name]).objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            t = obj.read_typetree()
        except Exception:
            continue
        if 'references' in t:
            refs = t['references'].get('RefIds', [])
            print('SCRIPT SAMPLE', obj.path_id, t.get('m_Name'), len(refs), json.dumps(refs[:8], ensure_ascii=False))
            break
    target = ROOT / '解析报告/20261122_对白尺寸探针.json'
    target.write_text(json.dumps({'printer': printer, 'trees': trees, 'scripts': scripts}, ensure_ascii=False, default=lambda value: value.hex()), encoding='utf-8')
if __name__ == '__main__':
    main()

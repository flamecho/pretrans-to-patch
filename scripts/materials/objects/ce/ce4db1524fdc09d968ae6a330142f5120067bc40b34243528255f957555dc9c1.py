"""Resume native evidence and freeze accepted translations without changing history."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_context import *
import collections
import copy
import csv
import io
import re
sys.stdout.reconfigure(encoding='utf-8')
BUILD11 = WORK / 'build_v011_20261211'
AA = SOURCE / 'Data/StreamingAssets/aa/Switch'

def templates():
    result = {}
    for name in ('5e7d8f74d366476d0446a5ff12899e01.bundle', 'prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'):
        env = UnityPy.load(str(AA / name))
        for obj in env.objects:
            st = obj.serialized_type
            if obj.type.name == 'MonoBehaviour' and st.node:
                result[st.script_id] = st.node
    return result

def freeze():
    rows = [json.loads(x) for x in (WORK / 'translation_draft.jsonl').read_text(encoding='utf-8').splitlines()]
    decisions = json.loads((WORK / 'decisions_20261211.json').read_text(encoding='utf-8'))
    for dec in decisions['translation_decisions']:
        matches = [r for r in rows if all((r['record_selector'][k] == v for k, v in dec['selector'].items()))]
        assert len(matches) == 1
        r = matches[0]
        assert r['database_translation'] == dec['database_translation']
        r['projected_body'] = dec['target_body']
        r['projected_speaker'] = '拉斐尔'
        r['reviewed_override'] = {'translation': dec['database_translation'], 'reason': dec['user_instruction']}
        r['projection_issues'] = []
        r['explicit_macro_exception'] = True
    out = BUILD11 / 'translation_frozen.jsonl'
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        assert out.read_text(encoding='utf-8') == ''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    else:
        out.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
    supplements = [json.loads(x) for x in (WORK / 'ui_translation_supplement.jsonl').read_text(encoding='utf-8').splitlines()]
    titlepath = 'Data/StreamingAssets/Setting/EV_TITLE.csv'
    raw = (SOURCE / titlepath).read_bytes()
    table = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
    assert table[0][3] == '始まりの夜'
    assert not any((r['member'] == titlepath and r['selector']['row'] == 0 for r in supplements))
    supplements.insert(0, {'category': 'chapter_event_title', 'member': titlepath, 'source_sha256': sha(raw), 'selector': {'row': 0, 'column': 3, 'script_id': table[0][2]}, 'source_text': table[0][3], 'translation': '故事的开端', 'provenance': 'direct translation; headerless row 0'})
    save_json(BUILD11 / 'ui_frozen.json', supplements)
    save_json(BUILD11 / 'freeze_manifest.json', {'records': len(rows), 'ui_records': len(supplements), 'source_draft_sha256': sha((WORK / 'translation_draft.jsonl').read_bytes()), 'frozen_sha256': sha(out.read_bytes()), 'decisions': decisions, 'donor_database_unchanged': True})
    print('Frozen:', len(rows), len(supplements), flush=True)

def consumers():
    nodes = templates()
    output, errors = ([], [])
    for path in sorted((SOURCE / 'Data').iterdir()):
        if path.suffix != '.assets' and (not re.fullmatch('level\\d+', path.name)):
            continue
        env = UnityPy.load(str(path))
        objects = {o.path_id: o for o in env.objects}
        names = {o.path_id: o.peek_name() for o in env.objects if o.type.name == 'GameObject'}
        rects = {}
        for o in env.objects:
            if o.type.name == 'RectTransform':
                tr = o.read_typetree()
                rects[tr['m_GameObject']['m_PathID']] = tr
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            node = nodes.get(obj.serialized_type.script_id)
            if node is None:
                continue
            try:
                tr = obj.read_typetree(nodes=node, check_read=True)
            except Exception as exc:
                errors.append({'member': path.name, 'path_id': obj.path_id, 'error': str(exc)})
                continue
            if not any((k in tr for k in ('m_text', 'm_Text', 'm_fontAsset', 'm_CharacterTable'))):
                continue
            go = tr.get('m_GameObject', {}).get('m_PathID')
            rect = rects.get(go)
            ancestry = [names.get(go, str(go))]
            rr = rect
            for _ in range(15):
                if not rr:
                    break
                parent = objects.get(rr.get('m_Father', {}).get('m_PathID'))
                if parent is None:
                    break
                rr = parent.read_typetree()
                ancestry.append(names.get(rr.get('m_GameObject', {}).get('m_PathID'), '?'))
            output.append({'member': 'Data/' + path.name, 'path_id': obj.path_id, 'name': names.get(go), 'ancestry': ancestry, 'rect': rect, 'script_id': obj.serialized_type.script_id.hex(), 'tree': tr, 'externals': [{'name': e.path} for e in obj.assets_file.externals]})
    save_json(BUILD11 / 'text_consumers.json', output)
    save_json(BUILD11 / 'consumer_errors.json', errors)
    print('Consumers:', len(output), 'errors:', len(errors))
    for r in output:
        if not 'm_text' in r['tree']:
            continue
        t = r['tree']
        print(r['member'], r['path_id'], '/'.join(r['ancestry'][:4]), repr(t.get('m_text')), 'font', t.get('m_fontAsset'), 'size', t.get('m_fontSize'), 'rect', (r['rect'] or {}).get('m_SizeDelta'))

def cache():
    env = UnityPy.load(str(next(AA.glob('scenario_talk_data*.bundle'))))
    for obj in env.objects:
        if obj.type.name == 'MonoBehaviour':
            tr = obj.read_typetree()
            print(obj.path_id, json.dumps(tr, ensure_ascii=False)[:3600])
            if 'dataList' in tr:
                break
if __name__ == '__main__':
    {'freeze': freeze, 'consumers': consumers, 'cache': cache}[sys.argv[1]]()

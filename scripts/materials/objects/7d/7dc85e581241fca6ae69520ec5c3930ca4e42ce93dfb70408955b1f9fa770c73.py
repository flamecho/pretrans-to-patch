"""Native CSV/TextAsset/TMP edits; preserve structural columns and all other objects."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from script_writer_v011 import flat, wrap
DELTA = BUILD11 / 'ui_text_delta'
NAMES = {k: max(v, key=v.get) for k, v in json.loads((BUILD11 / 'speaker_translations.json').read_text(encoding='utf-8')).items()}
TMP_ZH = _ptp_config.value('tmp_zh_4cd9c2efcb')

def replacement_for_tmp(t):
    if t in TMP_ZH:
        return TMP_ZH[t]
    if t.startswith('最大25文字') or t.startswith('<line-height=2em>最大25文字'):
        prefix = '<line-height=2em>' if t.startswith('<') else ''
        sample = '繁星映照古老宅邸，命运的齿轮悄然转动。'
        return prefix + '\n'.join((sample for _ in range(3))) + ('\n' if t.endswith('\n') else '')
    if t == '最大10文字あいうえお':
        return '莎拉'
    return None

def read_table(raw):
    return list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))

def encode_table(table, raw):
    s = io.StringIO(newline='')
    csv.writer(s, lineterminator='\r\n' if b'\r\n' in raw else '\n').writerows(table)
    return (b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + s.getvalue().encode('utf-8')

def norm(t):
    t = re.sub('#([^#]*?)#\\[([^]]*)\\]', '\\1', t)
    t = re.sub('\\$([^$]*)\\$', '\\1', t)
    return re.sub('[\\s\\\\]', '', t).replace('サラ', '&')

def records():
    return [json.loads(x) for x in (BUILD11 / 'translation_frozen_v012.jsonl').read_text(encoding='utf-8').splitlines()]

def inspect():
    rows = records()
    bysrc = collections.defaultdict(list)
    for r in rows:
        if r['kind'] in ('dialogue', 'novel_segment', 'choice_prompt'):
            bysrc[norm(r['source_text'])].append(r)
    table = read_table((SOURCE / 'Data/StreamingAssets/Setting/CHOICE.csv').read_bytes())
    current = ''
    unknown = []
    count = 0
    for i, row in enumerate(table):
        if i == 0:
            continue
        if row[0]:
            current = row[0]
        if row[2]:
            matches = bysrc.get(norm(row[2]), [])
            if not matches:
                unknown.append([i, current, row[1], row[2]])
            count += 1
    print('Choice prompts total', count, 'without donor', unknown)
    for r in rows:
        if r['kind'] == 'dictionary':
            print('Dictionary example', json.dumps(r, ensure_ascii=False))
            break
    dt = read_table((SOURCE / 'Data/StreamingAssets/Setting/DICT.csv').read_bytes())
    print('Dictionary source sample', json.dumps(dt[:3], ensure_ascii=False))
    consumers = json.loads((BUILD11 / 'text_consumers.json').read_text(encoding='utf-8'))
    seen = set()
    for r in consumers:
        t = r['tree'].get('m_text')
        if not t or t in seen or r['member'] in ('Data/level1', 'Data/level18', 'Data/sharedassets18.assets'):
            continue
        seen.add(t)
        print('TMP', r['member'], r['path_id'], '/'.join(r['ancestry'][:3]), repr(t))

def build():
    rows = records()
    supplements = json.loads((BUILD11 / 'ui_frozen.json').read_text(encoding='utf-8'))
    edits = []
    csv_edits = collections.defaultdict(dict)
    expected_tables = {}
    pending = []

    def setcell(member, table, i, j, old, new, why):
        assert table[i][j] == old, (member, i, j, table[i][j], old)
        if old == new:
            return
        csv_edits[member][i, j] = new
        table[i][j] = new
        edits.append({'member': member, 'row': i, 'column': j, 'source': old, 'translation': new, 'category': why})
    member = 'Data/StreamingAssets/Setting/CHOICE.csv'
    raw = (SOURCE / member).read_bytes()
    table = read_table(raw)
    bysrc = collections.defaultdict(list)
    for r in rows:
        if r['kind'] in ('dialogue', 'novel_segment', 'choice_prompt'):
            bysrc[norm(r['source_text'])].append(r)
        elif r['kind'] == 'choice':
            i = r['record_selector']['csv_row'] - 1
            setcell(member, table, i, 3, r['source_text'], r['projected_text'], 'choice')
    for i, row in enumerate(table):
        if not i or not row[2]:
            continue
        if i == 1:
            text = '我犹豫着，最终――。'
        else:
            candidates = bysrc[norm(row[2])]
            exact = [r for r in candidates if r['kind'] == 'choice_prompt']
            if not exact:
                exact = candidates
            r = exact[0]
            text = r.get('projected_prompt', r.get('projected_body'))
            assert text is not None
        setcell(member, table, i, 2, row[2], wrap(text), 'choice_prompt_including_duplicates')
        if row[1] and row[1] != '&':
            setcell(member, table, i, 1, row[1], NAMES.get(row[1], row[1]), 'choice_speaker')
    translated_options = {r['record_selector']['csv_row'] - 1 for r in rows if r['kind'] == 'choice'}
    direct = _ptp_config.value('direct_1e9b66937f')
    for i, row in enumerate(table):
        if not i or not row[3] or i in translated_options:
            continue
        if row[3] in direct:
            setcell(member, table, i, 3, row[3], direct[row[3]], 'unused_choice')
        else:
            pending.append({'member': member, 'row': i, 'column': 3, 'source': row[3]})
    expected_tables[member] = table
    member = 'Data/StreamingAssets/Setting/DICT.csv'
    table = read_table((SOURCE / member).read_bytes())
    for r in rows:
        if r['kind'] != 'dictionary':
            continue
        i = r['record_selector']['csv_row'] - 1
        assert table[i][2] == r['source_text']
        head = r['projected_glossary_headword']
        body = r['projected_glossary_body']
        setcell(member, table, i, 1, table[i][1], head, 'dictionary_headword')
        setcell(member, table, i, 2, table[i][2], body, 'dictionary_body')
        setcell(member, table, i, 4, table[i][4], head, 'dictionary_display_title')
    expected_tables[member] = table
    asset_supp = collections.defaultdict(list)
    for r in supplements:
        member = r['member']
        if member.endswith('.csv'):
            if member not in expected_tables:
                expected_tables[member] = read_table((SOURCE / member).read_bytes())
            s = r['selector']
            table = expected_tables[member]
            setcell(member, table, s['row'], s['column'], r['source_text'], r['translation'], r['category'])
        else:
            asset_supp[member].append(r)
    for member, table in expected_tables.items():
        original = read_table((SOURCE / member).read_bytes())
        assert len(original) == len(table)
        for i, (a, b) in enumerate(zip(original, table)):
            assert len(a) == len(b)
            for j, (x, y) in enumerate(zip(a, b)):
                assert x == y or csv_edits[member][i, j] == y
        output = encode_table(table, (SOURCE / member).read_bytes())
        assert read_table(output) == table
        out = DELTA / member
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(output)
    consumers = json.loads((BUILD11 / 'text_consumers.json').read_text(encoding='utf-8'))
    tmp_edits = collections.defaultdict(dict)
    for r in consumers:
        t = r['tree'].get('m_text')
        if not t or any(('Debug' in part or part.endswith('_old') for part in r['ancestry'])):
            continue
        new = replacement_for_tmp(t)
        if new is not None:
            tmp_edits[r['member']][r['path_id']] = (t, new)
    verified = []
    nodes = templates()
    for member in sorted(set(asset_supp) | set(tmp_edits)):
        env = UnityPy.load(str(SOURCE / member))
        objects = {o.path_id: o for o in env.objects}
        expected = {}
        grouped = collections.defaultdict(list)
        for r in asset_supp[member]:
            grouped[r['selector']['path_id']].append(r)
        for pid, rs in grouped.items():
            obj = objects[pid]
            if obj.type.name == 'TextAsset':
                tr = obj.read_typetree()
                tab = list(csv.reader(io.StringIO(tr['m_Script'], newline='')))
                for r in rs:
                    s = r['selector']
                    assert tab[s['row']][s['column']] == r['source_text']
                    tab[s['row']][s['column']] = r['translation']
                stream = io.StringIO(newline='')
                csv.writer(stream, lineterminator='\n').writerows(tab)
                tr['m_Script'] = stream.getvalue()
                obj.save_typetree(tr)
            else:
                tr = obj.read_typetree()
                for r in rs:
                    f = r['selector']['field']
                    assert tr[f] == r['source_text']
                    tr[f] = r['translation']
                obj.save_typetree(tr)
            expected[pid] = (tr, None)
            edits.extend(rs)
        for pid, (old, new) in tmp_edits[member].items():
            obj = objects[pid]
            node = nodes[obj.serialized_type.script_id]
            tr = obj.read_typetree(nodes=node, check_read=True)
            assert tr['m_text'] == old
            tr['m_text'] = new
            obj.save_typetree(tr, nodes=node)
            expected[pid] = (tr, node)
            edits.append({'member': member, 'path_id': pid, 'field': 'm_text', 'source': old, 'translation': new, 'category': 'builtin_tmp'})
        packed = env.file.save(packer='original') if member.endswith('.bundle') else env.file.save()
        out = DELTA / member
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(packed)
        reopened = UnityPy.load(str(out))
        before = stable_objects(UnityPy.load(str(SOURCE / member)))
        after = stable_objects(reopened)
        assert before.keys() == after.keys()
        for key, obj in after.items():
            if obj.path_id in expected:
                tr, node = expected[obj.path_id]
                assert obj.read_typetree(nodes=node) == tr
            else:
                assert obj.get_raw_data() == before[key].get_raw_data(), key
        verified.append({'member': member, 'objects': len(expected), 'sha256': sha(packed)})
    save_json(BUILD11 / 'ui_text_edits_v013.json', edits)
    save_json(BUILD11 / 'ui_text_pending_v013.json', pending)
    save_json(BUILD11 / 'ui_text_verification_v013.json', {'edits': len(edits), 'tables': len(expected_tables), 'assets': verified, 'pending': pending, 'runtime_tested': False})
    print('UI text build:', len(edits), 'edits; pending', json.dumps(pending, ensure_ascii=False))
if __name__ == '__main__':
    {'inspect': inspect, 'build': build}[sys.argv[1] if len(sys.argv) > 1 else 'inspect']()

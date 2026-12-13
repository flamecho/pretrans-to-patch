"""Title-local native/serialized geometry and conservative donor-match proof."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import json
import re
import sqlite3
import struct
import sys
import zipfile
from continue_intake import W, ROOT, PATCH, PREFIX, save, progress
from native_probe import Probe
import UnityPy

def main():
    p = Probe()
    focus = [m for m in p.methods if m['type'].startswith('<talkRun>') and m['name'] == 'MoveNext' or (m['type'] in {'AdvRun', 'LogMain', 'LogScrollCtrl', 'GameManager'} and m['name'] in {'Awake', 'Start', 'Update', 'OnUpdateItem', 'OnPostSetupItems', 'setSnr', 'SetSnr', 'callKeyboard'})]
    (W / 'focused_consumer_trace.txt').write_text(p.dump(focus), 'utf8')
    env = UnityPy.load(str(ROOT / 'Data/StreamingAssets/prefab/advui.jp'))
    objs = {o.path_id: o for o in env.objects}
    trees = {i: o.read_typetree() for i, o in objs.items()}

    def name(t):
        return trees[t['m_GameObject']['m_PathID']]['m_Name']

    def rect(t):
        go = trees[t['m_GameObject']['m_PathID']]
        found = [trees[c['component']['m_PathID']] for c in go['m_Component'] if objs[c['component']['m_PathID']].type.name == 'RectTransform']
        assert len(found) == 1
        return found[0]
    geom = []
    for i, t in trees.items():
        if 'm_Text' not in t or 'm_FontData' not in t or t['m_FontData']['m_FontSize'] != 30:
            continue
        rt = rect(t)
        chain = []
        for _ in range(3):
            chain.append(dict(rect_id=next((k for k, v in trees.items() if v is rt)), name=name(rt), size=rt['m_SizeDelta'], amin=rt['m_AnchorMin'], amax=rt['m_AnchorMax']))
            if not rt['m_Father']['m_PathID']:
                break
            rt = trees[rt['m_Father']['m_PathID']]
        if chain[1]['name'] in {'SelectBtn1', 'SelectBtn2', 'SelectBtn3'}:
            assert chain[0]['size']['x'] == -160 and chain[1]['size'] == {'x': 820.0, 'y': 120.0}
            geom.append(dict(text_id=i, text=t['m_Text'], font_size=30, chain=chain))
    assert len(geom) == 3
    save(W / 'choice_geometry.json', geom)
    details = json.loads((W / 'prefab_consumer_details.json').read_text('utf8'))
    panel = next((r for r in details if r['game_object'] == 'Jp_GamePanel'))
    widgets = []
    with zipfile.ZipFile(PATCH) as z:
        current = UnityPy.load(z.read(PREFIX + 'Data/StreamingAssets/prefab/advui.jp'))
        current_objs = {o.path_id: o for o in current.objects}
        for field in ['MainText', 'NarrationText']:
            i = panel['tree'][field]['m_PathID']
            t = trees[i]
            rt = rect(t)
            ct = current_objs[i].read_typetree()
            assert rt['m_SizeDelta']['x'] == 850 and t['m_FontData']['m_FontSize'] == 32
            assert ct['m_FontData']['m_HorizontalOverflow'] == 0
            widgets.append(dict(field=field, path_id=i, size=rt['m_SizeDelta'], original_font=t['m_FontData'], baseline_font=ct['m_FontData']))
    inv = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf8'))
    log = next((r for r in inv['texts'] if r['member'].endswith('advlog.jp') and r['font_data']['m_FontSize'] == 32))
    assert log['rect_transform']['m_SizeDelta'] == {'x': 800.0, 'y': 48.0}
    save(W / 'consumer_geometry.json', dict(build_id=p.build_id, primary_panel=panel['path_id'], widgets=widgets, log_widget=log, choice_inner_width=660, shared_explicit_line_limit=800, original_size=32, native_trace='focused_consumer_trace.txt', runtime_tested=False))
    con = sqlite3.connect((W / 'db/translation.sqlite').as_uri() + '?mode=ro', uri=True)
    normalize = lambda s: re.sub('\\s+', '', s.replace('/last_name/', '関口').replace('/first_name/', 'マユ').replace('/pet_name/', 'ロビン'))
    contexts = json.loads((W / 'normalized_database_context_review.json').read_text('utf8'))
    differences = Counter()
    for r in contexts:
        donor = []
        for key, target in r['candidates']:
            source, value = con.execute('select source,machineTrans from artificialtrans where id=?', (key,)).fetchone()
            assert normalize(source) == normalize(r['source']) and json.loads(value)['rengong'] == target
            donor.append(dict(id=key, source=source, translation=target))
            differences['whitespace_only' if re.sub('\\s+', '', source) == re.sub('\\s+', '', r['source']) else 'default_name_and_whitespace'] += 1
        r['donor_source_readback'] = donor
    save(W / 'normalized_database_context_review_complete.json', dict(entries=contexts, counts=dict(differences), criteria='Exact source identity after whitespace/default-name substitution only; no punctuation, number or lexical removal. Context preserved for human audit.', ambiguous=0))
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    lookup = []
    for r in ledger['csv'] + ledger['metadata']:
        results = con.execute('select id,source,machineTrans from artificialtrans where source=?', (r['source'],)).fetchall()
        lookup.append(dict(location={k: r[k] for k in ['member', 'row', 'field', 'index'] if k in r}, source=r['source'], candidates=[dict(id=i, source=s, preferred=json.loads(t or '{}').get('rengong')) for i, s, t in results]))
    save(W / 'supplement_donor_exact_candidates.json', lookup)
    progress(_ptp_config.value('text_data_b073d1938a'))
    print('Geometry and donor proof complete', dict(differences), 'supplement exact matches', sum((bool(r['candidates']) for r in lookup)))
if __name__ == '__main__':
    main()

"""Historical v0.6 font-routing stage.

The former BODY_IDS below are fullscreen/ending, not ordinary dialogue. Their
ineffective size change was superseded after the user's 2026-11-22 feedback.
The current pipeline must also apply repair_volonte_runtime_size.py.
"""
import copy
import re
import UnityPy
BODY_IDS = {-6498413229978309178: 'FullscreenPrinter2', -6133769363328790633: 'Ending'}

def patch(blob, name, body_font_size=72.0):
    env = UnityPy.load(blob)
    objects = {o.path_id: o for o in env.objects}
    font_objects = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            d = obj.read_typetree()
        except Exception:
            continue
        if d.get('m_Name') == 'Volonte WenKai SDF' and 'm_CharacterTable' in d:
            font_objects.append((obj, d))
    (font, font_tree), = font_objects
    target_font = {'m_FileID': 0, 'm_PathID': font.path_id}
    target_material = font_tree['material']
    assert target_material['m_FileID'] == 0 and target_material['m_PathID'] in objects
    supported = {r['m_Unicode'] for r in font_tree['m_CharacterTable']}
    audit = []
    expected = {}
    bodies = set()
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            d = obj.read_typetree()
        except Exception:
            continue
        if 'm_text' not in d or 'm_fontAsset' not in d:
            continue
        source = copy.deepcopy(d)
        fields = {}
        for k, value in [('m_fontAsset', target_font), ('m_sharedMaterial', target_material)]:
            assert k in d, k
            if d[k] != value:
                fields[k] = {'source': d[k], 'target': value}
                d[k] = copy.deepcopy(value)
        if obj.path_id in BODY_IDS:
            assert 'textprinters_' in name
            assert d['m_fontSize'] == d['m_fontSizeBase'] == 40 and d['m_enableAutoSizing'] == 0
            assert d['m_enableWordWrapping'] == 1 and d['m_overflowMode'] == 5
            for k in ('m_fontSize', 'm_fontSizeBase'):
                fields[k] = {'source': d[k], 'target': float(body_font_size)}
                d[k] = float(body_font_size)
            bodies.add(obj.path_id)
        visible = re.sub('<[^>]*>', '', d['m_text'])
        missing = {ord(c) for c in visible if ord(c) >= 32 and ord(c) not in supported} - {160, 8203, 65279}
        assert not missing, ('TMP consumer font lacks static text glyphs', obj.path_id, ''.join(map(chr, missing)))
        if fields:
            obj.save_typetree(d)
            expected[obj.path_id] = d
            go = objects[d['m_GameObject']['m_PathID']].read_typetree()['m_Name']
            audit.append({'file': name, 'object': obj.path_id, 'game_object': go, 'fields': fields, 'body_role': BODY_IDS.get(obj.path_id), 'word_wrap': d['m_enableWordWrapping'], 'overflow_mode': d['m_overflowMode']})
    if 'textprinters_' in name:
        assert bodies == set(BODY_IDS)
    out = next(iter(env.files.values())).save(packer='original')
    actual = {o.path_id: o for o in UnityPy.load(out).objects}
    for pid, value in expected.items():
        assert actual[pid].read_typetree() == value
    return (out, audit)

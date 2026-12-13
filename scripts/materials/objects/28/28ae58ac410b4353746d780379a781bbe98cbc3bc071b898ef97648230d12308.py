"""Independently reread the delivered archive and preserve native resources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile
import UnityPy
from build_kannagi_repair import framework, PREFIX, VERSION, wrap, token_widths
from kannagi_display_translations import nameplate
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_d73d1c8af7')

def messages(script):
    lines = script.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if not re.match('\\s*@talk\\b', line):
            continue
        body = []
        while index < len(lines) and (not lines[index].strip().startswith('@')):
            text = lines[index]
            index += 1
            if text.strip() and (not text.strip().startswith((';', '*'))):
                body.append(text)
        if body:
            yield (line, body)

def talk_argument(line, key):
    match = re.search('(?:^|\\s)' + key + '=(.*?)(?=\\s+[A-Za-z_]+=|;|$)', line)
    return match[1].strip() if match else None

def verify():
    path = WORK / f'神凪ノ杜 五月雨綴り_简体中文修复候选_v{VERSION}.zip'
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read('校验报告.json'))
        payload = {n: archive.read(n) for n in archive.namelist() if n.startswith(PREFIX)}
        manifest = dict((line.split('  ', 1)[::-1] for line in archive.read('SHA256SUMS.txt').decode().splitlines()))
        assert set(payload) == set(manifest)
        assert all((hashlib.sha256(blob).hexdigest() == manifest[name] for name, blob in payload.items()))
        assert report['version'] == report['patch_version'] == VERSION and report['runtime_tested'] is False
    rebuilt = framework(payload[PREFIX + 'Data/data.unity3d'])
    original = framework(str(WORK / 'data.unity3d'))
    font, = [o for o in rebuilt.objects if o.type.name == 'Font']
    fd = font.read_typetree()
    width = token_widths(fd)
    original_objects = {(o.assets_file.name, o.path_id): o for o in original.objects}
    modified = Counter()
    ui = Counter()
    for obj in rebuilt.objects:
        key = (obj.assets_file.name, obj.path_id)
        before = original_objects[key]
        if obj.get_raw_data() != before.get_raw_data():
            modified[obj.type.name] += 1
            assert obj.type.name in ('Font', 'Texture2D', 'MonoBehaviour'), key
            if obj.type.name == 'MonoBehaviour':
                old = before.read_typetree()
                new = obj.read_typetree()
                assert 'm_Text' in old and 'm_Text' in new, key
                delta = {k for k in old if old[k] != new[k]}
                assert delta <= {'m_Text', 'm_FontData'}, (key, delta)
                if 'm_FontData' in delta:
                    assert {k for k in old['m_FontData'] if old['m_FontData'][k] != new['m_FontData'][k]} == {'m_Font'}, key
        if obj.type.name == 'MonoBehaviour':
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if 'm_FontData' in tree:
                ref = tree['m_FontData']['m_Font']
                assert ref['m_PathID'] == font.path_id, key
                ui['font_consumers'] += 1
    assert modified['Font'] == modified['Texture2D'] == 1
    assert ui['font_consumers'] == report['ui']['font_consumers_checked']
    source_scripts = UnityPy.load(str(WORK / 'script'))
    scripts = UnityPy.load(payload[PREFIX + 'Data/StreamingAssets/ab_switch/script'])
    source = {o.path_id: o.read() for o in source_scripts.objects if o.type.name == 'TextAsset'}
    histogram, custom_histogram, stored_histogram = (Counter(), Counter(), Counter())
    count = 0
    macro_checks = 0
    human_name_reference_variations = []
    for obj in scripts.objects:
        if obj.type.name != 'TextAsset':
            continue
        old, new = (source[obj.path_id], obj.read())
        if old.m_Name.startswith('test'):
            assert old.m_Script == new.m_Script
            continue
        before, after = (list(messages(old.m_Script)), list(messages(new.m_Script)))
        assert len(before) == len(after), new.m_Name
        old_commands = [s for s in old.m_Script.splitlines() if s.strip().startswith(('@', '*'))]
        new_commands = [s for s in new.m_Script.splitlines() if s.strip().startswith(('@', '*'))]
        assert len(old_commands) == len(new_commands), new.m_Name
        for a, b in zip(old_commands, new_commands):
            if re.match('\\s*@talk\\b', a):
                name = talk_argument(a, 'name')
                if name is not None:
                    assert talk_argument(b, 'name') == nameplate(name), (new.m_Name, a, b)
                real = talk_argument(a, 'real')
                assert talk_argument(b, 'real') == (real or name) or a == b, (new.m_Name, a, b)
                assert talk_argument(a, 'voice') == talk_argument(b, 'voice')
            elif re.match('\\s*@choice\\b', a):
                assert talk_argument(a, 'file') == talk_argument(b, 'file'), (new.m_Name, a, b, talk_argument(a, 'file'), talk_argument(b, 'file'))
            else:
                assert a == b, (new.m_Name, a, b)
        for (a, old_rows), (b, rows) in zip(before, after):
            assert len(rows) <= 3, (new.m_Name, rows)
            assert len(rows) == 1, ('Fixed breaks can overfill a page with a longer custom name', new.m_Name)
            stored_histogram[len(rows)] += 1
            visual_rows = sum((len(wrap(row, width, report['layout']['maximum_width'])) for row in rows))
            assert visual_rows <= 3
            histogram[visual_rows] += 1
            custom_width = lambda token: 5 * 28 * 52 / 28 if token == '<pf>' else width(token)
            custom_rows = sum((len(wrap(row, custom_width, report['layout']['maximum_width'])) for row in rows))
            assert custom_rows <= 3, (new.m_Name, rows, custom_rows)
            custom_histogram[custom_rows] += 1
            old_count = ''.join(old_rows).count('<pf>')
            new_count = ''.join(rows).count('<pf>')
            if old_count:
                assert new_count, ('Dynamic name was entirely lost', new.m_Name)
            else:
                assert new_count == 0, ('Fixed name incorrectly made dynamic', new.m_Name)
            if old_count != new_count:
                assert (new.m_Name, old_count, new_count) in (('sp_05_03', 2, 1), ('sp_05_05', 1, 2))
                human_name_reference_variations.append({'script': new.m_Name, 'source_name_mentions': old_count, 'human_translation_name_mentions': new_count, 'reason': 'Existing human wording uses a pronoun/additional name; every rendered name remains dynamic.'})
            macro_checks += '<pf>' in ''.join(old_rows)
            count += 1
    assert count == 36676
    result = {'archive': str(path), 'archive_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size, 'payload_files': len(payload), 'verified_messages': count, 'stored_row_histogram': dict(sorted(stored_histogram.items())), 'default_name_visual_row_histogram': dict(sorted(histogram.items())), 'five_character_name_visual_row_histogram': dict(sorted(custom_histogram.items())), 'extra_pages': 0, 'font_size': 52, 'verified_dynamic_name_messages': macro_checks, 'preserved_human_name_reference_variations': human_name_reference_variations, 'modified_framework_objects': dict(modified), 'unrelated_framework_objects_preserved': True, 'glyphs': len(fd['m_CharacterRects']), 'font_consumers': ui['font_consumers'], 'runtime_tested': False}
    (WORK / 'independent_verification_v030.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    verify()

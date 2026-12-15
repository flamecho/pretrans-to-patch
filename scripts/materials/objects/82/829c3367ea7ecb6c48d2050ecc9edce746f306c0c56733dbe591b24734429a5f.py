"""Build the mirrored-font repair with names, system text and verified native paging."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
from PIL import Image, ImageDraw, ImageFont
from build_kannagi_zh import tables, translated, patch_script, font_atlas
from kannagi_display_translations import display, nameplate
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_37851b2e4c')
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
VERSION = '0.3.0'
TITLE = '0100B5801D7CE000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
CLOSING = set('，。！？、；：…—～）〕〉》」』】〗〙〛’”.,!?;:%')
OPENING = set('（〔〈《「『【〖〘〚‘“')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def framework(blob):
    env = UnityPy.load(blob)
    gen = TypeTreeGenerator('2021.3.31f1')
    for dll in (WORK / 'native_dump/DummyDll').glob('*.dll'):
        gen.load_dll(dll.read_bytes())
    env.typetree_generator = gen
    return env

def translate_display(source, db, provenance, kind):
    human = translated(source, db)
    result = human if human is not None else display(source)
    assert re.findall('<[^>]+>|\\[n\\]', source) == re.findall('<[^>]+>|\\[n\\]', result), (source, result)
    provenance.append({'kind': kind, 'source': source, 'translation': result, 'origin': 'SQLite artificialtrans.machineTrans.rengong' if human is not None else 'reviewed supplement; names follow the supplied human dialogue'})
    return result

def raw_string(obj, source, result):
    """Preserve the native object header and all fields other than this string."""
    raw = obj.data if obj.data is not None else obj.get_raw_data()
    old, new = (source.encode('utf-8'), result.encode('utf-8'))
    slot = struct.pack('<I', len(old)) + old + b'\x00' * (-len(old) % 4)
    replacement = struct.pack('<I', len(new)) + new + b'\x00' * (-len(new) % 4)
    assert raw.count(slot) == 1, (obj.assets_file.name, obj.path_id, source)
    obj.set_raw_data(raw.replace(slot, replacement, 1))

def names(script, provenance, name_counts):
    out = []
    for line in script.splitlines(keepends=True):
        if not re.match('\\s*@talk\\b', line):
            out.append(line)
            continue
        match = re.search('(?:^|\\s)name=(.*?)(?=\\s+[A-Za-z_]+=|;|[\\r\\n]*$)', line)
        if not match:
            out.append(line)
            continue
        source = match[1].strip()
        result = nameplate(source)
        name_counts[source] += 1
        assert source.count('<pf>') == result.count('<pf>')
        if result != source:
            start, end = match.span(1)
            line = line[:start] + result + line[end:]
            if not re.search('(?:^|\\s)real=', line):
                boundary = line.find(';')
                if boundary < 0:
                    boundary = len(line.rstrip('\r\n'))
                line = line[:boundary] + ' real=' + source + ' ' + line[boundary:]
            provenance.append({'kind': 'nameplate', 'source': source, 'translation': result, 'origin': 'names/generic speakers reviewed against human dialogue', 'original_cast_lookup_preserved': True})
        out.append(line)
    return ''.join(out)

def token_widths(font_tree):
    glyphs = {g['index']: g for g in font_tree['m_CharacterRects']}
    base = font_tree['m_FontSize']

    def advance(char):
        if ord(char) in glyphs:
            return glyphs[ord(char)]['advance']
        return 28.0
    scale = 52 / base

    def width(token):
        if token == '<pf>':
            return sum((advance(c) for c in '瑞希')) * scale
        assert len(token) == 1, token
        return advance(token) * scale
    return width

def wrap(source, width, maximum):
    tokens = re.findall('<pf>|.', source)
    rows = []
    while tokens:
        length, used = (0, 0.0)
        while length < len(tokens) and used + width(tokens[length]) <= maximum + 1e-05:
            used += width(tokens[length])
            length += 1
        assert length, ('A single glyph exceeds the native frame', tokens[0])
        if length < len(tokens):
            while length > 1 and (tokens[length] in CLOSING or tokens[length - 1] in OPENING):
                length -= 1
        row = ''.join(tokens[:length])
        rows.append(row)
        tokens = tokens[length:]
    assert ''.join(rows) == source
    assert all((sum((width(t) for t in re.findall('<pf>|.', row))) <= maximum + 1e-05 for row in rows))
    assert all((not row or row[0] not in CLOSING for row in rows[1:])), rows
    return rows

def wrap_script(script, width, maximum, layout):
    lines = script.splitlines(keepends=True)
    out, index = ([], 0)
    while index < len(lines):
        line = lines[index]
        out.append(line)
        index += 1
        if not re.match('\\s*@talk\\b', line):
            continue
        start = index
        while index < len(lines) and (not lines[index].strip().startswith('@')):
            index += 1
        body = [s.rstrip('\r\n') for s in lines[start:index] if s.strip() and (not s.strip().startswith((';', '*')))]
        if not body:
            out.extend(lines[start:index])
            continue
        source = ''.join(body)
        rows = wrap(source, width, maximum)
        assert len(rows) <= 3, ('User requested one page per message', source)
        out.append(source + '\r\n')
        out.extend((s for s in lines[start:index] if s.strip().startswith((';', '*'))))
        layout['messages'] += 1
        layout['rows'] += len(rows)
        layout['stored_rows'] += 1
        layout['native_continuation_pages'] += (len(rows) - 1) // 3
        layout['max_rows_per_message'] = max(layout['max_rows_per_message'], len(rows))
    return ''.join(out)

def build():
    db = tables(next((WORK / 'db').glob('*.sqlite')))
    provenance = []
    data_env = UnityPy.load(str(WORK / 'data'))
    selected = json.loads((WORK / 'display_sources.json').read_text('utf-8'))
    by_object = {}
    for row in selected:
        by_object.setdefault(row['path_id'], []).append(row)
    data_expected = {}
    for obj in data_env.objects:
        if obj.path_id not in by_object:
            continue
        tree = obj.read_typetree()
        original = copy.deepcopy(tree)
        for entry in by_object[obj.path_id]:
            row = tree['param'][entry['index']]
            source = row[entry['field']]
            result = translate_display(source, db, provenance, tree['m_Name'] + '/' + entry['field'])
            if tree['m_Name'].startswith('DataChapter') and entry['field'] == 'data2':
                result = result.replace('\n', '')
            row[entry['field']] = result
        obj.save_typetree(tree)
        data_expected[obj.path_id] = tree
        for index, row in enumerate(original['param']):
            allowed = {r['field'] for r in by_object[obj.path_id] if r['index'] == index}
            assert all((tree['param'][index][k] == v for k, v in row.items() if k not in allowed))
    data_blob = next(iter(data_env.files.values())).save(packer='original')
    data_check = UnityPy.load(data_blob)
    assert all((o.read_typetree() == data_expected[o.path_id] for o in data_check.objects if o.path_id in data_expected))
    env = framework(str(WORK / 'data.unity3d'))
    font_obj, = [o for o in env.objects if o.type.name == 'Font']
    font_tree = font_obj.read_typetree()
    advance = token_widths(font_tree)
    hierarchy = json.loads((WORK / 'dialogue_hierarchy.json').read_text('utf-8'))
    body, panel, parent = [entry[2] for entry in hierarchy[:3]]
    usable = parent['m_SizeDelta']['x'] + panel['m_SizeDelta']['x'] + body['m_SizeDelta']['x']
    assert abs(usable - 1425.2) < 0.01
    chars = set()
    ui_expected = {}
    ui_counts = Counter()
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_Text' not in tree:
            continue
        source = tree['m_Text']
        result = source
        if source and re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', source):
            result = translate_display(source, db, provenance, 'serialized UI')
            if result != source:
                raw_string(obj, source, result)
                ui_counts['translated_text_objects'] += 1
        chars.update(map(ord, result))
        expected = {'m_Text': result}
        fd = tree.get('m_FontData')
        if fd:
            ui_counts['font_consumers_checked'] += 1
            old = fd['m_Font']
            if obj.assets_file is font_obj.assets_file:
                fid = 0
            else:
                fid = next((i + 1 for i, external in enumerate(obj.assets_file.externals) if Path(external.path).name == font_obj.assets_file.name), None)
            assert fid is not None, (obj.assets_file.name, font_obj.assets_file.name)
            target = {'m_FileID': fid, 'm_PathID': font_obj.path_id}
            if old != target:
                raw = obj.data if obj.data is not None else obj.get_raw_data()
                slot = struct.pack('<iqii?3xiii?3x?3xiif', old['m_FileID'], old['m_PathID'], fd['m_FontSize'], fd['m_FontStyle'], bool(fd['m_BestFit']), fd['m_MinSize'], fd['m_MaxSize'], fd['m_Alignment'], bool(fd['m_AlignByGeometry']), bool(fd['m_RichText']), fd['m_HorizontalOverflow'], fd['m_VerticalOverflow'], fd['m_LineSpacing'])
                assert raw.count(slot) == 1, (obj.assets_file.name, obj.path_id, old)
                replacement = struct.pack('<iq', fid, font_obj.path_id) + slot[12:]
                obj.set_raw_data(raw.replace(slot, replacement, 1))
                ui_counts['fallback_font_references_fixed'] += 1
            expected['m_Font'] = target
        ui_expected[obj.assets_file.name, obj.path_id] = expected
    ui_blob = next(iter(env.files.values())).save(packer='original')
    ui_path = WORK / 'ui_repaired_v030.unity3d'
    ui_path.write_bytes(ui_blob)
    scripts = UnityPy.load(str(WORK / 'script'))
    counts, name_counts, layout = (Counter(), Counter(), Counter())
    missing, script_expected = ([], {})
    for obj in scripts.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        original = asset.m_Script
        if asset.m_Name.startswith('test'):
            new = original
        else:
            new = patch_script(original, db, counts, missing, asset.m_Name)
            new = names(new, provenance, name_counts)
            new = wrap_script(new, advance, usable, layout)
        chars.update(map(ord, new.replace('<pf>', '瑞希')))
        asset.m_Script = new
        asset.save()
        script_expected[obj.path_id] = new
    assert not missing
    assert counts['matched_dialogue'] == counts['dialogue'] == 36676
    assert counts['matched_choices'] == counts['choices'] == 138
    script_blob = next(iter(scripts.files.values())).save(packer='original')
    script_check = UnityPy.load(script_blob)
    assert {o.path_id: o.read().m_Script for o in script_check.objects if o.type.name == 'TextAsset'} == script_expected
    for item in data_expected.values():
        for row in item['param']:
            for value in row.values():
                if isinstance(value, str):
                    chars.update(map(ord, value.replace('<pf>', '瑞希')))
    atlas_blob, atlas_report = font_atlas(ui_path, FONT, chars, WORK / 'font_repaired_v030.unity3d')
    delivered = framework(atlas_blob)
    checked = 0
    for obj in delivered.objects:
        key = (obj.assets_file.name, obj.path_id)
        if key not in ui_expected:
            continue
        tree = obj.read_typetree()
        expect = ui_expected[key]
        assert tree['m_Text'] == expect['m_Text'], key
        if 'm_Font' in expect:
            assert tree['m_FontData']['m_Font'] == expect['m_Font'], key
        checked += 1
    assert checked == len(ui_expected)
    width_proof = {'component': 'level7/Text_Message (path_id 739)', 'font_size': 52, 'canvas_panel_width': 1920, 'body_size_delta_x': body['m_SizeDelta']['x'], 'maximum_width': usable, 'unit': 'native Canvas reference units', 'formula': '1920 + 0 - 494.8000183105469; glyph advance * 52 / 28', 'default_player_name': '瑞希', 'name_input_character_limit': 5, 'dynamic_player_macro_preserved': True, 'native_page_consumer': "EventTalk.SetMessage 0x20D7120; every delivered message has one stored paragraph, consumed on its first page. Text's original width wrapping runs after runtime name expansion.", 'native_automatic_width_wrapping': True, 'layout': dict(layout), 'native_shrink_setter_calls_in_game_assembly': 0, 'custom_name_limit': 'Default two-character and maximum five-character player names both fit within three visual rows at size 52; no fixed breaks are stored.', 'runtime_tested': False}
    source_proof = json.loads((WORK / 'repair_native_source.json').read_text('utf-8'))
    report = {'title_id': TITLE, 'version': VERSION, 'patch_version': VERSION, 'previous_feedback': '2026-11-21: v0.1.0文字上下颠倒镜像，历史静态验收失效。', 'fix': 'Native negative-height CharacterInfo UV sampling now yields upright WenKai glyphs; special packed rotations preserved.', 'counts': dict(counts), 'nameplates': len(name_counts), 'ui': dict(ui_counts), 'data_display_fields': len(selected), 'font': atlas_report, 'layout': width_proof, 'source': source_proof, 'runtime_tested': False, 'scope': '剧情、选项、名札、默认姓名、可编辑系统/菜单文字、章节梗概、音乐与附加剧情标题及全部序列化Text字体；图片内文字不在本次文本修改范围。', 'unmatched': [], 'verified_serialized_text_objects': checked}
    payload = {'Data/data.unity3d': atlas_blob, 'Data/StreamingAssets/ab_switch/script': script_blob, 'Data/StreamingAssets/ab_switch/data': data_blob}
    (WORK / 'display_translation_provenance_v030.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'nameplate_map_v030.json').write_text(json.dumps({s: nameplate(s) for s in name_counts}, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'repair_report_v030.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    output = WORK / f'神凪ノ杜 五月雨綴り_简体中文修复候选_v{VERSION}.zip'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, blob in payload.items():
            archive.writestr(PREFIX + name, blob)
        archive.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        archive.writestr('显示补译来源.json', json.dumps(provenance, ensure_ascii=False, indent=2))
        archive.writestr('名札对照.json', json.dumps({s: nameplate(s) for s in name_counts}, ensure_ascii=False, indent=2))
        archive.writestr('原生行宽与分页证据.json', json.dumps(width_proof, ensure_ascii=False, indent=2))
        archive.writestr('安装说明.txt', _ptp_config.value('text_data_b1c9687789'))
        archive.writestr('SHA256SUMS.txt', ''.join((sha(blob) + '  ' + PREFIX + name + '\n' for name, blob in payload.items())))
        archive.write(FONT.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        assert all((archive.read(PREFIX + name) == blob for name, blob in payload.items()))
    print(json.dumps({'output': str(output), 'sha256': sha(output.read_bytes()), 'bytes': output.stat().st_size, 'counts': dict(counts), 'font': atlas_report, 'ui': dict(ui_counts), 'nameplates': len(name_counts), 'layout': dict(layout)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    build()

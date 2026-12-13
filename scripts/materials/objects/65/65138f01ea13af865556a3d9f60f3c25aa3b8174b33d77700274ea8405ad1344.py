"""Read-only native outline/nameplate consumers and omitted-text coverage.

Only the independent JSON report is written. No import of the historical
audit_visible_surfaces module, which has report-writing import side effects.
"""
from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
PLAIN = WORK / 'plain'
DB = WORK / 'translations/雅恋～MIYAKO～ あわゆきのうたげ.sqlite'
OUTPUT = AUDIT / 'outline_nameplate_coverage_audit_20261204.json'
PARSER = Path(_ptp_config.value('input_f2f27b3762'))
sys.path.insert(0, str(PARSER.parent))
import sqparse

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def normalize(source):
    source = re.sub('\\[[^\\]\\r\\n]*\\]', '', source)
    source = source.replace('$cf.playerName;', '彩雪').replace('彩雪○', '彩雪')
    source = unicodedata.normalize('NFKC', source)
    return ''.join((c for c in source if not c.isspace()))

def functions(path):
    data = Path(path).read_bytes()
    assert data[:10] == b'\xfa\xfaRIQS\x01\x00\x00\x00'
    reader = sqparse.Reader(data, 10)
    root = sqparse.parse_func(reader)
    reader.tag(b'LIAT')
    assert reader.p == len(data)
    output = {'main': root}
    todo = [('main', root)]
    while todo:
        parent, func = todo.pop()
        for index, child in enumerate(func.funcs):
            key = f'{parent}/{index}:{child.name[1]}'
            output[key] = child
            todo.append((key, child))
    return output

def snippet(func, start, stop):
    result = []
    for index in range(start, min(stop, len(func.instr))):
        op, a1, a0, a2, a3 = func.instr[index]
        record = {'instruction': index, 'byte_offset': func.instr_pos + 8 * index, 'opcode': f'0x{op:02x}', 'a1': a1, 'a0': a0, 'a2': a2, 'a3': a3}
        if op in (1, 8, 9) and 0 <= a1 < len(func.literals):
            record['literal'] = list(func.literals[a1])
        if op == 4:
            record['literal_pair'] = [list(func.literals[a1]), list(func.literals[a3])]
        result.append(record)
    return result

def main():
    source_jsons = sorted((p for p in (PLAIN / 'scenario_psb').glob('*.json') if not p.name.endswith('.resx.json')))
    scripts = {name: PLAIN / f'script_psb/{name}.psb' for name in ('envplayer', 'override', 'commanddialog', 'historydialog', 'savesystem')}
    story_path = AUDIT / 'story_translation_match_audit_20261204.json'
    watched = [DB, PARSER, story_path, *source_jsons, *scripts.values()]
    before = {str(p): sha(p) for p in watched}
    previous = read(story_path)
    narrative_files = {x['location'].split(':')[0] for x in previous['proposals']}
    assert len(narrative_files) == 187
    with sqlite3.connect(DB.resolve().as_uri() + '?mode=ro', uri=True) as conn:
        rows = conn.execute('SELECT id, source, machineTrans, origin FROM artificialtrans ORDER BY id').fetchall()
    exact, normal = (defaultdict(list), defaultdict(list))
    for rid, source, machine, origin in rows:
        try:
            target = json.loads(machine).get('rengong', '')
        except (TypeError, ValueError, AttributeError):
            target = ''
        record = {'id': rid, 'source': source, 'translation': target, 'origin': origin}
        exact[source].append(record)
        normal[normalize(source)].append(record)

    def lookup(source):
        found = exact.get(source)
        kind = 'exact'
        if not found:
            found = normal.get(normalize(source), [])
            kind = 'normalized' if found else 'missing'
        targets = sorted({x['translation'] for x in found if x['translation']})
        return {'match_type': kind, 'translation_candidates': found, 'distinct_nonempty_target_count': len(targets), 'candidate_targets': targets, 'unambiguous_nonempty_candidate': len(targets) == 1}
    fs = {name: functions(path) for name, path in scripts.items()}
    convert = fs['envplayer']['main/3:convertSceneText']
    assert convert.instr[5] == (2, 0, 4, 0, 0)
    assert convert.instr[9] == (2, 1, 4, 0, 0)
    assert convert.instr[13] == (2, 2, 4, 0, 0)
    assert (8, 11, 6, 6, 7) == fs['envplayer']['main/188:doText'].instr[43]
    assert fs['envplayer']['main/243:interrupt'].instr[18] == (2, 0, 4, 0, 0)
    assert ('str', 'DEFAULT_NAME_SCRIPT') in fs['override']['main/26:nameFilter'].literals
    evidence_specs = [('envplayer', 'main/3:convertSceneText', 0, 45), ('envplayer', 'main/9:getOutlineText', 0, 18), ('envplayer', 'main/132:canOutline', 0, 5), ('envplayer', 'main/134:getOutlineText', 0, 7), ('envplayer', 'main/148:loadScene', 11, 23), ('envplayer', 'main/205:main', 205, 220), ('envplayer', 'main/205:main', 250, 289), ('envplayer', 'main/213:sceneOutline', 0, 31), ('envplayer', 'main/243:interrupt', 10, 22), ('envplayer', 'main/245:interruptOutlineChange', 0, 8), ('envplayer', 'main/188:doText', 21, 73), ('envplayer', 'main/20:writeName', 0, 13), ('envplayer', 'main/12:setMsgInfo', 13, 24), ('envplayer', 'main/12:setMsgInfo', 77, 122), ('envplayer', 'main/17:initName', 0, 19), ('envplayer', 'main/180:playVoice', 8, 44), ('historydialog', 'main/5:drawHistory', 36, 91), ('override', 'main/26:nameFilter', 0, 10), ('override', 'main/43:cmdOption', 136, 142), ('override', 'main', 38, 103), ('commanddialog', 'main/1:checkOk', 74, 83), ('commanddialog', 'main/3:menu', 70, 75), ('savesystem', 'main/0:constructor', 0, 17), ('savesystem', 'main/1:getId', 0, 30), ('savesystem', 'main/2:getInfo', 0, 20), ('savesystem', 'main/3:constructor', 251, 266), ('savesystem', 'main/34:getVoiceOn', 0, 19)]
    evidence = [{'script': str(scripts[name]), 'function_path': fn, 'parameters': fs[name][fn].params, 'instructions': snippet(fs[name][fn], lo, hi)} for name, fn, lo, hi in evidence_specs]
    outline_items, outline_groups, outline_objects = ([], defaultdict(list), [])
    name_keys, explicit_names, effective_names, voice_names = (defaultdict(list) for _ in range(4))
    shape_counts, name_modes, outline_commands, source_row_counts = (Counter(), Counter(), Counter(), Counter())
    voice_row0_comparison = Counter()
    scene_rows = Counter()
    charvoice = read(PLAIN / 'scenario_psb/charvoice.json')
    voice_map = charvoice['map']
    for path in source_jsons:
        doc = read(path)
        filename = path.name.removesuffix('.json')
        classification = 'retail_narrative' if filename in narrative_files else 'debug_or_other_source'
        by_outline = defaultdict(list)
        for si, scene in enumerate(doc.get('scenes', [])):
            outline_no = scene.get('outline')
            if isinstance(outline_no, int):
                by_outline[outline_no].append({'scene_index': si, 'label': scene.get('label')})
            for ti, row in enumerate(scene.get('texts', [])):
                scene_rows[classification] += 1
                loc = f"{filename}:{scene.get('label')}:texts[{ti}]"
                key, disp = (row[0], row[1])
                context = {'location': loc, 'source_file_class': classification}
                if isinstance(key, str) and key:
                    name_keys[key].append({**context, 'field': '[0]', 'has_explicit_disp': disp is not None})
                if disp is not None:
                    assert isinstance(disp, str), (filename, loc, disp)
                    explicit_names[disp].append({**context, 'field': '[1]', 'internal_name_key': key})
                    effective, mode = (disp, 'explicit_disp')
                elif key == '彩雪○':
                    effective, mode = (key, 'dynamic_player_name')
                else:
                    effective, mode = (key, 'raw_name_after_passthrough_filter')
                name_modes[f'{classification}:{mode}'] += 1
                if isinstance(effective, str) and effective and (not effective.isspace()):
                    effective_names[effective].append({**context, 'display_mode': mode, 'internal_name_key': key, 'display_field': '[1]' if disp is not None else '[0] via nameFilter'})
                raw_voice = row[3]
                shape_counts[f'{classification}:{type(raw_voice).__name__}'] += 1
                voices = [{'name': key, 'voice': raw_voice}] if isinstance(raw_voice, str) else raw_voice
                if isinstance(voices, list):
                    for vi, voice in enumerate(voices):
                        assert isinstance(voice, dict), (loc, type(voice))
                        if 'name' in voice:
                            vname = voice['name']
                            voice_names[vname].append({**context, 'field': f'[3][{vi}].name' if not isinstance(raw_voice, str) else 'derived from [0] for string voice', 'voice_id': voice.get('voice'), 'row0_key': key})
                            voice_row0_comparison['same' if vname == key else 'different'] += 1
        for oi, outline in enumerate(doc.get('outlines', [])):
            command_counts = Counter()
            indices = []
            for li, line in enumerate(outline.get('lines', [])):
                if isinstance(line, list) and line and isinstance(line[0], str):
                    command_counts[line[0]] += 1
                    outline_commands[line[0]] += 1
                elif type(line) is int:
                    indices.append({'line_index': li, 'native_one_based_text_index': line, 'text_index': line - 1})
            texts = outline.get('texts', [])
            assert all((0 <= v['text_index'] < len(texts) for v in indices))
            outline_objects.append({'source_file': filename, 'outline_index': oi, 'source_file_class': classification, 'text_count': len(texts), 'referencing_scenes': by_outline[oi], 'integer_text_references': indices, 'commands': dict(command_counts), 'explicit_msgwin_command': 'msgwin' in command_counts})
            for ti, row in enumerate(texts):
                source = row[2]
                loc = f'{filename}:outlines[{oi}].texts[{ti}][2]'
                item = {'surface': 'scenario_outline_text', 'location': loc, 'source_file_class': classification, 'source': source, 'source_line_count': source.count('\n') + 1, 'outline_index': oi, 'text_index': ti, 'name_key': row[0], 'display_name': row[1], 'flag': row[4], 'state': row[5] if len(row) > 5 else None, 'referencing_scenes': by_outline[oi], 'referenced_from_lines': [r['line_index'] for r in indices if r['text_index'] == ti], **lookup(source)}
                outline_items.append(item)
                outline_groups[source].append(loc)
                source_row_counts[f"{classification}:{item['source_line_count']}"] += 1

    def grouped(source_map, field):
        out = []
        for source, occurrences in sorted(source_map.items()):
            retail_count = sum((o['source_file_class'] == 'retail_narrative' for o in occurrences))
            out.append({'surface': field, 'source': source, 'source_line_count': source.count('\n') + 1, 'occurrences': len(occurrences), 'retail_narrative_occurrences': retail_count, 'debug_or_other_occurrences': len(occurrences) - retail_count, 'whitespace_only': not source.strip(), 'dynamic_player_name': source == '彩雪○', **lookup(source), 'locations': occurrences})
        return out
    key_groups = grouped(name_keys, 'internal_name_key')
    disp_groups = grouped(explicit_names, 'explicit_nameplate_disp')
    effective_groups = grouped(effective_names, 'effective_nameplate')
    voice_groups = grouped(voice_names, 'internal_voice_name')
    retail_outline = [x for x in outline_items if x['source_file_class'] == 'retail_narrative']
    retail_display_groups = [x for x in effective_groups if x['retail_narrative_occurrences']]
    protected_player_rows = [o for o in effective_names['彩雪○'] if o['source_file_class'] == 'retail_narrative']
    summary = {'database_rows': len(rows), 'scenario_files_with_scenes': sum((bool(read(p).get('scenes')) for p in source_jsons)), 'retail_narrative_source_files': len(narrative_files), 'scene_text_rows': dict(scene_rows), 'outline_objects': len(outline_objects), 'outline_text_records': len(outline_items), 'outline_unique_texts': len(outline_groups), 'retail_outline_text_records': len(retail_outline), 'retail_outline_unique_texts': len({x['source'] for x in retail_outline}), 'outline_db_match_counts': dict(Counter((x['match_type'] for x in outline_items))), 'outline_source_line_counts': dict(source_row_counts), 'outline_unreferenced_text_rows': sum((not x['referenced_from_lines'] for x in outline_items)), 'outline_rows_without_source_scene_link': sum((not x['referencing_scenes'] for x in outline_items)), 'outline_nonnull_row_state_count': sum((x['state'] is not None for x in outline_items)), 'internal_name_key_unique': len(key_groups), 'explicit_disp_unique': len(disp_groups), 'retail_explicit_disp_unique': sum((bool(x['retail_narrative_occurrences']) for x in disp_groups)), 'effective_nameplate_unique': len(effective_groups), 'retail_effective_nameplate_unique': len(retail_display_groups), 'retail_effective_nameplate_db_match_counts': dict(Counter((x['match_type'] for x in retail_display_groups))), 'retail_dynamic_player_name_rows_to_keep_disp_null': len(protected_player_rows), 'voice_metadata_name_unique': len(voice_groups), 'voice_name_vs_row0': dict(voice_row0_comparison), 'voice_payload_shapes': dict(shape_counts), 'name_display_modes': dict(name_modes)}
    changed_inputs = [path for path, expected in before.items() if sha(path) != expected]
    assert not changed_inputs, changed_inputs
    report = {'status': 'COVERAGE_GAPS_CONFIRMED_NO_RESOURCE_WRITES', 'date': '2026-12-04', 'summary': summary, 'provenance': 'SQLite artificialtrans.machineTrans.rengong is the supplied DeepSeek-V4.1-Flash machine translation, unproofread; no translation API used.', 'normalization': 'Exact first; otherwise remove documented ruby annotations and whitespace, NFKC, and only map explicit protagonist macro/default marker to 彩雪. No similarity score or punctuation stripping.', 'bytecode_caveat': "sqparse supplies the closure structure only. Its Squirrel3 OPNAMES table is not valid for all this title's older opcodes; raw operands and literal references retained as evidence.", 'outline_consumer_findings': {'reachable': True, 'path': ['CommandDialog menu09/result outline', 'MyPlayer.cmdOption -> interruptOutlineChange', 'EnvPlayer.interrupt checks canOutline and raises OutlineChangeException', 'EnvPlayer.main catches and toggles outlineMode, outlineCur=0 on entry', 'sceneOutline -> getOutlineLine(outlineCur) -> one-based integer text index', 'getOutlineText -> StorageData.outlines[outlineNo].texts[idx]', 'convertSceneText -> doText -> msg.write -> BasicRender.add'], 'source_scene_link': 'loadScene reads scenario.outline with getval; canOutline is outlineNo != null. All indices and actual line references are inventoried per source member.', 'indexing': 'Outline line-stream integer text references are one-based. StorageData.getOutlineText instruction 8 decrements idx before its bounds check and texts lookup. Report text_index selectors are zero-based JSON array positions.', 'separate_from_config_replay': True, 'menu_toggle_entry_msgwin': 0, 'menu_toggle_entry_evidence': 'EnvPlayer.interrupt[17:20] calls setMsgType(0); outline command streams contain no msgwin commands and all outline text row states are null.', 'normal_window': {'left': -200, 'top': 60, 'width': 400, 'height': 72, 'font_size': 16, 'ruby_size': 8, 'line_height': 24, 'rows': 3}, 'other_startup_paths': 'The source also accepts an outline parameter in EnvPlayer.main. This audit proves retail menu entry and shared consumer statically; it does not claim a runtime test of every entry/save state.', 'outline_commands': dict(outline_commands)}, 'nameplate_consumer_findings': {'convert_scene_text': {'row_0': 'name: identity key and fallback display text', 'row_1': 'disp: explicit display-only override', 'row_2': 'text: story/outline body', 'row_3': 'voice: structured metadata; a string is wrapped with name from row[0]'}, 'on_screen': 'doText reads text.disp; only when null does it call nameFilter(text.name). Nonempty display goes to msg.writeName -> _name.render.', 'history': 'HistoryDialog.drawHistory uses getval(data,disp), and only when null nameFilter(getval(data,name)); it formats the resulting display as 【%s】 before the body.', 'name_filter': 'MyPlayer.nameFilter only replaces exact DEFAULT_NAME_SCRIPT 彩雪○ with config.playerName (default 彩雪); other names pass through.', 'voice_keys': 'playVoice passes each voice metadata.name to saveSystem.getVoiceOn, then uses the same name as playback target; SaveSystem.voiceIdMap loads charvoice.list plus charvoice.map and resolves name -> map index -> list.config.', 'safe_native_strategy': 'Translate existing row[1] display values. For static fallback row0 names requiring Chinese, populate row[1] with a display override while preserving row0 and all row3 metadata. For 彩雪○ keep row1 null to preserve configurable playerName. Preserve empty/whitespace suppressors.', 'must_preserve': ['scenes[*].texts[*][0] identity values', 'scenes[*].texts[*][3][*].name and all voice IDs/labels/vols', 'charvoice.map keys and indices', 'dynamic 彩雪○ rows with disp:null'], 'normal_name_area': {'left': -200, 'top': 32, 'width': 160, 'height': 24, 'font_size': 16}, 'name_font_source': 'EnvMessage.initName constructs BasicRender with the same _fontSize/_rubySize/_lineHeight/_shadow/_scale as body. setMsgInfo uses nleft/ntop/nwidth/nheight for name-area placement.', 'full_screen_mode_note': 'msgwin[1] defines 336x240 body but no name-area properties; setMsgInfo rebuilds renderers and only initializes _name when nleft exists. History still resolves display names separately.'}, 'outline_objects': outline_objects, 'outline_items': outline_items, 'outline_unique_texts': [{'source': source, 'source_line_count': source.count('\n') + 1, 'locations': locations, **lookup(source)} for source, locations in sorted(outline_groups.items())], 'internal_name_keys': key_groups, 'explicit_display_names': disp_groups, 'effective_nameplate_texts': effective_groups, 'internal_voice_names': voice_groups, 'voice_id_map': voice_map, 'voice_name_lookup_unknowns': [{'name': name, 'occurrences': len(occurrences), 'fallback': 'getVoiceOn uses ETCVOICE when map lookup has no entry'} for name, occurrences in voice_names.items() if name not in voice_map], 'native_consumer_evidence': evidence, 'inputs': [{'path': path, 'sha256': digest} for path, digest in before.items()], 'read_only_input_hashes_rechecked': True, 'game_resources_modified': False, 'source_iso_modified': False, 'translation_database_modified': False, 'runtime_tested': False}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'summary': summary, 'output': str(OUTPUT), 'sha256': sha(OUTPUT)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

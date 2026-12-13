"""Replay a read-only choice/UI geometry audit; write only this audit's JSON.

The word "choice" in the story plan includes image-map lookup keys.  Resolve
the actual scene.selectInfo.type before treating a string as drawn text.
No resource, translation candidate, database, or progress file is modified.
"""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = AUDIT / 'choice_ui_geometry_readonly_20261204.json'
PLAN = AUDIT / 'story_soft_wrap_plan_20261204_r6.json'
FONTS = WORK / 'production_fonts_20261204_r5'
CONFIG = WORK / 'production_config_archive_20261204_r1/readback/config'
PARSER = Path(_ptp_config.value('input_ace4aecc55'))
sys.path.insert(0, str(PARSER.parent))
import sqparse

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

@lru_cache(None)
def script(path):
    data = Path(path).read_bytes()
    assert data[:10] == b'\xfa\xfaRIQS\x01\x00\x00\x00'
    reader = sqparse.Reader(data, 10)
    root = sqparse.parse_func(reader)
    reader.tag(b'LIAT')
    assert reader.p == len(data)
    return root

def snippet(path, func_index, start=0, stop=None):
    root = script(path)
    f = root if func_index is None else root.funcs[func_index]
    stop = min(stop if stop is not None else len(f.instr), len(f.instr))
    rows = []
    for i in range(start, stop):
        op, a1, a0, a2, a3 = f.instr[i]
        row = {'instruction': i, 'byte_offset': f.instr_pos + 8 * i, 'opcode': f'0x{op:02x}', 'a1': a1, 'a0': a0, 'a2': a2, 'a3': a3}
        if op in (1, 8, 9) and 0 <= a1 < len(f.literals):
            row['literal'] = list(f.literals[a1])
        if op == 4:
            row['literal_pair'] = [list(f.literals[a1]), list(f.literals[a3])]
        rows.append(row)
    return {'file': str(path.relative_to(WORK)), 'function': 'main' if func_index is None else f'main/{func_index}:{f.name[1]}', 'parameters': f.params, 'locals': f.locals, 'instructions': rows}

def main():
    scripts = {name: WORK / f'plain/script_psb/{name}.psb' for name in ('selectdialog', 'basicrender', 'motion', 'override', 'envplayer', 'commanddialog', 'specialmusic', 'kaifukuro')}
    prod_select = WORK / 'production_script_archive_20261204_r1/readback/script/selectdialog.nut.m'
    motion = WORK / 'plain/motion_psb/select.json'
    music_config = CONFIG / 'specialmusic.psb.m.json'
    replay_config = CONFIG / 'kaifukuro.psb.m.json'
    source_music_config = WORK / 'plain/config_psb/specialmusic.json'
    source_replay_config = WORK / 'plain/config_psb/kaifukuro.json'
    name_proposals = AUDIT / 'nameplate_display_field_proposals_20261204_r2.json'
    font_paths = [FONTS / f'textfont{s}_16_0/readback/textfont{s}_16_0.json' for s in range(6)]
    plan = read(PLAN)
    choices = [x for x in plan['items'] if x['status'] == 'choice_retained_no_layout_change']
    assert len(choices) == 601
    documents = {}
    for x in choices:
        member = x['location'].split(':', 1)[0]
        if member not in documents:
            documents[member] = read(WORK / f'plain/scenario_psb/{member}.json')
    watched = [PLAN, PARSER, *scripts.values(), prod_select, motion, music_config, replay_config, source_music_config, source_replay_config, name_proposals, *font_paths, *[WORK / f'plain/scenario_psb/{m}.json' for m in documents]]
    before = {str(p): sha(p) for p in watched}
    fonts = [read(p)['code'] for p in font_paths]

    def measure(text, size=16):
        widths, missing = ([], {})
        for slot, font in enumerate(fonts):
            absent = sorted(set(text) - set(font))
            if absent:
                missing[str(slot)] = absent
                widths.append(None)
            else:
                widths.append(round(sum((float(font[ch]['width']) for ch in text)) * size / 16, 6))
        return {'font_size_px': size, 'width_by_slot_px': widths, 'maximum_width_px': max(widths) if not missing else None, 'missing_glyph_mappings': missing}
    native_select = script(scripts['selectdialog'])
    production_select = script(prod_select)
    keys = {native_select.literals[i][1]: native_select.literals[j][1] for i, j in [(40, 41), (42, 43), (44, 45), (46, 47), (48, 49), (50, 51), (52, 51), (53, 54), (55, 56)]}
    assert production_select.literals[39:57] == native_select.literals[39:57]
    assert all((production_select.funcs[i].instr == native_select.funcs[i].instr for i in (15, 18, 21, 22, 23, 24)))
    geom = read(motion)
    sprites = []
    for source_name, source in geom['source'].items():
        for icon_name, icon in source['icon'].items():
            left = 2 - icon['originX']
            right = left + icon['width']
            sprites.append({'source': source_name, 'icon': icon_name, **icon, 'strip_center_x': 2, 'local_left': left, 'local_right': right, 'symmetric_capacity_about_text_x0_px': 2 * min(-left, right)})
    capacity = min((s['symmetric_capacity_about_text_x0_px'] for s in sprites))
    assert capacity == 354
    ordinary, maps = ([], [])
    type_counts, pair_counts = (Counter(), Counter())
    for x in choices:
        m = re.fullmatch('([^:]+):(.+):selects\\[(\\d+)\\]', x['location'])
        assert m, x['location']
        member, label, n = m.groups()
        matches = [(i, s) for i, s in enumerate(documents[member]['scenes']) if s.get('label') == label]
        assert len(matches) == 1, x['location']
        scene_index, scene = matches[0]
        n = int(n)
        assert scene['selects'][n]['text'] == x['source'], x['location']
        select_type = scene.get('selectInfo', {}).get('type', 'ordinary')
        record = {'selector': x['location'], 'member': member, 'json_path': ['scenes', scene_index, 'selects', n, 'text'], 'scene_label': label, 'selectInfo': scene.get('selectInfo', {}), 'source': x['source'], 'target_candidate': x['target'], 'source_metrics': measure(x['source']), 'target_metrics': measure(x['target'])}
        type_counts[select_type] += 1
        if select_type.startswith('map'):
            assert x['source'] in keys
            dest = keys[x['source']]
            pair_counts[x['source'], x['target'], dest] += 1
            record.update({'consumer': 'MapSelectDialog: image-motion lookup key', 'actually_drawn_as_text_in_normal_ui': False, 'native_position_motion': dest, 'candidate_still_matches_native_key': x['target'] in keys, 'candidate_lookup_result': keys.get(x['target']), 'display_width_limit_px': None, 'width_classification': 'NOT_DRAWN_TEXT_IMAGE_LABEL_EXEMPTION', 'recommended_applied_value': x['source'], 'consumer_protection': 'No translation alias exists; preserve exact key.'})
            maps.append(record)
        else:
            assert len(scene['selects']) in (2, 3)
            assert '\n' not in x['target'] and (not re.search('[$%{}]', x['target']))
            width = record['target_metrics']['maximum_width_px']
            assert width is not None
            margins = [{'source': s['source'], 'left_margin_px': round(-width / 2 - s['local_left'], 6), 'right_margin_px': round(s['local_right'] - width / 2, 6)} for s in sprites]
            record.update({'consumer': 'SelectDialog.show -> ScaleText -> Indicator.print', 'actually_drawn_as_text_in_normal_ui': True, 'font_size_px': 16, 'text_center_x': 0, 'geometric_symmetric_capacity_px': capacity, 'capacity_kind': 'minimum outer sprite boundary; no explicit native labelLayer/text-box width', 'margins_to_outer_sprites': margins, 'width_classification': 'FITS_OUTER_STRIP_GEOMETRY' if width <= capacity else 'EXCEEDS_OUTER_STRIP_GEOMETRY', 'consumer_protection': 'No content-width shrink or wrap in inspected script. ScaleText only applies base viewport scale.'})
            ordinary.append(record)
    assert len(ordinary) == 264 and len(maps) == 337
    ordinary_over = [x for x in ordinary if x['target_metrics']['maximum_width_px'] > capacity]
    music, source_music = (read(music_config)['music'], read(source_music_config)['music'])
    music_items = []
    for i, v in enumerate(music['list']):
        z = measure(v['title'], music['font'])
        width = z['maximum_width_px']
        music_items.append({'selector': f'config/specialmusic.psb:music.list[{i}].title', 'source': source_music['list'][i]['title'], 'target': v['title'], **z, 'list_left_x': -width / 2, 'list_right_x': width / 2, 'time_column_left_x': music['coord']['list_time']['x'], 'right_gap_to_time_column_px': music['coord']['list_time']['x'] - width / 2})
    replay, source_replay = (read(replay_config), read(source_replay_config))
    replay_items = []
    replay_capacity = 240 - replay['coord']['title']['x']
    for i, v in enumerate(replay['data']):
        z = measure(v['title'], replay['font'])
        replay_items.append({'selector': f'config/kaifukuro.psb:data[{i}].title', 'source': source_replay['data'][i]['title'], 'target': v['title'], **z, 'text_left_x': replay['coord']['title']['x'], 'right_edge_to_psp_viewport_px': replay_capacity - z['maximum_width_px']})
    names = read(name_proposals)
    name_groups = {}
    for x in names['items']:
        group = name_groups.setdefault(x['target'], {'source_variants': set(), 'selectors': []})
        group['source_variants'].add(x['source'])
        group['selectors'].append(x['location'])
    name_items = [{'target': text, 'source_variants': sorted(v['source_variants'], key=lambda s: (s is not None, s or '')), 'occurrences': len(v['selectors']), 'example_selector': v['selectors'][0], 'name_area_width_px': 160, **measure(text)} for text, v in sorted(name_groups.items())]
    evidence = [('choice_dispatch_by_type', 'override', 36, 0, 39), ('choice_font_and_spacing_constants', 'selectdialog', None, 0, 18), ('choice_constructor', 'selectdialog', 15, 0, 38), ('choice_draw_and_center', 'selectdialog', 18, 0, 46), ('ScaleText_constructor', 'basicrender', 7, 0, 19), ('ScaleText_getWidth', 'basicrender', 9, 0, 8), ('base_viewport_scale', 'motion', 0, 0, 70), ('map_posNameMap_literals', 'selectdialog', None, 161, 182), ('map_constructor_image_resource_and_keys', 'selectdialog', 21, 0, 75), ('map_lookup_getPosMotion', 'selectdialog', 23, 0, 16), ('map_disabled_history_menu_state', 'commanddialog', 2, 0, 12), ('map_disabled_history_check', 'commanddialog', 1, 48, 67), ('choice_shortcut_list_has_no_history', 'override', None, 282, 325), ('map_clears_history_on_return', 'override', 37, 0, 44), ('generic_history_has_text_but_map_route_is_blocked', 'envplayer', 168, 87, 138), ('music_title_font_scale', 'specialmusic', 7, 174, 207), ('music_list_title_centering_only', 'specialmusic', 5, 59, 96), ('music_playing_title_centering_only', 'specialmusic', 6, 11, 54), ('replay_title_font_placement_print', 'kaifukuro', 3, 25, 71), ('replay_title_print', 'kaifukuro', 3, 122, 158), ('name_area_160px', 'override', None, 54, 76), ('name_render_creation', 'envplayer', 17, 0, 19), ('name_area_passes_dimensions', 'envplayer', 18, 0, 8)]
    after = {str(p): sha(p) for p in watched}
    assert before == after, 'A read-only audit input changed during inspection'
    report = {'date': '2026-12-04', 'status': 'ORDINARY_CHOICE_GEOMETRY_PASS_MAP_KEY_APPLICATION_BLOCKER_FOUND', 'runtime_tested': False, 'resources_written': False, 'main_progress_written': False, 'replay_script': str(Path(__file__).resolve()), 'inputs_unchanged': before == after, 'input_sha256': before, 'summary': {'plan_choice_records': 601, 'ordinary_text_choices': len(ordinary), 'map_image_lookup_keys': len(maps), 'type_counts': dict(type_counts), 'ordinary_text_outer_geometry_overflows': len(ordinary_over), 'ordinary_maximum_width_px': max((x['target_metrics']['maximum_width_px'] for x in ordinary)), 'conservative_outer_geometry_capacity_px': capacity, 'map_candidate_key_mismatches': sum((not x['candidate_still_matches_native_key'] for x in maps)), 'map_source_key_mismatches': 0, 'music_titles': len(music_items), 'music_maximum_width_px': max((x['maximum_width_px'] for x in music_items)), 'replay_titles': len(replay_items), 'replay_title_maximum_width_px': max((x['maximum_width_px'] for x in replay_items))}, 'consumer_findings': {'labelLayer_correction': "selectdialog has no labelLayer literal. That name belongs to configdialog's image-widget controls; not these scenario choices.", 'ordinary': 'SELECT_FONTSIZE=16. show creates ScaleText(textbase,16,_basescale), prints info.text, then centers at -text.width/2. No width comparison, truncation, content-dependent scale, or line-box wrap appears in this consumer.', 'ScaleText': 'Despite its name, this class applies only viewport scaling: fontSize=size*scale; fontScale=fontSize/nativeSize; getWidth=Indicator.getWidth()/scale. It is not an auto-fit class.', 'map': 'MapSelectDialog uses motion/map.psb with positional image motions. sel.text indexes posNameMap and sels; getPosMotion maps Japanese keys to se/iz/ra/ge/it/ni/do/ex. Candidate translations are not drawn text and must not overwrite keys.', 'map_history_visibility': 'A generic inherited history reader can format sel.text. In normal map flow history is unavailable: no history shortcut in selectCommands, menu check rejects judgeType=3, and the override clears history immediately after map selection. This is static reachability evidence, not emulator proof.', 'production_key_dictionary': 'The independently read-back production script retains the original 9 posNameMap keys; no Chinese aliases were added. Relevant choice/map instructions are unchanged.', 'related_dynamic_ui': 'Music/replay titles use native Indicator with fixed size and placement. Music is re-centered after printing. No content-dependent shrink protection is present in these inspected title consumers. Nameplates use BasicRender with a 160px area; no content-dependent squeeze was found in the inspected script path.'}, 'geometry': {'viewport': geom['screenSize'], 'sprites': sprites, 'ordinary_font_metrics': 'Actual compiled r5 16px variant0 code[character].width across all six slots; not character-count estimation.', 'choice_container_limit': None, 'unknown_interior_padding': True, 'interpretation': '354px is a conservative symmetric bound from all 3 outer sprite rectangles around text x=0, not an invented text-box width. Primary off/on sprites are360px wide; the backing is358px. All text widths fit well inside these outer boundaries. Decorative interior safety and native raster overhang are not asserted as a runtime proof.'}, 'ordinary_choices': ordinary, 'map_internal_keys': maps, 'map_translation_pair_summary': [{'source_key': a, 'target_candidate': b, 'native_motion': c, 'count': n} for (a, b, c), n in pair_counts.items()], 'overwidth_items': ordinary_over, 'related_ui': {'music_titles': {'config_font_px': music['font'], 'consumer_protection': 'center-only; no auto-fit', 'items': music_items, 'limits': 'Title-vs-time-column gap is proven. Decorative frame inset and number-column collision require a separate visual check; maximum title is192px and centered x=0.'}, 'replay_titles': {'config_font_px': replay['font'], 'consumer_protection': 'none found in script', 'viewport_capacity_px': replay_capacity, 'items': replay_items, 'limits': 'Viewport boundary only; exact interior artwork capacity not established in this scope.'}, 'translated_nameplate_groups': {'scope': 'Existing r2 display-field edit groups only; this is not a new whole-game coverage inventory.', 'items': name_items, 'missing_mapping_characters': sorted({c for x in name_items for cs in x['missing_glyph_mappings'].values() for c in cs}), 'limits': 'Player-entered names retain null display slots; their maximum input width is not verified here. 腴/黝 remain unmapped in the requested r5 font snapshot, already known to the main font-extension queue.'}}, 'evidence': {key: snippet(scripts[name], func, start, stop) for key, name, func, start, stop in evidence}, 'bytecode_caveat': "sqparse parses closure structure only. Its Squirrel3 OPNAMES are wrong for parts of this title's older bytecode. Evidence retains raw operands; opcode0x11 uses arg3 ASCII arithmetic operator. No named-opcode dump is trusted.", 'recommendations_for_main_agent': [{'priority': 'BLOCKER', 'action': 'Skip all337 map select.text candidates when writing scenario data; preserve original Japanese keys exactly, including fullwidth２. Keep337 selectors with source/candidate/unapplied status in coverage ledger as internal-key/image-label exemption.', 'reason': '296 target candidates fail original dictionary membership; no production alias was added. Text translation has no visible benefit in normal map path and breaks location lookup.'}, {'priority': 'NONE_FOR_WIDTH', 'action': 'Apply the264 ordinary-choice target candidates without adding wrapping or shrinking; keep the final package/runtime representative check.', 'reason': f"Largest measured width{max((x['target_metrics']['maximum_width_px'] for x in ordinary)):g}px fits conservative outer sprite geometry{capacity:g}px; no ordinary overwidth item found."}, {'priority': 'EXISTING_FONT_QUEUE', 'action': 'Retain the already-known腴/黝 font extension checks; do not label current r5 nameplate coverage complete.', 'reason': "These two characters are absent from r5's native code maps."}], 'unknowns': ['No emulator/hardware launch was performed.', 'Exact safe decorative insets of choice artwork are not declared by the script; this report uses explicit sprite geometry and reports the unknown.', 'Native Indicator print backend was not completely re-disassembled; no bounded wrap or fit operation appears in its choice construction/call path.', 'Player custom-name extremes and replay artwork insets are not claimed verified.']}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    checked = read(OUTPUT)
    assert len(checked['ordinary_choices']) == 264 and len(checked['map_internal_keys']) == 337
    print(json.dumps({'output': str(OUTPUT), 'sha256': sha(OUTPUT), **checked['summary']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

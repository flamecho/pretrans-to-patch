"""Bounded static Console/GPU evidence and final-font geometry, read only.

Writes only this audit's JSON/disassembly evidence. Does not modify the ELF,
fonts, proposals, configuration archive, ISO, database, or progress records.
The geometry model is conditional on a 16px base font, requested scales 1 and
15/16, and the constructor's zero spacing/origin/scroll offsets. It is not a
runtime screenshot test or a proof of the entire upper-level font selection.
"""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
sys.path.insert(0, str(AUDIT / 'local_native_analysis'))
sys.path.insert(0, _ptp_config.value('input_159877215e'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32
from PIL import Image
ELF = WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec'
FONT_ROOT = WORK / 'production_fonts_20261204_r5'
DICT = AUDIT / 'dictionary_definition_layout_review_20261204_r2.json'
REPLAY = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r4.json'
CONFIG = WORK / 'production_config_archive_20261204_r1/readback/config'
OUTPUT = AUDIT / 'native_layout_deep_readonly_20261204.json'
DISASM = AUDIT / 'native_layout_deep_readonly_disasm_20261204.txt'
BASE = 142618624
EXPECTED_ELF_SHA = 'd5d7a8aa09a19b6866532397a825bba0190b42ecbca4632f19a54a3baad7aa55'

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def rounded(value):
    return round(float(value), 6)

def union(a, b):
    if b is None:
        return a
    if a is None:
        return list(b)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]

def sides(box, width, height):
    if box is None:
        return []
    return [side for side, fail in zip(('left', 'top', 'right', 'bottom'), (box[0] < -1e-06, box[1] < -1e-06, box[2] > width + 1e-06, box[3] > height + 1e-06)) if fail]
ASSERTIONS = {'constructor_and_origin': [(143423060, 3860070488), (143423064, 3860136020), (143423072, 3858759772), (143423076, 3858759776), (143423080, 3858759780), (143423084, 3858759784), (143423088, 3858759788), (143423092, 3858759792), (143423100, 3858759796), (143423176, 2919235712), (143423184, 2919235720), (143423212, 2717909188), (143200952, 2946498560), (143200960, 2946498564)], 'core_parser_preserves_plain_characters_including_tab': [(143454276, 2516910080), (143454300, 2946826248), (143454320, 2892300288), (143454328, 2893217796), (143454532, 2516844544), (143454544, 604110883), (143454588, 2892234752), (143454596, 2893217796)], 'console_control_and_explicit_newline': [(143427404, 645136476), (143427572, 604110858), (143427576, 274858109), (143427580, 604110860), (143427588, 744620064), (143427592, 1413545956), (143428080, 3328180316), (143428088, 1174536242), (143428096, 1157889894), (143428104, 3328180340), (143428108, 3328245848), (143428120, 1174470656), (143428132, 3865182300), (143428136, 3867148292)], 'console_height_and_overflow': [(143427816, 3328180360), (143427820, 1175762176), (143427852, 1175715900), (143427860, 1157693571), (143427868, 3328180320), (143427872, 3328245876), (143427876, 1174453504), (143427880, 1175717948), (143427888, 1157824710), (143427892, 3866361972), (143428684, 237238364), (143428692, 1175715900), (143428700, 1157824311), (143428712, 237181276), (143428724, 3328180352), (143428728, 1175781426), (143428736, 1157758842), (143428204, 2925658120), (143418740, 2357526680), (143418744, 170072365), (143647088, 2357395456), (143647100, 2355232800), (143647112, 2946695172), (143647116, 3349151748)], 'console_no_scissor_when_offsets_are_zero': [(143417072, 3296854124), (143417076, 1174409266), (143417084, 1157627910), (143417092, 3326279684), (143417096, 1174411314), (143417104, 1157824648), (143417448, 237250475), (143417504, 237188763), (143417688, 237188763)], 'per_character_size_and_draw_step': [(143451468, 237240256), (143451460, 614857172), (143451508, 3865051148), (143451504, 614857180), (143451552, 3865051152), (143451548, 614856500), (143451596, 3865051168), (143451592, 614831800), (143451640, 3865051172), (143451636, 614799096), (143451684, 3865051156), (143448548, 2357329944), (143448552, 2357395484), (143448596, 2355232780), (143448632, 1174409218), (143448636, 1174474882), (143452000, 237189303), (143452020, 3322085396), (143452024, 3322019856), (143452028, 3349151764), (143452032, 3349217304), (143452036, 1174536194), (143452040, 1174603842), (143448948, 1174450176), (143448960, 1174447360), (143449020, 638582796), (143449024, 1174453510), (143449028, 1174454272), (143449040, 1174449472)], 'gpu_rectangle_and_texture_uv_use_glyph_w_h_a': [(143661616, 237189303), (143661660, 3350855700), (143661664, 3350462500), (143661668, 3325886484), (143661672, 3323985936), (143661676, 1176151297), (143661680, 3350593568), (143661692, 1174451586), (143661696, 1175776514), (143661708, 1175827842), (143661712, 1175760130), (143661724, 1174451584), (143661732, 1174512896), (143661756, 1174457920), (143661796, 1174455808), (143661848, 1176360578), (143661864, 1176153410), (143661884, 1175784769), (143661920, 3829661708), (143661932, 3830775824), (143661960, 3832938508), (143661976, 3832807440), (143661984, 237272880)]}
RANGES = [('Console defaults/getters', 143415936, 143416120), ('Console draw and conditional scissor', 143417040, 143417724), ('Put back token at pending queue start', 143418736, 143418752), ('Console string printing calls token parser', 143421884, 143422012), ('Console constructor', 143422964, 143423312), ('Console update, bounded to this complete function', 143425828, 143429304), ('Font size, draw list, measurement', 143448548, 143449696), ('PSB glyph cache lookup and metric extraction', 143450844, 143452084), ('Plain token parser including format-token branch', 143454112, 143455676), ('Console height helper and inherited size getter', 143647088, 143647168), ('Default SQConsole spacing pair', 143200940, 143201000), ('MPSBFont draw setup/character/end', 143661416, 143662072), ('Scissor rectangle setter', 143695532, 143695716), ('Native draw submission', 143785152, 143785260)]

def native_evidence():
    data = ELF.read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED_ELF_SHA
    header = struct.unpack_from('<16sHHIIIIIHHHHHH', data)
    assert header[0][:6] == b'\x7fELF\x01\x01' and header[2] == 8
    sections = [struct.unpack_from('<IIIIIIIIII', data, header[6] + i * header[11]) for i in range(header[12])]
    for _, start, end in RANGES:
        for address in (start, end - 4):
            matching = [s for s in sections if s[1] != 8 and s[3] <= address < s[3] + s[5]]
            assert len(matching) == 1
            s = matching[0]
            assert s[4] + address - s[3] == address - BASE
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    proofs = {}
    for group, assertions in ASSERTIONS.items():
        proofs[group] = []
        for address, expected in assertions:
            actual = struct.unpack_from('<I', data, address - BASE)[0]
            assert actual == expected, (hex(address), hex(actual), hex(expected))
            ins = list(md.disasm(data[address - BASE:address - BASE + 4], address))
            proofs[group].append({'va': f'0x{address:08x}', 'offset': address - BASE, 'word': f'{actual:08x}', 'decode': f'{ins[0].mnemonic} {ins[0].op_str}' if ins else '.word'})
    font_vtable = struct.unpack_from('<9I', data, 144200088 - BASE)
    assert font_vtable[2:9] == (143448548, 143451984, 143451956, 143449696, 143661516, 143661416, 143661508)
    console_vtable = struct.unpack_from('<10I', data, 144199264 - BASE)
    assert console_vtable[2] == 143425828 and console_vtable[3] == 143417040
    names = {144197804: 'id', 144198716: 'x', 144217696: 'y', 144177620: 'width', 144177628: 'height', 144185080: 'a', 144200136: 'b', 144229952: 'd', 144176948: 'w', 144217784: 'h'}
    for address, name in names.items():
        assert data[address - BASE:address - BASE + len(name) + 1] == name.encode() + b'\x00'
    lines = []
    for label, start, end in RANGES:
        lines.append(f'\n## {label} [0x{start:08x},0x{end:08x})\n')
        for address in range(start, end, 4):
            raw = data[address - BASE:address - BASE + 4]
            ins = list(md.disasm(raw, address))
            text = f'{ins[0].mnemonic} {ins[0].op_str}' if ins else '.word (unrecognized instruction; raw word retained)'
            lines.append(f"{address:08x}: {struct.unpack('<I', raw)[0]:08x}  {text}\n")
    DISASM.write_text(''.join(lines), encoding='utf-8')
    gpu_direct_font_loads = []
    for ins in md.disasm(data[143661516 - BASE:143662072 - BASE], 143661516):
        if ins.mnemonic in ('lw', 'lwc1') and '($s1)' in ins.op_str:
            gpu_direct_font_loads.append({'va': f'0x{ins.address:08x}', 'decode': f'{ins.mnemonic} {ins.op_str}'})
    assert len(gpu_direct_font_loads) == 3
    return {'source_sha256': EXPECTED_ELF_SHA, 'address_mapping': 'fileOffset = VA - 0x08803000; checked against ELF section headers', 'assertion_count': sum(map(len, ASSERTIONS.values())), 'assertions': proofs, 'metric_name_assertions': {f'0x{k:08x}': v for k, v in names.items()}, 'console_vtable': [f'0x{x:08x}' for x in console_vtable], 'font_vtable': [f'0x{x:08x}' for x in font_vtable], 'gpu_direct_font_loads': gpu_direct_font_loads, 'disassembly': str(DISASM), 'disassembly_sha256': sha(DISASM)}

class Font:

    def __init__(self, slot, variant):
        self.resource = f'textfont{slot}_16_{variant}'
        self.root = FONT_ROOT / self.resource / 'readback'
        self.path = self.root / f'{self.resource}.json'
        self.data = read(self.path)
        self.resx = self.root / f'{self.resource}.resx.json'
        self.resources = read(self.resx)['Resources']
        self.images = {}
        self.ink = {}
        self.image_hashes = {}

    def glyph(self, char):
        g = self.data['code'][char]
        if char not in self.ink:
            source = self.data['source'][int(g['id'])]
            key = source['pixel'].removeprefix('#resource#')
            path = self.root / self.resources[key]
            if key not in self.images:
                self.images[key] = Image.open(path).convert('RGBA').getchannel('A')
                self.image_hashes[str(path)] = sha(path)
            vals = [g[k] for k in ('x', 'y', 'w', 'h')]
            assert all((float(v) == int(v) for v in vals)), (char, vals)
            x, y, w, h = map(int, vals)
            assert 0 <= x <= x + w <= source['width']
            assert 0 <= y <= y + h <= source['height']
            assert self.images[key].size == (source['width'], source['height'])
            self.ink[char] = self.images[key].crop((x, y, x + w, y + h)).getbbox()
        return (g, self.ink[char])

    def inventory(self):
        return {'resource': self.resource, 'path': str(self.path), 'sha256': sha(self.path), 'maxWidth': self.data['maxWidth'], 'maxHeight': self.data['maxHeight'], 'images_used': self.image_hashes}

def measure_surface(label, items, width, height, scale, fonts):
    measured = []
    all_glyph_heights = set()
    aggregate = Counter()
    widest = logical_bottom = 0
    union_quad = union_ink = None
    examples = []
    for font in fonts:
        font_summary = Counter({k: 0 for k in ('glyph_occurrences', 'ignored_control_occurrences', 'quad_outside_rect_occurrences', 'ink_outside_rect_occurrences', 'ink_outside_left_occurrences', 'ink_outside_top_occurrences', 'ink_outside_right_occurrences', 'ink_outside_bottom_occurrences', 'item_font_conditions_with_ink_outside_rect', 'advance_overflow_lines', 'logical_height_overflow_lines')})
        for item in items:
            text = item['target']
            assert '#{' not in text and '\x0c' not in text
            rows = text.split('\n')
            y = 0
            item_quad = item_ink = None
            rows_report = []
            item_sides = set()
            for row_no, line in enumerate(rows):
                x = row_h = 0
                row_quad = row_ink = None
                visible_chars = 0
                for char in line:
                    if ord(char) < 32:
                        font_summary['ignored_control_occurrences'] += 1
                        continue
                    visible_chars += 1
                    g, bbox = font.glyph(char)
                    glyph_h = float(g['height']) * scale
                    all_glyph_heights.add(glyph_h)
                    row_h = max(row_h, glyph_h)
                    quad = [x, y - float(g['a']) * scale, x + float(g['w']) * scale, y + (float(g['h']) - float(g['a'])) * scale]
                    row_quad = union(row_quad, quad)
                    q_sides = sides(quad, width, height)
                    font_summary['quad_outside_rect_occurrences'] += bool(q_sides)
                    ink = None
                    if bbox:
                        ink = [x + bbox[0] * scale, y + (bbox[1] - float(g['a'])) * scale, x + bbox[2] * scale, y + (bbox[3] - float(g['a'])) * scale]
                        row_ink = union(row_ink, ink)
                    i_sides = sides(ink, width, height)
                    if i_sides:
                        font_summary['ink_outside_rect_occurrences'] += 1
                        for side in i_sides:
                            font_summary[f'ink_outside_{side}_occurrences'] += 1
                        item_sides.update(i_sides)
                        if len(examples) < 30 or ('bottom' in i_sides and (not any(('bottom' in z['outside'] for z in examples)))):
                            examples.append({'resource': font.resource, 'index': item['index'], 'row': row_no + 1, 'char': char, 'codepoint': f'U+{ord(char):04X}', 'glyph': {k: g[k] for k in ('width', 'height', 'w', 'h', 'a')}, 'ink': list(map(rounded, ink)), 'outside': i_sides})
                    x += float(g['width']) * scale
                    font_summary['glyph_occurrences'] += 1
                assert visible_chars > 0, (label, item['index'], row_no, 'empty lines need separate native treatment')
                if x > width + 1e-06:
                    font_summary['advance_overflow_lines'] += 1
                if y + row_h > height + 1e-06:
                    font_summary['logical_height_overflow_lines'] += 1
                rows_report.append({'row': row_no + 1, 'pen_y': rounded(y), 'height': rounded(row_h), 'advance': rounded(x), 'quad_bounds': list(map(rounded, row_quad)) if row_quad else None, 'ink_bounds': list(map(rounded, row_ink)) if row_ink else None})
                item_quad, item_ink = (union(item_quad, row_quad), union(item_ink, row_ink))
                widest = max(widest, x)
                y += row_h
            if item_sides:
                font_summary['item_font_conditions_with_ink_outside_rect'] += 1
            logical_bottom = max(logical_bottom, y)
            union_quad, union_ink = (union(union_quad, item_quad), union(union_ink, item_ink))
            measured.append({'resource': font.resource, 'index': item['index'], 'line_count': len(rows), 'logical_bottom': rounded(y), 'ink_outside_sides': sorted(item_sides), 'rows': rows_report})
        aggregate.update(font_summary)
        font.summary = getattr(font, 'summary', {}) | {label: dict(font_summary)}
    by_variant = {}
    for variant in (0, 1):
        selected = [f for f in fonts if f.resource.endswith(f'_{variant}')]
        sums = sum((Counter(f.summary[label]) for f in selected), Counter())
        selected_rows = [m for m in measured if m['resource'].endswith(f'_{variant}')]
        iq = ii = None
        for item in selected_rows:
            for row in item['rows']:
                iq, ii = (union(iq, row['quad_bounds']), union(ii, row['ink_bounds']))
        by_variant[str(variant)] = {'resources': len(selected), 'counts': dict(sums), 'quad_bounds': iq, 'ink_bounds': ii, 'all_ink_inside_local_rect': sums['ink_outside_rect_occurrences'] == 0}
        for key in ('advance_overflow_lines', 'logical_height_overflow_lines', 'quad_outside_rect_occurrences', 'ink_outside_rect_occurrences', 'ink_outside_left_occurrences', 'ink_outside_right_occurrences'):
            by_variant[str(variant)]['counts'].setdefault(key, 0)
    return {'label': label, 'items': len(items), 'font_conditions': len(fonts), 'width': width, 'height': height, 'scale': scale, 'actual_scaled_glyph_height_values': sorted(all_glyph_heights), 'maximum_target_rows': max((len(x['target'].split('\n')) for x in items)), 'maximum_line_advance': rounded(widest), 'maximum_logical_bottom': rounded(logical_bottom), 'variant_results': by_variant, 'counts': dict(aggregate), 'local_quad_union': union_quad, 'local_ink_union': union_ink, 'outside_ink_examples': examples, 'per_item_per_font': measured}

def squirrel_consumer_evidence():
    import review_dictionary_final_semantic_geometry_20261204 as helper
    paths = {name: WORK / f'plain/script_psb/{name}.psb' for name in ('specialdictionary', 'kaifukuro', 'override', 'baselayer')}
    parsed = {name: helper.parse(path) for name, path in paths.items()}
    expected_open = [(8, 0, 2, 0, 3), (9, 1, 4, 0, 0), (2, 0, 5, 0, 0), (6, 2, 2, 3, 3)]
    opens = {}
    for name in ('specialdictionary', 'kaifukuro'):
        f = parsed[name][1]['open']
        assert f.instr[:4] == expected_open
        assert f.literals[0] == ('str', 'switchFont')
        assert f.literals[1] == ('str', 'curFontFace')
        opens[name] = helper.snippet(f, 0, 3)
    switch = helper.function_named(parsed['override'][0], 'switchFont')
    assert switch.instr[23] == (2, 24, 5, 0, 0)
    assert switch.instr[30] == (2, 16, 5, 0, 0)
    assert switch.instr[26] == (23, 1, 9, 10, 2)
    assert switch.instr[33] == (23, 1, 9, 10, 2)
    assert switch.literals[7] == ('str', 'textfont%d_24_%d')
    assert switch.literals[8] == ('str', 'textfont%d_16_%d')
    dictionary_create = parsed['specialdictionary'][1]['openSub']
    replay_open = parsed['kaifukuro'][1]['open']
    replay_create = parsed['kaifukuro'][1]['updateList']
    assert dictionary_create.instr[217] == (17, 10, 9, 9, 47)
    assert replay_create.instr[95] == (17, 4, 3, 3, 47)
    assert replay_open.instr[32] == (9, 15, 6, 6, 0)
    assert replay_open.literals[15] == ('str', 'font_info')
    assert replay_create.literals[8] == ('str', 'fontScale')
    find = helper.function_named(parsed['baselayer'][0], '_findFont')
    consumer_path = AUDIT / 'dictionary_final_semantic_geometry_review_20261204.json'
    consumer = read(consumer_path)['display_consumer']
    assert consumer['font_selection']['registered_main_sizes_in_order'] == [24, 16]
    assert consumer['font_selection']['definition'] == {'requested_px': 16, 'native_psb_px': 16, 'base_scale': 1}
    return {'active_variant': 0, 'menu_entry_rule': 'Both original menu open closures execute switchFont(curFontFace,0) in raw instructions 0..3. Variant1 remains a non-active diagnostic for these menu entries.', 'raw_opcaveat': 'Numeric instruction tuples and literal identities retained. No Squirrel-3 mnemonic labels are used for opcodes >=0x10. Opcode0x11 uses ASCII operator47 for division in this build.', 'source_inputs': [{'path': str(path), 'sha256': sha(path)} for path in paths.values()], 'open_force_variant_zero': opens, 'registered_font_paths_and_sizes': helper.snippet(switch, 22, 42), 'dictionary_console_and_scale': helper.snippet(dictionary_create, 193, 218), 'replay_find_font_request': helper.snippet(replay_open, 23, 34), 'replay_console_and_scale': helper.snippet(replay_create, 72, 107), 'find_font_raw': helper.snippet(find, 0, len(find.instr) - 1), 'selection_interpretation_source': {'path': str(consumer_path), 'sha256': sha(consumer_path), 'font_selection': consumer['font_selection']}, 'selected_scales': {'dictionary': {'requested': 16, 'base': 16, 'scale': 1}, 'replay': {'requested': 15, 'base': 16, 'scale': 15 / 16}}, 'selection_note': 'Registered main-font sizes are24 then16. The parent-reviewed _findFont rule retains the last registered size>=request, so requests16 and15 select16. Console.fontScale is request/base in the retained raw caller snippets.'}

def wide_glyph_inventory():
    rows = []
    resources = []
    for slot in range(6):
        for size in (8, 16, 24):
            for variant in (0, 1):
                name = f'textfont{slot}_{size}_{variant}'
                path = FONT_ROOT / name / 'readback' / f'{name}.json'
                data = read(path)
                count = 0
                for char, g in data['code'].items():
                    if float(g['width']) <= data['maxWidth'] and float(g['w']) <= data['maxWidth']:
                        continue
                    count += 1
                    source = data['source'][int(g['id'])]
                    fits = 0 <= g['x'] <= g['x'] + g['w'] <= source['width'] and 0 <= g['y'] <= g['y'] + g['h'] <= source['height']
                    rows.append({'resource': name, 'char': char, 'codepoint': f'U+{ord(char):04X}', 'maxWidth': data['maxWidth'], 'glyph': {k: g[k] for k in ('width', 'w', 'height', 'h', 'a', 'x', 'y', 'id')}, 'source_size': [source['width'], source['height']], 'sampled_rectangle_inside_atlas': fits})
                    assert fits
                resources.append({'resource': name, 'path': str(path), 'sha256': sha(path), 'width_or_w_above_maxWidth': count})
    return {'resource_count': len(resources), 'glyph_count_above_header_maxWidth': len(rows), 'all_wide_glyph_rectangles_inside_their_atlas': True, 'resources': resources, 'glyphs': rows}

def main():
    native = native_evidence()
    squirrel = squirrel_consumer_evidence()
    dictionary = read(DICT)
    replay = read(REPLAY)
    config_dict_path = CONFIG / 'specialdictionary.psb.m.json'
    config_replay_path = CONFIG / 'kaifukuro.psb.m.json'
    config_dict = read(config_dict_path)['dic']
    config_replay = read(config_replay_path)
    dict_items = [{'index': x['index'], 'target': x['target']} for x in dictionary['items']]
    replay_items = [{'index': int(re.search('data\\[(\\d+)\\]', x['location'])[1]), 'target': x['target']} for x in replay['items'] if x['surface'] == 'replay_summary_synopsis']
    assert len(dict_items) == 319 and len(replay_items) == 134
    for x in dict_items:
        assert x['target'] == config_dict['data'][x['index']]['data']
    for x in replay_items:
        assert x['target'] == config_replay['data'][x['index']]['text']
    assert config_dict['coord']['data']['w'] == 272 and config_dict['coord']['data']['h'] == 128
    assert config_dict['font']['data'] == 16
    assert config_replay['coord']['text']['w'] == 120 and config_replay['coord']['text']['h'] == 200
    assert config_replay['font_info'] == 15
    fonts = [Font(slot, variant) for slot in range(6) for variant in (0, 1)]
    measured_dict = measure_surface('dictionary', dict_items, 272, 128, 1, fonts)
    measured_replay = measure_surface('replay', replay_items, 120, 200, 15 / 16, fonts)
    for m in (measured_dict, measured_replay):
        assert m['counts'].get('advance_overflow_lines', 0) == 0
        assert m['counts'].get('logical_height_overflow_lines', 0) == 0
        assert m['variant_results']['0']['all_ink_inside_local_rect']
        assert m['variant_results']['0']['counts']['quad_outside_rect_occurrences'] == 0
    assert measured_dict['maximum_target_rows'] == 8 and measured_dict['maximum_logical_bottom'] == 128
    assert measured_replay['maximum_target_rows'] == 9 and measured_replay['maximum_logical_bottom'] == 135
    out = {'date': '2026-12-04', 'status': 'STATIC_NATIVE_GEOMETRY_PASS_FOR_ACTIVE_MENU_VARIANT_ZERO', 'source_elf': str(ELF), 'font_snapshot': str(FONT_ROOT), 'native_evidence': native, 'squirrel_consumer_evidence': squirrel, 'active_menu_geometry_pass': True, 'proven_native_rules': {'initial_pen_and_draw_origin': 'MConsole constructor initializes penX(+5c), penY(+60), origin(+64,+68), scroll offsets(+6c,+70), running max bottom(+74) to zero. clear at 0x088c65a0 resets the pen and bottom to zero too.', 'plain_tabs': '0x088cefa0 tokenizes ordinary UTF-16 characters unchanged. Console 0x088c8124 handles 0a LF and 0c separately, then ignores all remaining codepoints below 20 at 0x088c8804/8808. U+0009 TAB has no pen advance and creates no visible indent in this path. U+0020 is an ordinary width-bearing glyph.', 'newline': 'At 0x088c89f0 LF is discarded when penX==0. Otherwise penX=0 and penY=runningMaxBottom(+74)+spaceY(+58); an LF token is appended to the draw list. Leading or repeated blank LF rows are therefore not ordinary full-height empty rows.', 'character_height': '0x088cd9f8 calls font vtable+0c, scales returned glyph width/height by token scale. MPSBFont getter 0x088ce750 uses lookup.width/height and font scaleX/Y, without maxWidth/maxHeight clamp. Console compares penY+this scaled glyph.height against runningMaxBottom and window height.', 'vertical_overflow': '0x088c8c4c rejects only when windowHeight < new logical bottom; equality is accepted. It puts the rejected glyph back at the pending queue start through 0x088c6570. With scrollSpeed(+80)==0, 0x088c8c80 branches to set completion(+8) and returns before appending that glyph. Remaining pending tokens are retained; this proves stopped visible flow, not destruction of source data.', 'draw_list_steps': '0x088cda6c draws from the supplied origin. X advance is per-character scaled width+spaceX. LF resets x to initial origin and advances y by maximum per-character scaled height on that row+spaceY. Header maxHeight is not this row pitch.', 'horizontal_fit_boundary': '0x088c890c/8914 tests windowWidth < penX+characterWidth+additionalSpace(+88). Equality is accepted. The additional-space field is zero in the constructor; the tested explicit rows never exceed width in any of the12 font conditions, so no extra native horizontal fold is required by those widths.', 'gpu_rectangle': 'MPSBFont vtable+18 is 0x089019cc. With sx,sy=font scales and q=token scale: left=penX, right=penX+glyph.w*sx*q, top=penY-glyph.a*sy*q, bottom=penY+(glyph.h-glyph.a)*sy*q. UV rectangle is x..x+w and y..y+h divided by source texture dimensions. No header maxWidth clamp occurs in this complete per-character path.', 'maxima_use_boundary': 'Header maxima are live through vtable+8. Console invokes this getter in constructor +78-field setup and selected kinsoku/word-boundary heuristics (0x088c8d28 and 0x088c8e70); the latter code uses returned global Y size as a heuristic, not glyph quad width. This audit does not exhaust every consumer of the font class elsewhere in the game.', 'console_clip': "0x088c5ed0 checks scroll offsets(+6c,+70). When both are zero it takes 0x088c6134 and calls the font draw directly, without setting this Console's scissor rectangle. When either is nonzero it intersects the inherited screen rectangle and calls 0x08909eac to set scissor, then restores prior scissor after drawing. Therefore an ink rectangle outside local Console bounds does not alone prove clipping in the zero-offset path."}, 'geometry_model': {'conditions': ['16px base glyph resources; six faces and both 0/1 variants checked', 'dictionary font.scaleX=font.scaleY=1; replay scales=15/16; token scale=1', 'spaceX=spaceY=originX=originY=scrollOffsetX=scrollOffsetY=0', 'plain strings without #{...} format tokens; no empty visible rows in tested targets'], 'pixel_bounds': 'Exact alpha>0 bounding boxes from final compiled/readback atlas PNGs, transformed by native GPU formulas. Quads are checked separately. Bounds use exclusive right/bottom pixel edges.', 'native_equal_height_boundary': "Dictionary row 8 has logical bottom 8*16=128, accepted because native rejection is strictly >128. Row 9 would have bottom144 and stop. Replay's nine rows have bottom9*15=135<200; nine is the final proposal maximum, not this widget's theoretical maximum (13 uniform 15px rows fit logically).", 'upper_level_selection_evidence': [str(AUDIT / 'dictionary_final_semantic_geometry_review_20261204.json'), str(AUDIT / 'replay_wrap_geometry_review_20261204.json')], 'active_path': 'Both menu open closures force variant0, independently guarded by raw instruction assertions below. All six selected faces keep logical extents, every GPU quad, and exact alpha support inside their allocated local rectangles.', 'remaining_conditions': ['The base-size selection interpretation is reused from the parent-reviewed display-consumer evidence; original raw _findFont and caller instructions are retained here. Unrelated font-class consumers elsewhere are not exhausted.', 'All 12 conditions pass logical width/height. The inactive variant1 diagnostic can extend ink1px above the first row and, for8-row dictionary entries,1px below the last row; replay scales this extension to0.9375px. These are measured boundary extensions, not a claim that the zero-offset Console clips them, and do not block the proven variant0 entry path.', 'This is static native-path and atlas-bound evidence. No runtime GPU-filter or screenshot test was performed, and a deliberately smaller ancestor/global scissor is outside this local rectangle proof.']}, 'configuration_readback_exact_match': {'dictionary_bodies': 319, 'replay_synopses': 134, 'dictionary_path': str(config_dict_path), 'dictionary_sha256': sha(config_dict_path), 'replay_path': str(config_replay_path), 'replay_sha256': sha(config_replay_path)}, 'proposal_inputs': [{'path': str(p), 'sha256': sha(p)} for p in (DICT, REPLAY)], 'font_inputs': [f.inventory() for f in fonts], 'dictionary': measured_dict, 'replay': measured_replay, 'wide_glyph_header_audit': wide_glyph_inventory(), 'resources_modified': False, 'runtime_tested': False, 'script_sha256': sha(__file__)}
    assert sha(ELF) == EXPECTED_ELF_SHA
    OUTPUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    reread = read(OUTPUT)
    assert reread['native_evidence']['assertion_count'] == native['assertion_count']
    print(json.dumps({'output': str(OUTPUT), 'native_assertions': native['assertion_count'], 'dictionary': {k: measured_dict[k] for k in ('items', 'font_conditions', 'maximum_target_rows', 'maximum_line_advance', 'maximum_logical_bottom', 'variant_results')}, 'replay': {k: measured_replay[k] for k in ('items', 'font_conditions', 'maximum_target_rows', 'maximum_line_advance', 'maximum_logical_bottom', 'variant_results')}, 'wide_glyphs_above_header': out['wide_glyph_header_audit']['glyph_count_above_header_maxWidth']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import copy
import hashlib
import io
import json
import math
import re
import shutil
import struct
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
sys.path.insert(0, str(EXTRACTION / '_lib'))
from vinculum_csr import clean_text, parse as parse_csr, verify_flow
sys.path.insert(0, str(WORK / 'font_dependencies'))
import UnityPy
import freetype
from ctypes import byref
from fontTools import subset
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from PIL import ImageFont
import translations
BUILD = WORK / 'build_v3'
STAGING = BUILD / 'payload'
PREFAB_SOURCE = WORK / 'unpacked/romfs/Data/StreamingAssets/prefab'
CSR_SOURCE = WORK / 'unpacked/romfs/Data/StreamingAssets/csr'
SOURCE_FONT = ROOT / 'resources/fonts/lxgw-xihei/LxgwXiHeiMN-v1.003.ttf'
PREVIEW_DIR = DURABLE / '字体预览'
PREVIEW_FONTS = WORK / 'font_preview_v3'
FONT_NAMES = {'L': (300, -0.75), 'M': (500, -0.5), 'B': (700, 0.5), 'EB': (800, 1.0)}
SCALE_X = 1.04
SCALE_Y = 1.06
BOX_WIDTH = 850.0
DIALOGUE_SIZE = 32
PREFIX = 'atmosphere/contents/0100AD300B786000/romfs/'
CSR_PREFIX = PREFIX + 'Data/StreamingAssets/csr/'
PREFAB_PREFIX = PREFIX + 'Data/StreamingAssets/prefab/'
METADATA_PATH = PREFIX + 'Data/Managed/Metadata/global-metadata.dat'
METADATA_VISIBLE_RANGES = ((64, 129), (1842, 1940), (4120, 4274))
METADATA_VISIBLE_INDICES = (1944, 2297)
EXEFS_IPS = 'atmosphere/exefs_patches/Vinculum_zh_140/14D1244392F59F43993808CE04CD15AE00000000000000000000000000000000.ips'
RELEASE_NAME = '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.2_霞鹜晰黑_20261204.zip'
OPEN_PUNCTUATION = set('（([{【「『〈《〔〖“‘')
CLOSE_PUNCTUATION = set('，、。！？!?；：:…）)]】」』〉》〕〗”’')
LINE_PUNCTUATION = OPEN_PUNCTUATION | CLOSE_PUNCTUATION | set('—-·')
SHORT_STANDALONE_WORDS = set('啊呀哦嗯诶唉喂哎呃咦')
SENTENCE_END = set('。！？!?')
CLAUSE_END = set('；：:;')
PAUSE_END = set('，、,')
BAD_LINE_START = set('，、。！？!?；：:…）)]】」』〉》〕〗”’的地得了着过吗呢吧呀啦么')
BAD_LINE_END = set('的地得和与及在是为把被从对向将按让使而却但')
CONNECTORS = ('虽然', '即使', '不过', '但是', '可是', '然而', '而且', '因此', '所以', '于是', '随后', '接着', '然后', '之后', '如果', '要是', '只是', '反而', '而', '却', '但', '因为', '当然')
DEPENDENT_CONNECTORS = ('虽然', '因为', '如果', '要是', '即使', '哪怕', '不管', '无论', '既然', '只要', '除非')
PROTECTED_TOKENS = ('{{.*?}}', '</?color(?:=[^>]*)?>', '</?size(?:=[^>]*)?>', '</?b>', '</?i>', '%[0-9]*[sdif]', '[A-Za-z][A-Za-z0-9_./:@+-]*', '\\d+(?:[.:/]\\d+)*')
PROTECTED_RE = re.compile('|'.join((f'(?:{p})' for p in PROTECTED_TOKENS)))

def ensure_dirs():
    BUILD.mkdir(parents=True, exist_ok=True)
    STAGING.mkdir(parents=True, exist_ok=True)

def japanese_csr_files():
    return sorted((path for path in CSR_SOURCE.glob('*.CSR') if not path.stem.endswith('_en')))

def read_intake():
    intake = json.loads((WORK / 'intake.json').read_text(encoding='utf-8'))
    assert sha(intake['baseline']) == intake['baseline_sha256']
    assert sha(SOURCE_FONT) == json.loads((DURABLE / '字体预览/预览参数与核验_v3.json').read_text(encoding='utf-8'))['source_font_sha256']
    return intake

def load_jieba():
    import jieba
    glossary = set(translations.NAMES.values())
    glossary.update(translations.ALBUM.values())
    glossary.update({'魔法学园', '魔法生物自然学', '风纪委员', '克拉鲁斯王国'})
    for token in sorted(glossary):
        if not token or token.startswith('{{'):
            continue
        jieba.add_word(token, freq=10 ** 8)
    return jieba

def tokenize(text, jieba):
    atoms = []
    cursor = 0
    for match in PROTECTED_RE.finditer(text):
        if match.start() > cursor:
            atoms.extend((token for token in jieba.cut(text[cursor:match.start()], HMM=False) if token))
        atoms.append(match.group(0))
        cursor = match.end()
    if cursor < len(text):
        atoms.extend((token for token in jieba.cut(text[cursor:], HMM=False) if token))
    if ''.join(atoms) != text:
        raise ValueError('tokenizer did not reconstruct text')
    return atoms

def source_lines(text):
    parts = text.split('\x01')
    out = []
    for index, part in enumerate(parts):
        if index and part.startswith('\u3000'):
            part = part[1:]
        out.append(part)
    return out

def chinese_boundary_cost(prefix, suffix):
    left = prefix.rstrip()
    right = suffix.lstrip()
    if not left or not right:
        return None
    if left[-1] in OPEN_PUNCTUATION or right[0] in CLOSE_PUNCTUATION - {'…'}:
        return None
    cursor = len(left)
    while cursor and left[cursor - 1] in '”’」』）》】〕〗':
        cursor -= 1
    prior = left[:cursor]
    if prior and prior[-1] in SENTENCE_END:
        return (0, 0, 0)
    if left.endswith('……') or left.endswith('——'):
        return (0, 0, 0)
    if prior and prior[-1] in CLAUSE_END:
        return (0, 1, 0)
    if left[-1] in PAUSE_END:
        return (0, 2, 0)
    if any((left.endswith(word) for word in DEPENDENT_CONNECTORS)):
        return (100, 0, 0)
    bad_starters = BAD_LINE_START - CLOSE_PUNCTUATION - OPEN_PUNCTUATION
    if right[0] in bad_starters:
        return (100, 0, 0)
    if any((right.startswith(word) for word in CONNECTORS)):
        return (1, 0, 0)
    if any((left.endswith(word) for word in CONNECTORS)):
        return (2, 0, 0)
    if left[-1] in BAD_LINE_END or right[0] in BAD_LINE_START:
        return (100, 0, 0)
    return (3, 0, 0)

def span_valid(span, allow_punctuation_only=False):
    stripped = span.strip()
    if not stripped:
        return False
    visible = ''.join((ch for ch in stripped if ch not in CLOSE_PUNCTUATION))
    if not visible and (not allow_punctuation_only):
        return False
    return True

def short_semantic_line_penalty(span):
    stripped = span.strip().replace('\u3000', '')
    visible = ''.join((ch for ch in stripped if ch not in CLOSE_PUNCTUATION))
    if not visible:
        return 0
    if stripped in CONNECTORS:
        return 1
    if len(visible) == 1 and visible[0] not in SHORT_STANDALONE_WORDS:
        return 1
    return 0

def make_width_table(font_path, text):
    font = TTFont(font_path)
    cmap = font.getBestCmap()
    hmtx = font['hmtx'].metrics
    units = font['head'].unitsPerEm
    result = {}
    missing = []
    for ch in set(text):
        if ch.isspace():
            result[ch] = 0.0 if ch in '\r\n\t' else 32.0
            continue
        glyph_name = cmap.get(ord(ch))
        if glyph_name is None or glyph_name == '.notdef':
            missing.append(ch)
            continue
        advance = hmtx[glyph_name][0]
        result[ch] = advance * DIALOGUE_SIZE / units
    if missing:
        raise ValueError('unmapped glyphs in approved font: ' + ''.join(sorted(missing)))
    return result

def plan_fixed_lines(flat, atoms, wanted_count, source_widths, advances, indent_width, punctuation_only_rows=()):
    """Fixed-count semantic partition with a line-specific width budget."""
    count = wanted_count
    if count <= 0 or len(atoms) < count:
        return None
    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    if positions[-1] != len(flat):
        return None
    char_prefix = [0.0]
    for ch in flat:
        char_prefix.append(char_prefix[-1] + advances[ch])

    def width(start_atom, end_atom, row):
        return char_prefix[positions[end_atom]] - char_prefix[positions[start_atom]] + (indent_width if row > 0 else 0.0)
    flat_width = char_prefix[-1]
    if len(source_widths) == wanted_count and sum(source_widths) > 0:
        weights = list(source_widths)
    else:
        weights = [1.0] * count
    total_weight = sum(weights)
    desired = []
    running = 0.0
    for value in weights[:-1]:
        running += value
        desired.append(flat_width * running / total_weight)
    old_cuts = []
    for desired_width in desired:
        options = range(1, len(atoms) - (count - len(old_cuts) - 1) + 1)
        valid = [index for index in options if not old_cuts or index > old_cuts[-1]]
        if not valid:
            return None
        old_cuts.append(min(valid, key=lambda i: abs(char_prefix[positions[i]] - desired_width)))
    if any((a >= b for a, b in zip((0, *old_cuts), (*old_cuts, len(atoms))))):
        return None
    costs = {}
    for index in range(1, len(atoms)):
        raw = chinese_boundary_cost(flat[:positions[index]], flat[positions[index]:])
        costs[index] = raw
    ideal = min((flat_width + indent_width * (count - 1)) / count, BOX_WIDTH)
    states = {0: ((0, 0, 0, 0, 0, 0.0), ())}
    for row in range(count):
        remaining = count - row - 1
        next_states = {}
        for start, (score, cuts) in states.items():
            maximum = len(atoms) - remaining
            for end in range(start + 1, maximum + 1):
                span = flat[positions[start]:positions[end]]
                if not span_valid(span, row < len(punctuation_only_rows) and punctuation_only_rows[row]):
                    continue
                actual_width = width(start, end, row)
                if actual_width > BOX_WIDTH + 0.01:
                    continue
                penalty = costs[end] if remaining else (0, 0, 0)
                if penalty is None:
                    continue
                cut_slot = len(cuts)
                shift = abs(positions[end] - positions[old_cuts[cut_slot]]) if remaining else 0
                candidate = (score[0] + penalty[0] + 100 * short_semantic_line_penalty(span), score[1] + penalty[1], score[2] + penalty[2], score[3] + bool(shift), score[4] + shift, score[5] + ((actual_width - ideal) / BOX_WIDTH) ** 2)
                if end not in next_states or candidate < next_states[end][0]:
                    next_states[end] = (candidate, cuts + ((end,) if remaining else ()))
        states = next_states
        if not states:
            return None
    if len(atoms) not in states:
        return None
    cut_atoms = states[len(atoms)][1]
    spans = list(zip((0,) + cut_atoms, cut_atoms + (len(atoms),)))
    lines = tuple((flat[positions[a]:positions[b]] for a, b in spans))
    widths = tuple((width(a, b, row) for row, (a, b) in enumerate(spans)))
    return (lines, widths, tuple((positions[index] for index in cut_atoms)))

def wrap_translation(source, target, advances, jieba, japanese_measure):
    flat = clean_text(target)
    jp_lines = source_lines(source)
    source_count = len(jp_lines)
    punctuation_only_rows = [bool(line) and all((ch.isspace() or ch in LINE_PUNCTUATION for ch in line)) for line in jp_lines]
    source_widths = [max(1.0, japanese_measure(line)) for line in jp_lines]
    indent = '\u3000' if '\x01\u3000' in source else ''
    indent_width = advances.get('\u3000', 32.0) if indent else 0.0
    atoms = tokenize(flat, jieba)
    if source_count == 1 and sum((advances[ch] for ch in flat)) <= BOX_WIDTH:
        return (target, {'source_lines': 1, 'target_lines': 1, 'widths_px': [round(sum((advances[ch] for ch in flat)), 2)], 'cut_tiers': [], 'extra_width_lines': 0, 'short_semantic_lines': 0, 'changed': False})
    target_count = max(2, source_count) if source_count == 1 and sum((advances[ch] for ch in flat)) > BOX_WIDTH else source_count
    total_width = sum((advances[ch] for ch in flat))
    source_capacity = max(0.0, BOX_WIDTH * source_count - indent_width * max(0, source_count - 1))
    needs_extra_width_lines = total_width > source_capacity + 0.01
    maximum = min(target_count + 4, max(2, len(atoms))) if needs_extra_width_lines else target_count
    plan = None
    while target_count <= maximum:
        plan = plan_fixed_lines(flat, atoms, target_count, source_widths if target_count == source_count else [], advances, indent_width, punctuation_only_rows)
        if plan:
            break
        target_count += 1
    if not plan:
        atoms = list(flat)
        target_count = max(target_count, source_count, math.ceil((sum((advances[ch] for ch in flat)) + indent_width * max(0, source_count - 1)) / BOX_WIDTH))
        maximum = min(max(target_count + 4, target_count), len(atoms)) if needs_extra_width_lines else target_count
        while target_count <= maximum:
            plan = plan_fixed_lines(flat, atoms, target_count, [], advances, indent_width, punctuation_only_rows)
            if plan:
                break
            target_count += 1
    if not plan:
        raise ValueError(f'unable to wrap target {flat[:80]!r}')
    lines, widths, cuts = plan
    breaks = []
    for cut in cuts:
        penalty = chinese_boundary_cost(flat[:cut], flat[cut:])
        if penalty and penalty[0] == 0:
            breaks.append('punctuation')
        elif penalty and penalty[0] == 1:
            breaks.append('clause')
        else:
            breaks.append('phrase')
    rebuilt = ('\x01' + indent).join(lines)
    if clean_text(rebuilt) != flat:
        raise AssertionError('wrap changed flattened translation')
    return (rebuilt, {'source_lines': source_count, 'target_lines': len(lines), 'widths_px': [round(width, 2) for width in widths], 'cut_tiers': breaks, 'extra_width_lines': max(0, len(lines) - source_count), 'short_semantic_lines': sum((short_semantic_line_penalty(line) for line in lines)), 'changed': rebuilt != target})

def serialize_csr(template, records, labels):
    header_size = struct.unpack_from('<I', template, 8)[0]
    starts = {}
    cursor = 0
    for record in records:
        starts[record['relative']] = cursor
        record['new_relative'] = cursor
        op = tuple(record['op'])
        if 'text' in record:
            cursor += 2 + (1 if op == (4, 17) else 0)
            cursor += len(record['text'].encode('utf-8')) + 1
            cursor += 4 if op == (4, 17) else 0
        else:
            cursor += 2 + len(bytes.fromhex(record['payload']))
    output = bytearray(template[:header_size])
    for index, (key, old_relative) in enumerate(labels.items()):
        if old_relative not in starts:
            raise ValueError('label offset does not target a known record')
        struct.pack_into('<I', output, 12 + index * 8 + 4, starts[old_relative])
    for record in records:
        op = tuple(record['op'])
        output.extend(bytes(record['op']))
        if op in {(6, 1), (6, 3), (4, 16), (4, 17)}:
            if op == (4, 17):
                output.append(record['flag'])
            output.extend(record['text'].encode('utf-8'))
            output.append(0)
            if op == (4, 17):
                target = record['target']
                if target not in labels:
                    raise ValueError(f'choice target not found: {target}')
                output.extend(struct.pack('<I', target))
        elif op in {(1, 0), (1, 1), (7, 2)}:
            payload = bytearray.fromhex(record['payload'])
            label_id = record.get('target')
            if label_id not in labels:
                raise ValueError(f'branch target not found: {label_id}')
            output.extend(payload)
        else:
            output.extend(bytes.fromhex(record['payload']))
    if len(output) != header_size + cursor:
        raise AssertionError('CSR writer length mismatch')
    return bytes(output)

def build_scenario(intake, baseline_zip, advances, jieba):
    original_names = [path.name for path in japanese_csr_files()]
    records_by_file = {}
    wrap_rows = []
    counts = Counter()
    changed_translations = {}
    user_correction = '啊，好的。请多关照……。等等，诶诶！？女孩子？…………那个，真的吗？'
    sample_jp_font = ImageFont.truetype(str(WORK / 'font_preview/FOT-NewRodinPro-M.otf'), DIALOGUE_SIZE)
    japanese_measure = lambda text: sample_jp_font.getlength(text)
    for filename in original_names:
        source_raw = (CSR_SOURCE / filename).read_bytes()
        source_records, source_labels = parse_csr(source_raw)
        rel = CSR_PREFIX + filename
        if rel not in baseline_zip.namelist():
            raise ValueError(f'baseline does not contain scenario {filename}')
        baseline_raw = baseline_zip.read(rel)
        baseline_records, baseline_labels = parse_csr(baseline_raw)
        if len(source_records) != len(baseline_records):
            raise ValueError(f'source/baseline record count mismatch: {filename}')
        verify_flow(source_records)
        verify_flow(baseline_records)
        if list(source_labels) != list(baseline_labels):
            raise ValueError(f'source/baseline label keys changed: {filename}')
        expected_records = copy.deepcopy(baseline_records)
        if source_labels.keys() != baseline_labels.keys():
            raise ValueError(f'source/baseline label IDs changed: {filename}')
        for ordinal, (src, target) in enumerate(zip(source_records, baseline_records)):
            if src['op'] != target['op']:
                raise ValueError(f'opcode mismatch at {filename}:{ordinal}')
            op = tuple(src['op'])
            for key in ('target', 'flag', 'name_id'):
                if src.get(key) != target.get(key):
                    raise ValueError(f'control mismatch at {filename}:{ordinal}:{key}')
            if op not in {(1, 0), (1, 1), (7, 2)}:
                if src.get('payload') != target.get('payload'):
                    raise ValueError(f'control payload mismatch at {filename}:{ordinal}')
            elif op == (7, 2):
                source_payload = bytes.fromhex(src['payload'])
                target_payload = bytes.fromhex(target['payload'])
                if source_payload[:7] + source_payload[11:] != target_payload[:7] + target_payload[11:]:
                    raise ValueError(f'branch payload mismatch at {filename}:{ordinal}')
            if 'text' not in src:
                continue
            jp = src['text']
            baseline_flat = clean_text(target['text'])
            current = baseline_flat
            corrected = (filename, ordinal) in {('adv001.CSR', 280), ('adv505.CSR', 727)}
            if corrected:
                current = user_correction
            wrapped, layout = wrap_translation(jp, current, advances, jieba, japanese_measure)
            if clean_text(wrapped) != current:
                raise AssertionError(f'flattened text changed at {filename}:{ordinal}')
            if '\x01' in jp and layout['target_lines'] > layout['source_lines']:
                if layout['extra_width_lines'] <= 0:
                    raise AssertionError(f'extra line without width justification at {filename}:{ordinal}')
            if corrected:
                counts['manual_translation_corrections'] += 1
                if clean_text(wrapped) == baseline_flat:
                    raise AssertionError(f'manual correction was not applied at {filename}:{ordinal}')
            target['text'] = wrapped
            if layout['changed'] or corrected:
                changed_translations[filename, ordinal] = current
            if '\x01' in jp:
                counts['source_explicit_records'] += 1
                counts[f"source_lines_{layout['source_lines']}"] += 1
                counts[f"final_lines_{layout['target_lines']}"] += 1
                counts['layout_changed_records'] += bool(layout['changed'])
                counts['width_extra_lines'] += layout['extra_width_lines']
                counts['cuts_punctuation'] += layout['cut_tiers'].count('punctuation')
                counts['cuts_clause'] += layout['cut_tiers'].count('clause')
                counts['cuts_phrase'] += layout['cut_tiers'].count('phrase')
            elif layout['target_lines'] > 1:
                counts['single_source_overwidth_records'] += 1
                counts['width_extra_lines'] += layout['extra_width_lines']
            if layout['widths_px']:
                counts['max_width_px'] = max(counts['max_width_px'], max(layout['widths_px']))
            counts['short_semantic_lines'] += layout['short_semantic_lines']
            row = {'file': filename, 'ordinal': ordinal, 'source': jp, 'original_lines': layout['source_lines'], 'target_before': current, 'target_after': wrapped, **layout}
            if layout['changed'] or layout['extra_width_lines']:
                wrap_rows.append(row)
            target['source_offset'] = src['relative']
            target['new_source_text'] = jp
        output_raw = serialize_csr(baseline_raw, baseline_records, baseline_labels)
        final_records, final_labels = parse_csr(output_raw)
        verify_flow(final_records)
        if len(final_records) != len(source_records):
            raise AssertionError('serialized CSR changed record count')
        if list(final_labels) != list(source_labels):
            raise AssertionError('serialized CSR changed label IDs')
        for ordinal, (baseline, final) in enumerate(zip(expected_records, final_records)):
            if baseline['op'] != final['op']:
                raise AssertionError(f'serialized opcode mismatch {filename}:{ordinal}')
            op = tuple(baseline['op'])
            if 'text' in baseline:
                expected_flat = user_correction if (filename, ordinal) in {('adv001.CSR', 280), ('adv505.CSR', 727)} else clean_text(baseline['text'])
                if clean_text(final['text']) != expected_flat:
                    raise AssertionError(f'serialized translation changed at {filename}:{ordinal}')
                if baseline.get('flag') != final.get('flag'):
                    raise AssertionError(f'serialized choice flag changed at {filename}:{ordinal}')
                if baseline.get('target') != final.get('target'):
                    raise AssertionError(f'serialized choice target changed at {filename}:{ordinal}')
            elif op in {(1, 0), (1, 1), (7, 2)}:
                if baseline.get('target') != final.get('target'):
                    raise AssertionError(f'serialized branch target ID changed at {filename}:{ordinal}')
                old_payload = bytes.fromhex(baseline['payload'])
                new_payload = bytes.fromhex(final['payload'])
                if op == (7, 2):
                    if old_payload[:7] + old_payload[11:] != new_payload[:7] + new_payload[11:]:
                        raise AssertionError(f'serialized branch payload changed at {filename}:{ordinal}')
                elif len(new_payload) != len(old_payload):
                    raise AssertionError(f'serialized branch payload size changed at {filename}:{ordinal}')
            elif baseline.get('payload') != final.get('payload'):
                raise AssertionError(f'serialized non-branch payload changed at {filename}:{ordinal}')
        records_by_file[filename] = output_raw
    return (records_by_file, wrap_rows, counts)

def make_face(required_text, weight_name, weight_class, strength_px):
    base_font = TTFont(SOURCE_FONT)
    source_face = freetype.Face(str(SOURCE_FONT))
    units = base_font['head'].unitsPerEm
    source_tt = TTFont(SOURCE_FONT)
    for glyph_name in base_font.getGlyphOrder():
        if glyph_name not in source_tt.getGlyphOrder():
            continue
        source_glyph_id = source_tt.getGlyphID(glyph_name)
        source_face.load_glyph(source_glyph_id, freetype.FT_LOAD_NO_SCALE | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_BITMAP)
        outline = source_face.glyph.outline
        if not outline.n_points:
            continue
        strength = round(strength_px * units / DIALOGUE_SIZE)
        result = freetype.FT_Outline_EmboldenXY(byref(outline._FT_Outline), strength, strength)
        if result != 0:
            raise RuntimeError(f'outline adjustment failed for {glyph_name}: {result}')
        advance, _ = base_font['hmtx'][glyph_name]
        center = advance / 2
        pen = TTGlyphPen(None)

        def point(v):
            return (round(center + (v.x - center) * SCALE_X), round(v.y * SCALE_Y))

        def move(v, state):
            if state[0]:
                pen.closePath()
            pen.moveTo(point(v))
            state[0] = True

        def line(v, state):
            pen.lineTo(point(v))

        def conic(control, end, state):
            pen.qCurveTo(point(control), point(end))

        def cubic(a, b, end, state):
            raise AssertionError('the source face should contain TrueType quadratic outlines')
        state = [False]
        outline.decompose(state, move, line, conic, cubic)
        if state[0]:
            pen.closePath()
        base_font['glyf'][glyph_name] = pen.glyph()
        glyph = base_font['glyf'][glyph_name]
        glyph.recalcBounds(base_font['glyf'])
        base_font['hmtx'][glyph_name] = (advance, glyph.xMin)
    base_font['OS/2'].usWeightClass = weight_class
    base_font['OS/2'].fsSelection &= ~(1 << 0 | 1 << 5 | 1 << 6)
    base_font['OS/2'].fsSelection |= 1 << 5 if weight_class >= 700 else 1 << 6
    base_font['head'].macStyle = 1 if weight_class >= 700 else 0
    family = 'Vinculum Sans MN'
    names = {1: family, 2: weight_name, 3: f'{family} {weight_name} 20261203', 4: f'{family} {weight_name}', 6: f'VinculumSansMN-{weight_name}', 16: family, 17: weight_name}
    for record in base_font['name'].names:
        if record.nameID in names:
            record.string = names[record.nameID].encode(record.getEncoding())
    buffer = io.BytesIO()
    base_font.save(buffer)
    return buffer.getvalue()

def font_coverage(font_blob, required_text, weight_name):
    font = TTFont(io.BytesIO(font_blob))
    cmap = font.getBestCmap()
    source = TTFont(SOURCE_FONT)
    source_cmap = source.getBestCmap()
    missing_source = sorted(set(source_cmap) - set(cmap))
    extra_source = sorted(set(cmap) - set(source_cmap))
    remapped_source = sorted((cp for cp in set(source_cmap) & set(cmap) if source_cmap[cp] != cmap[cp]))
    if missing_source or extra_source or remapped_source:
        raise ValueError(f'{weight_name} does not preserve the full source cmap: missing={len(missing_source)}, extra={len(extra_source)}, remapped={len(remapped_source)}')
    missing = sorted((ch for ch in set(required_text) if not ch.isspace() and (ord(ch) not in cmap or cmap[ord(ch)] == '.notdef')))
    if missing:
        raise ValueError(f"{weight_name} missing required glyphs: {''.join(missing)}")
    face = ImageFont.truetype(io.BytesIO(font_blob), 32)
    bad = []
    for ch in set(required_text):
        if ch.isspace():
            continue
        box = face.getbbox(ch)
        if box is None or box[2] <= box[0] or box[3] <= box[1]:
            bad.append(ch)
    if bad:
        raise ValueError(f"{weight_name} has blank required glyphs: {''.join(sorted(bad))}")
    return {'bytes': len(font_blob), 'glyph_count': len(font.getGlyphOrder()), 'source_cmap_characters': len(source_cmap), 'output_cmap_characters': len(cmap), 'full_source_cmap_preserved': True, 'required_characters': len(set(required_text)), 'missing_characters': 0, 'blank_characters': 0, 'sha256': hashlib.sha256(font_blob).hexdigest()}

def validate_approved_sample(full_fonts):
    sample = '永国心月花雨空魔法学'
    for weight in FONT_NAMES:
        sample_path = PREVIEW_FONTS / f'VinculumSansSample-{weight}.ttf'
        full_path = BUILD / f'VinculumSansMN-{weight}.ttf'
        approved = TTFont(sample_path)
        final = TTFont(io.BytesIO(full_fonts[weight]))
        a_cmap, f_cmap = (approved.getBestCmap(), final.getBestCmap())
        for ch in sample:
            a_name, f_name = (a_cmap[ord(ch)], f_cmap[ord(ch)])
            if approved['glyf'][a_name].coordinates != final['glyf'][f_name].coordinates:
                raise AssertionError(f'approved V3 outline mismatch {weight}:{ch}')
            if approved['hmtx'][a_name] != final['hmtx'][f_name]:
                raise AssertionError(f'approved V3 metrics mismatch {weight}:{ch}')
        a_face = freetype.Face(str(sample_path))
        f_face = freetype.Face(str(full_path))
        a_face.set_pixel_sizes(0, 32)
        f_face.set_pixel_sizes(0, 32)
        flags = freetype.FT_LOAD_DEFAULT | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT | freetype.FT_LOAD_NO_BITMAP
        for ch in sample:
            rasters = []
            for face in (a_face, f_face):
                glyph_index = face.get_char_index(ord(ch))
                face.load_glyph(glyph_index, flags)
                face.glyph.render(freetype.FT_RENDER_MODE_NORMAL)
                bitmap = face.glyph.bitmap
                pitch = abs(bitmap.pitch)
                raw = bytes(bitmap.buffer)
                rows = tuple((raw[row * pitch:row * pitch + bitmap.width] for row in range(bitmap.rows)))
                rasters.append((face.glyph.bitmap_left, face.glyph.bitmap_top, bitmap.width, bitmap.rows, rows))
            if rasters[0] != rasters[1]:
                raise AssertionError(f'approved V3 raster mismatch {weight}:{ch}')

def read_metadata(data):
    magic, version, table_off, table_size, blob_off, blob_size = struct.unpack_from('<6I', data, 0)
    if magic != 4205910959 or version != 24 or table_size % 8:
        raise ValueError('unexpected IL2CPP metadata string-literal layout')
    literals = []
    rows = []
    for index in range(table_size // 8):
        length, offset = struct.unpack_from('<II', data, table_off + index * 8)
        value = data[blob_off + offset:blob_off + offset + length].decode('utf-8', 'strict')
        literals.append(value)
        rows.append((length, offset))
    return {'version': version, 'table_offset': table_off, 'table_size': table_size, 'blob_offset': blob_off, 'blob_size': blob_size, 'literals': literals, 'rows': rows}

def metadata_visible_updates(original_literals, baseline_literals):
    changed = {}
    audit = []
    prior_map = {}
    for index, (src, current) in enumerate(zip(original_literals, baseline_literals)):
        if src != current and src not in prior_map:
            prior_map[src] = current
        if src != current and re.fullmatch('[\\u3040-\\u30ff\\u4e00-\\u9fffＡ-Ｚａ-ｚ０-９・＝ー]+', src):
            prior_map.setdefault(src, current)
    name_map = dict(prior_map)
    name_map.update(translations.NAMES)
    for index, src in enumerate(original_literals):
        target = None
        reason = None
        if index == 1944 and src == '衣装':
            target, reason = ('服装', 'OHLib dress/category label')
        elif index == 2297 and src == '保存中':
            target, reason = ('正在保存', 'visible save-progress label')
        elif index in range(64, 129) and src in name_map and (src != name_map[src]):
            target, reason = (name_map[src], 'voice/album character category')
        elif 1842 <= index < 1940 and src in name_map and (src != name_map[src]) and (';' not in src):
            target, reason = (name_map[src], 'voice/album character category')
        elif 1842 <= index < 1940 and ';' in src:
            leading, rest = src.split(';', 1)
            japanese_head = rest.split(',', 1)[0]
            if japanese_head in translations.ALBUM:
                translated = translations.ALBUM[japanese_head]
                target = leading + ';' + translated + rest[len(japanese_head):]
                reason = 'album/replay title shown by OHLib item table'
            elif japanese_head in name_map and japanese_head != name_map[japanese_head]:
                translated = name_map[japanese_head]
                target = leading + ';' + translated + rest[len(japanese_head):]
                reason = 'voice-gallery character category'
            else:
                match = re.fullmatch('挨拶ボイス([０-９0-9]+)', japanese_head)
                if match:
                    number = match.group(1).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
                    target = leading + ';问候语' + number + rest[len(japanese_head):]
                    reason = 'voice-gallery item label'
        if target is None:
            continue
        if target != baseline_literals[index]:
            changed[index] = target
            audit.append({'index': index, 'source': src, 'previous': baseline_literals[index], 'translation': target, 'reason': reason})
    return (changed, audit)

def metadata_visible_text(literals):
    ranged = ''.join((literals[index] for start, end in METADATA_VISIBLE_RANGES for index in range(start, min(end, len(literals)))))
    singles = ''.join((literals[index] for index in METADATA_VISIBLE_INDICES if index < len(literals)))
    return ranged + singles

def rewrite_metadata(data, updates):
    info = read_metadata(data)
    old_blob = data[info['blob_offset']:info['blob_offset'] + info['blob_size']]
    new_blob = bytearray(old_blob)
    replacements = {}
    for index, value in updates.items():
        encoded = value.encode('utf-8')
        new_offset = len(new_blob)
        new_blob.extend(encoded)
        replacements[index] = (len(encoded), new_offset)
    aligned_offset = len(data) + 3 & ~3
    result = bytearray(data)
    result.extend(b'\x00' * (aligned_offset - len(result)))
    result.extend(new_blob)
    struct.pack_into('<I', result, 16, aligned_offset)
    struct.pack_into('<I', result, 20, len(new_blob))
    for index, (length, offset) in replacements.items():
        struct.pack_into('<II', result, info['table_offset'] + index * 8, length, offset)
    return bytes(result)

def source_to_baseline_ui(source_bundle, base_bundle, bundle_name):
    src_env = UnityPy.load(source_bundle)
    dst_env = UnityPy.load(base_bundle)
    src_objects = {obj.path_id: obj for obj in src_env.objects}
    targets = {}
    for obj in dst_env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        src_obj = src_objects.get(obj.path_id)
        if not src_obj:
            continue
        try:
            original = src_obj.read_typetree()
            current = obj.read_typetree()
        except Exception:
            continue
        source_text = original.get('m_Text')
        current_text = current.get('m_Text')
        if isinstance(source_text, str) and isinstance(current_text, str) and (source_text != current_text):
            targets.setdefault(source_text, set()).add(current_text)
    return {key: next(iter(values)) for key, values in targets.items() if len(values) == 1}

def patch_bundle(bundle_name, source_bytes, base_bytes, font_blobs, prior_ui_map):
    source_env = UnityPy.load(source_bytes)
    source_objects = {obj.path_id: obj for obj in source_env.objects}
    env = UnityPy.load(base_bytes)
    before_raw = {obj.path_id: obj.get_raw_data() for obj in env.objects}
    modified = set()
    text_updates = []
    unresolved_visible = []
    translations_by_source = _ptp_config.value('text_mapping_9da5456470')
    for key, value in prior_ui_map.items():
        translations_by_source.setdefault(key, value)
    for obj in env.objects:
        source_obj = source_objects.get(obj.path_id)
        if obj.type.name == 'MonoBehaviour' and source_obj:
            try:
                tree = obj.read_typetree()
                source_tree = source_obj.read_typetree()
            except Exception:
                continue
            source_text = source_tree.get('m_Text')
            if not isinstance(source_text, str) or not source_text:
                continue
            translation = translations_by_source.get(source_text)
            if translation is None:
                if re.search('[ぁ-ゖァ-ヺ一-龯]', source_text):
                    if not source_text.startswith(('あいうえお', '０１２３４５６７８９')):
                        unresolved_visible.append({'bundle': bundle_name, 'path_id': obj.path_id, 'name': tree.get('m_Name'), 'source': source_text})
                continue
            if tree.get('m_Text') != translation:
                tree['m_Text'] = translation
                obj.save_typetree(tree)
                modified.add(obj.path_id)
                text_updates.append({'bundle': bundle_name, 'path_id': obj.path_id, 'source': source_text, 'translation': translation})
        if obj.type.name == 'Font':
            tree = obj.read_typetree()
            name = tree.get('m_Name', '')
            weight = name.rsplit('-', 1)[-1]
            if weight not in font_blobs:
                raise ValueError(f'unrecognized NewRodin weight in {bundle_name}: {name}')
            tree['m_FontData'] = list(font_blobs[weight])
            tree['m_FontNames'] = ['Vinculum Sans MN']
            obj.save_typetree(tree)
            modified.add(obj.path_id)
    if unresolved_visible:
        raise ValueError(f'untranslated Japanese MonoBehaviour text in {bundle_name}: ' + json.dumps(unresolved_visible, ensure_ascii=False))
    changed = next(iter(env.files.values())).save(packer='original')
    output_env = UnityPy.load(changed)
    output_objects = {obj.path_id: obj for obj in output_env.objects}
    if set(output_objects) != set(before_raw):
        raise AssertionError(f'Unity object set changed in {bundle_name}')
    for obj in output_env.objects:
        if obj.path_id not in modified:
            if obj.get_raw_data() != before_raw[obj.path_id]:
                raise AssertionError(f'unmodified Unity object changed: {bundle_name}:{obj.path_id}')
    return (changed, {'bundle': bundle_name, 'objects': len(before_raw), 'modified_objects': len(modified), 'text_updates': text_updates, 'font_objects': sum((obj.type.name == 'Font' for obj in output_env.objects)), 'sha256': hashlib.sha256(changed).hexdigest()})

def create_release(intake):
    global JIEBA
    ensure_dirs()
    baseline_zip = zipfile.ZipFile(intake['baseline'], 'r')
    baseline_entries = {info.filename: baseline_zip.read(info.filename) for info in baseline_zip.infolist() if not info.is_dir()}
    original_metadata = read_metadata((WORK / 'unpacked/romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes())
    previous_metadata = read_metadata(baseline_entries[METADATA_PATH])
    baseline_metadata_bytes = baseline_entries[METADATA_PATH]
    metadata_updates, metadata_audit = metadata_visible_updates(original_metadata['literals'], previous_metadata['literals'])
    scenario_outputs, wrap_rows, wrap_counts = build_scenario(intake, baseline_zip, ADVANCES, JIEBA)
    for name, content in scenario_outputs.items():
        STAGING.joinpath(CSR_PREFIX + name).parent.mkdir(parents=True, exist_ok=True)
        (STAGING / (CSR_PREFIX + name)).write_bytes(content)
        baseline_entries[CSR_PREFIX + name] = content
    patched_metadata = rewrite_metadata(baseline_entries[METADATA_PATH], metadata_updates)
    readback_metadata = read_metadata(patched_metadata)
    for index, expected in metadata_updates.items():
        if readback_metadata['literals'][index] != expected:
            raise AssertionError(f'metadata string readback mismatch: {index}')
    unchanged_metadata = set(range(len(previous_metadata['literals']))) - set(metadata_updates)
    for index in unchanged_metadata:
        if readback_metadata['literals'][index] != previous_metadata['literals'][index]:
            raise AssertionError(f'unintended metadata string change: {index}')
    baseline_entries[METADATA_PATH] = patched_metadata
    all_text_for_glyphs = [''.join((record['text'] for record in parse_csr(data)[0] if 'text' in record)) for data in scenario_outputs.values()]
    all_text_for_glyphs.extend((metadata_visible_text(original_metadata['literals']), metadata_visible_text(previous_metadata['literals']), metadata_visible_text(readback_metadata['literals'])))
    prior_ui_map = {}
    source_bundles = {}
    for path in sorted(PREFAB_SOURCE.glob('*.jp')):
        source_bundle = path.read_bytes()
        source_bundles[path.name] = source_bundle
        rel = PREFAB_PREFIX + path.name
        if rel in baseline_entries:
            prior_ui_map.update(source_to_baseline_ui(source_bundle, baseline_entries[rel], path.name))
    ui_glossary = _ptp_config.value('text_mapping_9f2be28b60')
    for key, value in prior_ui_map.items():
        ui_glossary.setdefault(key, value)
    all_text_for_glyphs.extend(ui_glossary.values())
    required_text = ''.join(all_text_for_glyphs).replace('\x01', '').replace('\x00', '')
    advances = make_width_table(SOURCE_FONT, required_text)
    JIEBA = load_jieba()
    required_text += metadata_visible_text(original_metadata['literals'])
    required_text = required_text.replace('\x01', '').replace('\x00', '')
    advances = make_width_table(SOURCE_FONT, required_text)
    font_blobs = {}
    font_reports = {}
    for weight, (weight_class, strength_px) in FONT_NAMES.items():
        blob = make_face(required_text, weight, weight_class, strength_px)
        font_blobs[weight] = blob
        font_reports[weight] = font_coverage(blob, required_text, weight)
        (BUILD / f'VinculumSansMN-{weight}.ttf').write_bytes(blob)
    validate_approved_sample(font_blobs)
    bundle_reports = []
    output_bundle_names = []
    for bundle_name, source_bytes in source_bundles.items():
        env = UnityPy.load(source_bytes)
        fonts = [obj for obj in env.objects if obj.type.name == 'Font']
        texts = []
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if isinstance(tree.get('m_Text'), str) and tree.get('m_Text'):
                texts.append(tree['m_Text'])
        if not fonts and (not texts):
            continue
        rel = PREFAB_PREFIX + bundle_name
        base_bytes = baseline_entries.get(rel, source_bytes)
        changed, report = patch_bundle(bundle_name, source_bytes, base_bytes, font_blobs, prior_ui_map)
        baseline_entries[rel] = changed
        (STAGING / rel).parent.mkdir(parents=True, exist_ok=True)
        (STAGING / rel).write_bytes(changed)
        bundle_reports.append(report)
        output_bundle_names.append(bundle_name)
    if EXEFS_IPS not in baseline_entries:
        raise ValueError('existing ExeFS IPS is missing from the accepted baseline')
    metadata_entry_audit = {'source_metadata_sha256': sha(WORK / 'unpacked/romfs/Data/Managed/Metadata/global-metadata.dat'), 'baseline_metadata_sha256': hashlib.sha256(zipfile.ZipFile(intake['baseline']).read(METADATA_PATH)).hexdigest(), 'final_metadata_sha256': hashlib.sha256(patched_metadata).hexdigest(), 'baseline_size': len(baseline_metadata_bytes), 'final_size': len(patched_metadata), 'font_glyph_scope': {'ranges': [list(bounds) for bounds in METADATA_VISIBLE_RANGES], 'indices': list(METADATA_VISIBLE_INDICES)}, 'updated_literals': metadata_audit}
    manifest_entries = []
    for path, content in sorted(baseline_entries.items()):
        manifest_entries.append({'path': path, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()})
    build_manifest = {'title': 'Vinculum Hearts ～アイリス魔法学園～', 'platform': 'Nintendo Switch / LayeredFS (Atmosphere)', 'title_id': '0100AD300B786000', 'game_update': 'v1.4.0 (content version 262144)', 'runtime_tested': False, 'source_baseline': intake['baseline'], 'source_baseline_sha256': intake['baseline_sha256'], 'source_update_sha256': intake['inputs'][1]['sha256'], 'source_translation_database': intake['database'], 'source_translation_database_sha256': intake['database_sha256'], 'font': {'family': 'Vinculum Sans MN', 'derived_from': '霞鹜晰黑 MN v1.003', 'scale_x': SCALE_X, 'scale_y': SCALE_Y, 'source_cmap_characters': len(TTFont(SOURCE_FONT).getBestCmap()), 'full_source_cmap_preserved': True, 'glyph_outline_effects_px_at_32px': {key: value[1] for key, value in FONT_NAMES.items()}, 'font_sizes_and_unity_text_styles_preserved': True, 'approved_preview': str(PREVIEW_DIR / 'NewRodin与霞鹜晰黑_十字四字重对比_v3.png'), 'font_files': font_reports}, 'scenario': {'files': len(scenario_outputs), 'records': sum((len(parse_csr(data)[0]) for data in scenario_outputs.values())), 'wrap_statistics': dict(wrap_counts), 'layout_overrides': wrap_rows}, 'metadata': metadata_entry_audit, 'updated_prefab_bundles': bundle_reports, 'payload': manifest_entries}
    (BUILD / 'build_manifest.json').write_text(json.dumps(build_manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (DURABLE / '换行与语义审校.json').write_text(json.dumps({'width_limit_px': BOX_WIDTH, 'font_size_px': DIALOGUE_SIZE, 'font_metric_source': str(SOURCE_FONT), 'source_line_count_unit': 'CSR text field explicit U+0001 soft-break marker + one visible line', 'indent_rule': 'preserve source U+3000 continuation indent; added width-only wraps on a single-line source use no indent', 'flattened_text_preserved': True, 'punctuation_preferred': True, 'no_line_breaks_added_to_single-line_sources_under_width': True, 'wrap_rows': wrap_rows, 'statistics': dict(wrap_counts)}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (DURABLE / '界面补译审计.json').write_text(json.dumps({'bundles': bundle_reports, 'native_metadata': metadata_audit, 'runtime_tested': False}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return (baseline_entries, build_manifest, bundle_reports, metadata_audit, wrap_counts, wrap_rows)
JIEBA = None
ADVANCES = None

def main():
    global JIEBA, ADVANCES
    intake = read_intake()
    JIEBA = load_jieba()
    baseline_meta = read_metadata(zipfile.ZipFile(intake['baseline']).read(METADATA_PATH))
    source_meta = read_metadata((WORK / 'unpacked/romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes())
    required = metadata_visible_text(baseline_meta['literals']) + metadata_visible_text(source_meta['literals'])
    baseline_zip = zipfile.ZipFile(intake['baseline'], 'r')
    for path in japanese_csr_files():
        source_records = parse_csr(path.read_bytes())[0]
        baseline_records = parse_csr(baseline_zip.read(CSR_PREFIX + path.name))[0]
        required += ''.join((record['text'] for record in (*source_records, *baseline_records) if 'text' in record))
    required = required.replace('\x01', '').replace('\x00', '')
    ADVANCES = make_width_table(SOURCE_FONT, required)
    result = create_release(intake)
    payload, manifest, bundle_reports, metadata_audit, wrap_counts, wrap_rows = result
    payload['licenses/IPA_Font_License_1.0.md'] = (SOURCE_FONT.parent / 'LICENSE.md').read_bytes()
    payload['licenses/IPA_Font_License_1.0_Chinese_Translation.md'] = (SOURCE_FONT.parent / 'LICENSE_CHT.md').read_bytes()
    for weight in FONT_NAMES:
        payload[f'fonts/VinculumSansMN-{weight}.ttf'] = (BUILD / f'VinculumSansMN-{weight}.ttf').read_bytes()
    restore_tool = WORK / 'restore_original_font.py'
    if not restore_tool.is_file():
        raise FileNotFoundError('font-license restoration tool is missing')
    payload['tools/restore_original_font.py'] = restore_tool.read_bytes()
    payload['README_安装与说明.txt'] = _ptp_config.value('text_data_5b98a429bb').encode('utf-8')
    payload['FONT_MODIFICATIONS.txt'] = _ptp_config.value('text_data_56b868b7fa').encode('utf-8')
    manifest['payload'] = [{'path': path, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()} for path, content in sorted(payload.items())]
    (BUILD / 'build_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    checksums = []
    for path, content in sorted(payload.items()):
        if path == 'SHA256SUMS.txt':
            continue
        checksums.append(f'{hashlib.sha256(content).hexdigest()}  {path}')
    payload['SHA256SUMS.txt'] = ('\n'.join(checksums) + '\n').encode('utf-8')
    zip_path = BUILD / RELEASE_NAME
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path, content in sorted(payload.items()):
            zf.writestr(path, content)
    with zipfile.ZipFile(zip_path, 'r') as check_zip:
        names = [item.filename for item in check_zip.infolist()]
        if len(names) != len(set(names)):
            raise ValueError('candidate ZIP contains duplicate members')
        if check_zip.testzip() is not None:
            raise ValueError('candidate ZIP CRC check failed')
        if set(names) != set(payload):
            raise ValueError('candidate ZIP membership mismatch')
        for path, expected in payload.items():
            actual = check_zip.read(path)
            if hashlib.sha256(actual).digest() != hashlib.sha256(expected).digest():
                raise ValueError(f'candidate ZIP readback hash mismatch: {path}')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    release_path = OUTPUT / RELEASE_NAME
    if release_path.exists():
        raise FileExistsError(f'refusing to overwrite an existing release: {release_path}')
    shutil.copyfile(zip_path, release_path)
    if sha(release_path) != sha(zip_path):
        raise ValueError('delivered ZIP differs from the verified candidate')
    zip_report = {'path': str(release_path), 'candidate_path': str(zip_path), 'bytes': zip_path.stat().st_size, 'sha256': sha(zip_path), 'members': len(payload), 'payload_files': len(payload) - 1, 'runtime_tested': False}
    (DURABLE / '候选补丁摘要.json').write_text(json.dumps({'release': zip_report, 'manifest': manifest, 'metadata_audit': metadata_audit, 'wrap_statistics': dict(wrap_counts), 'changed_layout_records': len(wrap_rows), 'bundle_reports': bundle_reports}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(zip_report, ensure_ascii=False, indent=2))
    print(json.dumps(dict(wrap_counts), ensure_ascii=False, indent=2))
    print('metadata updates:', len(metadata_audit))
    print('bundle updates:', [(r['bundle'], r['modified_objects'], len(r['text_updates'])) for r in bundle_reports])
if __name__ == '__main__':
    main()

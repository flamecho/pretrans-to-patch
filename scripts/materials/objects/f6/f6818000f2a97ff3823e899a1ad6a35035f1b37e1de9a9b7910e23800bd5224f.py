"""Build and independently verify a translated Malie PC EXEC resource."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import ctypes as C
import ctypes.wintypes as W
import hashlib
import json
import re
import struct
import sys
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
REPORT = next(ROOT.rglob('full-patch-font-verification.json')).parent
sys.path.insert(0, _ptp_config.value('input_b2120fe9ea'))
import mysteria_pc_text as P
from intake_grimmdc import progress, save
FONT = WORK / 'patch-payload/fonts/GrimmDC-SourceHanSansSC-Regular.otf'
FACE = 'GrimmDC Source Han Sans SC'
FONT_PRIVATE = 16
FONT_SIZE = 20
MACRO_MARKER = '\ue000'
RUBY_MARKERS = [chr(57600 + i) for i in range(16)]
RUBY_BASES = {6317: ['风压之墙'], 6875: ['魔法书'], 7117: ['火焰之剑'], 7753: ['3号'], 7893: ['三号']}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text('utf8').splitlines()]

class GdiMeasure:

    def __init__(self, font_path, face, size):
        self.gdi = C.WinDLL('gdi32', use_last_error=True)
        self.user = C.WinDLL('user32', use_last_error=True)
        self.add = self._bind(self.gdi, 'AddFontResourceExW', C.c_int, [W.LPCWSTR, W.DWORD, C.c_void_p])
        self.remove = self._bind(self.gdi, 'RemoveFontResourceExW', C.c_int, [W.LPCWSTR, W.DWORD, C.c_void_p])
        self.create_dc = self._bind(self.gdi, 'CreateCompatibleDC', C.c_void_p, [C.c_void_p])
        self.delete_dc = self._bind(self.gdi, 'DeleteDC', C.c_int, [C.c_void_p])
        self.create_font = self._bind(self.gdi, 'CreateFontIndirectW', C.c_void_p, [C.c_void_p])
        self.delete_object = self._bind(self.gdi, 'DeleteObject', C.c_int, [C.c_void_p])
        self.select_object = self._bind(self.gdi, 'SelectObject', C.c_void_p, [C.c_void_p, C.c_void_p])
        self.get_metrics = self._bind(self.gdi, 'GetTextMetricsW', C.c_int, [C.c_void_p, C.c_void_p])
        self.get_extent = self._bind(self.gdi, 'GetTextExtentPoint32W', C.c_int, [C.c_void_p, W.LPCWSTR, C.c_int, C.c_void_p])
        self.get_face = self._bind(self.gdi, 'GetTextFaceW', C.c_int, [C.c_void_p, C.c_int, W.LPWSTR])
        assert self.add(str(font_path), FONT_PRIVATE, None) > 0
        self.font_path = str(font_path)
        self.dc = self.create_dc(None)
        assert self.dc
        logfont = struct.pack('<5i8B', -size, 0, 0, 0, 400, 0, 0, 0, 128, 0, 0, 3, 0) + face.encode('utf-16-le').ljust(64, b'\x00')
        self.font = self.create_font(C.create_string_buffer(logfont))
        assert self.font
        self.old_font = self.select_object(self.dc, self.font)
        self.metrics = self._metrics()
        selected = C.create_unicode_buffer(128)
        assert self.get_face(self.dc, 128, selected)
        self.selected_face = selected.value
        assert self.selected_face == face, self.selected_face

    @staticmethod
    def _bind(dll, name, restype, argtypes):
        fn = getattr(dll, name)
        fn.restype = restype
        fn.argtypes = argtypes
        return fn

    def _metrics(self):

        class TextMetric(C.Structure):
            _fields_ = [('height', W.LONG), ('ascent', W.LONG), ('descent', W.LONG), ('internal_leading', W.LONG), ('external_leading', W.LONG), ('average_width', W.LONG), ('maximum_width', W.LONG), ('weight', W.LONG), ('overhang', W.LONG), ('digitized_x', W.LONG), ('digitized_y', W.LONG), ('first_char', W.WCHAR), ('last_char', W.WCHAR), ('default_char', W.WCHAR), ('break_char', W.WCHAR), ('italic', C.c_ubyte), ('underlined', C.c_ubyte), ('struck_out', C.c_ubyte), ('pitch_family', C.c_ubyte), ('charset', C.c_ubyte)]
        value = TextMetric()
        assert self.get_metrics(self.dc, C.byref(value))
        return {name: getattr(value, name) for name in ('height', 'ascent', 'descent', 'internal_leading', 'external_leading', 'average_width', 'maximum_width')}

    @lru_cache(maxsize=16384)
    def width(self, text):
        if not text:
            return 0
        size = C.create_unicode_buffer(text)
        result = C.create_string_buffer(8)
        assert self.get_extent(self.dc, size, len(text), result)
        return struct.unpack('<i', result.raw[:4])[0]

    def close(self):
        self.select_object(self.dc, self.old_font)
        self.delete_object(self.font)
        self.delete_dc(self.dc)
        assert self.remove(self.font_path, FONT_PRIVATE, None)

def display_text(text, ruby_display):
    text = text.replace(MACRO_MARKER, '亨利艾塔')
    for marker, phrase in ruby_display.items():
        text = text.replace(marker, phrase)
    return text

def split_clusters(text):
    clusters = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == MACRO_MARKER or ch in RUBY_MARKERS:
            clusters.append(ch)
            i += 1
            continue
        if ch == '…':
            take = 2 if i + 1 < len(text) and text[i + 1] == ch else 1
            clusters.append(text[i:i + take])
            i += take
            continue
        if ch in '—–':
            clusters.append(ch)
            i += 1
            continue
        if ch.isascii() and (ch.isalnum() or ch in '._%+-'):
            j = i + 1
            while j < len(text) and text[j].isascii() and (text[j].isalnum() or text[j] in '._%+-'):
                j += 1
            clusters.append(text[i:j])
            i = j
            continue
        if clusters and (768 <= ord(ch) <= 879 or 65024 <= ord(ch) <= 65039):
            clusters[-1] += ch
        else:
            clusters.append(ch)
        i += 1
    return clusters
OPENERS = set('「『（([{《【“‘')
CLOSERS = set('」』）)]》】”’。，、；：！？!?.,;:%')
STRONG_BREAKS = set('。！？!?；：')
MEDIUM_BREAKS = set('，,、')
CLAUSE_STARTS = ('但是', '不过', '可是', '然而', '所以', '因此', '如果', '要是', '即使', '虽然', '接着', '然后', '于是', '至于', '只不过', '与此同时', '反而')

def wrap_text(text, width_limit, line_limit, meter, ruby_display):
    clusters = split_clusters(text)
    if not clusters:
        return (text, {'lines': 0, 'line_widths': []})

    def shown(value):
        return display_text(value, ruby_display)

    def width(value):
        return meter.width(shown(value))
    lines = []
    widths = []
    start = 0
    while start < len(clusters):
        end = start
        current = []
        while end < len(clusters):
            trial = current + [clusters[end]]
            if width(''.join(trial)) > width_limit:
                break
            current = trial
            end += 1
        if end == start:
            raise AssertionError(('single cluster wider than frame', clusters[start], width_limit))
        if end == len(clusters):
            line = ''.join(clusters[start:end])
            lines.append(line)
            widths.append(width(line))
            break
        possible = []
        for boundary in range(start + 1, end + 1):
            left = clusters[boundary - 1]
            right = clusters[boundary] if boundary < len(clusters) else ''
            if right and right[0] in CLOSERS:
                continue
            if left[-1] in OPENERS:
                continue
            left_width = width(''.join(clusters[start:boundary]))
            if left_width == 0:
                continue
            end_char = left[-1]
            if end_char in STRONG_BREAKS:
                possible.append((3, boundary, left_width))
            elif end_char in MEDIUM_BREAKS:
                possible.append((2, boundary, left_width))
            elif end_char in '…—–':
                possible.append((1, boundary, left_width))
            elif left[-1].isspace():
                possible.append((0, boundary, left_width))
        chosen = None
        for priority in (3, 2, 1, 0):
            candidates = [row for row in possible if row[0] == priority]
            if candidates:
                chosen = max(candidates, key=lambda row: row[1])[1]
                break
        if chosen is None:
            joined = ''.join(clusters[start:end])
            positions = []
            for connector in CLAUSE_STARTS:
                pos = joined.find(connector)
                while pos > 0:
                    prefix = joined[:pos]
                    prefix_clusters = split_clusters(prefix)
                    boundary = start + len(prefix_clusters)
                    if boundary <= end and width(prefix) >= width_limit * 0.4:
                        positions.append(boundary)
                    pos = joined.find(connector, pos + 1)
            if positions:
                chosen = max(positions)
            else:
                chosen = end
                while chosen > start + 1 and (clusters[chosen - 1][-1] in OPENERS or (chosen < len(clusters) and clusters[chosen][0] in CLOSERS)):
                    chosen -= 1
        line = ''.join(clusters[start:chosen])
        if not line:
            raise AssertionError(('empty wrapped line', start, chosen, clusters))
        exact_width = width(line)
        if exact_width > width_limit:
            raise AssertionError(('wrapped line exceeds frame width', exact_width, width_limit, line))
        lines.append(line)
        widths.append(exact_width)
        start = chosen
    assert ''.join(lines) == text
    assert len(lines) <= line_limit, (len(lines), line_limit, text)
    return ('\n'.join(lines), {'lines': len(lines), 'line_widths': widths})

def marker_body(index, raw, target, controls):
    target = target.replace('\r\n', '').replace('\r', '').replace('\n', '')
    macros = [row['literal'] for row in controls if row['subcode'] == 12]
    assert target.count('亨利艾塔') == len(macros), (index, target.count('亨利艾塔'), len(macros))
    ruby_controls = [row for row in controls if row['subcode'] == 1]
    ruby_phrases = RUBY_BASES.get(index, [])
    assert len(ruby_controls) == len(ruby_phrases), (index, len(ruby_controls), ruby_phrases)
    replacements = []
    cursor = 0
    for _ in macros:
        pos = target.find('亨利艾塔', cursor)
        assert pos >= 0, (index, 'dynamic name macro target missing')
        replacements.append((pos, pos + len('亨利艾塔'), MACRO_MARKER, '\x07\x0c1\x00'))
        cursor = pos + len('亨利艾塔')
    cursor = 0
    ruby_display = {}
    ruby_payload = {}
    for i, phrase in enumerate(ruby_phrases):
        marker = RUBY_MARKERS[i]
        pos = target.find(phrase, cursor)
        assert pos >= 0, (index, 'ruby base missing from translation', phrase, target)
        replacements.append((pos, pos + len(phrase), marker, f'\x07\x01{phrase}\n\x00'))
        ruby_display[marker] = phrase
        ruby_payload[marker] = f'\x07\x01{phrase}\n\x00'
        cursor = pos + len(phrase)
    for start, end, marker, encoded in sorted(replacements, reverse=True):
        target = target[:start] + marker + target[end:]
    return (target, ruby_display, ruby_payload)

def message_controls(raw):
    found = []
    i = 0
    while i < len(raw):
        if raw[i] != '\x07':
            i += 1
            continue
        start = i
        assert i + 1 < len(raw)
        subcode = ord(raw[i + 1])
        i += 2
        if subcode in (1, 8, 12):
            end = raw.find('\x00', i)
            assert end >= 0, (repr(raw), start, subcode)
            i = end + 1
        else:
            assert subcode in (6, 9), (repr(raw), start, subcode)
        found.append((subcode, raw[start:i]))
    return found

def serialize_exec(original, parsed, messages, vm_data, vm_code):
    strings = bytearray()
    new_indices = []
    old_indices = parsed['indices']
    old_pool = parsed['strings']
    for index, (offset, size) in enumerate(old_indices):
        if index in messages:
            raw_text = messages[index]
        else:
            raw_text = old_pool[offset:offset + size].decode('utf-16-le')
        encoded = raw_text.encode('utf-16-le')
        new_offset = len(strings)
        strings.extend(encoded)
        new_indices.append((new_offset, len(encoded)))
        if index + 1 < len(old_indices):
            next_offset = old_indices[index + 1][0]
            gap = old_pool[offset + size:next_offset]
            assert not any(gap), (index, offset, size, next_offset, gap.hex())
            strings.extend(gap)
        else:
            tail = old_pool[offset + size:]
            assert not any(tail), (index, 'nonzero trailing string pool data')
            strings.extend(tail)
    index_blob = b''.join((struct.pack('<II', *row) for row in new_indices))
    prefix_end = parsed['vm_data_offset'] - 4
    prefix = original[:prefix_end]
    out = bytearray(prefix)
    out.extend(struct.pack('<I', len(vm_data)))
    out.extend(vm_data)
    out.extend(struct.pack('<I', len(vm_code)))
    out.extend(vm_code)
    out.extend(struct.pack('<I', len(new_indices)))
    out.extend(index_blob)
    out.extend(struct.pack('<I', len(strings)))
    out.extend(strings)
    return (bytes(out), new_indices, bytes(strings))

def trace_visible_pushes(parsed):
    """Return VM-data offsets and the exact string-push instruction PCs used for visible args."""
    funcs = {row[1]: row for row in parsed['functions']}
    code = parsed['vm_code']
    stack = []
    bounds = sorted({row[3] for row in parsed['functions'] if row[3]}) + [len(code)]
    argcounts = {}
    for name, fid, res, start in parsed['functions']:
        if not start:
            continue
        stop = next((offset for offset in bounds if offset > start))
        returns = [arg // 4 for pc, op, arg, size in P.instructions(code[start:stop]) if op == 51]
        if returns:
            argcounts[fid] = returns[-1]
    function_at = {row[3]: row[0] for row in parsed['functions'] if row[3]}
    visible = defaultdict(set)
    function = ''
    for pc, op, arg, size in P.instructions(code):
        if pc in function_at:
            function = function_at[pc]
            stack.clear()
        if op in (8, 13, 17):
            stack.append(('int', arg, pc))
        elif op == 15:
            stack.append(('int', 0, pc))
        elif op in (9, 10, 12):
            stack.append(('str', arg, pc))
        elif op == 6:
            if stack:
                stack[-1] = ('unknown', stack[-1][1], stack[-1][2])
        elif op in (7, 14):
            if stack:
                stack.pop()
        elif op in (20, 21, 22, 23, 24, 25, 26, 27, 30, 31, 33, 34, 35, 36, 37, 38, 39, 40):
            if len(stack) >= 2:
                b = stack.pop()
                a = stack.pop()
                operations = {20: lambda: a[1] + b[1], 21: lambda: a[1] - b[1], 22: lambda: a[1] * b[1], 26: lambda: a[1] | b[1], 25: lambda: a[1] & b[1], 27: lambda: a[1] ^ b[1], 39: lambda: a[1] << b[1], 40: lambda: a[1] >> b[1]}
                if a[0] == b[0] == 'int' and op in operations:
                    stack.append(('int', operations[op]() & 4294967295, pc))
                else:
                    stack.append(('unknown', None, pc))
        if op in (3, 4, 45):
            assert arg in funcs, (pc, arg)
            name, fid, res, offset = funcs[arg]
            argc = code[pc + size - 1] if op in (3, 4) else argcounts.get(arg, 0)
            args = stack[-argc:] if argc else []
            if name == 'MALIE_NAME':
                for kind, value, source_pc in args:
                    if kind == 'str':
                        visible[value].add(source_pc)
            elif name == 'tag':
                for kind, value, source_pc in args:
                    if kind == 'str' and '<chapter name=' in P.vm_string(parsed, value):
                        visible[value].add(source_pc)
            elif name == 'FrameLayer_SendMessage' and function == 'maliescenario':
                if len(args) >= 3 and args[2][:2] == ('int', 116) and (args[0][0] == 'str'):
                    visible[args[0][1]].add(args[0][2])
            if argc and len(stack) >= argc:
                del stack[-argc:]
            stack.append(('unknown', None, pc))
        if op in (50, 51):
            stack.clear()
    return visible

def patch_vm_data(parsed, vm_rows, push_trace):
    old_data = parsed['vm_data']
    new_data = bytearray(old_data)
    code = bytearray(parsed['vm_code'])
    instruction_by_pc = {pc: (op, arg, size) for pc, op, arg, size in P.instructions(code)}
    full_refs = defaultdict(set)
    for pc, op, arg, size in P.instructions(code):
        if op in (9, 10, 12):
            full_refs[arg].add(pc)
    updates = []
    unresolved = []
    for row in vm_rows:
        old_offset = row['offset']
        source = P.vm_string(parsed, old_offset)
        target = row['translation_candidate']
        if 'chapter_title' in row['role']:
            chapter = re.fullmatch('(<chapter name=)([\'\\"])(.*?)(\\2>)', source)
            assert chapter and chapter.group(3) == row['original_vm_string'], (old_offset, source, row['original_vm_string'])
            target = chapter.group(1) + chapter.group(2) + target + chapter.group(4)
        target_bytes = target.encode('utf-16-le')
        old_bytes = source.encode('utf-16-le')
        if old_offset in push_trace:
            visible_refs = set(push_trace[old_offset])
        elif row['role'] == 'unclassified_visible_vm_literal':
            visible_refs = set(full_refs[old_offset])
        else:
            unresolved.append({'offset': old_offset, 'reason': 'no display argument reference'})
            continue
        if not visible_refs or not visible_refs <= full_refs[old_offset]:
            unresolved.append({'offset': old_offset, 'reason': 'display reference trace mismatch', 'display': sorted(visible_refs), 'all': sorted(full_refs[old_offset])})
            continue
        if len(target_bytes) <= len(old_bytes) and full_refs[old_offset] == visible_refs:
            new_data[old_offset:old_offset + len(target_bytes)] = target_bytes
            terminator = old_offset + len(target_bytes)
            new_data[terminator:terminator + 2] = b'\x00\x00'
            new_offset = old_offset
            method = 'same-offset-in-place' if len(target_bytes) == len(old_bytes) else 'shorter-in-place-with-early-terminator'
        else:
            positions = [instruction_by_pc[pc] for pc in visible_refs]
            widths = {op for op, arg, size in positions}
            if not widths <= {12}:
                unresolved.append({'offset': old_offset, 'reason': 'relocation exceeds narrow VM operand', 'opcodes': sorted(widths), 'target_chars': len(target)})
                continue
            if len(new_data) % 2:
                new_data.extend(b'\x00')
            new_offset = len(new_data)
            new_data.extend(target_bytes + b'\x00\x00')
            for pc in visible_refs:
                struct.pack_into('<I', code, pc + 1, new_offset)
            method = 'append-and-retarget-visible-pushes'
        updates.append({'old_offset': old_offset, 'new_offset': new_offset, 'source': source, 'translation': target, 'visible_reference_pcs': sorted(visible_refs), 'method': method, 'visible_reference_count': len(visible_refs), 'non_display_reference_count': len(full_refs[old_offset] - visible_refs)})
    if unresolved:
        save(REPORT / 'vm-patch-unresolved.json', unresolved)
        raise AssertionError(f'{len(unresolved)} VM string offsets could not be patched safely')
    return (bytes(new_data), bytes(code), updates)

def main():
    original = (WORK / 'original-full-exec.dat').read_bytes()
    assert digest(original) == 'b96088172d0903ba91a4011d3e559adf49e196a12cfc4ef6a99132af7f175a78'
    parsed = P.parse_exec(original)
    message_rows = read_jsonl(WORK / 'native-message-records.jsonl')
    story = {row['index']: row for row in read_jsonl(WORK / 'story-translations-frozen.jsonl')}
    correction_path = WORK / 'story-translation-corrections.jsonl'
    story_corrections = {row['index']: row for row in read_jsonl(correction_path)} if correction_path.exists() else {}
    notices = {row['index']: row for row in read_jsonl(WORK / 'notice-translation-candidates.jsonl')}
    vm_rows = read_jsonl(WORK / 'vm-surface-translations-frozen.jsonl')
    vm_correction_path = WORK / 'vm-translation-corrections.jsonl'
    vm_corrections = {row['offset']: row for row in read_jsonl(vm_correction_path)} if vm_correction_path.exists() else {}
    for row in vm_rows:
        correction = vm_corrections.get(row['offset'])
        if correction:
            row['translation_candidate'] = correction['translation_candidate']
    meter = GdiMeasure(FONT, FACE, FONT_SIZE)
    ruby_display_all = {}
    message_payloads = {}
    expected_bodies = {}
    layout_counts = Counter()
    layout_widths = defaultdict(int)
    layout_lines = defaultdict(int)
    try:
        line_pitch = meter.metrics['height'] + meter.metrics['external_leading']
        assert line_pitch == 20, meter.metrics
        for row in message_rows:
            index = row['index']
            candidate = story.get(index)
            if candidate and candidate.get('category') == 'story':
                if 'translation_candidate_body' not in candidate:
                    assert row['raw'] == '\x07\x06', (index, ascii(row['raw']))
                    message_payloads[index] = row['raw']
                    expected_bodies[index] = ''
                    layout_counts['empty_placeholder_messages_preserved'] += 1
                    continue
                correction = story_corrections.get(index)
                target = correction['translation_candidate_body'] if correction else candidate['translation_candidate_body']
            else:
                notice = notices.get(index)
                if not notice:
                    raise AssertionError(('missing message translation', index, row['category']))
                target = notice['translation_candidate']
            controls = row['controls']
            body, ruby_display, ruby_payload = marker_body(index, row['raw'], target, controls)
            ruby_display_all[index] = ruby_display
            width_limit, height = (593, 85) if row['frame_visible'] else (837, 509)
            line_limit = height // line_pitch
            try:
                wrapped, audit = wrap_text(body, width_limit, line_limit, meter, ruby_display)
            except AssertionError as error:
                raise AssertionError((index, row['category'], ascii(target), error.args)) from error
            layout_counts['messages_with_soft_wraps'] += int(audit['lines'] > 1)
            layout_counts['soft_breaks'] += max(0, audit['lines'] - 1)
            layout_counts['max_visual_lines'] = max(layout_counts['max_visual_lines'], audit['lines'])
            layout_counts['visual_lines'] += audit['lines']
            frame = 'normal' if row['frame_visible'] else 'novel'
            layout_lines[frame] = max(layout_lines[frame], audit['lines'])
            layout_widths[frame] = max(layout_widths[frame], max(audit['line_widths'], default=0))
            replacements = []
            marker_index = 0
            for token, control in ((MACRO_MARKER, '\x07\x0c1\x00'), *[(marker, payload) for marker, payload in ruby_payload.items()]):
                count = wrapped.count(token)
                replacements.append((token, control, count))
            raw_body = wrapped
            for token, control, count in replacements:
                if count:
                    raw_body = raw_body.replace(token, control)
            voice = ''.join((control['literal'] for control in controls if control['subcode'] == 8))
            suffix = ''.join((control['literal'] for control in controls if control['subcode'] in (9, 6)))
            assert row['raw'].startswith(voice), (index, 'voice control not at source start')
            assert row['raw'].endswith(suffix), (index, 'click/page controls not at source end')
            rebuilt = voice + raw_body + suffix
            expected_bodies[index] = display_text(wrapped, ruby_display).replace('\n', '')
            old_codes = Counter((control['subcode'] for control in controls))
            new_codes = Counter((sub for sub, literal in message_controls(rebuilt)))
            assert old_codes == new_codes, (index, old_codes, new_codes)
            assert rebuilt.count('\x07\x0c1\x00') == sum((control['subcode'] == 12 for control in controls)), index
            message_payloads[index] = rebuilt
    finally:
        meter.close()
    vm_trace = trace_visible_pushes(parsed)
    new_vm_data, new_vm_code, vm_updates = patch_vm_data(parsed, vm_rows, vm_trace)
    translated, new_indices, new_strings = serialize_exec(original, parsed, message_payloads, new_vm_data, new_vm_code)
    result = P.parse_exec(translated)
    assert len(result['indices']) == len(parsed['indices']) == 26086
    assert result['vm_data'] == new_vm_data and result['vm_code'] == new_vm_code
    assert result['functions'] == parsed['functions'] and result['labels'] == parsed['labels']
    decoded_rows = []
    for index, row in enumerate(message_rows):
        off, size = result['indices'][index]
        raw = result['strings'][off:off + size].decode('utf-16-le')
        body, stats = P.decode(raw, '亨利艾塔')
        expected_body = expected_bodies[index]
        assert body == expected_body, (index, ascii(body), ascii(expected_body))
        decoded_rows.append({'index': index, 'body': body, 'controls': stats})
    instructions = {pc: (op, arg, size) for pc, op, arg, size in P.instructions(result['vm_code'])}
    for updated in vm_updates:
        assert P.vm_string(result, updated['new_offset']) == updated['translation'], updated
        for pc in updated['visible_reference_pcs']:
            assert instructions[pc][1] == updated['new_offset'], (updated, pc, instructions[pc])
    output = WORK / 'patch-payload/main_script/translated-full-exec.dat'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(translated)
    vm_updates_by_offset = {row['old_offset']: row for row in vm_updates}
    vm_info = [{'offset': row['offset'], 'source': vm_updates_by_offset[row['offset']]['source'], 'translation_candidate': row['translation_candidate'], 'patched_vm_string': vm_updates_by_offset[row['offset']]['translation'], 'role': row['role']} for row in vm_rows]
    (WORK / 'patch-payload/main_script/vm-translations.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in vm_info)), encoding='utf8')
    save(REPORT / 'translated-full-exec-build.json', {'source_sha256': digest(original), 'output_sha256': digest(translated), 'source_bytes': len(original), 'output_bytes': len(translated), 'message_count': len(message_payloads), 'vm_translation_count': len(vm_rows), 'story_translation_corrections': list(story_corrections.values()), 'vm_translation_corrections': list(vm_corrections.values()), 'vm_data_bytes_before': len(parsed['vm_data']), 'vm_data_bytes_after': len(new_vm_data), 'vm_code_bytes_before': len(parsed['vm_code']), 'vm_code_bytes_after': len(new_vm_code), 'vm_string_updates': vm_updates, 'layout': {'font_face': FACE, 'font_weight': 400, 'font_size': FONT_SIZE, 'gdi_metrics': meter.metrics if False else {'height': line_pitch, 'external_leading': 0}, 'normal_frame': {'width': 593, 'height': 85, 'max_lines': 85 // line_pitch, 'max_observed_lines': layout_lines['normal'], 'max_observed_width': layout_widths['normal']}, 'novel_frame': {'width': 837, 'height': 509, 'max_lines': 509 // line_pitch, 'max_observed_lines': layout_lines['novel'], 'max_observed_width': layout_widths['novel']}, 'wrapped_messages': layout_counts['messages_with_soft_wraps'], 'soft_breaks': layout_counts['soft_breaks'], 'visual_lines': layout_counts['visual_lines'], 'flattened_text_verified': True, 'controls_and_name_macros_verified': True}, 'functions_unchanged': True, 'labels_unchanged': True, 'runtime_tested': False, 'game_launched': False})
    progress(f'已在隔离副本中重建主脚本：{len(message_payloads)}条正文/通知消息和{len(vm_rows)}处名札、选项、章节及运行字符串；动态姓名与点击边界经回读校验，依据593×85/837×509框和GDI 20px度量添加软换行。尚未封装补丁。')
    print(json.dumps({'output': str(output), 'source_bytes': len(original), 'output_bytes': len(translated), 'sha256': digest(translated), 'messages': len(message_payloads), 'vm_translations': len(vm_rows), 'layout': dict(layout_counts), 'frame_max_lines': dict(layout_lines), 'frame_max_widths': dict(layout_widths)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

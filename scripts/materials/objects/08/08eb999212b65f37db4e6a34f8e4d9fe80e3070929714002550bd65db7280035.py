"""Replay Beasts layout with the packaged ARM64 text setter and its original glyph routines."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
import math
import re
import struct
import zipfile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_S0, UC_ARM64_REG_S1, UC_ARM64_REG_S9, UC_ARM64_REG_S2, UC_ARM64_REG_S10, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X19, UC_ARM64_REG_X29
from beasts_variants import FULL, NICK
from build_beasts_wrap import ARCHIVE, BASE, BODY, BODY_ANCHOR, BODY_DRAW, BUILD_ID, LOG, LOG_DRAW, MARK_START, MARK_CONTINUE, NOVEL, OUT, PREVIOUS, WORK, read
from build_ghp_native_wrap import CLOSE, OPEN
from ghp_native_renderer import Renderer
from repair_beasts_display import save, sha
from bws_ffu_font import read_uf
STUB_ADDRESSES = {1114896: 1203520, 1115008: 1203632, 2276320: 2441632, 2276208: 2441520, 2276224: 2441536, 2276368: 2441664, 2276192: 2441504, 2276352: 2441680, 2276336: 2441648, 2276304: 2441616, 2276288: 2441600, 2277584: 2441728, 1334768: 1432720}
GEOMETRY_REFERENCE = WORK / 'repair_v0.2.2'

class BeastsRenderer(Renderer):
    widget_padding = 2368

    def __init__(self, image, fonts):
        self.cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.cpu.mem_map(0, len(image) + 65535 & ~65535)
        self.cpu.mem_write(0, image)
        module, = struct.unpack_from('<I', image, 4)
        dynamic = module + struct.unpack_from('<i', image, module + 4)[0]
        tags = {}
        for tag, value in struct.iter_unpack('<QQ', image[dynamic:dynamic + 384]):
            if not tag:
                break
            tags[tag] = value
        for addr, kind, addend in struct.iter_unpack('<QQq', image[tags[7]:tags[7] + tags[8]]):
            if kind == 1027 and addr + 8 <= len(image):
                self.cpu.mem_write(addr, struct.pack('<Q', addend))
        self.arena = 1342177280
        self.cpu.mem_map(self.arena, 4194304)
        self.source = self.arena
        self.object = self.arena + 65536
        self.manager = self.arena + 131072
        self.widget = self.arena + 1114112
        self.stop = self.arena + 4190208
        self.stack = self.arena + 4186112
        self.heap_start = self.arena + 1310720
        self.heap = self.heap_start
        self.allocations = 0
        for address, handler in STUB_ADDRESSES.items():

            def stub(cpu, pc, size, userdata, handler=handler):
                super(BeastsRenderer, self).stub(cpu, handler, size, userdata)
            self.cpu.hook_add(UC_HOOK_CODE, stub, begin=address, end=address)
        self.fonts = {}
        for index, blob in enumerate(fonts):
            raw = 1610612736 + index * 268435456
            self.cpu.mem_map(raw, len(blob) + 65535 & ~65535)
            self.cpu.mem_write(raw, blob)
            state = self.arena + 196608 + index * 262144
            assert self.invoke(1331536, [state, raw]) == 0
            self.cpu.mem_write(self.manager + index * 56, struct.pack('<I', 1))
            self.cpu.mem_write(self.manager + index * 56 + 16, struct.pack('<Q', state))
            self.fonts[index] = read_uf(blob)
        self.invoke(1017216, [self.manager])

def patched_image(original, payload, proof):
    assert proof['build_id'] == BUILD_ID
    assert sha(original) == proof['original_sha256'] and sha(payload) == proof['ips_sha256']
    assert payload.startswith(b'PATCH') and payload.endswith(b'EOF')
    result = bytearray(original)
    offset, last = (5, 0)
    while offset < len(payload) - 3:
        start = int.from_bytes(payload[offset:offset + 3], 'big') - 256
        length = int.from_bytes(payload[offset + 3:offset + 5], 'big')
        offset += 5
        assert last <= start and start + length <= len(result) and (length > 0)
        result[start:start + length] = payload[offset:offset + length]
        offset += length
        last = start + length
    assert offset == len(payload) - 3 and sha(result) == proof['patched_sha256']
    return bytes(result)

def archive_image(original, proof):
    ips, = (name for name in proof['payloads'] if name.endswith('/' + BUILD_ID + '.ips'))
    with zipfile.ZipFile(proof['archive']) as package:
        return patched_image(original, package.read(ips), proof['native'])

def consume(renderer, text, **kw):
    try:
        return renderer.render(text, **kw)
    except Exception as error:
        raise RuntimeError(f'Native text fixture failed at {renderer.cpu.reg_read(UC_ARM64_REG_PC):#x}: {text!r}') from error

def plain(text):
    return re.sub('#[A-Za-z]+\\[[^\\]]*\\]|#n|[\\r\\n]', '', text)

def scene(rows):
    return next((row for row in rows if row['archive'] == 'STORY_01' and row['file'] == 'SCRIPT/800.DAT' and (row['versions'][0]['fields'][0] == 345604)))

def scalar(cpu, register):
    return struct.unpack('<f', struct.pack('<I', cpu.reg_read(register)))[0]

def enter_draw(renderer, site, x, y):
    cpu = renderer.cpu
    for register, value in ((UC_ARM64_REG_S0, x), (UC_ARM64_REG_S1, y)):
        cpu.reg_write(register, struct.unpack('<I', struct.pack('<f', value))[0])
    for register, value in ((UC_ARM64_REG_X0, renderer.object), (UC_ARM64_REG_SP, renderer.stack), (UC_ARM64_REG_LR, renderer.stop)):
        cpu.reg_write(register, value)
    cpu.emu_start(site, site + 4, count=100000)
    assert cpu.reg_read(UC_ARM64_REG_PC) == site + 4

def check_draw(original, current):
    draw_evidence = []
    for renderer in (original, current):
        captured = []

        def draw(cpu, address, size, userdata):
            captured.append((scalar(cpu, UC_ARM64_REG_S0), scalar(cpu, UC_ARM64_REG_S1)))
            cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))
        hook = renderer.cpu.hook_add(UC_HOOK_CODE, draw, begin=219632, end=219632)
        try:
            consume(renderer, MARK_START + '中文对白', call_site=BODY)
            bottom, = struct.unpack('<f', renderer.cpu.mem_read(renderer.object + 116, 4))
            for y in (410, 532 - bottom, 535 - bottom, 538 - bottom):
                enter_draw(renderer, BODY_DRAW, 168, y)
            consume(renderer, '未标记系统文本', call_site=BODY)
            enter_draw(renderer, BODY_DRAW, 168, 410)
        finally:
            renderer.cpu.hook_del(hook)
        draw_evidence.append(captured)
        assert len(captured) == 5 and all((x == 168 for x, _ in captured))
    assert [pos[1] for pos in draw_evidence[0]] == [418, 488, 488, 490, 410]
    assert [pos[1] for pos in draw_evidence[1]] == [418, 488, 488, 488, 410]
    return dict(body_before=draw_evidence[0], body_after=draw_evidence[1])

def nameplate_frames(renderer, label, font_index, font_size):
    cpu = renderer.cpu
    parent = renderer.widget + 4096
    origin_table = renderer.arena + 3932160
    origin_pointer, draw_gate = (3099016, 3027696)
    original_pointer = bytes(cpu.mem_read(origin_pointer, 8))
    original_gate = bytes(cpu.mem_read(draw_gate, 4))
    layout = consume(renderer, label, call_site=274924, font_index=font_index, font_size=font_size, spacing=-4)
    data = label.encode('utf-8')
    cpu.mem_write(parent + 36, struct.pack('<2f', 60, 310))
    cpu.mem_write(parent + 84, struct.pack('<f', 0.75))
    cpu.mem_write(parent + 128, struct.pack('<Q', renderer.widget))
    cpu.mem_write(origin_pointer, struct.pack('<Q', origin_table + 8))
    cpu.mem_write(origin_table, struct.pack('<2fQ', 5, 8, origin_table - 406176))
    cpu.mem_write(renderer.widget + 8, struct.pack('<Q', renderer.object))
    cpu.mem_write(renderer.widget + 72, data + b'\x00')
    cpu.mem_write(renderer.widget + 2140, struct.pack('<ihhhh', 28, -4, 0, 63, 25))
    names, panels = ([], [])

    def draw_name(cpu, address, size, userdata):
        assert cpu.reg_read(UC_ARM64_REG_X0) == renderer.object
        x, y = (scalar(cpu, UC_ARM64_REG_S0), scalar(cpu, UC_ARM64_REG_S1))
        assert (x, y) == struct.unpack('<2f', cpu.mem_read(renderer.widget + 2120, 8))
        opacity, = struct.unpack('<f', cpu.mem_read(cpu.reg_read(UC_ARM64_REG_SP), 4))
        names.append(dict(x=x, y=y, opacity=opacity, call_site=hex(cpu.reg_read(UC_ARM64_REG_LR) - 4)))
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

    def draw_panel(cpu, address, size, userdata):
        assert renderer.cstring(cpu.reg_read(UC_ARM64_REG_X1) + 72) == data
        panels.append(tuple((scalar(cpu, register) for register in (UC_ARM64_REG_S0, UC_ARM64_REG_S1, UC_ARM64_REG_S2))))
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))
    hooks = [cpu.hook_add(UC_HOOK_CODE, capture, begin=address, end=address) for address, capture in ((219632, draw_name), (272928, draw_panel))]
    frames = {}
    try:
        for phase, callback, command, gate, opacity, expected_site, expected_opacity in (('panel_only', 274512, 2, 0, 0.25, None, 0.1875), ('first_draw', 274512, 2, 1, 0.25, '0x43004', 0.046875), ('transition', 274512, 3, 1, 0.5, '0x43004', 0.1875), ('steady', 273424, 0, 1, 1.0, '0x42d08', 0.75), ('hidden', 273424, 0, 1, 0.0, None, None)):
            names.clear()
            panels.clear()
            cpu.mem_write(draw_gate, struct.pack('<I', gate))
            cpu.mem_write(renderer.widget + 2176, struct.pack('<f', opacity))
            renderer.invoke(callback, [parent, command])
            assert panels == ([] if expected_opacity is None else [(65, 318, expected_opacity)])
            if expected_site is None:
                assert not names
            else:
                name, = names
                assert name['y'] == 343 and name['opacity'] == expected_opacity and (name['call_site'] == expected_site)
                frames[phase] = name
        cpu.mem_write(renderer.widget + 8, bytes(8))
        names.clear()
        cpu.mem_write(renderer.widget + 2176, struct.pack('<f', 0.5))
        for callback, command in ((274512, 2), (273424, 0)):
            renderer.invoke(callback, [parent, command])
            assert not names
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
        cpu.mem_write(origin_pointer, original_pointer)
        cpu.mem_write(draw_gate, original_gate)
    left, _, right, _ = struct.unpack('<4f', cpu.mem_read(renderer.object + 104, 16))
    panel_width = 304 + 24 * max(0, len(data) // 3 - 7)
    midpoint = 65 + (64 + panel_width - 16) / 2
    fits = layout['glyphs'] > 0 and right - left <= panel_width - 80
    return (frames, panel_width, midpoint - (left + right) / 2 if fits else 128, fits)

def check_nameplate_transition(previous, current):
    samples = []
    for label, font_index, font_size in ((FULL, 1, 27), (NICK, 2, 27), ('理夏德', 1, 28), ('塔楼上的卫兵一号', 1, 27), ('自定义名字测试用', 2, 27), ('A·理夏德', 2, 28), ('', 1, 27), ('中' * 12, 1, 72)):
        before, width, expected, fits = nameplate_frames(previous, label, font_index, font_size)
        after, new_width, new_expected, new_fits = nameplate_frames(current, label, font_index, font_size)
        assert (width, expected, fits) == (new_width, new_expected, new_fits)
        assert before['first_draw']['x'] == before['transition']['x'] == 128
        assert abs(before['steady']['x'] - expected) < 0.002
        assert all((abs(name['x'] - expected) < 0.002 for name in after.values()))
        for phase, submission in after.items():
            assert {key: value for key, value in submission.items() if key != 'x'} == {key: value for key, value in before[phase].items() if key != 'x'}
        samples.append(dict(label=label, font=font_index, size=font_size, panel_width=width, fits=fits, expected_x=expected, before=before, after=after))
    assert sum((sample['fits'] for sample in samples)) == 6
    assert all((abs(sample['before']['first_draw']['x'] - sample['before']['steady']['x']) > 1 for sample in samples if sample['fits']))
    return samples

def check_long_page(current, text, site, **parameters):
    current.render(text, call_site=site, **parameters)
    cpu = current.cpu
    bottom, = struct.unpack('<f', cpu.mem_read(current.object + 116, 4))
    actual = []

    def capture(cpu, address, size, userdata):
        actual.append(scalar(cpu, UC_ARM64_REG_S1))
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))
    if site == LOG:
        cpu.reg_write(UC_ARM64_REG_X19, current.widget)
    hook = cpu.hook_add(UC_HOOK_CODE, capture, begin=219632, end=219632)
    try:
        start = 400 if site == BODY else 200
        enter_draw(current, BODY_DRAW if site == BODY else LOG_DRAW, 181, start)
        assert len(actual) == 1
        assert actual[0] + bottom <= (536 if site == BODY else start + 122) + 0.002
    finally:
        cpu.hook_del(hook)
    return dict(site=hex(site), nominal_y=start, drawn_y=actual[0], text_bottom=bottom)

def book_source(targets, fields):
    return '#n'.join(((MARK_START if index == 0 else MARK_CONTINUE) + targets[str(field)] for index, field in enumerate(fields) if targets[str(field)]))

def check_book_anchor(renderers, targets):
    results = []
    pages = ((342336, 342464), (342716, 342836, 342956))
    for renderer in renderers:
        positions = []
        for fields in pages:
            result = consume(renderer, book_source(targets, fields), call_site=BODY, font_size=28, spacing=-3, line_spacing=-4, padding=156)
            cpu = renderer.cpu
            cpu.mem_write(renderer.widget + 8, struct.pack('<Q', renderer.object))
            cpu.mem_write(renderer.widget + 2360, struct.pack('<I', 28))
            cpu.mem_write(renderer.widget + 2366, struct.pack('<h', 7))
            cpu.mem_write(renderer.widget + 2372, struct.pack('<I', len(fields)))
            for register, value in ((UC_ARM64_REG_X19, renderer.widget), (UC_ARM64_REG_X29, renderer.stack - 256)):
                cpu.reg_write(register, value)
            for register, value in ((UC_ARM64_REG_S9, 156.0), (UC_ARM64_REG_S10, 424.0)):
                cpu.reg_write(register, struct.unpack('<I', struct.pack('<f', value))[0])
            cpu.emu_start(BODY_ANCHOR, 269448, count=100000)
            assert cpu.reg_read(UC_ARM64_REG_PC) == 269448
            assert scalar(cpu, UC_ARM64_REG_S9) == 142.0
            positions.append(dict(source_fields=len(fields), layout_lines=result['lines'], y=scalar(cpu, UC_ARM64_REG_S10)))
        results.append(positions)
    assert results[0][0]['y'] - results[0][1]['y'] == 17.5
    assert results[1][0]['y'] == results[1][1]['y'] == results[0][0]['y']
    return dict(before=results[0], after=results[1], ordinary_book_draw_path='0x41C50..0x41C88')

def expected_width(site, font_size, tracking, padding=0):
    native = 896 - padding if site == BODY else 896
    width = native - math.ceil(3 * (46 + tracking) * font_size / 48) - math.ceil((46 + max(tracking, 2)) * font_size / 48)
    return min(width, 663) if site == LOG else width

def main():
    proof = read(OUT / 'independent_verification.json')
    assert sha(ARCHIVE.read_bytes()) == proof['archive_sha256']
    original = (WORK / 'main.flat').read_bytes()
    last_proof = read(PREVIOUS / 'independent_verification.json')
    geometry_proof = read(GEOMETRY_REFERENCE / 'independent_verification.json')
    blobs = [(BASE / 'system/WINDOW/FONT' / name).read_bytes() for name in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')]
    current, last, previous = (BeastsRenderer(archive_image(original, version), blobs) for version in (proof, last_proof, geometry_proof))
    nameplates = check_nameplate_transition(last, current)
    groups = [group for group in read(WORK / 'targets/groups.json') if group['kind'] == 'B']
    captured = scene(groups)
    targets = read(WORK / 'targets/STORY_01/SCRIPT/800.DAT.json')
    original_parts = [targets[str(field)] for field in captured['versions'][0]['fields']]
    assert len(original_parts) == 3 and ''.join(original_parts) == captured['versions'][0]['expected']
    old_source = '#n'.join(original_parts)
    observed = read(BASE / 'eden_wrap_observation.json')
    assert any((item['source'] == old_source for item in observed))
    marked = '#n'.join((marker + part for marker, part in zip([MARK_START, MARK_CONTINUE, MARK_CONTINUE], original_parts, strict=True)))
    geometry = dict(call_site=BODY, font_index=1, font_size=28, spacing=-3, padding=142, line_spacing=-4)
    old = consume(previous, marked, **geometry)
    result = consume(current, marked, **geometry)
    assert ''.join((line['text'] for line in old['lines'])) == ''.join(original_parts)
    assert ''.join((line['text'] for line in result['lines'])) == ''.join(original_parts)
    assert all((line['right'] <= expected_width(BODY, 28, -3, 142) + 0.02 for line in result['lines']))
    stats = Counter()
    explicit = '甲#n' + MARK_START + '乙#n' + MARK_CONTINUE + '丙#n#n丁'
    literal = '甲#n乙丙#n#n丁'
    for site in (BODY, LOG, NOVEL):
        for font_index in (1, 2):
            kwargs = dict(call_site=site, font_size=32, font_index=font_index, spacing=-3, padding=110)
            expected = consume(previous, literal, **kwargs)
            actual = consume(current, explicit, **kwargs)
            assert [row['text'] for row in actual['lines']] == [row['text'] for row in expected['lines']]
            assert consume(current, literal, **kwargs) == expected
            assert consume(current, '#Color[3]' + MARK_START + '甲#n' + MARK_CONTINUE + '乙', **kwargs)['glyphs'] == 2
    metric_cases = []
    for site in (BODY, LOG, NOVEL):
        for size in (26, 28, 32, 40):
            for tracking in (-4, -3, 4):
                opts = dict(call_site=site, font_size=size, spacing=tracking, padding=142)
                sample = MARK_START + '中' * 80
                prior = consume(previous, sample, **opts)
                tuned = consume(current, sample, **opts)
                old_width, new_width = (row['flag'] >> 16 & 32767 for row in (prior, tuned))
                assert new_width == expected_width(site, size, tracking, 142)
                if site != LOG:
                    assert old_width - new_width == math.ceil((46 + max(tracking, 2)) * size / 48)
                old_step, new_step = (row['placements'][1]['x'] - row['placements'][0]['x'] for row in (prior, tuned))
                assert abs(old_step - (46 + max(tracking, 2)) * size / 48) < 0.002
                assert abs(new_step - (46 + max(tracking, 2)) * size / 48) < 0.002
                assert all((row['right'] <= new_width + 0.02 for row in tuned['lines']))
                metric_cases.append(dict(site=hex(site), size=size, spacing_before=tracking, width_before=old_width, width_after=new_width, step_before=old_step, step_after=new_step))
        fixed = dict(call_site=site, font_size=28, spacing=28, advance_mode=1, padding=142)
        prior = consume(previous, MARK_START + '中' * 90, **fixed)
        tuned = consume(current, MARK_START + '中' * 90, **fixed)
        width = (754 if site == BODY else 896) - 112
        assert tuned['flag'] >> 16 & 32767 == (min(width, 663) if site == LOG else width)
        assert prior['placements'][1]['x'] - prior['placements'][0]['x'] == tuned['placements'][1]['x'] - tuned['placements'][0]['x']
    targets_by_file = {}
    candidate_groups = sorted(groups, key=lambda row: max((len(line['expected']) for line in row['versions'])), reverse=True)
    checked = list(dict.fromkeys([*range(200), *range(0, len(candidate_groups), 61)]))
    wraps = []
    for index in checked:
        group = candidate_groups[index]
        key = (group['archive'], group['file'])
        if key not in targets_by_file:
            targets_by_file[key] = read(WORK / 'targets' / key[0] / (key[1] + '.json'))
        source_targets = targets_by_file[key]
        for version in group['versions']:
            parts = [source_targets[str(field)] for field in version['fields']]
            formatted = '#n'.join(((MARK_CONTINUE if offset else MARK_START) + part for offset, part in enumerate(parts) if part))
            variants = [(FULL, NICK)]
            if '#Name[' in formatted:
                variants.append(('自定义五字名', '自定昵称'))
            for full, nick in variants:
                text = formatted.replace('#Name[1]', full).replace('#Name[2]', nick)
                expected = plain(version['expected'].replace('#Name[1]', full).replace('#Name[2]', nick))
                for site in (BODY, LOG):
                    result_row = consume(current, text, call_site=site, font_index=1 if key[0] == 'STORY_01' else 2, font_size=32, spacing=-3, padding=110)
                    lines = result_row['lines']
                    assert ''.join((line['text'] for line in lines)) == expected, (key, version, lines)
                    width = expected_width(site, 32, -3, 110)
                    assert all((line['right'] <= width + 0.02 for line in lines)), (key, text, lines)
                    for left, right in zip(lines, lines[1:]):
                        assert left['text'][-1] not in OPEN and right['text'][0] not in CLOSE, (key, text, lines)
                    stats[f'{site:#x}'] += 1
                    if len(lines) >= 4:
                        assert len(lines) == 4, (key, lines)
                        wraps.append((key, check_long_page(current, text, site, font_index=1 if key[0] == 'STORY_01' else 2, font_size=32, spacing=-3, padding=110)))
    observation = read(GEOMETRY_REFERENCE / 'eden_issue_text.json')['0']
    screenshot_source = next((row['text'] for row in observation if row['text'].startswith(MARK_START) and '#n' + MARK_CONTINUE in row['text']))
    before_screenshot = consume(previous, screenshot_source, call_site=LOG, font_size=28, spacing=-3)
    after_screenshot = consume(current, screenshot_source, call_site=LOG, font_size=28, spacing=-3)
    for output in (before_screenshot, after_screenshot):
        assert ''.join((row['text'] for row in output['lines'])) == screenshot_source.replace(MARK_START, '').replace(MARK_CONTINUE, '').replace('#n', '')
    assert 181 + max((row['right'] for row in before_screenshot['lines'])) > 860
    assert 181 + max((row['right'] for row in after_screenshot['lines'])) <= 844.02
    drawing = check_draw(previous, current)
    report = dict(status='native_beasts_wrap_pass', archive_sha256=proof['archive_sha256'], version=proof['version'], scene_eden='.screenshots/Beasts_20261123_175103_layout.png', screenshot_lines_before=before_screenshot['lines'], screenshot_lines_after=after_screenshot['lines'], earlier_scene_old_lines=old['lines'], earlier_scene_new_lines=result['lines'], fixture_parameters=geometry, checked_examples=dict(stats), authored_breaks_preserved=True, metric_cases=metric_cases, draw=drawing, nameplate_transition=nameplates, four_line_fit=wraps, book_anchor=check_book_anchor((previous, current), targets), runtime_tested=False)
    save(OUT / 'native_wrap_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

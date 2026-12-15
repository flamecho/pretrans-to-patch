"""Link small helpers into return-terminated, unreferenced native padding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from a64_refs import refs
from ghp_display_translations import NATIVE
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_793e937159')
OUT = WORK / 'repair_v0.2.5/native'
SDK = ROOT / 'resources/switch_sdk/devkitA64'
CLOSE = '，。！？；：、」』）》】）…,.!?;:)]}”’'
OPEN = '「『（《【({[“‘'
NATIVE_SYMBOLS = {'native_text_set': 1110704, 'native_text_set_continue': 1110708, 'native_place_continue': 1108356, 'native_decode': 1432364, 'native_size': 1435680, 'native_newline': 1107312, 'native_line_start': 1107040, 'body_return': 362640, 'log_return': 302920, 'native_strlen': 2441632, 'native_alloc': 1203520, 'native_free': 1203632, 'native_memcpy': 2441536, 'native_strcpy': 2441664, 'native_alloc_tag': 2594237, 'native_line_pitch_continue': 1107132, 'native_text_bounds_continue': 1111984, 'native_novel_manager': 3135264, 'native_novel_find': 1581808, 'native_next_space': 99200, 'native_novel_position': 198128, 'native_novel_extent': 198208, 'native_restore_begin_continue': 202756}
NAME_TEXT_CALLS = (669892, 670068, 670220, 673904)
VERTICAL_HOOKS = {1107128: (505544962, 'ghp_line_pitch', False), 1111980: (2986941416, 'ghp_text_bounds', False), 98204: (520169483, 'ghp_novel_advance', True), 98248: (3175088384, 'ghp_novel_gap', True), 202752: (4177539103, 'ghp_novel_restore_begin', False), 203020: (2550135609, 'ghp_novel_restore_position', True), 203036: (2550135625, 'ghp_novel_restore_advance', True)}
INVERSE = {'eq': 'ne', 'ne': 'eq', 'hi': 'ls', 'ls': 'hi', 'hs': 'lo', 'lo': 'hs', 'gt': 'le', 'le': 'gt', 'ge': 'lt', 'lt': 'ge', 'mi': 'pl', 'pl': 'mi', 'cs': 'cc', 'cc': 'cs'}

def branch(at, target, link=False):
    delta = target - at
    assert delta % 4 == 0 and -(1 << 27) <= delta < 1 << 27
    return struct.pack('<I', (2483027968 if link else 335544320) | delta // 4 & 67108863)

def referenced(image, text_size, start=1396736):
    addresses = set(refs(image, text_size).values())
    for at in range(0, text_size, 4):
        w, = struct.unpack_from('<I', image, at)
        if w >> 26 in (5, 37):
            bits, imm = (26, w & 67108863)
        elif w & 4278190096 == 1409286144 or w & 2113929216 == 872415232:
            bits, imm = (19, w >> 5 & 524287)
        elif w & 2113929216 == 905969664:
            bits, imm = (14, w >> 5 & 16383)
        else:
            continue
        if imm & 1 << bits - 1:
            imm -= 1 << bits
        addresses.add(at + imm * 4)
    for at in range(text_size, len(image) - 8, 8):
        value, = struct.unpack_from('<Q', image, at)
        if start <= value < text_size:
            addresses.add(value)
    return addresses

def padding(image, text_size, start=1396736):
    pointers = referenced(image, text_size, start)
    result = []
    at = start
    while at < text_size:
        if struct.unpack_from('<I', image, at)[0]:
            at += 4
            continue
        start = at
        while at < text_size and (not struct.unpack_from('<I', image, at)[0]):
            at += 4
        previous, = struct.unpack_from('<I', image, start - 4)
        if at - start >= 8 and previous & 4294966303 == 3596550144 and (not any((start <= p < at for p in pointers))):
            result.append([start, at])
    return result

def punctuation_table():
    groups = defaultdict(lambda: [0, 0])
    for which, characters in enumerate((CLOSE, OPEN)):
        for char in characters:
            code = int.from_bytes(char.encode('utf-8'), 'big')
            groups[code & ~63][which] |= 1 << (code & 63)
    rows = sorted(groups.items())
    return (b''.join((struct.pack('<IIQQ', base, 0, *masks) for base, masks in rows)), len(rows))

def retarget_string(image, old, new):
    patches = []
    sites = [at for at, value in refs(image, 2445104).items() if value == old]
    for site in sites:
        add, = struct.unpack_from('<I', image, site)
        adrp, = struct.unpack_from('<I', image, site - 4)
        assert add & 4286578688 == 2432696320 and (not add & 1 << 22)
        reg = add >> 5 & 31
        assert adrp & 2667577344 == 2415919104 and adrp & 31 == reg
        delta = ((new & ~4095) - (site - 4 & ~4095)) // 4096
        assert -(1 << 20) <= delta < 1 << 20
        value = delta & 2097151
        updated = adrp & ~(3 << 29 | 524287 << 5) | (value & 3) << 29 | value >> 2 << 5
        patches.append((site - 4, struct.pack('<I', updated)))
        patches.append((site, struct.pack('<I', add & ~(4095 << 10) | (new & 4095) << 10)))
    pointers = []
    for at in range(2445104, len(image) - 8, 8):
        if struct.unpack_from('<Q', image, at)[0] == old:
            patches.append((at, struct.pack('<Q', new)))
            pointers.append(at)
    assert sites or pointers
    return (patches, sites, pointers)

def instructions(assembly=ROOT / 'tools/ghp_native_wrap.S'):
    text = assembly.read_text('utf-8')
    text = re.sub('/\\*[\\s\\S]*?\\*/', '', text)
    result = []
    labels = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('.'):
            continue
        if line.endswith(':'):
            labels.append(line[:-1])
            continue
        result.append((labels, line))
        labels = []
    assert not labels
    return result

def compile_scattered(image, text_size, *, assembly=ROOT / 'tools/ghp_native_wrap.S', output=None, native_symbols=None, globals_=None, executable_start=1396736, with_punctuation_pool=True):
    output = OUT if output is None else output
    native_symbols = NATIVE_SYMBOLS if native_symbols is None else native_symbols
    globals_ = ('ghp_text_entry', 'ghp_place_entry', 'ghp_punctuation', 'ghp_name_text_entry') if globals_ is None else globals_
    pool, n = punctuation_table() if with_punctuation_pool else (b'', 0)
    caves = padding(image, text_size, executable_start)
    page_end = text_size + 4095 & ~4095
    assert not any(image[text_size:page_end])
    assert len(pool) <= page_end - text_size
    pool_at = text_size
    units = []
    rows = instructions(assembly)
    for labels, instruction in rows:
        op = instruction.split()[0]
        conditional = op.startswith('b.') or op in ('cbz', 'cbnz', 'tbz', 'tbnz')
        terminal = op in ('b', 'ret')
        size = 12 if conditional else 4 if terminal else 8
        selected = next((c for c in caves if c[1] - c[0] >= size), None)
        assert selected is not None, ('insufficient checked executable padding', instruction)
        at = selected[0]
        selected[0] += size
        units.append(dict(at=at, size=size, labels=labels, instruction=instruction, conditional=conditional, terminal=terminal))
    source = []
    for k, unit in enumerate(units):
        name = f'u{k}'
        unit['section'] = name
        source.append(f'.section .text.{name},"ax"\n.L{name}:')
        source.extend((label + ':' for label in unit['labels']))
        instruction = unit['instruction']
        if unit['conditional']:
            op, arguments = instruction.split(None, 1)
            if op.startswith('b.'):
                inv = 'b.' + INVERSE[op[2:]]
                target = arguments
                local = f'.Lskip{k}'
                source.extend((f'{inv} {local}', f'b {target}', local + ':'))
            else:
                inv = {'cbz': 'cbnz', 'cbnz': 'cbz', 'tbz': 'tbnz', 'tbnz': 'tbz'}[op]
                fields = [v.strip() for v in arguments.split(',')]
                target = fields[-1]
                source.extend((f"{inv} {', '.join(fields[:-1])}, .Lskip{k}", f'b {target}', f'.Lskip{k}:'))
        else:
            source.append(instruction)
        if not unit['terminal']:
            assert k + 1 < len(units)
            source.append(f'b .Lu{k + 1}')
    source.append(f'.equ PUNCTUATION_GROUPS, {n}')
    source.extend(('.global ' + name for name in globals_))
    source.append('.section .rodata.punct,"a"\nghp_punctuation_table:')
    source.extend(('.byte ' + ','.join((str(x) for x in pool[p:p + 16])) for p in range(0, len(pool), 16)))
    asm = output / 'wrap_scattered.S'
    asm.write_text('\n'.join(source) + '\n', encoding='ascii')
    linker = output / 'wrap.ld'
    script = ['SECTIONS {']
    for unit in units:
        script.append(f".text.{unit['section']} 0x{unit['at']:x} : {{ *(.text.{unit['section']}) }}")
    script.append(f'.rodata.punct 0x{pool_at:x} : {{ *(.rodata.punct) }}')
    script.append('/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }')
    script.append('}')
    script.extend((f'{name} = 0x{value:x};' for name, value in native_symbols.items()))
    linker.write_text('\n'.join(script) + '\n', encoding='ascii')
    gcc = SDK / 'bin/aarch64-none-elf-gcc-16.1.0.exe'
    tools = SDK / 'aarch64-none-elf/bin'
    elf = output / 'wrap.elf'
    command = [str(gcc), '-B' + str(tools) + '/', '-nostdlib', '-Wl,-T,' + str(linker), '-Wl,--build-id=none', str(asm), '-o', str(elf)]
    run = subprocess.run(command, capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(run.stderr)
    nm = subprocess.run([str(tools / 'nm.exe'), str(elf)], check=True, capture_output=True, text=True)
    symbols = {parts[2]: int(parts[0], 16) for line in nm.stdout.splitlines() if len((parts := line.split())) == 3 and re.fullmatch('[0-9a-fA-F]+', parts[0])}
    patches = []
    for unit in units:
        section_file = output / (unit['section'] + '.bin')
        subprocess.run([str(tools / 'objcopy.exe'), '-O', 'binary', '--only-section=.text.' + unit['section'], str(elf), str(section_file)], check=True, capture_output=True)
        blob = section_file.read_bytes()
        assert len(blob) == unit['size'], (unit, len(blob))
        assert not any(image[unit['at']:unit['at'] + len(blob)])
        patches.append((unit['at'], blob))
    if pool:
        patches.append((pool_at, pool))
    return (patches, symbols, units)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    image = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    text_size, = struct.unpack_from('<I', nso, 24)
    patches, symbols, units = compile_scattered(image, text_size)
    callers = []
    for at in range(0, text_size, 4):
        if image[at:at + 4] == branch(at, NATIVE_SYMBOLS['native_text_set'], True):
            callers.append(at)
    assert len(callers) == 29, len(callers)
    assert image[1110704:1110708] == bytes.fromhex('ff0304d1')
    patches.append((1110704, branch(1110704, symbols['ghp_text_entry'])))
    assert image[1108352:1108356] == bytes.fromhex('ea0f1bfc')
    patches.append((1108352, branch(1108352, symbols['ghp_place_entry'])))
    for at in NAME_TEXT_CALLS:
        assert image[at:at + 4] == branch(at, NATIVE_SYMBOLS['native_text_set'], True)
        patches.append((at, branch(at, symbols['ghp_name_text_entry'], True)))
    for at, (original, symbol, link) in VERTICAL_HOOKS.items():
        assert struct.unpack_from('<I', image, at)[0] == original, hex(at)
        patches.append((at, branch(at, symbols[symbol], link)))
    assert struct.unpack_from('<I', image, 203056)[0] == 3175222976
    patches.append((203056, struct.pack('<I', 3175090144)))
    native_strings = []
    pool_size = len(punctuation_table()[0])
    new_string_at = text_size + pool_size
    page_end = text_size + 4095 & ~4095
    for jp, zh in NATIVE.items():
        old, new = (jp.encode('utf-8') + b'\x00', zh.encode('utf-8') + b'\x00')
        assert image.count(old) == 1
        at = image.index(old)
        assert new_string_at + len(new) <= page_end
        assert not any(image[new_string_at:new_string_at + len(new)])
        updates, sites, pointers = retarget_string(image, at, new_string_at)
        patches.extend(updates)
        patches.append((new_string_at, new))
        native_strings.append(dict(offset=hex(at), new_offset=hex(new_string_at), source=jp, translation=zh, code_sites=[hex(x) for x in sites], data_sites=[hex(x) for x in pointers]))
        new_string_at += len(new)
    output = bytearray(image)
    ips = bytearray(b'PATCH')
    prior_end = -1
    for at, blob in sorted(patches):
        assert at >= prior_end
        prior_end = at + len(blob)
        output[at:at + len(blob)] = blob
        ips.extend((at + 256).to_bytes(3, 'big'))
        ips.extend(len(blob).to_bytes(2, 'big'))
        ips.extend(blob)
    ips.extend(b'EOF')
    build_id = nso[64:96].hex().upper()
    path = OUT / (build_id + '.ips')
    path.write_bytes(ips)
    (OUT / 'main.patched.flat').write_bytes(output)
    proof = dict(build_id=build_id, header_offset=256, symbols=symbols, callers=[hex(x) for x in callers], hooked_text_set='0x10F2B0', indirect_callers_covered=True, helper_instructions=len(units), padding_bytes=sum((unit['size'] for unit in units)), padding_spans=[dict(address=hex(u['at']), bytes=u['size']) for u in units], punctuation_table_address=hex(text_size), native_strings=native_strings, source_sha256=hashlib.sha256(image).hexdigest(), image_sha256=hashlib.sha256(output).hexdigest(), ips_sha256=hashlib.sha256(ips).hexdigest(), width_evidence={'logical_viewport_width': 960, 'native_right_margin': 30, 'body': '930 - max(actual message template X padding, 0) - 121', 'body_padding_field': 'advTalkMsg + 0x94C', 'native_body': ['0x574FC', '0x57504', '0x58678', '0x58688'], 'log': 775, 'native_log_constructor': '0x46968..0x46974', 'original_log_width': 896, 'width_reduction': 121, 'width_reduction_characters': 3, 'width_reduction_formula': 'ceil(3 * (77 + 6) * 48 / 99) = 121 logical units', 'font_metrics': 'original placement and current FFU size/spacing/scale', 'fd_extra_width': 'min(121, ceil(2 * (77 + 6) * template font size / 99))', 'fd_extra_width_48': 81, 'fd_extra_width_41': 69}, marker='~GH~', fd_marker='~GF~', runtime_tested=False)
    proof['prefixed_marker'] = {'scope': 'complete messages after a contiguous leading run of native bracket controls', 'live_source_example': '#Color[3]~GH~其实我自己在了解私下的他时也相当吃惊。差点以为是双胞胎还是什么。', 'native_log_builder': '0x49E40 / text submission 0x49F44', 'leading_controls_preserved': True, 'source_buffer_mutated': False, 'temporary_allocation_freed_after_native_copy': True}
    proof['horizontal_spacing'] = {'scope': 'marked complete body/log messages, horizontal advance modes 0 and 2', 'state_field': 'native parse state + 0x64', 'minimum': 6, 'previous_normal': -4, 'normal_font_size': 48, 'normal_font_height': 99, 'normal_chinese_glyph_width': 77, 'previous_advance': (77 - 4) * 48 / 99, 'new_advance': (77 + 6) * 48 / 99, 'object_parameters_mutated': False, 'explicit_advance_mode_1_preserved': True, 'larger_existing_spacing_preserved': True, 'closing_punctuation_minimum': 0, 'closing_punctuation_reason': 'retain full glyph width while keeping enlarged closing runs with preceding text after width reduction'}
    proof['name_entry_fill'] = {'text_calls': [hex(at) for at in NAME_TEXT_CALLS], 'native_entry': 'UiNameEntry / AdvUiNameEntry', 'original_color_index': 7, 'original_fill_rgba': [230, 100, 147, 255], 'original_outline_rgba': [255, 255, 255, 255], 'new_fill_and_outline_rgba': [52, 52, 68, 255], 'glyph_color_index': -1, 'glyph_color_word': '0x343444FF', 'scope': 'name-entry prompt, editable surname/given name and auxiliary label', 'shared_palette_mutated': False, 'text_and_font_metrics_unchanged': True}
    proof['vertical_layout'] = {'hook_sites': [hex(at) for at in (*VERTICAL_HOOKS, 203056)], 'novel_text_setter_call': '0x30C74', 'marked_horizontal_line_pitch_added_font_units': 16, 'novel_font_size': 41, 'novel_native_vertical_tracking': -20, 'novel_line_pitch_before': 79 * 41 / 99, 'novel_line_pitch_after': 95 * 41 / 99, 'novel_paragraph_default_gap_floor': 40, 'novel_explicit_next_space_floor': 0, 'novel_live_advance': 'max(script advance, rendered vertical extent) + paragraph gap', 'novel_restored_advance': 'max(saved advance, rendered vertical extent + paragraph gap)', 'trailing_empty_lines_in_bounds': True}
    (OUT / 'build.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('NATIVE BUILD', build_id, len(ips), len(units), symbols['ghp_text_entry'])
if __name__ == '__main__':
    main()

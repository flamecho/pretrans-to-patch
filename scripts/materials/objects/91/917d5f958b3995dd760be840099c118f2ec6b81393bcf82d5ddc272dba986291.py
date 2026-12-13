"""Build version-locked native PC files and patch ZIP from audited ledgers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ac724754d as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
import json, hashlib, struct, shutil, zipfile, math, re
from functools import lru_cache
import pefile, capstone
from mes_format import parse, encode as shifted_encode, decode as shifted_decode
from charset import Codec
from prepare_text import chapter
from native_text import pe as source_pe, base as image_base, SOURCE, ROOT
from progress import record
BUILD = ROOT / 'build_v03'
OUT = Path(_ptp_config.value('input_67d3e8728d'))
EXE = 'MIYAKO_TSUKIYOMI.exe'
GLYPH_SIZE = 338
GLYPH_COUNT = 8836
SMALL_BYTES = GLYPH_SIZE * GLYPH_COUNT
CLOSE = set('，。！？!?；;：:、,.…」』”’）)]】》〉〉’”')
OPEN = set('「『“‘（([{【《〈')
SENTENCE = set('。！？!?；;…')
CLAUSE = set('，、,')
CONNECTORS = ('但是', '不过', '因此', '于是', '因为', '如果', '只要', '即使', '虽然', '可是', '随后', '而且', '然而', '况且', '既然', '虽然')

def raw_hash(data):
    return hashlib.sha256(data).hexdigest()

def align(v, a):
    return v + a - 1 & ~(a - 1)

def width(s):
    n = 0.0
    i = 0
    while i < len(s):
        if s.startswith('$n', i):
            n += 2
            i += 2
            continue
        c = s[i]
        if c in '\r\n':
            i += 1
            continue
        if c == '@' and i + 1 < len(s) and (s[i + 1] in 'snml'):
            i += 2
            continue
        if c == '\t':
            n += 2
            i += 1
            continue
        if c in '\u200b\u2060':
            i += 1
            continue
        if ord(c) < 32:
            n += 2
            i += 1
            continue
        n += 0.5 if c.isascii() or 65377 <= ord(c) <= 65439 else 1
        i += 1
    return n

def boundaries(s, start, end):
    out = []
    for p in range(start + 1, end + 1):
        c = s[p - 1]
        if c == '…' and p < end and (s[p] == '…'):
            continue
        if c in CLOSE and p < end and (s[p] in CLOSE):
            continue
        if c in SENTENCE:
            score = 0
        elif c in CLAUSE:
            score = 1
        elif c in CLOSE:
            score = 2
        elif c.isspace():
            score = 2
        elif s[max(start, p - 4):p] and any((s[max(start, p - 4):p].endswith(x) for x in CONNECTORS)):
            score = 3
        else:
            continue
        if p < end and s[p] in CLOSE:
            continue
        if p > start and s[p - 1] in OPEN:
            continue
        out.append((p, score))
    return out

def split_to_lines(text, count, capacities):
    text = re.sub('\\r?\\n[ \\t\\u3000]*', '', text)
    text = text.replace('\r', '')
    if count <= 0:
        return [text]
    if len(capacities) < count:
        capacities = list(capacities) + [capacities[-1] if capacities else 27] * (count - len(capacities))
    n = len(text)
    if n == 0:
        return [''] * count
    safe = [True] * (n + 1)
    for i in range(1, n):
        if text[i - 1:i + 1] in ('$n', '@s', '@n', '@m', '@l'):
            safe[i] = False
    phrase = {p: score for p, score in boundaries(text, 0, n)}
    caps = [max(1, c) for c in capacities[:count]]
    caps_left = [0.0] * (count + 1)
    for i in range(count - 1, -1, -1):
        caps_left[i] = caps_left[i + 1] + caps[i]

    @lru_cache(None)
    def solve(line, start):
        if line == count:
            return (0.0, ()) if start == n else None
        if start == n:
            return (0.0, tuple(('' for _ in range(count - line))))
        remaining = width(text[start:])
        if remaining > caps_left[line] + 1e-06:
            return None
        cap = caps[line]
        best = None
        for end in range(start + 1, n + 1):
            if not safe[end]:
                continue
            if end < n and (text[end] in CLOSE or text[end - 1] in OPEN):
                continue
            part = text[start:end]
            w = width(part)
            if w > cap + 1e-06:
                break
            tail = solve(line + 1, end)
            if tail is None:
                continue
            ideal = min(cap, remaining * cap / max(1e-09, caps_left[line]))
            cost = abs(w - ideal) * 0.2 + (phrase[end] * 0.18 if end in phrase else 0 if end == n else 5) + tail[0]
            candidate = (cost, (part,) + tail[1])
            if best is None or candidate[0] < best[0]:
                best = candidate
        return best
    found = solve(0, 0)
    return list(found[1]) if found else None

def line_indent(s):
    n = 0.0
    for c in s:
        if c == '\u3000':
            n += 1
        elif c == ' ':
            n += 0.5
        elif c == '\t':
            n += 2
        else:
            break
    return int(n + 0.5)

def format_text(source, target, cap=27):
    src_lines = source.replace('\r', '').split('\n')
    original_count = len(src_lines)
    base_indents = [line_indent(s) for s in src_lines]
    total = width(target)
    needed = max(original_count, math.ceil(total / max(1, cap - max(base_indents or [0]))))
    while True:
        indents = (base_indents + [0] * max(0, needed - len(base_indents)))[:needed]
        capacities = [max(1, cap - indent) for indent in indents]
        chunks = split_to_lines(target, needed, capacities)
        if chunks is not None:
            for i, indent in enumerate(indents):
                chunks[i] = '\u3000' * indent + chunks[i]
            if all((width(line) <= cap for line in chunks)):
                return ('\n'.join(chunks), needed)
        needed += 1
        if needed > len(target) + len(base_indents) + 2:
            raise AssertionError(('cannot-wrap', source, target))

def encode_display(text, op, codec):
    if op in (76, 77, 78):
        return shifted_encode(codec.encode(text))
    if op == 70:
        return codec.encode(text)
    raise ValueError((op, text))

def decode_display(raw, op, codec):
    if op in (76, 77, 78):
        raw = bytes((x + 32 & 255 for x in raw))
    return codec.decode(raw)

def build_mes(codec):
    ledger = json.loads((ROOT / 'translation-ledger.json').read_text('utf-8'))
    by_file = defaultdict(dict)
    for r in ledger:
        by_file[r['file']][r['field']] = r
    audit = []
    changed = Counter()
    maxwidth = Counter()
    line_expansions = []
    required = []
    folder = BUILD / 'AdvData' / 'MES'
    folder.mkdir(parents=True, exist_ok=True)
    for path in sorted((SOURCE / 'AdvData' / 'MES').glob('*.mes')):
        original = path.read_bytes()
        lay = parse(original)
        fields = by_file.get(path.name, {})
        code = original[lay['header_size']:]
        new_code = bytearray(code[:2])
        new_positions = []
        pos_map = {}
        delta_lines = 0
        changed_local = Counter()
        for r in lay['records']:
            new_positions.append(len(new_code))
            pos_map[r['position']] = len(new_code)
            op = r['op']
            at = r['offset']
            field_at = r['field']
            raw = r['raw']
            entry = fields.get(field_at)
            if entry:
                assert entry['op'] == op and (shifted_decode(raw) == entry['source'] if op in (76, 77, 78) else raw.decode('cp932') == entry['source']), (path.name, at)
                trans = entry['translation']
                if op in (76, 77, 78):
                    trans = trans.replace(' ', '')
                src_controls = re.findall('@[snml]', entry['source'])
                trg_controls = re.findall('@[snml]', trans)
                if src_controls != trg_controls:
                    if trg_controls:
                        raise ValueError(('font-control-mismatch', path.name, at, src_controls, trg_controls))
                    trans = ''.join(src_controls) + trans
                formatted, nlines = format_text(entry['source'], trans)
                assert all((width(line) <= 27 for line in formatted.split('\n'))), (path.name, at, formatted, [width(line) for line in formatted.split('\n')])
                delta_lines += nlines - (entry['source'].count('\n') + 1)
                if nlines > entry['source'].count('\n') + 1:
                    line_expansions.append(dict(file=path.name, field=at, source=entry['source'], translation=trans, formatted=formatted, lines=nlines))
                transbytes = encode_display(formatted, op, codec)
                new_code.append(op)
                if 41 <= op <= 46:
                    new_code.append(r['arg'])
                new_code.extend(transbytes)
                new_code.append(0)
                changed[op] += 1
                changed_local[op] += 1
                if op in (76, 77, 78):
                    required.extend(formatted)
            else:
                new_code.extend(code[r['position']:r['position'] + r['size']])
                if raw is not None and op in (76, 77, 78):
                    required.extend(shifted_decode(raw))
        new_code.extend(lay['tail'])
        head = lay['header_size']
        header = bytearray(original[:head])
        if lay['offsets']:
            for i, old in enumerate(lay['offsets']):
                assert old in pos_map, (path.name, old)
                struct.pack_into('<I', header, 4 + i * 4, pos_map[old])
        result = bytes(header + new_code)
        check = parse(result)
        assert len(check['records']) == len(lay['records'])
        for old, new in zip(lay['records'], check['records']):
            assert old['op'] == new['op']
            entry = fields.get(old['field'])
            if entry:
                visible = decode_display(new['raw'], new['op'], codec)
                target = entry['translation'].replace(' ', '') if new['op'] in (76, 77, 78) else entry['translation']
                assert visible == format_text(entry['source'], target)[0], (path.name, old['offset'], visible)
            elif old['raw'] is not None:
                assert old['raw'] == new['raw'], (path.name, old['offset'])
        dest = folder / path.name
        dest.write_bytes(result)
        audit.append(dict(file=path.name, original_sha256=raw_hash(original), patch_sha256=raw_hash(result), original_size=len(original), patch_size=len(result), records=len(lay['records']), changed_fields=sum(changed_local.values()), extra_soft_lines=delta_lines))
    (ROOT / 'mes-patch-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    (ROOT / 'soft-wrap-overflow.json').write_text(json.dumps(line_expansions, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('MES_FILES', len(audit), 'CHANGED', dict(changed), 'EXTRA_LINES', len(line_expansions))

def build_names_and_recap(codec):
    src = SOURCE / 'AdvData' / 'DAT' / 'names.dat'
    data = bytearray(src.read_bytes())
    records = json.loads((ROOT / 'namesdat-strings.json').read_text('utf-8'))
    count = 0
    for r in records:
        old = r['text']
        target = chapter(old)
        assert target
        at = r['offset']
        end = data.index(0, at, at + 188)
        assert bytes(data[at:end]).decode('cp932') == old
        raw = codec.encode(target)
        assert len(raw) < 188, (old, target)
        data[at:at + len(raw) + 1] = raw + b'\x00'
        count += 1
    path = BUILD / 'AdvData' / 'DAT' / 'names.dat'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    roundtrip = path.read_bytes()
    for r in records:
        at = r['offset']
        end = roundtrip.index(0, at, at + 188)
        assert codec.decode(roundtrip[at:end]) == chapter(r['text'])
    recaps = json.loads((ROOT / 'recap-translations.json').read_text('utf-8'))
    exe = bytearray(source_pe.__data__)
    recap_start = 422296
    stride = 260
    textcap = 256
    table_rows = {r['offset']: r for group in recaps for r in group['rows']}
    assert len(table_rows) == 703
    for g in recaps:
        old_lines = [r['source'] for r in g['rows']]
        trans = g['translation']
        formatted, _ = format_text('\n'.join(old_lines), trans, 27)
        lines = formatted.split('\n')
        assert len(lines) == len(old_lines), (g['id'], len(lines), len(old_lines))
        for rr, line in zip(g['rows'], lines):
            at = rr['offset']
            row_start = at - 4
            slot = exe[row_start:row_start + stride]
            assert struct.unpack_from('<I', slot)[0] == g['id']
            assert slot[4:4 + textcap].split(b'\x00', 1)[0].decode('cp932') == rr['source']
            payload = codec.encode(line)
            assert len(payload) < textcap, (g['id'], len(payload), line)
            exe[at:at + textcap] = payload + b'\x00' * (textcap - len(payload))
    assert exe[recap_start + 4:recap_start + stride] != source_pe.__data__[recap_start + 4:recap_start + stride]
    dest = BUILD / EXE
    dest.parent.mkdir(parents=True, exist_ok=True)
    (ROOT / 'names-recap-audit.json').write_text(json.dumps(dict(names_records=count, recap_groups=len(recaps), recap_rows=len(table_rows), text_start=recap_start, stride=stride, source_sha256=raw_hash(source_pe.__data__[recap_start:recap_start + stride * 703])), ensure_ascii=False, indent=2) + '\n', 'utf-8')
    return (data, exe)

def make_stub(stub_va, dll_va, export_va, old_entry):
    b = bytearray(b'\x9c`')
    b += b'h' + struct.pack('<I', dll_va)
    b += b'\xff\x15' + struct.pack('<I', 4481212)
    b += b'\x85\xc0t\x00'
    jz1 = len(b) - 1
    b += b'h' + struct.pack('<I', export_va) + b'P'
    b += b'\xff\x15' + struct.pack('<I', 4481492)
    b += b'\x85\xc0t\x00'
    jz2 = len(b) - 1
    b += b'\xff\xd0'
    pop_offset = len(b)
    b += b'a\x9d'
    b += b'\xe9\x00\x00\x00\x00'
    for i in (jz1, jz2):
        b[i] = pop_offset - (i + 1) & 255
    struct.pack_into('<i', b, len(b) - 4, old_entry - (stub_va + len(b)))
    return bytes(b)

def build_executable(names_bytes, exe_bytes, codec, initializer):
    original = bytes(source_pe.__data__)
    assert raw_hash(original) == json.loads((ROOT / 'intake.json').read_text('utf-8'))['source_exe_sha256']
    b = bytearray(exe_bytes)
    table_va = 4561960
    table_off = source_pe.get_offset_from_rva(table_va - image_base)
    section_rva = align(source_pe.OPTIONAL_HEADER.SizeOfImage, source_pe.OPTIONAL_HEADER.SectionAlignment)
    section_va = image_base + section_rva
    text_pool = []
    repointed = 0
    entries = []
    for i in range(277):
        a, c = struct.unpack_from('<II', original, table_off + i * 8)
        assert a and c
        script_off = source_pe.get_offset_from_rva(a - image_base)
        e = original.index(0, script_off)
        script = original[script_off:e].decode('cp932')
        assert script.startswith('s_'), (i, script)
        title_off = source_pe.get_offset_from_rva(c - image_base)
        z = original.index(0, title_off)
        source = original[title_off:z].decode('cp932')
        target = chapter(source)
        if target is None:
            continue
        text_pool.append((table_off + i * 8 + 4, source, target))
        repointed += 1
    assert repointed == 277, ('chapter-fallback-pointer-count', repointed)
    native_ledger = json.loads((ROOT / 'native-translation-ledger.json').read_text('utf-8'))
    in_place = 0
    for item in native_ledger:
        if item['kind'] != 'engine':
            continue
        va = item['va']
        off = source_pe.get_offset_from_rva(va - image_base)
        old = original[off:original.index(b'\x00', off)].decode('cp932')
        if item['source'] in ('【\u3000進む\u3000】', '【\u3000戻る\u3000】', '【\u3000消す\u3000】'):
            assert old == item['source']
            raw = codec.encode(item['translation'])
            assert len(raw) == len(old.encode('cp932')), (old, item['translation'], len(raw))
            b[off:off + len(raw)] = raw
            in_place += 1
    recap_start = 422296
    stride = 260
    recaps = json.loads((ROOT / 'recap-translations.json').read_text('utf-8'))
    for g in recaps:
        lines = format_text('\n'.join((r['source'] for r in g['rows'])), g['translation'], 27)[0].split('\n')
        assert len(lines) == len(g['rows'])
        for row, line in zip(g['rows'], lines):
            at = row['offset']
            raw = codec.encode(line)
            assert len(raw) < 256
            assert struct.unpack_from('<I', exe_bytes, at - 4)[0] == g['id']
            exe_bytes[at:at + 256] = raw + b'\x00' * (256 - len(raw))
    font16 = BUILD / 'AdvData' / 'GRP' / 'font0.img'
    f16 = font16.read_bytes()
    assert len(f16) == SMALL_BYTES
    content = bytearray(f16)
    content.extend(b'\x00' * (align(len(content), 16) - len(content)))
    stub_offset = len(content)
    stub_va = section_va + stub_offset
    dll = b'miyako_zh.dll\x00'
    export = initializer.encode('ascii') + b'\x00'
    strings_offset = stub_offset + 64
    dll_va = section_va + strings_offset
    export_va = dll_va + len(dll)
    stub = make_stub(stub_va, dll_va, export_va, source_pe.OPTIONAL_HEADER.AddressOfEntryPoint + image_base)
    strings_offset = stub_offset + len(stub)
    dll_va = section_va + strings_offset
    export_va = dll_va + len(dll)
    stub = make_stub(stub_va, dll_va, export_va, source_pe.OPTIONAL_HEADER.AddressOfEntryPoint + image_base)
    assert len(stub) <= 64
    content.extend(stub)
    content.extend(dll)
    content.extend(export)
    content.extend(b'\x00' * (align(len(content), 2) - len(content)))
    patch_base = section_va
    for va, expected, replacement in ((4267605, 15486880, patch_base), (4269763, 15486880, patch_base), (4269807, 15486880, patch_base), (4269753, 1478750, SMALL_BYTES), (4269797, 1478750, SMALL_BYTES)):
        off = source_pe.get_offset_from_rva(va - image_base)
        actual = struct.unpack_from('<I', b, off)[0]
        assert actual == expected, (hex(va), hex(actual), hex(expected))
        struct.pack_into('<I', b, off, replacement)
    new_texts = []
    for ptr_off, source, target in text_pool:
        new = codec.encode(target) + b'\x00'
        new_va = section_va + len(content)
        content.extend(new)
        new_texts.append(dict(source=source, translation=target, va=new_va))
        struct.pack_into('<I', b, ptr_off, new_va)
    source_bytes = bytes(source_pe.__data__)
    pointer_targets = {x['va']: x for x in native_ledger if x['kind'] == 'engine' and x['source'] not in ('【\u3000進む\u3000】', '【\u3000戻る\u3000】', '【\u3000消す\u3000】')}
    engine_refcounts = {}
    for old_va, item in pointer_targets.items():
        old_off = source_pe.get_offset_from_rva(old_va - image_base)
        end = source_bytes.find(b'\x00', old_off)
        assert end >= 0 and source_bytes[old_off:end].decode('cp932') == item['source'], (hex(old_va), item['source'])
        rawptr = struct.pack('<I', old_va)
        at = 0
        refs = []
        while (at := source_bytes.find(rawptr, at)) >= 0:
            refs.append(at)
            at += 1
        assert refs, ('native-string-unreferenced', hex(old_va), item['source'])
        replacement = codec.encode(item['translation']) + b'\x00'
        new_va = section_va + len(content)
        content.extend(replacement)
        for ref in refs:
            struct.pack_into('<I', b, ref, new_va)
        new_texts.append(dict(source=item['source'], translation=item['translation'], va=new_va))
        engine_refcounts[item['source']] = len(refs)
    file_alignment = source_pe.OPTIONAL_HEADER.FileAlignment
    section_alignment = source_pe.OPTIONAL_HEADER.SectionAlignment
    rawptr = align(len(b), file_alignment)
    rawsize = align(len(content), file_alignment)
    b.extend(b'\x00' * (rawptr - len(b)))
    b.extend(content)
    b.extend(b'\x00' * (rawsize - len(content)))
    section_table = source_pe.sections[0].get_file_offset()
    n = source_pe.FILE_HEADER.NumberOfSections
    assert section_table + (n + 1) * 40 <= source_pe.OPTIONAL_HEADER.SizeOfHeaders
    sh = struct.pack('<8sIIIIIIHHI', b'.patch\x00\x00', len(content), section_rva, rawsize, rawptr, 0, 0, 0, 0, 3758096480)
    b[section_table + n * 40:section_table + (n + 1) * 40] = sh
    struct.pack_into('<H', b, source_pe.FILE_HEADER.get_file_offset() + 2, n + 1)
    opt = source_pe.OPTIONAL_HEADER.get_file_offset()
    new_entry_rva = stub_va - image_base
    struct.pack_into('<I', b, opt + 16, new_entry_rva)
    struct.pack_into('<I', b, opt + 56, align(section_rva + len(content), section_alignment))
    sizecode, initialized = struct.unpack_from('<II', b, opt + 4)
    struct.pack_into('<II', b, opt + 4, sizecode + rawsize, initialized + rawsize)
    peout = BUILD / EXE
    peout.write_bytes(b)
    pre = pefile.PE(str(peout))
    checksum = pre.generate_checksum()
    pre.close()
    struct.pack_into('<I', b, opt + 64, checksum)
    peout.write_bytes(b)
    check = pefile.PE(str(peout))
    assert check.FILE_HEADER.NumberOfSections == n + 1
    assert check.OPTIONAL_HEADER.AddressOfEntryPoint == new_entry_rva
    assert check.sections[-1].Name.rstrip(b'\x00') == b'.patch'
    assert check.get_data(new_entry_rva, len(stub)) == stub
    assert check.get_data(patch_base - image_base, SMALL_BYTES) == f16
    for va, _, replacement in ((4267605, 0, patch_base), (4269763, 0, patch_base), (4269807, 0, patch_base), (4269753, 0, SMALL_BYTES), (4269797, 0, SMALL_BYTES)):
        assert struct.unpack_from('<I', check.__data__, check.get_offset_from_rva(va - image_base))[0] == replacement
    code = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    ins = list(code.disasm(stub, stub_va))
    assert any((i.mnemonic == 'call' for i in ins)) and ins[-1].mnemonic == 'jmp'
    for entry in new_texts:
        assert check.get_data(entry['va'] - image_base, len(codec.encode(entry['translation'])) + 1).endswith(b'\x00')
    result = bytes(check.__data__)
    check.close()
    return (bytes(result), dict(section_va=section_va, section_size=len(content), font16_cache_bytes=SMALL_BYTES, chapter_pointer_count=len(text_pool), engine_pointer_references=engine_refcounts, in_place_ui_labels=in_place, entry_stub_va=stub_va, new_entry_rva=new_entry_rva))

def runtime_readme():
    return _ptp_config.value('text_data_291208caf6')

def main():
    codec = Codec()
    cm = json.loads((ROOT / 'charset.json').read_text('utf-8'))
    reverse = defaultdict(list)
    for c, h in cm['mapping'].items():
        reverse[h].append(c)
    assert all((len(v) == 1 for v in reverse.values()))
    for c, h in cm['mapping'].items():
        assert codec.decode(bytes.fromhex(h)) == c
    fontpaths = sorted((BUILD / 'AdvData' / 'GRP').glob('font*.img'))
    assert len(fontpaths) == 6 and all((p.stat().st_size == SMALL_BYTES for p in fontpaths))
    wrap = json.loads((ROOT / 'soft-wrap-overflow.json').read_text('utf-8')) if (ROOT / 'soft-wrap-overflow.json').exists() else []
    build_mes(codec)
    names_data, exe_recap = build_names_and_recap(codec)
    names_path = BUILD / 'AdvData' / 'DAT' / 'names.dat'
    names_path.parent.mkdir(parents=True, exist_ok=True)
    names_path.write_bytes(names_data)
    dll = BUILD / 'miyako_zh.dll'
    ttf = BUILD / 'MiyakoZH.ttf'
    assert dll.is_file() and ttf.is_file()
    dpe = pefile.PE(str(dll))
    assert dpe.FILE_HEADER.Machine == 332
    exports = {x.name.decode('ascii') for x in dpe.DIRECTORY_ENTRY_EXPORT.symbols}
    dpe.close()
    initializer = next((n for n in exports if n.startswith('MiyakoZH_Initialize')), None)
    assert initializer, ('DLL export missing initializer', exports)
    patched_exe, exe_audit = build_executable(names_data, exe_recap, codec, initializer)
    (BUILD / EXE).write_bytes(patched_exe)
    (ROOT / 'executable-patch-audit.json').write_text(json.dumps(exe_audit, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    files = []
    runtime_paths = [BUILD / EXE, BUILD / 'miyako_zh.dll', BUILD / 'MiyakoZH.ttf', BUILD / 'AdvData' / 'DAT' / 'names.dat', *fontpaths, *sorted((BUILD / 'AdvData' / 'MES').glob('*.mes'))]
    license_source = Path(_ptp_config.value('input_ed5bae55ee'))
    license_dest = BUILD / 'FONT-LICENSE-OFL.txt'
    shutil.copy2(license_source, license_dest)
    readme = BUILD / 'README.txt'
    readme.write_text(runtime_readme(), encoding='utf-8')
    manifest_path = BUILD / 'manifest.json'
    for p in [*runtime_paths, license_dest, readme]:
        rel = p.relative_to(BUILD).as_posix()
        original_sha = None
        if p == BUILD / EXE:
            original_sha = json.loads((ROOT / 'intake.json').read_text('utf-8'))['source_exe_sha256']
        elif p == BUILD / 'AdvData' / 'DAT' / 'names.dat':
            original_sha = raw_hash((SOURCE / 'AdvData' / 'DAT' / 'names.dat').read_bytes())
        elif p.parent == BUILD / 'AdvData' / 'GRP':
            original_sha = raw_hash((SOURCE / 'AdvData' / 'GRP' / p.name).read_bytes())
        elif p.parent == BUILD / 'AdvData' / 'MES':
            original_sha = raw_hash((SOURCE / 'AdvData' / 'MES' / p.name).read_bytes())
        files.append(dict(path=rel, size=p.stat().st_size, sha256=raw_hash(p.read_bytes()), original_sha256=original_sha, runtime=rel not in ('README.txt', 'FONT-LICENSE-OFL.txt')))
    manifest = dict(title='雅恋～MIYAKO～月詠の夢', platform='PC-JP native', source_exe_sha256=json.loads((ROOT / 'intake.json').read_text('utf-8'))['source_exe_sha256'], translation_archive_sha256=json.loads((ROOT / 'intake.json').read_text('utf-8'))['database_archive_sha256'], translation_provenance='SQLite rengong (archive identifies unreviewed DeepSeek-V4.1-Flash machine translation) plus direct current-model supplements', runtime_tested=False, files=files)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / '雅恋～MIYAKO～月詠の夢 PC 简体中文补丁 v1.0.zip'
    with zipfile.ZipFile(archive, 'w', allowZip64=True) as zf:
        for p in [*runtime_paths, readme, license_dest, manifest_path]:
            zf.write(p, p.relative_to(BUILD).as_posix(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    with zipfile.ZipFile(archive, 'r') as zf:
        assert zf.testzip() is None
        members = set(zf.namelist())
        expected = {x['path'] for x in files} | {'manifest.json'}
        assert members == expected, members ^ expected
        loaded = json.loads(zf.read('manifest.json'))
        assert len(loaded['files']) == len(files)
        for r in loaded['files']:
            payload = zf.read(r['path'])
            assert len(payload) == r['size'] and raw_hash(payload) == r['sha256']
        scripts = [n for n in members if n.startswith('AdvData/MES/') and n.endswith('.mes')]
        assert len(scripts) == 320
        for n in scripts:
            parse(zf.read(n))
        assert len([n for n in members if re.fullmatch('AdvData/GRP/font[0-5]\\.img', n)]) == 6
        assert len(zf.read('AdvData/DAT/names.dat')) == len((SOURCE / 'AdvData' / 'DAT' / 'names.dat').read_bytes())
    report = dict(archive=str(archive), size=archive.stat().st_size, sha256=raw_hash(archive.read_bytes()), members=len(files) + 1, mes_files=320, font_files=6, chapter_pointer_count=exe_audit['chapter_pointer_count'], recap_groups=277, recap_rows=703, runtime_tested=False, status='STATIC_PACKAGE_PASS')
    (ROOT / 'acceptance-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    record(_ptp_config.value('text_data_abf451bd29'))
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

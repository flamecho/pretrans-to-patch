"""Read the candidate independently, with native structures and unchanged-byte checks."""
import _ptp_source_config_572209b4cf as _ptp_config
import importlib.util
import io
import re
import struct
import zipfile
from collections import Counter
from PIL import Image, ImageDraw, ImageFont
from project import *
LENGTHS = {0: 1, 1: 4, 2: 2, 4: 2, 5: 4, 6: 2, 7: 2, 8: 2}

def read_lsd(index, archive, alignment=2048):
    assert index[:12] == b'LSDARC V.100'
    count = struct.unpack_from('<I', index, 12)[0]
    at = 16
    members = {}
    order = []
    previous_end = 0
    for _ in range(count):
        compressed, offset, useful, stored = struct.unpack_from('<4I', index, at)
        at += 16
        end = index.index(0, at)
        name = index[at:end].decode('cp932')
        at = end + 1
        assert not compressed and name not in members
        assert offset == previous_end and offset % alignment == 0 and (stored % alignment == 0)
        assert useful <= stored and offset + stored <= len(archive)
        assert not any(archive[offset + useful:offset + stored])
        members[name] = archive[offset:offset + useful]
        order.append(name)
        previous_end = offset + stored
    assert at == len(index) and previous_end == len(archive)
    return (order, members)

def read_scr(raw):
    assert raw.startswith(b'SCR 2.00')
    at = 16
    rows = []
    while at + 5 <= len(raw):
        op, size, ident = struct.unpack_from('<HBH', raw, at)
        if size < 5 or at + size > len(raw):
            break
        stop = at + size
        pos = at + 5
        operands = []
        while pos < stop:
            kind = raw[pos]
            pos += 1
            if kind == 3:
                end = raw.index(0, pos, stop)
                value = raw[pos:end]
                pos = end + 1
            else:
                assert kind in LENGTHS, (hex(at), kind)
                end = pos + LENGTHS[kind]
                assert end <= stop
                value = raw[pos:end]
                pos = end
            operands.append((kind, value))
        assert pos == stop
        rows.append((at, op, ident, operands))
        at = stop
    return (rows, raw[at:])

def read_ips(raw):
    assert raw[:5] == b'PATCH'
    at = 5
    writes = {}
    previous_end = 0
    while raw[at:at + 3] != b'EOF':
        offset = int.from_bytes(raw[at:at + 3], 'big') - 256
        size = int.from_bytes(raw[at + 3:at + 5], 'big')
        at += 5
        assert size and offset >= previous_end and (offset >= 0)
        value = raw[at:at + size]
        assert len(value) == size
        assert offset not in writes
        writes[offset] = value
        at += size
        previous_end = offset + size
    assert at + 3 == len(raw)
    return writes

def glyph_lookup(raw):
    signature = struct.pack('<3H', 33088, 33150, 256)
    starts = [m.start() for m in re.finditer(re.escape(signature), raw)]
    assert len(starts) == 1
    start = starts[0]
    ranges = [struct.unpack_from('<3H', raw, start + n * 6) for n in range(20)]
    extended = struct.unpack_from('<3390H', raw, start + 144)
    assert extended[0] == 39071 and struct.unpack_from('<H', raw, start + 144 + 6780)[0] == 0
    extended = {code: 3776 + i for i, code in enumerate(extended)}

    def lookup(code):
        if code < 128:
            return max(0, code - 32)
        if code < 256:
            return code - 64 if code <= 223 else None
        if code >= 39028:
            return extended.get(code)
        if code >> 8 > 136:
            adjusted = code - int(bool(code & 128))
            return (16742144 + adjusted >> 8) * 188 + (adjusted & 255) + 841 & 65535
        return next((code - lo + base for lo, hi, base in ranges if lo <= code <= hi), None)
    return lookup

def cell(index):
    assert 0 <= index < 7168, index
    x = (index % 16 + index // 1024 * 16) * 38
    y = index // 16 % 64 * 38
    return (x, y, x + 38, y + 38)

def text_decode(raw, reverse):
    at = 0
    out = []
    while at < len(raw):
        width = 2 if 129 <= raw[at] <= 159 or 224 <= raw[at] <= 252 else 1
        code = raw[at:at + width]
        assert len(code) == width
        if code in reverse:
            out.append(reverse[code])
        else:
            out.append(code.decode('cp932'))
        at += width
    return ''.join(out)

def measured_width(text):
    at = pen = extent = 0
    while at < len(text):
        if text.startswith('%s', at):
            extent = max(extent, pen + 149)
            pen += 148
            at += 2
        elif text.startswith('{{', at):
            extent = max(extent, pen + 149)
            pen += 148
            at = text.index('}}', at) + 2
        elif text.startswith(('@r', '@0', '\\'), at):
            at += 2
        else:
            half = text[at].isascii()
            extent = max(extent, pen + (19 if half else 38))
            pen += 18 if half else 37
            at += 1
    return max(pen, extent)

def native_decode(raw, pua_reverse):
    text = raw.decode('utf-8', 'surrogateescape')
    result = []
    for c in text:
        value = ord(c)
        if 56448 <= value <= 56575:
            result.append(chr(983040 + value - 56320))
        else:
            result.append(pua_reverse.get(c, c))
    return ''.join(result)

def canonical_native_tokens(text):
    return ''.join((chr(ord(c) - 983040) if 983040 <= ord(c) < 983168 else c for c in text))

def verify():
    release = load(WORK / 'build-release.json')
    candidate = Path(release['candidate'])
    assert file_sha(candidate) == release['sha256']
    intake = load(WORK / 'intake.json')
    assert file_sha(BASELINE) == intake['baseline']['sha256']
    assert file_sha(DATABASE) == intake['database']['sha256']
    root = f'atmosphere/contents/{TITLE.lower()}/romfs/'
    ips_name = f"atmosphere/exefs_patches/Tsukikage_FD_zhCN/{intake['main']['build_id'].upper()}.ips"
    expected = {root + n for n in ('FONTDATA.BIN', 'FONTDATA.ARC', 'SCRDATA.BIN', 'SCRDATA.ARC')} | {ips_name}
    with zipfile.ZipFile(candidate) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and archive.testzip() is None
        assert all((not n.startswith('/') and '\\' not in n and (':' not in n) and all((v not in ('', '..', '.') for v in n.split('/'))) for n in names))
        assert not any((n.lower().endswith(('.exe', '.bat', '.cmd', '.ps1', '.xci', '.nsp', '.nca', '.keys')) for n in names))
        manifest = json.loads(archive.read('provenance.json'))
        assert manifest['runtime_tested'] is False and manifest['native_code_modified'] is False
        assert manifest['title_id'] == TITLE.lower() and manifest['build_id'] == intake['main']['build_id']
        payload = {name: archive.read(name) for name in names if name.startswith('atmosphere/')}
        assert set(payload) == expected == set(manifest['payload_sha256'])
        checksum = {name: sha for sha, name in (line.split('  ', 1) for line in archive.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert checksum == manifest['payload_sha256'] == release['payload_sha256']
        for name, raw in payload.items():
            assert digest(raw) == checksum[name]
        for source in manifest['font_sources']:
            assert archive.read('字体授权/' + source['license_file']) == Path(source['license_path']).read_bytes()
            assert file_sha(source['path']) == source['sha256']
        assert archive.read('译库授权/LICENSE') == (WORK / 'database/LICENSE').read_bytes()
        script_order, scripts = read_lsd(payload[root + 'SCRDATA.BIN'], payload[root + 'SCRDATA.ARC'])
        original_order, originals = read_lsd((WORK / 'original/romfs/SCRDATA.BIN').read_bytes(), (WORK / 'original/romfs/SCRDATA.ARC').read_bytes())
        font_order, fonts = read_lsd(payload[root + 'FONTDATA.BIN'], payload[root + 'FONTDATA.ARC'])
        original_font_order, original_fonts = read_lsd((WORK / 'original/romfs/FONTDATA.BIN').read_bytes(), (WORK / 'original/romfs/FONTDATA.ARC').read_bytes(), 32)
        assert script_order == original_order and font_order == original_font_order
    plans = load(WORK / 'layout-plan-reviewed.json')
    targets = {(r['script'], r['ordinal'], r['operand']): r for r in plans}
    assert len(targets) == len(plans)
    encoding = load(WORK / 'final-encoding.json')
    reverse = {bytes.fromhex(r['code']): c for c, r in encoding.items()}
    assert len(reverse) == len(encoding)
    found = set()
    counts = Counter()
    reader_rows = []
    for name in script_order:
        before_rows, before_tail = read_scr(originals[name])
        after_rows, after_tail = read_scr(scripts[name])
        assert len(before_rows) == len(after_rows) and before_tail == after_tail == b'\x00'
        assert originals[name][:16] == scripts[name][:16]
        inverse = bytearray(scripts[name][:16])
        counts['scripts'] += 1
        for ordinal, (before, after) in enumerate(zip(before_rows, after_rows, strict=True)):
            off, opcode, ident, operands = before
            _, op_after, id_after, result = after
            assert (opcode, ident) == (op_after, id_after) and len(operands) == len(result)
            counts['instructions'] += 1
            for operand, ((kind, raw), (new_kind, changed)) in enumerate(zip(operands, result, strict=True)):
                assert kind == new_kind
                key = (name.upper(), ordinal, operand)
                target = targets.get(key)
                if target is None:
                    assert raw == changed, (key, hex(opcode))
                    counts['untouched_operands'] += 1
                    continue
                assert kind == 3 and off == target['source_offset'] and (ident == target['id'])
                decoded = text_decode(changed, reverse)
                assert decoded == target['text'], (key, decoded, target['text'])
                assert decoded.replace('\\n', '') == target['template'].replace('\\n', '')
                control_pattern = b'%s|\\\\[a-mo-z]|@r|@0'
                assert re.findall(control_pattern, raw) == re.findall(control_pattern, changed), key
                if opcode == 92:
                    if b',' in raw:
                        assert raw.rpartition(b',')[1:] == changed.rpartition(b',')[1:], key
                if opcode in (90, 252) and operand == 0:
                    frame = target['layout_frame']
                    for page in decoded.split('\\c'):
                        lines = page.split('\\n')
                        assert len(lines) <= frame['max_rows'], (key, 'height')
                        assert all((measured_width(line) <= frame['width'] for line in lines)), (key, 'width', lines)
                        counts['dialogue_pages'] += 1
                        counts['dialogue_rows'] += len(lines)
                reader_rows.append({**target, 'text': decoded})
                counts['planned_text_fields'] += 1
                found.add(key)
            body = bytearray()
            for kind, raw in operands:
                body.append(kind)
                body.extend(raw)
                if kind == 3:
                    body.append(0)
            inverse.extend(struct.pack('<HBH', op_after, len(body) + 5, id_after))
            inverse.extend(body)
        inverse.extend(before_tail)
        assert bytes(inverse) == originals[name]
    assert found == set(targets)
    assert counts['scripts'] == 300 and counts['instructions'] == 162549
    progress('最终ZIP的300份脚本已独立读回：162549条指令身份及所有非计划字段保持，动态姓名、控制码、分支和原点击页界逐项一致；继续核对三套字库和原生文字。')
    native = (WORK / 'original/main.flat').read_bytes()
    lookup = glyph_lookup(native)
    table = fonts['UNICODE_SJIS']
    assert table.startswith((WORK / 'baseline/fonts/UNICODE_SJIS.bin').read_bytes())
    fields = table.split(b'\x00')
    assert fields[-1] == b'' and len(fields) % 2 == 1
    table_rows = [(a.decode('utf-8'), b) for a, b in zip(fields[:-1:2], fields[1:-1:2], strict=True)]
    unicode_codes = {c: raw for c, raw in table_rows}
    for c, row in encoding.items():
        assert unicode_codes[row['pua']] == bytes.fromhex(row['code'])
        assert lookup(int(row['code'], 16)) == row['index']
    records = load(WORK / 'font-build-records.json')
    approved = load(WORK / 'approved-fonts.json')
    images = {}
    font_results = []
    for name, record in records.items():
        image = Image.open(io.BytesIO(fonts[name])).convert('RGBA')
        original = Image.open(io.BytesIO(original_fonts[name])).convert('RGBA')
        assert image.size == original.size == (4256, 2432)
        assert digest(fonts[name]) == record['sha256']
        inverse = image.copy()
        for index, tile in record['cells'].items():
            box = cell(int(index))
            actual = image.crop(box)
            assert digest(actual.tobytes()) == tile['rgba_sha256']
            assert actual.getchannel('A').getbbox() or tile['character'] == '\u3000'
            inverse.paste(original.crop(box), box)
        assert inverse.tobytes() == original.tobytes()
        sample = next((r for r in approved['records'] if r['resource'] == name))
        for item in sample['records']:
            assert digest(image.crop(cell(item['index'])).tobytes()) == item['candidate_rgba_sha256']
            assert digest(image.crop(cell(encoding[item['character']]['index'])).tobytes()) == item['candidate_rgba_sha256']
        for code in range(32, 127):
            box = cell(lookup(code))
            assert image.crop(box).tobytes() == original.crop(box).tobytes()
        for symbol in record['retained_native_symbols']:
            assert image.crop(cell(encoding[symbol['character']]['index'])).tobytes() == original.crop(cell(symbol['index'])).tobytes()
        images[name] = image
        font_results.append({'resource': name, 'required_aliases': len(encoding), 'missing': 0, 'blank': 0, 'clipped': 0, 'approved_native_and_alias_samples_identical': True, 'native_digits_latin_symbols_verified': True, 'undeclared_pixels_original': True})
    for name, raw in fonts.items():
        if name not in records and name != 'UNICODE_SJIS':
            assert raw == original_fonts[name]
    pua_reverse = {row['pua']: c for c, row in encoding.items()}
    writes = read_ips(payload[ips_name])
    native_rows = load(WORK / 'supplement-native-frozen.json')
    assert len(writes) == len(native_rows) == 851
    patched = bytearray(native)
    inverse = bytearray(native)
    for off, raw in writes.items():
        assert off >= intake['main']['segments'][0]['bytes'] and off + len(raw) <= len(patched)
        patched[off:off + len(raw)] = raw
    inverse[:] = patched
    for row in native_rows:
        off = row['offset']
        end = native.index(0, off)
        assert off in writes and len(writes[off]) == end + 1 - off
        raw = bytes(patched[off:end + 1]).split(b'\x00', 1)[0]
        decoded = native_decode(raw, pua_reverse)
        assert canonical_native_tokens(decoded) == canonical_native_tokens(row['translation']), (hex(off), decoded, row['translation'])
        assert not any(patched[off + len(raw):end + 1])
        assert [c for c in canonical_native_tokens(decoded) if ord(c) < 32] == [c for c in canonical_native_tokens(row['source']) if ord(c) < 32]
        assert re.findall('%(?:%|\\d*\\$?[dsf])', decoded) == re.findall('%(?:%|\\d*\\$?[dsf])', row['source'])
        inverse[off:end + 1] = native[off:end + 1]
        counts['native_text_fields'] += 1
    assert bytes(inverse) == native
    code_size = intake['main']['segments'][0]['bytes']
    assert patched[:code_size] == native[:code_size]
    helper = Path(_ptp_config.value('input_acee29a985'))
    spec = importlib.util.spec_from_file_location('independent_soft_breaks', helper)
    auditor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auditor)
    layout = load(REPORT / '软换行复核摘要.json')
    body_audit = auditor.audit(reader_rows, ['\\n'], **layout['audit_options'])
    assert body_audit['status'] == 'PASS', body_audit['failures'][:5]
    sample_text = '天地世界王子公主人心0123456789，。！？'
    preview = Image.new('RGB', (1480, 430), '#ebe7df')
    draw = ImageDraw.Draw(preview)
    label = ImageFont.truetype(_ptp_config.value('input_4f6e5c6dca'), 20)
    for row_number, (name, image) in enumerate(images.items()):
        draw.text((12, row_number * 140 + 6), name + '  成品实际字库：确认十字、原生数字与标点', font=label, fill='#222222')
        for col, c in enumerate(sample_text):
            index = encoding[c]['index'] if c in encoding else lookup(int.from_bytes(c.encode('cp932'), 'big'))
            tile = image.crop(cell(index)).resize((50, 50), Image.Resampling.NEAREST)
            bg = Image.new('RGBA', (50, 50), '#383634')
            bg.alpha_composite(tile)
            preview.paste(bg.convert('RGB'), (12 + col * 58, row_number * 140 + 40))
    preview_path = REPORT / '成品实际字库_十字数字标点.png'
    preview.save(preview_path)
    assert file_sha(SOURCE) == intake['source']['sha256']
    result = {'status': 'PASS', 'candidate': str(candidate), 'bytes': candidate.stat().st_size, 'sha256': file_sha(candidate), 'payload_sha256': checksum, 'statistics': dict(counts), 'font_results': font_results, 'soft_break_readback_audit': body_audit, 'native_code_unchanged': True, 'native_only_declared_text_spans_changed': True, 'source_baseline_database_unchanged': True, 'runtime_tested': False, 'font_preview': str(preview_path), 'runtime_limit': 'No game, emulator or hardware was launched. Isolated A32 parser coordinates are separate CPU evidence.'}
    save(REPORT / '最终候选独立回读.json', result)
    save(WORK / 'verified-release.json', result)
    progress('最终候选独立回读通过：所有计划译文和软换行、三套完整字库、十字样本、数字标点及851条原生文字核验完成；程序指令与非计划资源保持原版，可发布到NS成品目录。')
    print(json.dumps({k: v for k, v in result.items() if k in ('status', 'bytes', 'sha256', 'statistics')}, ensure_ascii=False))
if __name__ == '__main__':
    verify()

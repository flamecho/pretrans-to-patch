import _ptp_source_config_71baaf8fed as _ptp_config
import argparse, json, os, struct, hashlib, re
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from chronostasia_format import read_cached_archive_index
ROOT = Path(__file__).parent
USR = ROOT / 'PSP_GAME/USRDIR'
GLYPH_BYTES = 231
CELL_W = 22
CELL_H = 21
GLYPHS = 8836
SCALE = 8
FONT_PATH = Path(_ptp_config.value('input_8aa5f122ca'))

def glyph_index_pair(lead, trail):
    return (lead - (129 if lead < 161 else 193)) * 188 + trail - 64 - (trail >= 128)

def glyph_pair(ch):
    b = ch.encode('cp932')
    if len(b) != 2:
        raise ValueError(ch)
    return b

def unpack(data):
    vals = []
    for x in data:
        vals += [x & 15, x >> 4]
    return np.array(vals, dtype=np.uint8).reshape(CELL_H, CELL_W)

def bake(ch):
    font = ImageFont.truetype(str(FONT_PATH), 20 * SCALE)
    fill = Image.new('L', (CELL_W * SCALE, CELL_H * SCALE))
    p = ImageDraw.Draw(fill)
    advance = font.getlength(ch)
    x = (CELL_W * SCALE - advance) / 2
    p.text((x, 18.1 * SCALE), ch, font=font, fill=255, anchor='ls', stroke_width=2, stroke_fill=255)
    fill = fill.filter(ImageFilter.MaxFilter(3))
    outer = fill.filter(ImageFilter.MaxFilter(17))
    fill = np.asarray(fill.resize((CELL_W, CELL_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    outer = np.asarray(outer.resize((CELL_W, CELL_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    alpha = np.array([0, 4, 7, 10, 13, 12, 14, 15, 16, 6, 8, 10, 11, 12, 14, 16], dtype=np.float32) / 16
    levels = np.array([0] * 9 + list(range(10, 17)), dtype=np.float32) / 16
    desired = np.maximum(fill, outer)
    rgb = np.divide(fill, desired, out=np.zeros_like(fill), where=desired > 0)
    cost = (desired[:, :, None] - alpha) ** 2 + (fill[:, :, None] - levels * alpha) ** 2 * 2
    idx = np.argmin(cost, axis=2).astype(np.uint8)
    return (idx.reshape(-1)[::2] | idx.reshape(-1)[1::2] << 4).tobytes()

def read_mes_archive(data):
    count = struct.unpack_from('<I', data)[0]
    base = 4 + 8 * count
    out = []
    for i in range(count):
        off, size = struct.unpack_from('<II', data, 4 + 8 * i)
        name = data[base + 64 * i:base + 64 * i + 48].split(b'\x00')[0].decode('ascii')
        out.append((name, off, size))
    return out

def read_res_archive(data):
    out = []
    pos = 4
    while any(data[pos:pos + 24]):
        name = data[pos:pos + 24].split(b'\x00')[0].decode('ascii')
        off, size = struct.unpack_from('<II', data, pos + 24)
        out.append((name, off + 4, size, pos))
        pos += 32
    return out

def parse_mes(data):
    count = struct.unpack_from('<I', data)[0]
    code_base = 4 + count * 6
    addresses = list(struct.unpack_from(f'<{count}I', data, 4))
    ids = list(struct.unpack_from(f'<{count}H', data, 4 + count * 4))
    assert addresses[0] == 3 and data[code_base:code_base + 3] == b'q\x08\x00'
    cmds = []
    pos = code_base + 3
    while pos < len(data) and data[pos]:
        op = data[pos]
        if op < 42:
            end = pos + 3
            ts = None
            text = None
        elif op < 81:
            ts = pos + (2 if op < 50 else 1)
            end = data.find(b'\x00', ts) + 1
            assert end > ts
            text = bytes((v + 32 & 255 for v in data[ts:end - 1])).decode('cp932') if op >= 77 else data[ts:end - 1].decode('cp932')
        else:
            end = pos + 9
            ts = None
            text = None
        cmds.append((pos, end, op, ts, text))
        pos = end
    return (count, code_base, addresses, ids, cmds, pos)

def enc_text(text, cmap):
    text = text.replace(' ', '`')
    out = bytearray()
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '\r':
            i += 1
            continue
        if ch == '\n':
            out.append(10 - 32 & 255)
            i += 1
            continue
        if ord(ch) < 128:
            out.append(ord(ch) - 32 & 255)
            i += 1
            continue
        pair = cmap[ch]
        out.extend((pair[0] - 32 & 255, pair[1] - 32 & 255))
        i += 1
    return bytes(out)

def build_one(data, translations, cmap):
    count, base, addresses, ids, cmds, end = parse_mes(data)
    byoff = translations
    chunks = []
    mapping = {}
    old_end = end - base
    new_rel = 3
    for start, stop, op, ts, text in cmds:
        oldrel = start - base
        mapping[oldrel] = new_rel
        raw = data[start:stop]
        if op >= 77 and text is not None and (start in byoff):
            target = byoff[start]
            body = enc_text(target, cmap)
            raw = bytes([op]) + (data[start + 1:ts] if op < 81 else b'') + body + b'\x00'
        chunks.append(raw)
        new_rel += len(raw)
    mapping[old_end] = new_rel
    newaddr = []
    for a in addresses:
        flag = a & 2147483648
        old = a & 2147483647
        assert old in mapping, (hex(a), hex(old))
        newaddr.append(flag | mapping[old])
    header = struct.pack('<I', count) + struct.pack(f'<{count}I', *newaddr) + struct.pack(f'<{count}H', *ids) + b'q\x08\x00' + b''.join(chunks) + b'\x00'
    assert len(header) == base + new_rel + 1 - 0
    return (header, mapping)

def align(v, a=2048):
    return (v + a - 1) // a * a

def build_mes_archive(trans_by_file, cmap):
    src = (USR / 'MES.DAT').read_bytes()
    entries = read_mes_archive(src)
    built = []
    for name, off, size in entries:
        data = src[off:off + size]
        rows = trans_by_file.get(name, {})
        out, _ = build_one(data, rows, cmap)
        built.append((name, out))
    count = len(built)
    name_base = 4 + 8 * count
    pos = align(name_base + 64 * count)
    out = bytearray(pos)
    struct.pack_into('<I', out, 0, count)
    for i, (name, payload) in enumerate(built):
        pos = align(len(out))
        out.extend(b'\x00' * (pos - len(out)))
        off = pos
        out.extend(payload)
        struct.pack_into('<II', out, 4 + 8 * i, off, len(payload))
        nb = name_base + 64 * i
        out[nb:nb + len(name)] = name.encode('ascii')
    return (bytes(out), built)

def build_res_archive(mes_payloads, font_payload, mes_archive):
    src = (USR / 'RES.DAT').read_bytes()
    entries = read_res_archive(src)
    mes_entries = read_mes_archive(mes_archive)
    original_mes_entries = read_mes_archive((USR / 'MES.DAT').read_bytes())
    original_index = next((src[offset:offset + size] for name, offset, size, _ in entries if name == 'MES.DAT'))
    assert read_cached_archive_index(original_index) == original_mes_entries
    assert len(mes_entries) == len(original_mes_entries)
    cached_index = bytearray(original_index)
    for index, (name, offset, size) in enumerate(mes_entries):
        position = 4 + index * 64
        cached_name = cached_index[position:position + 56].split(b'\x00')[0].decode('ascii')
        assert cached_name == name
        struct.pack_into('<II', cached_index, position + 56, offset, size)
    assert read_cached_archive_index(cached_index) == mes_entries
    first_offset = entries[0][1]
    assert all(((offset - 4) % 64 == 0 for _, offset, _, _ in entries))
    assert (len(src) - 4) % 64 == 0
    out = bytearray(src[:first_offset])
    for index, (name, offset, size, _) in enumerate(entries):
        if name == 'FONT0.IMG':
            payload = font_payload
        elif name == 'MES.DAT':
            payload = bytes(cached_index)
        elif name in mes_payloads:
            payload = mes_payloads[name]
        else:
            payload = src[offset:offset + size]
        aligned_offset = align(len(out) - 4, 64) + 4
        out.extend(b'\x00' * (aligned_offset - len(out)))
        out.extend(payload)
        struct.pack_into('<24sII', out, 4 + 32 * index, name.encode('ascii'), aligned_offset - 4, len(payload))
    final_size = align(len(out) - 4, 64) + 4
    out.extend(b'\x00' * (final_size - len(out)))
    struct.pack_into('<I', out, 0, len(out) - 4)
    return bytes(out)

def build_font(cmap):
    from fontTools.ttLib import TTFont
    with TTFont(str(FONT_PATH)) as font_source:
        coverage = font_source.getBestCmap()
        missing = [ch for ch in cmap if ord(ch) not in coverage]
    assert not missing, ('Selected font does not cover mapped characters', missing)
    original = bytearray((ROOT / 'FONT0.IMG').read_bytes())
    out = bytearray(original)
    for ch, pair in cmap.items():
        idx = glyph_index_pair(*pair)
        assert 0 <= idx < GLYPHS
        out[idx * GLYPH_BYTES:(idx + 1) * GLYPH_BYTES] = bake(ch)
    return bytes(out)

def collect_mapping(trans_by_file, eboot_sources):
    texts = []
    vis = json.loads((ROOT / 'visible_records.json').read_text(encoding='utf-8'))
    texts += [r['text'] for r in vis]
    texts += [target for rows in trans_by_file.values() for target in rows.values()]
    texts += eboot_sources
    elf = (ROOT / 'EBOOT.ELF').read_bytes()
    ascii_pairs = elf[776960:777150]
    assert len(ascii_pairs) == 95 * 2
    texts.append(''.join((ascii_pairs[i:i + 2].decode('cp932') for i in range(0, len(ascii_pairs), 2))))
    used = set()
    for text in texts:
        if not text:
            continue
        for ch in text:
            if ord(ch) > 127:
                try:
                    used.add(tuple(glyph_pair(ch)))
                except UnicodeEncodeError:
                    pass
    chars = sorted({ch for text in texts for ch in text if ord(ch) > 127})
    cmap = {}
    candidates = []
    for lead in list(range(129, 160)) + list(range(224, 253)):
        for trail in list(range(64, 127)) + list(range(128, 253)):
            pair = (lead, trail)
            idx = glyph_index_pair(*pair)
            if idx < 0 or idx >= GLYPHS or pair in used:
                continue
            try:
                bytes(pair).decode('cp932')
            except UnicodeDecodeError:
                continue
            candidates.append(pair)
    for ch in chars:
        try:
            pair = glyph_pair(ch)
            if glyph_index_pair(*pair) >= GLYPHS:
                pair = None
            else:
                try:
                    bytes(pair).decode('cp932')
                except UnicodeDecodeError:
                    pair = None
        except (UnicodeEncodeError, ValueError):
            pair = None
        if pair is not None:
            cmap[ch] = pair
    fresh = [ch for ch in chars if ch not in cmap]
    assert len(fresh) <= len(candidates), (len(fresh), len(candidates))
    for ch, pair in zip(fresh, candidates):
        cmap[ch] = pair
    return (cmap, used, fresh)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'build_eboot_ready')
    parser.add_argument('--glyph-map', type=Path, default=ROOT / 'glyph_map_eboot_ready.json')
    parser.add_argument('--eboot-translations', type=Path, default=ROOT / 'eboot_translations.json')
    parser.add_argument('--extra-texts', type=Path)
    args = parser.parse_args()
    rows = json.loads((ROOT / 'translations_prepared.json').read_text(encoding='utf-8'))
    trans = defaultdict(dict)
    for r in rows:
        if r['opcode'] >= 77 and r['target'] is not None:
            trans[r['file']][r['offset']] = r['target']
    inv = json.loads((ROOT / 'eboot_text_inventory.json').read_text(encoding='utf-8'))
    eboot_trans = json.loads(args.eboot_translations.read_text(encoding='utf-8'))
    eboot_texts = [x['source'] for x in inv]
    eboot_texts += [x['source'] for x in eboot_trans]
    eboot_texts += [x['target'] for x in eboot_trans if x.get('target') is not None]
    if args.extra_texts:
        eboot_texts += json.loads(args.extra_texts.read_text(encoding='utf-8'))
    cmap, used, fresh = collect_mapping(trans, eboot_texts)
    args.glyph_map.write_text(json.dumps({ch: [p[0], p[1], glyph_index_pair(*p)] for ch, p in cmap.items()}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    mes, built = build_mes_archive(trans, cmap)
    font = build_font(cmap)
    res = build_res_archive({name: p for name, p in built if name in {x[0] for x in read_res_archive((USR / 'RES.DAT').read_bytes())}}, font, mes)
    out = args.output
    out.mkdir(exist_ok=True)
    (out / 'MES.DAT').write_bytes(mes)
    (out / 'RES.DAT').write_bytes(res)
    (out / 'FONT0.IMG').write_bytes(font)
    report = {'source_mes_sha256': hashlib.sha256((USR / 'MES.DAT').read_bytes()).hexdigest(), 'built_mes_sha256': hashlib.sha256(mes).hexdigest(), 'source_res_sha256': hashlib.sha256((USR / 'RES.DAT').read_bytes()).hexdigest(), 'built_res_sha256': hashlib.sha256(res).hexdigest(), 'new_glyphs': len(fresh), 'mapped_chars': len(cmap), 'mes_size': len(mes), 'res_size': len(res), 'includes_eboot_targets': True}
    (out / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()

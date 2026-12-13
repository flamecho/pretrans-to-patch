"""Finish one same-family composite and merge guarded literal deltas."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import re
from pathlib import Path
from make_font_preview import WORK, REPORT, FONTS, read_uf, write_uf, utf8key, bake_glyph_round, decode_glyph
import numpy as np
from native_supplements import DISPLAY, DIAGNOSTICS
from build_fonts import progress
import _lib
_lib.__path__.append(_ptp_config.value('input_4aa9555b62'))
from audit_current import apply_ips

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def ips_delta(before, after):
    assert len(before) == len(after)
    output = bytearray(b'PATCH')
    ranges = []
    p = 0
    while p < len(before):
        if before[p] == after[p]:
            p += 1
            continue
        start = p
        end = p + 1
        while end < len(before) and end - start < 65535:
            q = end
            while q < min(len(before), end + 8) and before[q] == after[q]:
                q += 1
            if q == min(len(before), end + 8):
                break
            end = q + 1
        payload = after[start:end]
        assert start + 256 != 4542278
        output.extend((start + 256).to_bytes(3, 'big') + len(payload).to_bytes(2, 'big') + payload)
        ranges.append((start, end))
        p = end
    output.extend(b'EOF')
    assert apply_ips(bytes(output), before)[0] == after
    return (bytes(output), ranges)

def main():
    out = WORK / 'final'
    out.mkdir(exist_ok=True)
    folder = out / 'fonts'
    folder.mkdir(exist_ok=True)
    report = json.loads((WORK / 'fonts-final-r1/font_build_report.json').read_text('utf-8'))
    required = set(report['required_characters']) | {'ヴ'}
    for name, entry in report['fonts'].items():
        blob = (WORK / 'fonts-final-r1' / name).read_bytes()
        face = read_uf(blob)
        spec = entry['spec']
        idx = face.mapping[utf8key('ヴ')]
        width, height = face.glyphs[idx][:2]
        width = max(width, 63 if name == 'advfont1.ffu' else 86 if name == 'msgfont.ffu' else 30)
        palette = [tuple(face.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
        layers = []
        for c in 'ウ゛ガ':
            packed = bake_glyph_round(c, FONTS / spec['font'], width, height, palette, raster_size=spec['raster_size'], baseline=spec['baseline'], embolden=spec['embolden'], outline=spec['outline'], centering='advance', supersample=4)
            arr = np.frombuffer(packed, dtype=np.uint8)
            layers.append(np.stack((arr >> 4, arr & 15), axis=1).reshape(height, -1))
        pal = np.array(palette, dtype=np.float32) / 255
        values = np.stack((pal[:, 0] * pal[:, 3], pal[:, 3]), axis=1)
        ink = lambda a: (pal[a, 0] > 0.63) & (pal[a, 3] > 0.47)
        right_mark = np.where(ink(layers[1]))[1].max()
        right_reference = np.where(ink(layers[2]))[1].max()
        shift = int(right_reference - right_mark)
        transparent = next((i for i, p in enumerate(palette) if not p[3]))
        shifted = np.full(layers[1].shape, transparent, dtype=np.uint8)
        shifted[:, shift:] = layers[1][:, :-shift]
        assert not np.any(pal[layers[1][:, -shift:], 3] > 0.13)
        layers[1] = shifted
        target = np.maximum(values[layers[0]], values[layers[1]])
        costs = ((target[:, :, None, :] - values[None, None, :, :]) ** 2).sum(axis=-1)
        merged = np.argmin(costs, axis=2).astype(np.uint8)
        face.glyphs[idx] = (width, height, (merged[:, ::2] << 4 | merged[:, 1::2]).tobytes())
        payload = write_uf(face)
        check = read_uf(payload)
        assert check.mapping == face.mapping and write_uf(check) == payload
        old = read_uf(blob)
        assert all((a == b for j, (a, b) in enumerate(zip(old.glyphs, check.glyphs, strict=True)) if j != idx))
        (folder / name).write_bytes(payload)
        entry.update(sha256=hashlib.sha256(payload).hexdigest(), bytes=len(payload), required=len(required), input_vu='same-family ウ and ゛ masks composed at approved common baseline; mark right edge aligned to same-family ガ', composite_index=idx)
        entry['stats'].pop('input_only_original_vu', None)
        entry['stats']['same_family_composite_vu'] = 1
        retained = entry['dormant_retained_originals']
        removed = [row for row in retained if row['char'] == 'ヴ']
        assert len(removed) == 1
        entry['dormant_retained_originals'] = [row for row in retained if row['char'] != 'ヴ']
        entry['stats']['dormant_original_uncovered'] -= len(removed)
        for char in required:
            assert utf8key(char) in check.mapping
            assert char.isspace() or decode_glyph(payload, char).getchannel('A').getbbox(), (name, char)
    report['required_characters'] = ''.join(sorted(required))
    save(out / 'font_report.json', report)
    original = (WORK / 'source/main.flat').read_bytes()
    baseline = (WORK / 'baseline/main.patched.flat').read_bytes()
    patched = bytearray(baseline)
    ledger = []
    spans = []
    for role, items in (('visible_native_ui', DISPLAY), ('output_diagnostic', DIAGNOSTICS)):
        for at, (source, target) in sorted(items.items()):
            source_bytes = source.encode('utf-8') + b'\x00'
            assert original[at:at + len(source_bytes)] == source_bytes, (hex(at), source)
            assert baseline[at:at + len(source_bytes)] == source_bytes, (hex(at), 'already edited')
            output = target.encode('utf-8') + b'\x00'
            assert len(output) <= len(source_bytes), (hex(at), len(output), len(source_bytes))
            verbs = '%[-+ #0-9.*]*[a-zA-Z]|#[A-Za-z]+\\[[^\\]]*\\]|#n'
            assert re.findall(verbs, source) == re.findall(verbs, target), (source, target)
            patched[at:at + len(source_bytes)] = output.ljust(len(source_bytes), b'\x00')
            spans.append((at, at + len(source_bytes)))
            ledger.append({'offset': hex(at), 'source': source, 'target': target, 'role': role, 'origin': '本轮结合原生显示表和剧情专名直接补译', 'capacity': len(source_bytes)})
    p = 0
    for a, b in sorted(spans):
        assert p <= a and patched[p:a] == baseline[p:a]
        p = b
    assert patched[p:] == baseline[p:]
    payload, ranges = ips_delta(original, bytes(patched))
    (out / 'main.patched.flat').write_bytes(patched)
    (out / 'system.ips').write_bytes(payload)
    save(out / 'native_supplements.json', {'rows': ledger, 'visible_count': len(DISPLAY), 'diagnostic_count': len(DIAGNOSTICS), 'merged_nonoverlapping_ips_ranges': ranges, 'baseline_nonliteral_bytes_unchanged': True, 'runtime_tested': False})
    progress(f'三套完整寒蝉字库已补齐姓名输入用ヴ（同字体字形合成）；原生补译{len(DISPLAY)}条显示文案及{len(DIAGNOSTICS)}条输出诊断已合并，原IPS其他改动全部保留。')
if __name__ == '__main__':
    main()

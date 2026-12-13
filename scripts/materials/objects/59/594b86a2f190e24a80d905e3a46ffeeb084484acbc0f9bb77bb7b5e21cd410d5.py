"""Bake approved native fonts, preserving sample records and native index contracts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import sys
from make_font_preview import WORK, ROOT, REPORT, FONTS, SAMPLE, UF, read_uf, write_uf, utf8key, TTFont, bake_glyph_round, decode_glyph
from _lib.indexed_uf_raster import GlyphClippingError
from native_supplements import DISPLAY, DIAGNOSTICS

def save(path, obj):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def progress(message):
    line = '\n- ' + datetime.now().astimezone().isoformat(timespec='seconds') + '：猛獣使いと王子様：' + message + '\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_c67b0b6e62'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(message, flush=True)

def main():
    selected = json.loads((REPORT / '字体方案_系统圆体修订_r2.json').read_text('utf-8'))
    required = set(json.loads((REPORT / '字形预检候选集合.json').read_text('utf-8'))['characters'])
    for source, target in (*DISPLAY.values(), *DIAGNOSTICS.values()):
        required.update((c for c in target if ord(c) >= 32))
    image = (WORK / 'baseline/main.patched.flat').read_bytes()
    for start, count, stride in ((2659124, 46, 184), (3110012, 46, 184)):
        for i in range(count):
            raw = image[start + i * stride:]
            text = raw[:raw.index(0)].decode('utf-8')
            required.update(text)
    required.discard('ヴ')
    out = WORK / 'fonts-final-r1'
    out.mkdir(exist_ok=False)
    summaries = {}
    for name in ('advfont1.ffu', 'msgfont.ffu', 'sysfont.ffu'):
        entry = selected[name]
        if name == 'sysfont.ffu':
            spec, sample_path = (entry['spec'], Path(entry['sample_ffu']))
        else:
            spec, sample_path = (entry['spec'], Path(entry['sample_ffu']))
        original = read_uf((WORK / 'source/members/SYSTEM.cpk/window/font' / name).read_bytes())
        baseline = read_uf((WORK / 'baseline/fonts' / name).read_bytes())
        sample = read_uf(sample_path.read_bytes())
        assert all((baseline.mapping[k] == v for k, v in original.mapping.items()))
        assert baseline.prefix == original.prefix and baseline.footer == original.footer
        font_path = FONTS / spec['font']
        with TTFont(font_path) as ttf:
            cmap = ttf.getBestCmap()
        missing = sorted((c for c in required if ord(c) not in cmap))
        assert not missing, (name, missing)
        face = UF(original.header, original.prefix, original.footer, list(baseline.glyphs), dict(baseline.mapping))
        palette = [tuple(face.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
        chars = {}
        for code, index in face.mapping.items():
            text = code.to_bytes(max(1, (code.bit_length() + 7) // 8), 'big').decode('utf-8')
            assert len(text) == 1
            chars[text] = index
        for char in sorted(required):
            if char not in chars:
                chars[char] = len(face.glyphs)
                face.mapping[utf8key(char)] = len(face.glyphs)
                face.glyphs.append((30, 33, b''))
        sizes = (63, 66) if name == 'advfont1.ffu' else (85, 106) if name == 'msgfont.ffu' else (30, 33)
        stats, exceptions, resized = (Counter(), [], [])
        ordered = sorted(chars)
        for n, char in enumerate(ordered, 1):
            idx = chars[char]
            if char in SAMPLE:
                face.glyphs[idx] = sample.glyphs[sample.mapping[utf8key(char)]]
                stats['approved_samples_reused'] += 1
                continue
            if ord(char) not in cmap:
                assert char not in required
                stats['dormant_original_uncovered'] += 1
                exceptions.append({'char': char, 'codepoint': f'U+{ord(char):04X}', 'reason': 'not required; selected cmap lacks this original multilingual symbol'})
                continue
            width, height = original.glyphs[idx][:2] if idx < len(original.glyphs) else sizes
            original_size = (width, height)
            if char.isspace():
                transparent = next((i for i, p in enumerate(palette) if p[3] == 0))
                face.glyphs[idx] = (width, height, bytes([transparent * 17]) * ((width + 7) // 8 * 4 * height))
                stats['spaces'] += 1
                continue
            failure = None
            for attempt in range(5):
                try:
                    pixels = bake_glyph_round(char, font_path, width, height, palette, raster_size=spec['raster_size'], baseline=spec['baseline'], embolden=spec['embolden'], outline=spec['outline'], centering='advance', supersample=4)
                    failure = None
                    break
                except GlyphClippingError as error:
                    failure = error
                    left, top, right, bottom = error.bounds
                    if top < 0:
                        break
                    extra_width = math.ceil(2 * max(-left, right - width, 0))
                    extra_height = math.ceil(max(bottom - height, 0))
                    if not extra_width and (not extra_height):
                        break
                    width += extra_width
                    height += extra_height
                    assert 0 < width < 256 and 0 < height < 256
            if failure:
                if char in required or '㐀' <= char <= '鿿':
                    raise failure
                stats['dormant_original_top_clipping'] += 1
                exceptions.append({'char': char, 'codepoint': f'U+{ord(char):04X}', 'reason': 'unused original multilingual glyph exceeds approved shared baseline; original retained', 'bounds': failure.bounds})
                continue
            face.glyphs[idx] = (width, height, pixels)
            if original_size != (width, height):
                resized.append({'char': char, 'before': original_size, 'after': [width, height], 'reason': 'storage extent only; raster size/shared baseline preserved'})
            stats['rerasterized'] += 1
            if n % 1000 == 0:
                print(name, n, '/', len(ordered), dict(stats), flush=True)
            if n % 4000 == 0:
                progress(f'{name} 正在生成：已检查 {n}/{len(ordered)} 个映射；保留已确认十字样本和共同基线。')
        assert utf8key('ヴ') in face.mapping
        stats['input_only_original_vu'] = 1
        data = write_uf(face)
        path = out / name
        with path.open('xb') as stream:
            stream.write(data)
        check = read_uf(path.read_bytes())
        assert write_uf(check) == data and check.mapping == face.mapping
        assert check.header[8:16] == original.header[8:16]
        assert check.prefix == original.prefix and check.footer == original.footer
        assert all((check.mapping[k] == idx for k, idx in baseline.mapping.items()))
        for char in SAMPLE:
            assert check.glyphs[check.mapping[utf8key(char)]] == sample.glyphs[sample.mapping[utf8key(char)]]
        for char in required:
            assert utf8key(char) in check.mapping
            im = decode_glyph(data, char)
            assert char.isspace() or im.getchannel('A').getbbox(), (name, char)
        summaries[name] = {'spec': spec, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'required': len(required), 'glyphs': len(check.glyphs), 'mapping_range_count': int.from_bytes(data[2:4], 'little'), 'stats': dict(stats), 'storage_growth': resized, 'dormant_retained_originals': exceptions, 'approved_sample_records_exact': True, 'runtime_tested': False}
        save(out / (name + '.json'), summaries[name])
        progress(f'{name} 完整字库生成并回读通过：{len(check.glyphs)}字形，必需字符{len(required)}，十字样本记录完全一致。')
    save(out / 'font_build_report.json', {'fonts': summaries, 'required_characters': ''.join(sorted(required)), 'runtime_tested': False})
if __name__ == '__main__':
    main()

"""Bake the approved faces into required Han glyphs, retaining native metrics.

Existing Latin, kana input alphabet and special controller symbols retain their
original native records. They have separate proportional/halfwidth metrics and
were not part of the approved Han replacement. No cell or advance is enlarged.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from project import *
from font_format import read_font, decode, utf8key
from make_font_preview import CONFIGS, FONT_ROOT, SAMPLE, independent_decode
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(_ptp_config.value('input_b79a05dac0'))))
from indexed_uf_raster import bake_glyph_round

def texts_and_chars():
    texts = []
    with (WORK / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8') as handle:
        for line in handle:
            row = json.loads(line)
            texts.extend((v['text'] for v in row['variants']))
    for name in ('other_targets', 'table_targets'):
        texts.extend((r['target'] for r in json.loads((WORK / f'wording_review/{name}.json').read_text('utf-8'))))
    texts.extend(('新建存档数据', '片桐枫', SAMPLE))
    chars = set(''.join((legacy.MACRO_RE.sub('', t).replace('#n', '') for t in texts)))
    chars.difference_update('\r\n\t')
    return (texts, chars)

def pack_font(source, glyph_map):
    native = read_font(source)
    ranges = []
    records = bytearray()
    pixels = bytearray()
    for index, (key, g) in enumerate(sorted(glyph_map.items())):
        if ranges and ranges[-1][1] == key:
            ranges[-1][1] += 1
        else:
            ranges.append([key, key + 1, index])
        assert len(g['bytes']) <= 65535
        records.extend(struct.pack('<BBHI', g['width'], g['height'], len(g['bytes']), len(pixels)))
        pixels.extend(g['bytes'])
    rs = 32 + len(native['prefix'])
    table = rs + len(ranges) * 12
    bitmap = table + len(records)
    end = bitmap + len(pixels)
    header = bytearray(source[:32])
    struct.pack_into('<HI', header, 2, len(ranges), len(glyph_map))
    struct.pack_into('<4I', header, 16, end, rs, table, bitmap)
    return bytes(header) + native['prefix'] + b''.join((struct.pack('<3I', *r) for r in ranges)) + records + pixels + native['footer']

def main():
    state = json.loads((WORK / 'wording_review/state.json').read_text('utf-8'))
    assert state['wording_frozen']
    texts, required = texts_and_chars()
    reports = []
    out = WORK / 'fonts_final'
    out.mkdir(exist_ok=True)
    dump('fonts_final/required_characters.json', sorted(required, key=ord))
    for cfg in CONFIGS:
        dest = out / cfg['native']
        evidence = out / (cfg['native'] + '.json')
        prior = None
        if dest.exists() and evidence.exists():
            old = json.loads(evidence.read_text('utf-8'))
            if old['required_sha256'] == sha(''.join(sorted(required)).encode('utf-8')) and old['font_sha256'] == sha(dest.read_bytes()):
                reports.append(old)
                continue
            assert old['font_sha256'] == sha(dest.read_bytes())
            assert all((old[k] == cfg[k] for k in cfg))
            prior = old
        raw = (WORK / 'original_fonts' / cfg['native']).read_bytes()
        native = read_font(raw)
        glyphs = {k: dict(native['glyphs'][i]) for k, i in native['mapping'].items()}
        if prior:
            cached = read_font(dest.read_bytes())
            glyphs = {k: dict(cached['glyphs'][i]) for k, i in cached['mapping'].items()}
        face = FONT_ROOT / cfg['font']
        with TTFont(face) as tt:
            cmap = tt.getBestCmap()
        default = native['glyphs'][native['mapping'][utf8key('少')]]
        requested = sorted(required | set(SAMPLE), key=utf8key)
        baked = []
        retained = []
        missing = []
        failed = []
        for char in requested:
            key = utf8key(char)
            if prior and char in prior['replaced_characters']:
                baked.append(char)
                continue
            if prior and char in prior['retained_required_characters']:
                retained.append(char)
                continue
            replace = bool(re.match('[\\u2e80-\\u303f\\u3400-\\u9fff\\uf900-\\ufaff]', char))
            if cfg['native'] == 'sysfont.ffu' and char in '「『【' and (key in glyphs):
                retained.append(char)
                continue
            if not replace and key in glyphs:
                retained.append(char)
                continue
            if ord(char) not in cmap:
                if key in glyphs:
                    retained.append(char)
                else:
                    missing.append(char)
                continue
            old = glyphs.get(key, default)
            width, height = (old['width'], old['height'])
            draw_width = max(default['width'], width)
            try:
                pixels = bake_glyph_round(char, face, draw_width, height, native['palette'], raster_size=cfg['raster_size'], baseline=cfg['baseline'], embolden=cfg['embolden'], outline=cfg['outline'], edge_softness=cfg['edge_softness'], supersample=4)
                if width != draw_width:
                    import numpy as np
                    stride = (draw_width + 7) // 8 * 8
                    p = np.frombuffer(pixels, dtype=np.uint8).reshape(height, stride // 2)
                    indices = np.empty((height, stride), dtype=np.uint8)
                    indices[:, ::2] = p >> 4
                    indices[:, 1::2] = p & 15
                    alpha = np.array(native['palette'], dtype=np.uint8)[indices[:, width:draw_width], 3]
                    assert not alpha.any(), ('native punctuation crop removes ink', char)
                    stride2 = (width + 7) // 8 * 8
                    q = np.full((height, stride2), native['transparent_index'], dtype=np.uint8)
                    q[:, :width] = indices[:, :width]
                    pixels = (q[:, ::2] << 4 | q[:, 1::2]).tobytes()
            except (ValueError, AssertionError) as error:
                failed.append({'char': char, 'cell': [width, height], 'error': str(error)})
                continue
            extra = old['bytes'][old['pixel_bytes']:]
            glyphs[key] = {'width': width, 'height': height, 'bytes': pixels + extra}
            baked.append(char)
            if len(baked) % 500 == 0:
                progress(f"{cfg['native']}已按批准参数烘焙{len(baked)}字，保持原字格/advance及共同基线。")
        diagnostic = {'native': cfg['native'], 'missing': missing, 'clipping': failed, 'baked': len(baked), 'retained': len(retained)}
        dump('fonts_final/' + cfg['native'] + '.diagnostic.json', diagnostic)
        assert not missing and (not failed), diagnostic
        blob = pack_font(raw, glyphs)
        dest.write_bytes(blob)
        parsed = read_font(blob)
        assert parsed['prefix'] == native['prefix'] and parsed['footer'] == native['footer']
        for key, index in native['mapping'].items():
            a = native['glyphs'][index]
            b = parsed['glyphs'][parsed['mapping'][key]]
            assert (a['width'], a['height']) == (b['width'], b['height'])
            assert a['bytes'][a['pixel_bytes']:] == b['bytes'][b['pixel_bytes']:]
        approved = read_font((WORK / 'font_previews/proposal_v2' / (cfg['native'] + '.candidate_sample.ffu')).read_bytes())
        for char in SAMPLE:
            assert parsed['glyphs'][parsed['mapping'][utf8key(char)]]['bytes'] == approved['glyphs'][approved['mapping'][utf8key(char)]]['bytes']
        assert all((utf8key(c) in parsed['mapping'] for c in required))
        proofs = []
        for char in SAMPLE + '，爱与希望。':
            im, record = independent_decode(dest, char)
            proofs.append({'char': char, **record})
        report = {**cfg, 'required_sha256': sha(''.join(sorted(required)).encode('utf-8')), 'required': len(required), 'replaced_characters': baked, 'retained_required_characters': retained, 'missing': [], 'source_font_sha256': sha(face.read_bytes()), 'native_source_sha256': sha(raw), 'font_sha256': sha(blob), 'glyph_count': len(glyphs), 'approved_ten_records_identical': True, 'native_metrics_preserved': True, 'sample_readback': proofs, 'runtime_tested': False}
        evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        reports.append(report)
        progress(f"{cfg['native']}完整资源已写入并独立回读：所需{len(required)}字均有原生映射，批准十字记录完全一致。")
    dump('fonts_final/font_build_report.json', reports)
if __name__ == '__main__':
    main()

"""Render selected final strings from packaged glyphs and native CPU positions.

Neutral proof sheet only: not a game screenshot or a GPU/native UI test.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_06afedc74d as _ptp_config
from io import BytesIO
import json
from pathlib import Path
import re
import zipfile
from PIL import Image, ImageDraw, ImageFont
from probe_native_layout import NativeProbe
from verify_release import ROM, IPS, unpack, glyph_index, box, apply_ips, BUILD
WORK = Path(__file__).resolve().parent

def main():
    candidate = json.loads((WORK / 'release_candidate_receipt.json').read_text('utf-8'))['candidate']
    font = json.loads((WORK / 'fonts_ready/proof.json').read_text('utf-8'))
    records = [json.loads(s) for s in (WORK / 'layout_ready/records.jsonl').open(encoding='utf-8')]
    original = (WORK / 'main.flat').read_bytes()
    with zipfile.ZipFile(candidate) as z:
        assets = unpack(z.read(ROM + 'FONTDATA.BIN'), z.read(ROM + 'FONTDATA.ARC'))
        native, _ = apply_ips(original, z.read(IPS))
    atlas = Image.open(BytesIO(assets['FONTMARU'])).convert('RGBA')
    probe = NativeProbe(native=native, unicode_table=assets['UNICODE_SJIS'])
    samples = [('COM004', 379), ('COM004', 397), ('COM021', 427), ('COM032', 113), ('YAMA023', 453), ('KYO046', 560)]
    canvas = Image.new('RGB', (1952, 6 * 250 + 80), '#18202a')
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(_ptp_config.value('input_80e5f07666'), 24)
    draw.text((24, 12), '最终ZIP字库与原生CPU排字位置 · 静态附核（非游戏截图）', font=label, fill='white')
    evidence = []
    for n, (script, ident) in enumerate(samples):
        row = next((r for r in records if r['script'] == script and r.get('id') == ident))
        names = iter([s[2] for s in row.get('name_spans', [])])
        text = re.sub('%s|@GameFirst', lambda m: next(names), row['text'])
        encoded = b''.join((bytes.fromhex(font['character_encoding'][c]) if c in font['character_encoding'] else c.encode('cp932') for c in text))
        layout = probe.layout(encoded, width=row['surface']['width'], height=row['surface']['height'])
        y = 65 + n * 250
        draw.text((24, y), f'{script} / ID {ident}', font=label, fill='#9edaff')
        draw.rectangle((24, y + 42, 24 + row['surface']['width'], y + 230), outline='#617588')
        for point in layout['points']:
            index = glyph_index(native, int(point['code'], 16))
            assert index is not None
            tile = atlas.crop(box(index, 60))
            canvas.paste(tile, (24 + point['x'], y + 47 + point['y']), tile)
        evidence.append({'script': script, 'id': ident, 'default_name_preview': text, 'native_glyph_positions': layout['points']})
    target = WORK / 'final_typography_static.png'
    canvas.resize((1171, 948), Image.Resampling.LANCZOS).save(target)
    (WORK / 'final_typography_static.json').write_text(json.dumps({'runtime_tested': False, 'samples': evidence}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(str(target))
if __name__ == '__main__':
    main()

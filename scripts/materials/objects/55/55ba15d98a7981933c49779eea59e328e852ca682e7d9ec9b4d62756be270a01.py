"""Check decoded native palette transparency/fill against independent PIL masks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import math
import struct
import hashlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from bws_ffu_font import read_uf, utf8key
root = Path(__file__).resolve().parents[1]
font_path = root / 'resources/fonts/LXGWWenKai-Regular.ttf'
all_proof = {}
for game in ('mouju', 'beasts'):
    w = root / (_ptp_config.value('input_1969dcc749') + game)
    proof = json.loads((w / 'fonts_ready/proof.json').read_text('utf-8'))
    rows = {}
    required = set(json.loads((w / 'targets/proof.json').read_text('utf-8'))['required_characters'])
    for name, meta in proof['fonts'].items():
        raw = (w / 'fonts_ready' / name).read_bytes()
        f = read_uf(raw)
        palette = np.array([list(f.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)], dtype=np.uint16)
        face = ImageFont.truetype(str(font_path), meta['font_size'])
        stats = {'glyphs': 0, 'transparent_pixels': 0, 'solid_fill_pixels': 0, 'max_intensity_error': 0}
        for c in sorted(required):
            if c.isspace():
                continue
            width, height, packed = f.glyphs[f.mapping[utf8key(c)]]
            stride = (width + 7) // 8 * 8
            b = np.frombuffer(packed, dtype=np.uint8)
            indices = np.empty(len(b) * 2, dtype=np.uint8)
            indices[::2] = b >> 4
            indices[1::2] = b & 15
            actual = palette[indices]
            mask = Image.new('L', (stride, height))
            left, top, right, bottom = face.getbbox(c, anchor='ls')
            origin = max(0, -left)
            ImageDraw.Draw(mask).text((origin, meta['baseline']), c, font=face, fill=255, anchor='ls')
            expected = np.frombuffer(mask.tobytes(), dtype=np.uint8)
            transparent = expected == 0
            solid = expected == 255
            assert np.all(actual[transparent, 3] == 0), (game, name, c, 'opaque background')
            assert np.all(actual[solid, :] == 255), (game, name, c, 'hollow/incorrect solid fill')
            intensity = actual[:, :3].max(axis=1).astype(np.int32) * actual[:, 3].astype(np.int32) / 255
            error = float(np.max(np.abs(intensity - expected)))
            assert error <= 24, (game, name, c, error)
            stats['max_intensity_error'] = max(stats['max_intensity_error'], error)
            stats['glyphs'] += 1
            stats['transparent_pixels'] += int(transparent.sum())
            stats['solid_fill_pixels'] += int(solid.sum())
        rows[name] = {**stats, 'sha256': hashlib.sha256(raw).hexdigest(), 'palette_bgra': palette.tolist(), 'transparent_index': int(np.argmin(palette[:, 3])), 'native_range_count': struct.unpack_from('<H', raw, 2)[0], 'font_size': meta['font_size'], 'baseline': meta['baseline']}
    result = {'fonts': rows, 'runtime_tested': False, 'verification': '实际原生BGRA调色板解码；检查背景全透明、实心笔画白色不透明及AA强度，非仅比较同一构建器返回值'}
    (w / 'font_palette_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    all_proof[game] = rows
    print(game, json.dumps({name: {k: v for k, v in meta.items() if k not in ('palette_bgra', 'sha256')} for name, meta in rows.items()}, ensure_ascii=False), flush=True)

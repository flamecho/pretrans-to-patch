"""Rerasterize the user's heavier/smoother revision as native preview UF files."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from copy import deepcopy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
PREVIOUS = WORK / 'font_preview_v1'
OUTPUT = WORK / 'font_preview_v2'
ROOT = WORK.parent
SKILL = Path(_ptp_config.value('input_cedbd21a57'))
sys.path.insert(0, str(SKILL))
from _lib.uf_font import Font, read_font, write_font, utf8key
from _lib.indexed_uf import decode_glyph
from preview_raster import bake_glyph_round
from make_font_preview import TEN, metrics, strip, sha

def verify_bold_source(font):
    previous = json.loads((ROOT / 'resources/fonts/source-han-sans/来源与校验.json').read_text('utf-8'))
    saved, = [r for r in previous['files'] if Path(r['path']).name == font.name]
    data = font.read_bytes()
    assert sha(data) == saved['sha256']
    blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
    revision = saved['revision']
    url = 'https://api.github.com/repos/adobe-fonts/source-han-sans/contents/OTF/SimplifiedChinese/SourceHanSansSC-Bold.otf?ref=' + revision
    request = urllib.request.Request(url, headers={'User-Agent': 'VN-font-source-audit/1.0'})
    with urllib.request.urlopen(request, timeout=30) as response:
        remote = json.load(response)
    assert remote['sha'] == blob and remote['size'] == len(data)
    return dict(saved, verified_metadata_url=url, git_blob_verified=blob, license='SIL Open Font License 1.1', checked_at=datetime.now().astimezone().isoformat(timespec='seconds'))

def main():
    OUTPUT.mkdir(exist_ok=False)
    source_proof = json.loads((PREVIOUS / 'preview_proof.json').read_text('utf-8'))
    profiles = deepcopy(source_proof['profiles'])
    profiles[0].update(outline=2.25, edge_softness=0.2, fill_softness=0.08)
    profiles[1].update(outline=2.5, edge_softness=0.2, fill_softness=0.08)
    profiles[2].update(font=str(ROOT / 'resources/fonts/source-han-sans/SourceHanSansSC-Bold.otf'), label='思源黑体 SC Bold', embolden=0, edge_softness=0.1, fill_softness=0.1)
    source = verify_bold_source(Path(profiles[2]['font']))
    shared = ROOT / 'resources/fonts/BeastsPrincesses_candidates_20261205'
    (shared / '思源黑体Bold_官方核验_v2.json').write_text(json.dumps(source, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'revision': 2, 'user_request': '1、2描边加粗；3字体加粗；重新栅格化，优化边缘柔顺', 'sample': TEN, 'sample_count': len(TEN), 'approved': False, 'runtime_tested': False, 'supersample': 16, 'profiles': [], 'bold_provenance': source, 'scope': 'Only ten-character preview fonts; existing game and release unchanged', 'palette_reason': 'Original dialogue palettes have no partially transparent black; reserve indices 12–14 for black alpha 192/128/64 to retain outline edge antialiasing.', 'previous_preview_sha256': sha((PREVIOUS / '字体十字对照.png').read_bytes())}
    image = Image.new('RGB', (1320, 1960), '#f3f4f2')
    draw = ImageDraw.Draw(image)
    label_path = _ptp_config.value('input_5de1fcfd6b')
    title = ImageFont.truetype(label_path, 30)
    label = ImageFont.truetype(label_path, 22)
    small = ImageFont.truetype(label_path, 18)
    draw.text((28, 18), '《猛兽们与公主》字体预览 v2 · 描边／字重加粗与边缘优化', font=title, fill='#172b43')
    draw.text((28, 62), '同样十字：' + TEN + '  ｜ 每组顺序：原版 → 上版 v1 → 本版 v2', font=label, fill='#40546b')
    draw.text((28, 99), '从矢量字体重新栅格化，写入原生 UF 后回读；原字格与基线保留。静态字形预览。', font=small, fill='#526478')
    for index, p in enumerate(profiles):
        original = (WORK / 'font_analysis' / p['name']).read_bytes()
        old = (PREVIOUS / p['name']).read_bytes()
        native = read_font(original)
        assert write_font(native) == original
        prefix = bytearray(native.prefix)
        palette_before = [list(prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
        if index < 2:
            for entry, alpha in ((12, 192), (13, 128), (14, 64)):
                prefix[8 + 4 * entry:12 + 4 * entry] = bytes((0, 0, 0, alpha))
        palette = [tuple(prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
        assert palette[0 if index == 2 else 15] == (0, 0, 0, 0)
        font = Font(native.header, bytes(prefix), native.footer, [], {})
        with TTFont(p['font']) as vector:
            cmap = vector.getBestCmap()
            weight = vector['OS/2'].usWeightClass
            version = sorted({n.toUnicode() for n in vector['name'].names if n.nameID == 5})
        glyphs = {}
        for char in TEN:
            assert ord(char) in cmap
            width, height = native.glyphs[native.mapping[utf8key(char)]][:2]
            pixels = bake_glyph_round(char, p['font'], width, height, palette, raster_size=p['raster_size'], baseline=p['baseline'], embolden=p['embolden'], outline=p['outline'], supersample=16, edge_softness=p['edge_softness'], fill_softness=p['fill_softness'], thinning=p['thinning'], thinning_mode='circle', x_offset=p['x_offset'])
            font.mapping[utf8key(char)] = len(font.glyphs)
            font.glyphs.append((width, height, pixels))
            glyphs[char] = {'width': width, 'height': height, 'pixel_sha256': sha(pixels)}
        packed = write_font(font)
        reread = read_font(packed)
        assert reread.glyphs == font.glyphs and reread.mapping == font.mapping
        assert reread.header[8:16] == native.header[8:16] and reread.footer == native.footer
        changed = 0
        for char in TEN:
            image_char = np.asarray(decode_glyph(packed, char))
            assert image_char[:, :, 3].max() == 255
            assert image_char[:, :, 3].min() == 0
            if index < 2:
                changed += int(np.isin(image_char[:, :, 3], (64, 128, 192)).sum())
        if index < 2:
            assert changed > 0
        destination = OUTPUT / p['name']
        destination.write_bytes(packed)
        settings = {key: p[key] for key in ('name', 'role', 'label', 'font', 'raster_size', 'baseline', 'embolden', 'outline', 'thinning', 'x_offset', 'edge_softness', 'fill_softness')}
        entry = dict(settings, supersample=16, thinning_mode='circle', glyphs=glyphs, weight=weight, version=version, font_sha256=sha(Path(p['font']).read_bytes()), original_sha256=sha(original), previous_sample_ffu_sha256=sha(old), sample_ffu_sha256=sha(packed), original_metrics=metrics(original, TEN), previous_metrics=metrics(old, TEN), candidate_metrics=metrics(packed, TEN), palette_before=palette_before, palette_after=palette, partially_transparent_outline_pixels=changed)
        assert entry['sample_ffu_sha256'] != entry['previous_sample_ffu_sha256']
        report['profiles'].append(entry)
        print(p['name'], p['label'], 'previous', entry['previous_metrics'], 'v2', entry['candidate_metrics'], 'partial outline pixels', changed, flush=True)
        y = 148 + index * 600
        draw.rounded_rectangle((18, y, 1302, y + 580), radius=12, fill='#ffffff', outline='#d9dfde')
        draw.text((34, y + 12), p['role'] + '  ' + p['name'] + '  →  ' + p['label'], font=label, fill='#172b43')
        dimensions = native.glyphs[native.mapping[utf8key(TEN[0])]][:2]
        change = f"黑描边 {source_proof['profiles'][index]['outline']} → {p['outline']} px" if index < 2 else '字重 Medium → Bold（直接使用字体原生粗字重）'
        draw.text((34, y + 46), f'原字格 {dimensions[0]}×{dimensions[1]} px；' + change + '；16 倍重栅格化与柔和边缘', font=small, fill='#526478')
        for row, (caption, blob) in enumerate((('原版 2×', original), ('上版 v1 2×', old), ('本版 v2 2×', packed))):
            rendered = strip(blob, TEN)
            yy = y + 82 + row * 120
            draw.text((34, yy + 12), caption, font=label, fill='#172b43')
            image.paste(rendered.resize((rendered.width * 2, rendered.height * 2), Image.Resampling.NEAREST), (190, yy))
        draw.text((34, y + 454), '1×像素：上版 v1（左）／本版 v2（右）', font=small, fill='#526478')
        image.paste(strip(old, TEN), (34, y + 486))
        image.paste(strip(packed, TEN), (690, y + 486))
    image.save(OUTPUT / '字体十字对照_v2.png')
    (OUTPUT / 'preview_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(OUTPUT / '字体十字对照_v2.png', flush=True)
if __name__ == '__main__':
    main()

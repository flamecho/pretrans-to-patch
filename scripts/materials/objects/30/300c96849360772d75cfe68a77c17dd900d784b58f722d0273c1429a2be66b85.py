"""Font-only ten-character proposal from the exact v1.1.0 native resources."""
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sys
import zipfile
import numpy as np
BASE = Path(_ptp_config.value('input_5839ea8291'))
WORK = Path(__file__).resolve().parent
ROOT = BASE.parent
REPORT = ROOT / '解析报告/忍び恋うつつ_NS_宋体替换_20261206'
sys.path.insert(0, str(BASE))
from make_font_preview import subset, independent_decode, compose, FONT_ROOT, SAMPLE, DETAIL
from font_format import read_font, decode, utf8key
from verify_release_current import MemoryCpk
from native_core import NativeCore
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from indexed_uf_raster import bake_glyph_round

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    text = f'\n- {stamp}《忍び、恋うつつ NS》{message}\n'
    for path in (WORK / 'progress.md', BASE / 'progress.md', Path(_ptp_config.value('input_519fd1129f'))):
        with path.open('a', encoding='utf-8') as handle:
            handle.write(text)
    print(message, flush=True)

def main():
    out = WORK / 'preview_v2'
    assert not out.exists(), 'Preserve existing preview revisions; inspect before rerunning.'
    out.mkdir()
    verification = json.loads((BASE / 'build/final_zip_verification.json').read_text('utf-8'))
    package = Path(verification['archive'])
    assert package.exists() and sha(package.read_bytes()) == verification['archive_sha256']
    progress('收到字体修订：以已交付v1.1.0为基线，只预览两套思源黑体改思源宋体；译文、换行、字格、字距和旧成品冻结，字体预览确认前不制作新版补丁。')
    with zipfile.ZipFile(package) as z:
        manifest = json.loads(z.read('PATCH_MANIFEST.json'))
        system = next((p for p in manifest['payloads'] if p['path'].endswith('/SYSTEM.cpk')))
        packed = z.read(system['path'])
        assert sha(packed) == system['sha256']
        cpk = MemoryCpk(packed)
        fonts = {Path(e['name']).name: cpk.raw(e) for e in cpk.entries if e['name'].endswith('.ffu')}
    assert len(fonts) == 3
    source_manifest = json.loads((BASE / 'font_sources.json').read_text('utf-8'))
    configs = [{'native': 'advfont.ffu', 'before': '思源黑体 SC Medium', 'after': '思源宋体 SC Medium', 'font': 'source-han-serif/SourceHanSerifSC-Medium.otf', 'raster_size': 68, 'baseline': 62, 'outline': 3.5, 'embolden': 0.25, 'edge_softness': 0.0, 'scale': 2}, {'native': 'sysfont.ffu', 'before': '思源黑体 SC Bold', 'after': '思源宋体 SC Bold', 'font': 'source-han-serif/SourceHanSerifSC-Bold.otf', 'raster_size': 28, 'baseline': 26, 'outline': 0.0, 'embolden': 0.0, 'edge_softness': 0.0, 'scale': 4}]
    label = ImageFont.truetype(_ptp_config.value('input_4c8e92f626'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_4c8e92f626'), 21)
    required = json.loads((BASE / 'fonts_final/required_characters.json').read_text('utf-8'))
    font_reports = json.loads((BASE / 'fonts_final/font_build_report.json').read_text('utf-8'))
    evidence = []
    candidate_fonts = {name[:-4]: raw for name, raw in fonts.items()}
    rows_for_body = []
    for cfg in configs:
        native = read_font(fonts[cfg['native']])
        original = (BASE / 'original_fonts' / cfg['native']).read_bytes()
        face = FONT_ROOT / cfg['font']
        provenance = next((r for r in source_manifest['files'] if Path(r['file']) == face))
        assert sha(face.read_bytes()) == provenance['sha256']
        assert (face.parent / 'LICENSE.txt').exists()
        with TTFont(face) as tt:
            cmap = tt.getBestCmap()
        old_report = next((r for r in font_reports if r['native'] == cfg['native']))
        assert sha(fonts[cfg['native']]) == old_report['font_sha256']
        missing = [c for c in old_report['replaced_characters'] if ord(c) not in cmap]
        assert not missing, (cfg['native'], missing)
        chars = list(dict.fromkeys(SAMPLE + DETAIL))
        changes = {}
        default = native['glyphs'][native['mapping'][utf8key('少')]]
        for char in chars:
            assert ord(char) in cmap
            g = native['glyphs'][native['mapping'][utf8key(char)]]
            if char in SAMPLE:
                assert (g['width'], g['height']) == ((80, 80) if cfg['native'] == 'advfont.ffu' else (30, 33))
            draw_width = max(default['width'], g['width'])
            pixels = bake_glyph_round(char, face, draw_width, g['height'], native['palette'], raster_size=cfg['raster_size'], baseline=cfg['baseline'], outline=cfg['outline'], embolden=cfg['embolden'], edge_softness=cfg['edge_softness'], supersample=4)
            if draw_width != g['width']:
                stride = (draw_width + 7) // 8 * 8
                packed = np.frombuffer(pixels, dtype=np.uint8).reshape(g['height'], stride // 2)
                indices = np.empty((g['height'], stride), dtype=np.uint8)
                indices[:, ::2], indices[:, 1::2] = (packed >> 4, packed & 15)
                assert not np.asarray(native['palette'], dtype=np.uint8)[indices[:, g['width']:draw_width], 3].any()
                new_stride = (g['width'] + 7) // 8 * 8
                clipped = np.full((g['height'], new_stride), native['transparent_index'], dtype=np.uint8)
                clipped[:, :g['width']] = indices[:, :g['width']]
                pixels = (clipped[:, ::2] << 4 | clipped[:, 1::2]).tobytes()
            changes[char] = (g['width'], g['height'], pixels)
        sample = out / (cfg['native'] + '.candidate_sample.ffu')
        sample.write_bytes(subset(fonts[cfg['native']], chars, changes))
        current_sample = out / (cfg['native'] + '.current_sample.ffu')
        current_sample.write_bytes(subset(fonts[cfg['native']], chars))
        original_sample = out / (cfg['native'] + '.original_sample.ffu')
        original_sample.write_bytes(subset(original, SAMPLE))
        f = read_font(sample.read_bytes())
        assert f['prefix'] == native['prefix'] and f['footer'] == native['footer']
        candidate_fonts[cfg['native'][:-4]] = sample.read_bytes()
        image_rows = []
        records = []
        for name, path in [('原版日文字库', original_sample), ('当前：' + cfg['before'], current_sample), ('拟用：' + cfg['after'], sample)]:
            images = []
            for char in SAMPLE:
                im, proof = independent_decode(path, char)
                parsed = read_font(path.read_bytes())
                im2, g = decode(parsed, char)
                assert im.tobytes() == im2.tobytes()
                images.append(im)
                records.append({'row': name, 'char': char, **proof})
            image_rows.append((name, images))
        w, h = image_rows[0][1][0].size
        scale = cfg['scale']
        width = max(1450, 10 * w * scale + 35)
        height = 130 + 3 * (h * scale + 52)
        panel = Image.new('RGB', (width, height), '#eef0f3')
        d = ImageDraw.Draw(panel)
        d.text((20, 10), cfg['native'] + '：' + cfg['before'] + ' → ' + cfg['after'], font=label, fill='#142035')
        d.text((20, 47), f'同十字：{SAMPLE}  |  原字格 {w}×{h}  |  {scale}倍像素放大', font=small, fill='#39465b')
        d.text((20, 80), '均从游戏格式字库回读；字格线仅用于比较，非游戏截图。', font=small, fill='#39465b')
        y = 122
        for caption, images in image_rows:
            d.text((20, y), caption, font=small, fill='#142035')
            panel.paste(compose(images, grid=True, scale=scale), (20, y + 32))
            y += h * scale + 52
        destination = out / (cfg['native'] + '_原版_黑体_宋体_十字.png')
        panel.save(destination)
        evidence.append({**cfg, 'source_font': str(face), 'source_font_sha256': sha(face.read_bytes()), 'source_provenance': provenance, 'current_font_sha256': sha(fonts[cfg['native']]), 'candidate_sample': str(sample), 'candidate_sample_sha256': sha(sample.read_bytes()), 'comparison': str(destination), 'cell': [w, h], 'records': records, 'cmap_preflight_replacement_characters': len(old_report['replaced_characters']), 'cmap_missing': missing, 'full_font_baked': False})
        if cfg['native'] == 'advfont.ffu':
            rows_for_body = image_rows
    core = NativeCore(candidate_fonts)
    measurement = core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    assert measurement['glyph_count'] == 10
    assert measurement['glyphs'][1]['x'] - measurement['glyphs'][0]['x'] == 30.625
    positions = measurement['glyphs']
    scale = 4
    screen = Image.new('RGB', (1400, 655), '#eef0f3')
    d = ImageDraw.Draw(screen)
    d.text((20, 12), '普通正文十字：原生字号35，字距参数 -10，字符起点间距30.625', font=small, fill='#142035')
    d.text((20, 47), '原程序隔离CPU坐标＋实际UF字形；4倍放大，非游戏/GPU截图。', font=small, fill='#39465b')
    y = 90
    for caption, images in rows_for_body:
        d.text((20, y), caption, font=small, fill='#142035')
        strip = Image.new('RGBA', (1250, 140), '#737986')
        for im, position in zip(images, positions, strict=True):
            quad = im.resize((140, 140), Image.Resampling.LANCZOS)
            strip.alpha_composite(quad, (round(position['left'] * scale), 0))
        screen.paste(strip.convert('RGB'), (20, y + 32))
        y += 185
    body = out / '正文十字_原版_黑体_宋体_原生间距.png'
    screen.save(body)
    report = {'status': 'preview-awaiting-approval', 'requested_change': '思源黑体 → 思源宋体（仅 advfont 和 sysfont）', 'baseline_package': str(package), 'baseline_package_sha256': verification['archive_sha256'], 'baseline_runtime_payloads': manifest['payloads'], 'sample': SAMPLE, 'characters': len(SAMPLE), 'fonts': evidence, 'unchanged_font_Normal_sha256': sha(fonts['font_Normal.ffu']), 'unchanged_font_Normal_face': '思源宋体 SC Bold', 'native_measurement': measurement, 'body_comparison': str(body), 'required_characters': len(required), 'full_font_baked': False, 'new_patch_built': False, 'wording_line_controls_and_all_unrelated_resources_frozen': True, 'runtime_tested': False}
    dump(out / 'preview_manifest.json', report)
    REPORT.mkdir(parents=True, exist_ok=True)
    dump(REPORT / '宋体替换预览记录.json', report)
    assert sha(package.read_bytes()) == verification['archive_sha256']
    progress(_ptp_config.value('text_data_079c98a110'))
    print(json.dumps({'previews': [r['comparison'] for r in evidence], 'body': str(body), 'status': report['status']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

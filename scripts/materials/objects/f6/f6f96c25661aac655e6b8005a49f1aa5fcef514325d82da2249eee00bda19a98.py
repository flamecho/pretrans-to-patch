from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import gc
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_v5_release as v
from PIL import Image, ImageDraw, ImageFont
b = v.b
DEST = b.DURABLE / '字体预览/最终包_v1.5'
DEST.mkdir(parents=True, exist_ok=True)
SAMPLE = '永国，心月。雨…—学'
LABEL_FACE = b.ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'

def load_embedded(archive):
    with zipfile.ZipFile(archive) as package:
        name = next((name for name in package.namelist() if name.startswith(b.PREFAB_PREFIX) and name.endswith('/advui.jp')))
        env = b.UnityPy.load(package.read(name))
        fonts = {}
        for obj in env.objects:
            if obj.type.name == 'Font':
                tree = obj.read_typetree()
                weight = tree['m_Name'].rsplit('-', 1)[-1]
                fonts[weight] = bytes(tree['m_FontData'])
        assert set(fonts) == {'L', 'M', 'B', 'EB'}
        return fonts

def main():
    old = load_embedded(v.release.a.BASE)
    gc.collect()
    new = load_embedded(v.release.OUTPUT)
    params = json.loads((b.DURABLE / '字体预览/标点位置_v4/预览参数_v4.json').read_text(encoding='utf-8'))
    image = Image.new('RGB', (1120, 750), (250, 249, 245))
    draw = ImageDraw.Draw(image)
    label = ImageFont.truetype(str(LABEL_FACE), 20)
    title = ImageFont.truetype(str(LABEL_FACE), 27)
    draw.text((26, 20), 'Vinculum Hearts：从最终补丁内嵌字库提取的实际字形', font=title, fill=(32, 37, 43))
    draw.text((26, 62), '32 px · 十字样本 · 横线为基线 · 左：v1.4 实际内嵌字体 · 右：v1.5 实际内嵌字体', font=label, fill=(79, 84, 89))
    evidence = {}
    for row, weight in enumerate(('L', 'M', 'B', 'EB')):
        y = 112 + row * 145
        baseline = y + 87
        draw.text((26, y), f'{weight} 字重', font=label, fill=(68, 75, 82))
        for column, (heading, blob) in enumerate((('v1.4 内嵌', old[weight]), ('v1.5 内嵌', new[weight]))):
            x = 86 + column * 526
            font = ImageFont.truetype(io.BytesIO(blob), 32)
            draw.text((x, y), heading, font=label, fill=(83, 89, 95))
            draw.line((x - 8, baseline, x + 435, baseline), fill=(175, 185, 194), width=1)
            for i, char in enumerate(SAMPLE):
                draw.text((x + i * 43, baseline), char, font=font, fill=(32, 37, 43), anchor='ls')
        digest = hashlib.sha256(new[weight]).hexdigest()
        assert digest == params['release_font_comparison'][weight]['candidate_font_sha256']
        old_font = b.TTFont(io.BytesIO(old[weight]))
        new_font = b.TTFont(io.BytesIO(new[weight]))
        assert old_font.getBestCmap() == new_font.getBestCmap()
        assert old_font.getGlyphOrder() == new_font.getGlyphOrder()
        assert old_font['hmtx'].metrics == new_font['hmtx'].metrics
        evidence[weight] = {'packaged_font_sha256': digest, 'matches_approved_preview': True, 'cmap_glyph_order_and_horizontal_metrics_preserved': True, 'unicode_mappings': len(new_font.getBestCmap())}
    draw.text((26, 708), '这是补丁字库的静态栅格对照，尚未在游戏内运行验证。', font=label, fill=(88, 92, 98))
    path = DEST / '最终内嵌字库_标点位置对照_十字.png'
    image.save(path)
    result = {'release': str(v.release.OUTPUT), 'release_sha256': b.sha(v.release.OUTPUT), 'runtime_asset': 'advui.jp / Font.m_FontData', 'sample': SAMPLE, 'font_size_px': 32, 'preview': str(path), 'weights': evidence, 'runtime_tested': False}
    b.save(DEST / '最终包字形证据.json', result)
    acceptance = json.loads(v.FINAL_REPORT.read_text(encoding='utf-8'))
    acceptance['packaged_font_glyph_evidence'] = result
    b.save(v.FINAL_REPORT, acceptance)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

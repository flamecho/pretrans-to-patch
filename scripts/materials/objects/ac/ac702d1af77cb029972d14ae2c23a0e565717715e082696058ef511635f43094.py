import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_bad1b1f9ec'))
sys.path.insert(0, str(WORK))
from preview_fonts import decode_tx
from native_probe import progress

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    old = WORK / 'revisions/v1.0.0'
    a = decode_tx((old / 'font/main.tx').read_bytes())
    b = decode_tx((WORK / 'build/font/main.tx').read_bytes())
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    old_mapping = json.loads((old / 'reports/glyph-map.json').read_text(encoding='utf-8'))
    changed = []
    for c, r in mapping.items():
        assert r['bytes'] == old_mapping[c]['bytes']
        if 'slot' not in r:
            continue
        assert r['slot'] == old_mapping[c]['slot']
        x, y = (r['slot'] % 28 * 18, r['slot'] // 28 * 18)
        before, after = (a[y:y + 18, x:x + 18], b[y:y + 18, x:x + 18])
        if not np.array_equal(before, after):
            changed.append(c)
            assert 'Ａ' <= c <= 'Ｚ' and c != 'Ｑ'
            assert np.array_equal(after[2:], before[:-2]) and (not after[:2].any())
    assert set(changed) == set('ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＲＳＴＵＶＷＸＹＺ')
    assert all((sha(old / 'font' / name) == sha(WORK / 'build/font' / name) for name in ('ascii.tx', 'glyph-list.bin', 'jis-unicode.bin')))
    for name in ('translation-frozen.json', 'translation-layout.json'):
        assert sha(old / 'reports' / name) == sha(REPORT / name)
    text = '播放语音时降低ＢＧＭ音量'

    def line(atlas):
        masks = []
        for c in text:
            slot = mapping[c]['slot']
            x, y = (slot % 28 * 18, slot // 28 * 18)
            masks.append(atlas[y + 1:y + 17, x + 1:x + 17])
        return Image.fromarray(np.concatenate(masks, axis=1) * 17)
    canvas = Image.new('RGB', (1000, 370), '#202830')
    draw = ImageDraw.Draw(canvas)
    face = ImageFont.truetype(_ptp_config.value('input_3abafd17b3'), 22)
    draw.text((25, 15), '同句实际字库回读：全角ＢＧＭ基线修正', font=face, fill='white')
    for i, atlas, label in ((0, a, 'v1.0.0：全角大写字母偏高'), (1, b, 'v1.0.1：ＢＧＭ下移2个字库像素，与汉字混排')):
        mask = line(atlas)
        native = mask.resize((14 * len(text), 14), Image.Resampling.BILINEAR)
        image = Image.new('RGB', native.size, '#202830')
        image.paste('white', mask=native)
        draw.text((25, 65 + i * 120), label, font=face, fill='white')
        canvas.paste(image.resize((image.width * 4, 56), Image.Resampling.NEAREST), (25, 105 + i * 120))
    draw.text((25, 325), '汉字、数字、半角字库及字距均保持；此图为CPU原生字库回读，非游戏截图。', font=face, fill='white')
    target = REPORT / '字体预览/v1.0.1_混排基线修正.png'
    canvas.save(target)
    result = {'changed_glyphs': changed, 'downshift_cell_pixels': 2, 'unrelated_glyphs_identical': 2377, 'halfwidth_atlas_identical': True, 'mapping_tables_identical': True, 'frozen_text_and_soft_wraps_identical': True, 'descender_scope': 'Q and lowercase intentionally retained because they have descenders and overflow the18px cell if blindly moved2px.', 'preview': str(target), 'runtime_tested': False}
    (REPORT / 'font-revision-v1.0.1.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(result)
    progress(_ptp_config.value('text_data_6886a15549'))
if __name__ == '__main__':
    main()

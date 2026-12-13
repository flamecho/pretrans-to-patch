"""Sample-only Fire TX preview with exact accepted Earth/Wind glyph masks."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
WIND = Path(_ptp_config.value('input_bcae69c5f0'))
EARTH = Path(_ptp_config.value('input_17a4c8d133'))
EARTH_REPORT = Path(_ptp_config.value('input_e595d5f2bd'))
sys.path.insert(0, str(WIND))
from font_codec import decode, encode, palette, scalar_cell, render, dimensions
sys.path.insert(0, str(ROOT))
from resume_intake import WORK, REPORT, save, progress
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
FONT_DIR = Path(_ptp_config.value('input_edeb63256f'))
FONT = FONT_DIR / 'SourceHanSansSC-Medium.otf'
SAMPLE = '春花月天地心夢愛物語'
PUNCT = '，。…―「」'
FULL_LATIN = 'ＢＧＭＱｇｙ０１'
HALF = 'ABCxyz0123,.;!?'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    assert sha(FONT.read_bytes()) == '1df61d31687d04fd2f928a3bb6ca6cd61f0e988cc267cf317f32406edbb49f70'
    original = (WORK / 'font-original/main.tx').read_bytes()
    half_original = (WORK / 'font-original/half.tx').read_bytes()
    mapping = {c: i for i, c in enumerate((WORK / 'font-original/glyph-list.txt').read_text(encoding='utf-8'))}
    assert len(mapping) == 1927
    assert dimensions(original) == (512, 1536)
    assert dimensions(half_original) == (320, 96)
    for blob in (original, half_original):
        assert encode(blob, decode(blob)) == blob
    mainpal, halfpal = (palette(original), palette(half_original))
    assert list(mainpal[:, 3]) == list(range(0, 256, 17))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    keys, indices = (elf[513476:513606], elf[513607:513737])
    widths = elf[513744:513874]
    xs = struct.unpack_from('<130H', elf, 513874)
    half_records = {}
    for c in HALF:
        slot = indices[keys.index(ord(c))]
        half_records[c] = {'slot': slot, 'width': widths[slot], 'x': xs[slot], 'y': slot // 26 * 18}
    earthmap = json.loads((EARTH_REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    accepted_main = (EARTH / 'build/font/main.tx').read_bytes()
    accepted_half = (EARTH / 'build/font/ascii.tx').read_bytes()
    accepted_audit = json.loads((EARTH_REPORT / 'font-build.json').read_text(encoding='utf-8'))
    assert sha(accepted_main) == '967d14a732b310624d981c7fe3a1e0e5f2fa62a96758a23a2acb03e7aa78fe3d'
    assert sha(accepted_half) == 'e792a569d3fd9fee238949f1e24e99b29efd0e23b524b3969e84f9a6ef01fe06'
    main, half = (decode(original).copy(), decode(half_original).copy())
    font = ImageFont.truetype(str(FONT), 132)
    latin = ImageFont.truetype(str(FONT), 136)
    evidence = []
    for c in SAMPLE + PUNCT + FULL_LATIN:
        slot = mapping[c]
        x, y = (slot % 28 * 18, slot // 28 * 18)
        baseline = 13.5 if c in 'Ｑｇｙ' else 15.5
        mask = render(font, c, 18, mainpal[:, 3], baseline)
        accepted_slot = earthmap[c]['slot']
        accepted = scalar_cell(accepted_main, accepted_slot % 28 * 18, accepted_slot // 28 * 18, 18)
        assert np.array_equal(mask, accepted), (c, 'accepted glyph differs')
        main[y:y + 18, x:x + 18] = mask
        evidence.append({'char': c, 'slot': slot, 'x': x, 'y': y, 'width': 18, 'baseline': baseline, 'mask_sha256': sha(mask.tobytes()), 'earth_mask_identical': True})
    half_evidence = []
    for c, r in half_records.items():
        mask = scalar_cell(accepted_half, r['x'], r['y'], r['width'])
        old_record = accepted_audit['latin_records'][c]
        assert all((r[k] == old_record[k] for k in ('slot', 'width', 'x', 'y')))
        assert sha(mask.tobytes()) == old_record['mask_sha256'], c
        x, y = (r['x'], r['y'])
        half[y:y + 18, x:x + r['width']] = mask
        half_evidence.append({'char': c, **r, 'mask_sha256': sha(mask.tobytes()), 'earth_mask_identical': True})
    out = WORK / 'font-preview'
    out.mkdir(exist_ok=True)
    main_path, half_path = (out / 'Medium-main-sample.tx', out / 'Medium-half-sample.tx')
    main_path.write_bytes(encode(original, main))
    half_path.write_bytes(encode(half_original, half))
    newmain, newhalf = (main_path.read_bytes(), half_path.read_bytes())
    for r in evidence:
        assert sha(scalar_cell(newmain, r['x'], r['y'], r['width']).tobytes()) == r['mask_sha256']
    for r in half_evidence:
        assert sha(scalar_cell(newhalf, r['x'], r['y'], r['width']).tobytes()) == r['mask_sha256']
    required = set(mapping) | set(SAMPLE + PUNCT + FULL_LATIN + HALF)
    candidate = REPORT / 'agent_text/candidate-repertoire.txt'
    if candidate.exists():
        required.update(candidate.read_text(encoding='utf-8'))
    else:
        import sqlite3
        db = next((WORK / 'donor').glob('*.sqlite'))
        con = sqlite3.connect(f'file:{db.as_posix()}?mode=ro', uri=True)
        for value, in con.execute('SELECT machineTrans FROM artificialtrans'):
            target = json.loads(value).get('rengong', '')
            if isinstance(target, str):
                required.update(target)
        con.close()
    required.update(elf[514134:514647].decode('cp932'))
    required.difference_update('\r\n\t\x00')
    face = TTFont(FONT)
    cmap = face.getBestCmap()
    missing = [c for c in sorted(required) if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
    face.close()
    assert not missing, missing
    reportdir = REPORT / '字体预览'
    reportdir.mkdir(exist_ok=True)
    (reportdir / 'preview-required-repertoire.txt').write_text(''.join(sorted(required)), encoding='utf-8')

    def ribbon(blob, text, is_half=False):
        masks = []
        pal = palette(blob)
        for c in text:
            if is_half:
                r = half_records[c]
                mask = scalar_cell(blob, r['x'], r['y'], r['width'])
            else:
                s = mapping[c]
                mask = scalar_cell(blob, s % 28 * 18, s // 28 * 18, 18)
            masks.append(mask)
        alpha = pal[np.concatenate(masks, axis=1), 3]
        image = Image.new('RGB', (alpha.shape[1], 18), (30, 37, 45))
        image.paste((255, 255, 255), mask=Image.fromarray(alpha))
        return image
    canvas = Image.new('RGB', (1180, 815), (244, 245, 247))
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_69f25ebb5a'), 27)
    label = ImageFont.truetype(_ptp_config.value('input_75da3178df'), 22)
    small = ImageFont.truetype(_ptp_config.value('input_75da3178df'), 17)
    ink = (30, 43, 58)
    draw.text((25, 15), "Solomon's Ring 火之章｜原版与中文替换字库", font=title, fill=ink)
    draw.text((25, 59), '相同十字：' + SAMPLE + '\u3000｜\u3000先写入游戏 TX 格式，再独立解码读取', font=label, fill=ink)
    for index, (name, mainblob, halfblob) in enumerate((('原版日文字库', original, half_original), ('思源黑体 Medium 500｜与地之章、风之章最终字形一致', newmain, newhalf))):
        y = 112 + index * 305
        draw.text((25, y), name, font=label, fill=ink)
        row = ribbon(mainblob, SAMPLE)
        canvas.paste(row.resize((720, 72), Image.Resampling.NEAREST), (25, y + 34))
        draw.text((800, y + 33), '18×18 原始字格', font=small, fill=ink)
        canvas.paste(row, (800, y + 66))
        p = ribbon(mainblob, PUNCT)
        m = ribbon(mainblob, FULL_LATIN)
        canvas.paste(p.resize((p.width * 3, 54), Image.Resampling.NEAREST), (25, y + 125))
        canvas.paste(m.resize((m.width * 3, 54), Image.Resampling.NEAREST), (525, y + 125))
        draw.text((25, y + 183), '标点：，。…―「」', font=small, fill=ink)
        draw.text((525, y + 183), '全角：ＢＧＭ／Ｑｇｙ／０１', font=small, fill=ink)
        n = ribbon(halfblob, HALF, True)
        canvas.paste(n.resize((n.width * 3, 54), Image.Resampling.NEAREST), (25, y + 215))
        draw.text((600, y + 227), '半角变宽字格：' + HALF, font=small, fill=ink)
    draw.text((25, 744), '实际字库 CPU 回读预览，非游戏截图；保留原调色板，不额外烘焙黑描边。', font=small, fill=ink)
    draw.text((25, 776), f'当前原版映射＋译库候选共 {len(required)} 字符，字体源文件无缺字；补译冻结后将再次检查。', font=small, fill=ink)
    image_path = reportdir / '火之章_原版与前两部同字体_十字实际字库对比.png'
    canvas.save(image_path)
    result = {'sample': SAMPLE, 'sample_count': 10, 'font': str(FONT), 'font_sha256': sha(FONT.read_bytes()), 'main_sample_tx': str(main_path), 'main_tx_sha256': sha(newmain), 'half_sample_tx': str(half_path), 'half_tx_sha256': sha(newhalf), 'main_records': evidence, 'half_records': half_evidence, 'preview_image': str(image_path), 'font_family_choice': 'User explicitly requested same accepted Earth/Wind font.', 'preview_approval': 'pending Fire actual-native preview confirmation', 'coverage_count': len(required), 'missing': missing, 'coverage_is_provisional': True, 'main_raster_px': 16.5, 'half_raster_px': 17, 'main_cell': [18, 18], 'all_samples_equal_accepted_earth': True, 'runtime_tested': False}
    (reportdir / 'font-preview-evidence.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    save('当前状态.json', {'phase': 'native format and translation inventory; actual-font preview ready', 'font_family_selected': True, 'font_family': 'Source Han Sans SC Medium 500', 'font_preview_approved': False, 'font_family_authorization': '字体和前两部一致', 'font_preview': str(image_path), 'patch_produced': False, 'runtime_tested': False, 'next': 'show actual-native preview; finish public-text inventory and native capacity/width proof'})
    progress(f'已完成火之章实际TX十字预览：全部样本与地/风验收字形逐像素相同，标点/全半角字母数字已独立回读；当前{len(required)}字符字体源覆盖无缺字。仅生成样本，未制作正式补丁；等待实际预览确认。')
    print(json.dumps({k: v for k, v in result.items() if k not in ('main_records', 'half_records')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

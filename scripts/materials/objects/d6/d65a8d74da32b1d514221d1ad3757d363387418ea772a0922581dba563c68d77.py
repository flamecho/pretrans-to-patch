"""Actual PGF and state-preserving GIM previews for the user's new font choice."""
import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from revision_support import BASE, WORK, REPORT, save, progress
import build_sharpen_preview as pgf_preview
import build_image_samples as image_preview
from pgf_verify_independent import IndependentPGF
FONT_RELATIVE = 'chill-round-v3.200/ChillRoundFBold.otf'
FONT_PATH = Path(_ptp_config.value('input_82c02a8dd8')) / FONT_RELATIVE
FONT_SHA256 = '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'
OUT = WORK / 'uniform_bold_preview_v1'
DURABLE = REPORT / '统一寒蝉Bold预览_20261208'

def main():
    assert hashlib.sha256(FONT_PATH.read_bytes()).hexdigest() == FONT_SHA256
    OUT.mkdir(exist_ok=True)
    DURABLE.mkdir(exist_ok=True)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    previous = json.loads((BASE / 'font_preview_v2/preview_manifest.json').read_text('utf-8'))
    faces = []
    for entry in previous['faces']:
        face = dict(entry)
        face.update(candidate=FONT_RELATIVE, candidate_source_sha256=FONT_SHA256, label='寒蝉全圆体 Bold · 锐化', y_shift=-1, coverage_gamma=1.0)
        faces.append(face)
    pgf_preview.OUT = OUT / 'pgf'
    pgf_preview.OUT.mkdir(exist_ok=True)
    label_font = ImageFont.truetype(_ptp_config.value('input_fb7a809454'), 22)
    small = ImageFont.truetype(_ptp_config.value('input_fb7a809454'), 17)
    sheet = Image.new('RGB', (1400, 1540), '#f1f0e9')
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 16), '四套字库统一寒蝉全圆体 Bold · 实际 PGF 十字预览', font=label_font, fill='#172433')
    draw.text((24, 50), '同字：星空月夜心恋世界約束  |  左：4倍像素放大  右：原生位图尺寸', font=small, fill='#455466')
    manifests = []
    for number, face in enumerate(faces):
        path, records = pgf_preview.build_sample(face)
        original = IndependentPGF(BASE / 'native_extract/font' / face['original'])
        baseline = IndependentPGF(BASE / 'translated_native/font' / face['original'])
        candidate = IndependentPGF(path)
        y = 88 + number * 348
        draw.rounded_rectangle((16, y, 1384, y + 336), radius=8, fill='white')
        draw.text((30, y + 8), f"{face['id']}. {face['original']} → 寒蝉全圆体 Bold", font=label_font, fill='#172433')
        for row, (name, native) in enumerate([('原字体', original), ('v0.1.1', baseline), ('统一Bold', candidate)]):
            mask = pgf_preview.strip(native, pgf_preview.TEN)
            draw.text((32, y + 60 + row * 84), name, font=small, fill='#455466')
            pgf_preview.paste(sheet, mask, (160, y + 34 + row * 84), 4)
            pgf_preview.paste(sheet, mask, (1130, y + 66 + row * 84), 1)
        manifests.append({'id': face['id'], 'original': face['original'], 'file': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'source_font': str(FONT_PATH), 'source_sha256': FONT_SHA256, 'family': 'ChillRoundF', 'weight': 'Bold', 'y_shift': -1, 'coverage_gamma': 1.0, 'sample_records': records, 'advance_policy': 'preserve native except U+00B7 fullwidth 1152/64 px', 'independent_readback': True})
    draw.text((24, 1500), 'CPU预览，非游戏截图；保留原字号和比例字距，中点·为全角步长；四套均重新栅格化锐化。', font=small, fill='#455466')
    sheet.save(OUT / '四套原字体与统一寒蝉Bold_十字对比.png')
    punctuation = Image.new('RGB', (1320, 650), '#f1f0e9')
    draw = ImageDraw.Draw(punctuation)
    draw.text((24, 10), '统一寒蝉全圆体 Bold · 标点、姓名中点和数字 · 实际PGF回读放大2倍', font=label_font, fill='#172433')
    for i, face in enumerate(faces):
        native = IndependentPGF(pgf_preview.OUT / 'sample_pgf' / face['original'])
        draw.text((24, 60 + i * 138), f"{face['id']}. {face['original']}", font=small, fill='#172433')
        pgf_preview.paste(punctuation, pgf_preview.strip(native, pgf_preview.EXTRA), (24, 86 + i * 138), 2)
    punctuation.save(OUT / '统一寒蝉Bold_标点与姓名中点.png')
    required = set((BASE / 'text_audit/font_repertoire.txt').read_text('utf-8')) | set('·公主')
    with TTFont(FONT_PATH) as font:
        cmap = font.getBestCmap()
        missing = sorted((c for c in required if cmap.get(ord(c)) in (None, '.notdef')))
    assert not missing
    checks = {'required_characters': len(required), 'missing': missing, 'scope': 'known fixed patch text plus repairs; final image corpus to be checked after transcription', 'arbitrary_custom_names_guaranteed': False}
    report = {'updated_at': now, 'sample_only': True, 'user_approved': False, 'user_request': '都用寒蝉全圆体bold 包括图片', 'font_source': str(FONT_PATH), 'font_source_sha256': FONT_SHA256, 'sample_ten_characters': pgf_preview.TEN, 'coverage': checks, 'faces': manifests, 'runtime_tested': False}
    save(OUT / 'manifest.json', report)
    image_preview.OUT = OUT / 'images'
    image_preview.DURABLE = DURABLE
    image_preview.main(font_override=FONT_RELATIVE)
    for name in ['四套原字体与统一寒蝉Bold_十字对比.png', '统一寒蝉Bold_标点与姓名中点.png', 'manifest.json']:
        shutil.copyfile(OUT / name, DURABLE / name)
    shutil.copyfile(image_preview.OUT / 'manifest.json', DURABLE / '图片样张_manifest.json')
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text('utf-8'))
    state.update(updated_at=now, phase='全部字库及图片统一寒蝉全圆体Bold：实际资源样张已制作', revision_font_family='ChillRoundF', revision_font_weight='Bold', revision_font_scope='all four PGF faces and all translated image lettering', revision_preview=str(DURABLE), revision_font_preview_approved=False, revision_full_patch_built=False)
    save(state_path, state)
    ledger_path = REPORT / '修订缺陷台账_20261208.json'
    ledger = json.loads(ledger_path.read_text('utf-8'))
    ledger.update(updated_at=now, latest_font_request='全部PGF及图片文字采用寒蝉全圆体Bold', latest_preview=str(DURABLE), full_revision_packaged=False)
    save(ledger_path, ledger)
    progress(f'按最新要求重做实际资源预览：4套PGF及名札/按钮中文文字全部统一寒蝉全圆体Bold。十字与标点小样独立回读通过，现有{len(required)}字符源字形全覆盖；图片保留原始底纹、装饰、字色、描边与状态区别。旧混合字体样张作历史记录保留，未生成修订成品。')
if __name__ == '__main__':
    main()

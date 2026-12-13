"""Build small native Font samples, read them back and render approval previews."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
from io import BytesIO
import hashlib
import json
from pathlib import Path
import shutil
import sys
W = Path(__file__).resolve().parent
OUT = W.parents[1] / 'outputs/makai_adoration_ns'
S = Path(_ptp_config.value('input_d84504ae03'))
sys.path[:0] = [str(W / 'deps'), str(S / 'cp313-win_amd64'), str(S / 'py3-none-any')]
import UnityPy
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont
SAMPLE = '永夜魔界王子心之物語'
EXTRAS = '，。！？「」……—123Aa请与我一起走向明天。'
assert len(SAMPLE) == 10

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def create_sample_font(source, label, weight=None):
    font = TTFont(source)
    wanted = set(SAMPLE + EXTRAS)
    assert all((ord(c) in font.getBestCmap() for c in wanted))
    options = subset.Options()
    options.recalc_bounds = False
    options.recalc_timestamp = False
    options.hinting = True
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes={ord(c) for c in wanted})
    sub.subset(font)
    if 'fvar' in font:
        assert weight is not None
        font = instantiateVariableFont(font, {'wght': weight}, inplace=True)
    for record in font['name'].names:
        values = {1: 'Makai Sans SC Preview', 2: label, 3: 'MakaiSansSCPreview-' + label, 4: 'Makai Sans SC Preview ' + label, 6: 'MakaiSansSCPreview-' + label, 16: 'Makai Sans SC Preview', 17: label}
        if record.nameID in values:
            record.string = values[record.nameID].encode(record.getEncoding(), errors='replace')
    stream = BytesIO()
    font.save(stream)
    data = stream.getvalue()
    assert all((ord(c) in TTFont(BytesIO(data)).getBestCmap() for c in wanted))
    return data

def mask(data, text=SAMPLE, size=32):
    face = ImageFont.truetype(BytesIO(data), size)
    image = Image.new('L', (640, 72), 0)
    ImageDraw.Draw(image).text((4, 52), text, font=face, anchor='ls', fill=255)
    return image

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    provenance = json.loads((W / 'candidate_font_sources.json').read_text('utf-8'))
    all_candidates = {r['label']: r for r in provenance['candidates']}
    variable = Path(provenance['candidates'][0]['path']).parent / 'SourceHanSansSC-VF.ttf'
    candidates = {k: all_candidates[k] for k in ['Regular', 'ExtraBold']}
    for label, weight in [('Normal350', 350), ('Heavy900', 900)]:
        candidates[label] = dict(label=label, weight=weight, path=str(variable), sha256=sha(variable.read_bytes()), preview_instance_after_sample_subset=True)
    candidates_bytes = {label: create_sample_font(row['path'], label, row['weight']) for label, row in candidates.items()}
    samples = W / 'preview_font_data_v2'
    samples.mkdir(exist_ok=True)
    for label, data in candidates_bytes.items():
        (samples / (label + '.ttf')).write_bytes(data)
    original = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf-8'))
    original_data = {r['name']: Path(r['extracted']).read_bytes() for r in original['fonts'] if r['dynamic_data']}
    system = (W / 'font_sources/system/Switch_STD_NintendoUDSG_R.ttf').read_bytes()
    for data in [system] + list(original_data.values()):
        cmap = TTFont(BytesIO(data)).getBestCmap()
        assert all((ord(c) in cmap for c in SAMPLE))
    name_labels = {'FOT-NewRodinPro-L': 'Normal350', 'FOT-NewRodinPro-M': 'Regular', 'FOT-NewRodinPro-B': 'ExtraBold', 'FOT-NewRodinPro-EB': 'Heavy900'}
    resources = []
    readbacks = {}
    for member in ['Data/StreamingAssets/prefab/advui.jp', 'Data/StreamingAssets/prefab/charasel.jp']:
        source = W / 'source/romfs' / member
        env = UnityPy.load(str(source))
        object_before = {(o.assets_file.name, o.path_id): sha(o.get_raw_data()) for o in env.objects}
        changed = {}
        for o in env.objects:
            if o.type.name != 'Font':
                continue
            tree = o.read_typetree()
            label = name_labels.get(tree['m_Name'], 'Regular') if tree['m_FontData'] else 'Regular'
            tree['m_FontData'] = candidates_bytes[label]
            o.save_typetree(tree)
            changed[o.assets_file.name, o.path_id] = label
        destination = W / 'preview_resources_v2' / member
        destination.parent.mkdir(parents=True, exist_ok=True)
        assert not destination.exists(), 'Inspect prior preview write before retry'
        destination.write_bytes(env.file.save(packer='lz4'))
        reopened = UnityPy.load(str(destination))
        for o in reopened.objects:
            key = (o.assets_file.name, o.path_id)
            if key in changed:
                label = changed[key]
                data = bytes(o.read_typetree()['m_FontData'])
                assert data == candidates_bytes[label]
                assert mask(data).tobytes() == mask(candidates_bytes[label]).tobytes()
                readbacks[label] = data
            else:
                assert sha(o.get_raw_data()) == object_before[key], (member, o.path_id)
        resources.append(dict(member=member, sample_only=True, changed_font_objects=len(changed), sha256=sha(destination.read_bytes()), unrelated_objects_identical=True))
    assert set(readbacks) == set(candidates)
    regular = readbacks['Regular']
    label_font = ImageFont.truetype(candidates['Regular']['path'], 22)
    small_font = ImageFont.truetype(candidates['Regular']['path'], 19)
    title_font = ImageFont.truetype(all_candidates['Medium']['path'], 34)
    heading_font = ImageFont.truetype(all_candidates['Medium']['path'], 25)

    def label(draw, xy, text, font=label_font, fill='#263446'):
        draw.text(xy, text, font=font, fill=fill)

    def glyph_row(canvas, x, y, data, *, zoom=1, dark=False):
        native = mask(data)
        native = native.crop((0, 8, 328, 64))
        if zoom != 1:
            native = native.resize((native.width * zoom, native.height * zoom), Image.Resampling.NEAREST)
        bg = (34, 38, 47) if dark else (255, 255, 255)
        ink = (255, 255, 255) if dark else (50, 50, 50)
        panel = Image.new('RGB', native.size, bg)
        panel.paste(ink, (0, 0), native)
        canvas.paste(panel, (x, y))
    image = Image.new('RGB', (1500, 850), '#f4f6f8')
    d = ImageDraw.Draw(image)
    label(d, (38, 25), '《魔界王子 ～甘美の口づけ～》正文十字对比', title_font)
    label(d, (40, 78), '同一组十字：' + SAMPLE + '\u3000｜\u3000正文原字号 32 px；未额外加粗或增加描边', small_font)
    d.rounded_rectangle((25, 126, 1475, 790), radius=14, fill='white', outline='#dce1e7', width=2)
    label(d, (55, 150), '原版：Switch 标准字体回退', heading_font)
    label(d, (790, 150), '候选：思源黑体 SC Regular · 400', heading_font)
    label(d, (55, 195), '取自本机固件原字库；对应空 Font 的 Switch_Font_STD', small_font)
    label(d, (790, 195), '取自已写入样本 Font 并重新读回的中文字体数据', small_font)
    for x, data in [(55, system), (790, regular)]:
        label(d, (x, 246), '原生 32 px · 深色字 / 白底', small_font)
        glyph_row(image, x, 278, data)
        label(d, (x, 356), '原生 32 px · 白字 / 深色底', small_font)
        glyph_row(image, x, 388, data, dark=True)
        label(d, (x, 466), '同一份 32 px 像素放大 2 倍', small_font)
        glyph_row(image, x, 500, data, zoom=2)
    label(d, (55, 645), '候选中文补充示例（仅候选一侧）', small_font)
    face = ImageFont.truetype(BytesIO(regular), 32)
    d.text((55, 695), '请与我一起走向明天。', font=face, fill='#323232', anchor='ls')
    label(d, (55, 735), '当前盘点 3,865 个字符均覆盖；新增补译后还会核验最终字符集。', small_font)
    label(d, (40, 805), 'CPU 字形预览，非游戏实机截图。原字号与深浅两种文字颜色沿用资源；尚未制作正式补丁。', small_font)
    main_path = OUT / '字体预览_正文实际回退与中文候选_v2.png'
    assert not main_path.exists()
    image.save(main_path)
    image = Image.new('RGB', (1500, 1230), '#f4f6f8')
    d = ImageDraw.Draw(image)
    label(d, (38, 25), '四种内嵌原字重 → 中文候选对应关系', title_font)
    label(d, (40, 78), '按实际笔画粗细匹配，不机械套用字重数字；同字比较为 32 px，正式界面分别沿用原字号。', small_font)
    proof = []
    for i, (name, weight) in enumerate([('FOT-NewRodinPro-L', 350), ('FOT-NewRodinPro-M', 400), ('FOT-NewRodinPro-B', 800), ('FOT-NewRodinPro-EB', 900)]):
        y = 125 + i * 252
        choice = name_labels[name]
        d.rounded_rectangle((25, y, 1475, y + 234), radius=12, fill='white', outline='#dce1e7', width=2)
        label(d, (55, y + 16), f'原版内嵌：{name}', heading_font)
        label(d, (790, y + 16), f'思源黑体 SC {choice} · {weight}', heading_font)
        for x, data in [(55, original_data[name]), (790, readbacks[choice])]:
            glyph_row(image, x, y + 54, data)
            glyph_row(image, x, y + 110, data, zoom=2)
        proof.append(dict(original=name, original_sha256=sha(original_data[name]), candidate=choice, candidate_source_sha256=candidates[choice]['sha256'], sample_sha256=sha(readbacks[choice]), native_raster_sha256=sha(mask(readbacks[choice]).tobytes()), size=32, original_sample_ink_area=sum(mask(original_data[name]).tobytes()) / 255, candidate_sample_ink_area=sum(mask(readbacks[choice]).tobytes()) / 255))
    label(d, (40, 1158), '所有原字形均来自本游戏资源内的字体数据；候选字形均由样本资源重新读回后绘制。', small_font)
    label(d, (40, 1192), 'CPU 预览，未运行游戏。仅供字体确认；最终全量字库、运行时字号与换行仍需后续核验。', small_font)
    weight_path = OUT / '字体预览_原版四字重与中文候选_v2.png'
    assert not weight_path.exists()
    image.save(weight_path)
    required = json.loads((W / 'required_character_sets.json').read_text('utf-8'))
    coverage = []
    for name, row in candidates.items():
        cmap = TTFont(row['path'], lazy=True).getBestCmap()
        coverage.append(dict(label=name, weight=row['weight'], missing={k: ''.join((c for c in value if ord(c) not in cmap)) for k, value in required.items()}))
    for row in coverage:
        assert all((not missing for missing in row['missing'].values()))
    report = dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), title_id='0100050025CF6000', sample=SAMPLE, sample_characters=10, native_comparison_size=32, image_files=[dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p.read_bytes())) for p in [main_path, weight_path]], source_system_font_sha256=sha(system), system_font_route='Font records have no embedded data or static glyphs and declare Switch_Font_STD; firmware FontStandard is the comparison source. No runtime capture.', sample_native_resources=resources, weights=proof, provisional_character_counts={k: len(v) for k, v in required.items()}, cmap_coverage=coverage, shared_font_folder=str(Path(candidates['Regular']['path']).parent), sample_font_family_renamed=True, non_font_native_objects_preserved=True, cpu_only=True, runtime_tested=False, formal_patch_built=False, font_confirmation_pending=True, limitations=['Full-corpus font bake pending approval.', 'Native/UI supplements and 11 macro-difference candidates need review.', 'Final line widths must include runtime consumer/overrides; source prefab widths alone are insufficient.'])
    report['revision'] = 'v2 optical weight matching; v1 retained as superseded preview'
    report['optical_candidates'] = candidates
    save(W / 'font_preview_audit_v2.json', report)
    save(OUT / '字体预览与覆盖核验_v2.json', report)
    save(OUT / '字体来源与许可记录_v2.json', provenance)
    shutil.copy2(Path(candidates['Regular']['path']).parent / 'LICENSE.txt', OUT / '思源黑体_OFL许可.txt')
    print(json.dumps({k: report[k] for k in ['image_files', 'provisional_character_counts', 'sample_native_resources', 'font_confirmation_pending']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

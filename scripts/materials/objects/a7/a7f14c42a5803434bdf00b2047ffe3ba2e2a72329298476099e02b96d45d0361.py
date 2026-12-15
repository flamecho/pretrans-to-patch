"""Preview the user-selected Neo ZhiSong family using saved native font samples."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
from pathlib import Path
import sys
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
import prepare_font_reselection as native
from audit_current_corpus import scripts, strings
from inspect_baseline import progress
from kamigami_scr_extract import boxes
from prepare_font_preview import obj_find, render_sdf, dynamic_row
OUT = WORK / 'preview/user_neo_zhisong_20261206'
FONT = WORK.parent / 'resources/fonts/霞鹜新致宋/LXGWNeoZhiSong-v1.071.ttf'
REPORT = WORK / 'reports/font_user_neo_zhisong_20261206.json'
EXPECTED_FONT_SHA = 'fd5856f9e43513ab1ed6e50abd057b37b50f15faae1ff292c028049f168cb44f'

def corrected(text, corrections):
    for before, after in corrections:
        text = text.replace(before, after)
    return text

def corpus_chars():
    required = native.required_chars()
    ledger = [json.loads(line) for line in (WORK / 'reports/translation_corrections.jsonl').read_text(encoding='utf-8').splitlines()]
    corrections = [(row['before'], row['after']) for row in ledger]
    for row in json.loads((WORK / 'reports/current_widget_texts.json').read_text(encoding='utf-8')):
        required.update(corrected(row['text'], corrections))
    pages = 0
    for name in ('scenario00', 'scenario01'):
        for text in scripts(WORK / 'baseline/Data/StreamingAssets/scenario' / name).values():
            for page in boxes(text):
                required.update(corrected(page, corrections))
                pages += 1
    json_assets = 0
    for path in ('Data/data.unity3d', 'Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd', 'Data/StreamingAssets/ui/uiobj00'):
        environment = UnityPy.load(str(WORK / 'baseline' / path))
        for obj in environment.objects:
            if obj.type.name != 'TextAsset':
                continue
            try:
                tree = json.loads(obj.read().m_Script)
            except (ValueError, TypeError):
                continue
            for text in strings(tree):
                required.update(corrected(text, corrections))
            json_assets += 1
    return ({ch for ch in required if ord(ch) >= 32 and (not ch.isspace())}, pages, json_assets)

def main():
    OUT.mkdir(exist_ok=True)
    payload = FONT.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == EXPECTED_FONT_SHA
    progress('用户指定字体采用霞鹜新致宋标准版v1.071；共享字体及许可已核验，未采用Screen加粗版。开始制作并回读原生十字小样。')
    native.OUT = OUT
    native.SYMBOLS += '♪長馬'
    database_chars = native.required_chars()
    evidence, tree, alpha, embedded = native.native_sample('NeoZhiSong', '霞鹜新致宋 标准版 v1.071', FONT, database_chars)
    all_chars, pages, json_assets = corpus_chars()
    with TTFont(FONT) as font:
        cmap = font.getBestCmap()
        missing = sorted((ch for ch in all_chars if ord(ch) not in cmap or cmap[ord(ch)] == '.notdef'))
        evidence['font_line_gap'] = font['hhea'].lineGap
    evidence.update({'user_selected_family': True, 'preview_approved': False, 'date': '2026-12-06', 'current_corpus_characters': len(all_chars), 'current_corpus_missing_glyphs': missing, 'current_scenario_pages_and_choices': pages, 'current_json_assets': json_assets, 'coverage_scope': 'Corrected DB translation chars + current typed widget fields + current scenario pages/choices + JSON-string superset. Final additions, native literals and custom-name range need final audit.', 'shared_source_note': 'The unrelated game coverage mentioned in shared-font provenance was not reused as coverage evidence for Kamigami.', 'font_selection': 'User specifically selected Neo ZhiSong; stylistic mismatch with original sans is not a reason to substitute another family.', 'font_source_sha256_verified': EXPECTED_FONT_SHA})
    original = UnityPy.load(str(WORK / 'original/Data/StreamingAssets/scene/scene'))
    font_obj = next((obj for obj in original.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
    original_tree = font_obj.read_typetree()
    original_alpha = obj_find(original, font_obj.assets_file.name, original_tree['m_AtlasTextures'][0]['m_PathID']).read().image.convert('RGBA').getchannel('A')
    original_dynamic = next((WORK / 'preview/fonts').glob('original_Data_data.unity3d_*.ttf')).read_bytes()
    label_font = ImageFont.truetype(str(WORK.parent / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'), 23)
    small = ImageFont.truetype(str(WORK.parent / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'), 18)
    image = Image.new('RGB', (1300, 1150), '#f8f5ef')
    draw = ImageDraw.Draw(image)
    draw.text((26, 18), '神々の悪戯 Unite Edition｜用户指定：霞鹜新致宋', font=label_font, fill='#292521')
    draw.text((26, 54), '上：原版 FOT-Skip Std M\u3000下：霞鹜新致宋 标准版 v1.071', font=small, fill='#60574e')
    draw.text((26, 83), '相同十字：春夏秋冬花月星空物語｜实际字体资源写入并重新解码｜未额外加粗', font=small, fill='#60574e')
    draw.text((26, 128), '① 原生 SDF 字库基准 48px', font=label_font, fill='#292521')
    a = render_sdf(original_tree, original_alpha, native.SAMPLE)
    b = render_sdf(tree, alpha, native.SAMPLE)
    for name, row, y in (('原版', a, 164), ('新致宋', b, 256)):
        draw.text((26, y + 18), name, font=small, fill='#60574e')
        image.paste(row, (120, y), row)
    draw.text((26, 365), '② 同一字形放大 2 倍：查看笔画与边缘', font=label_font, fill='#292521')
    for name, row, y in (('原版', a, 397), ('新致宋', b, 578)):
        draw.text((26, y + 40), name, font=small, fill='#60574e')
        zoomed = row.resize((row.width * 2, row.height * 2), Image.Resampling.NEAREST)
        image.paste(zoomed, (120, y), zoomed)
    draw.text((26, 775), '③ 动态字体 32px：从保存后的 Font 资源重新读取', font=label_font, fill='#292521')
    for name, font_data, y in (('原版', original_dynamic, 812), ('新致宋', embedded, 880)):
        draw.text((26, y + 12), name, font=small, fill='#60574e')
        row = dynamic_row(font_data, 32, native.SAMPLE)
        image.paste(row, (120, y), row)
    draw.text((26, 971), '标点与简体', font=small, fill='#60574e')
    row = render_sdf(tree, alpha, native.CHINESE + '……——？！♪長馬', 32)
    image.paste(row, (132, 946), row)
    draw.text((26, 1062), '实际字库的 CPU 静态预览；描边、行距及 GPU 平滑仍需按原版组件核定和游戏内复测。', font=small, fill='#706155')
    output = OUT / '原版与霞鹜新致宋_实际字库十字对比.png'
    image.save(output)
    style = Image.new('RGB', (1240, 410), '#f8f5ef')
    sd = ImageDraw.Draw(style)
    sd.text((24, 16), '霞鹜新致宋｜加粗与描边静态诊断', font=label_font, fill='#292521')
    sd.text((190, 52), '原版', font=small, fill='#60574e')
    sd.text((680, 52), '新致宋', font=small, fill='#60574e')
    for i, (title, outline, bold) in enumerate((('常规 32px', 0, 0), ('同等加粗诊断', 0, 0.3), ('同等描边诊断', 0.7, 0))):
        y = 80 + i * 100
        sd.text((24, y), title, font=small, fill='#60574e')
        for x, data in ((190, original_dynamic), (680, embedded)):
            row = dynamic_row(data, 32, native.SAMPLE, outline, bold)
            style.paste(row, (x, y - 5), row)
    sd.text((24, 380), '两边施加同等静态处理，仅用于比较边缘；不等于Unity运行时的描边实现。', font=small, fill='#706155')
    style_path = OUT / '原版与霞鹜新致宋_加粗描边诊断.png'
    style.save(style_path)
    evidence['images'] = [{'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()} for path in (output, style_path)]
    REPORT.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"霞鹜新致宋实际字库十字和加粗描边预览已生成并回读；译库字符缺失{len(evidence['missing_db_characters'])}种，当前已盘点文字/JSON超集{len(all_chars)}种字符缺失{len(missing)}种。字体家族按用户指定，仍待本版预览确认；未制作新补丁。")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

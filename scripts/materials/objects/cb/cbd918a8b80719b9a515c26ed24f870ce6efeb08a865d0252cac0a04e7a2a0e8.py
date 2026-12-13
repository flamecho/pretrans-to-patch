"""Only small native-format samples, not a formal font/patch bake."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
W = Path(__file__).parent
sys.path[:0] = [str(W), _ptp_config.value('input_015596e464')]
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from garnet_font import Font, bake, palette_from_pair
from native_font_check import Native
OUT = W.parents[1] / 'outputs' / 'garnet_cradle_psp'
OUT.mkdir(parents=True, exist_ok=True)
SAMPLES = W / 'font_samples'
SAMPLES.mkdir(exist_ok=True)
FONTS = Path(_ptp_config.value('input_810a6fb20c'))
SAMPLE = '世界時間主名前私心愛'
EXTRAS = '0123456789「」、。…'

def line_from_native(native, text, palette, pen_step=22):
    line = Image.new('RGBA', (pen_step * len(text) + 8, 31))
    for n, char in enumerate(text):
        rows = native.decoded_cache_indices(char)
        glyph = Image.new('RGBA', (len(rows[0]), len(rows)))
        glyph.putdata([palette[i] for row in rows for i in row])
        line.alpha_composite(glyph, (n * pen_step + 2, 1))
    return line

def main():
    original = Font((W / 'font_original.uf').read_bytes())
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = palette_from_pair(elf[1062088:1062096])
    original_native = Native(original.data)
    rows = [dict(label='原版：内嵌宋／明朝体字库', native=original_native, font=original)]
    audit = dict(sample=SAMPLE, sample_character_count=len(SAMPLE), glyph_storage='18 × 25 px fullwidth; original per-glyph width/height/stride preserved', preview_method='Read back original-format UF sample through isolated original MIPS glyph cache. Native-size panels show decoded bitmap cells, enlarged panels use nearest-neighbor. Not a game or GPU screenshot.', preview_cell_step=22, native_fullwidth_advance_at_scale_1=16.899999618530273, runtime_tested=False, font_approval_received=False, formal_patch_built=False, candidates=[])
    for weight, letter, description in [('Regular', 'A', '常规字重，较细'), ('Medium', 'B', '中等字重，推荐')]:
        path = FONTS / f'SourceHanSerifSC-{weight}.otf'
        replacements = {}
        for char in SAMPLE:
            width, height, length, off = original.record(original.index(char))
            replacements[char] = bake(char, path, width, height, palette, size=16, baseline=22, outline=1.25)
        data = original.replace_sample(replacements)
        sample_file = SAMPLES / f'{letter}_SourceHanSerifSC_{weight}_16px.uf'
        sample_file.write_bytes(data)
        reopened = Font(sample_file.read_bytes())
        allowed = set()
        for char in SAMPLE:
            _, _, length, off = original.record(original.index(char))
            allowed.update(range(original.pixels + off, original.pixels + off + length))
        assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(original.data, data))))
        native = Native(reopened.data)
        for char in SAMPLE:
            assert native.decoded_cache_indices(char) == reopened.indices(char)
        rows.append(dict(label=f'{letter}：思源宋体 SC {description}', native=native, font=reopened))
        audit['candidates'].append(dict(id=letter, weight=weight, font_path=str(path), source_font_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), sample_font_sha256=hashlib.sha256(data).hexdigest(), sample_font_path=str(sample_file), raster_size=16, baseline=22, outline=1.25, oversampling=16, sample_fingerprints={c: reopened.fingerprint(c) for c in SAMPLE}, native_cache_verified=True, replaced_glyphs=len(replacements)))
    ui_path = Path(_ptp_config.value('input_0f6500ff53'))
    ui = ImageFont.truetype(str(ui_path), 22)
    small = ImageFont.truetype(str(ui_path), 17)
    title = ImageFont.truetype(str(ui_path), 29)
    image = Image.new('RGB', (1280, 960), '#f2f0eb')
    draw = ImageDraw.Draw(image)
    draw.text((38, 24), 'GARNET CRADLE PSP｜实际字库十字对比', font=title, fill='#202c38')
    draw.text((38, 70), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=ui, fill='#263747')
    draw.text((38, 107), '原版位图与候选小样均经原生字库函数独立读回；静态预览，非实机截图。', font=small, fill='#536273')
    y = 152
    for row in rows:
        draw.text((40, y), row['label'], font=ui, fill='#202c38')
        line = line_from_native(row['native'], SAMPLE, palette)
        draw.rounded_rectangle((40, y + 39, 1240, y + 178), radius=8, fill='#46505b')
        draw.text((56, y + 48), '1× 原生字格', font=small, fill='#e6e9eb')
        image.paste(line, (60, y + 91), line)
        draw.text((342, y + 48), '4× 最近邻放大', font=small, fill='#e6e9eb')
        enlarged = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
        image.paste(enlarged, (338, y + 75), enlarged)
        y += 204
    draw.text((40, 782), '建议 B：宋体风格、字格和配色沿用原版，笔画明亮程度更接近原字形。', font=ui, fill='#263747')
    draw.text((40, 826), '字号以原字形校准；白色字芯与黑色描边分开生成，再量化到原生 4 位调色板。', font=small, fill='#536273')
    draw.text((40, 861), '展示字距为比较排版留白；实际行宽、字距与换行将在获批后另按游戏显示逻辑验证。', font=small, fill='#536273')
    draw.text((40, 902), '覆盖检查：详见随附说明。此阶段只写入十字小样，尚未生成正式补丁。', font=small, fill='#536273')
    preview_path = OUT / '字体十字对比_v1.png'
    image.save(preview_path)
    audit['preview_path'] = str(preview_path)
    donor = json.loads((W / 'intake/database_rows.json').read_text(encoding='utf8'))
    target_chars = {c for r in donor for c in r['target'] or '' if not c.isspace() and ord(c) >= 32}
    source_chars = set(json.loads((W / 'intake/source_character_set.json').read_text(encoding='utf8')))
    source_chars = {c for c in source_chars if not c.isspace() and ord(c) >= 32 and (not 57344 <= ord(c) <= 63743)}
    native_chars = set()
    invalid_keys = []
    for key in original.mapping:
        b = key.to_bytes(1 if key < 256 else 2, 'big')
        try:
            native_chars.add(b.decode('cp932'))
        except UnicodeDecodeError:
            invalid_keys.append(key)
    native_literals = json.loads((W / 'intake/native_string_candidates.json').read_text(encoding='utf8'))
    ui_chars = {c for row in native_literals for cand in row['candidates'] for c in cand['text'] if c.isprintable() and (not c.isspace()) and (not 57344 <= ord(c) <= 63743)}
    sets = {'translation_database': target_chars, 'script_source': source_chars, 'original_font_repertoire': native_chars, 'native_literal_candidates': ui_chars}
    coverage = dict(stage='pre-approval provisional repertoire audit, not frozen final translation', database_rows=len(donor), native_font_keys=len(original.mapping), native_invalid_cp932_keys=invalid_keys, candidates=[])
    for item in audit['candidates']:
        face = TTFont(item['font_path'])
        cmap = face.getBestCmap()
        checks = {name: dict(required=len(chars), mapped=sum((ord(c) in cmap and cmap[ord(c)] != '.notdef' for c in chars)), missing=''.join(sorted((c for c in chars if ord(c) not in cmap or cmap[ord(c)] == '.notdef')))) for name, chars in sets.items()}
        coverage['candidates'].append(dict(id=item['id'], weight=item['weight'], version=face['name'].getDebugName(5), checks=checks))
    (W / 'font_preview_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (OUT / '字体覆盖检查_v1.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(dict(preview=str(preview_path), coverage=coverage), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

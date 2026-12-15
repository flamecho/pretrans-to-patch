"""Preserve v1.0.0 glyphs and add only missing mappings from its original font."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from fontTools.ttLib import TTFont
import bws_ffu_font as uf
FONT_PATH = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'

def generator_environment():
    environment = dict(Image=Image, ImageDraw=ImageDraw, ImageFont=ImageFont, ImageFilter=ImageFilter, math=math, DIALOGUE_OUTLINE_WIDTH=2)
    tree = ast.parse((TOOLS / 'build_shinobi_ns_patch.py').read_text('utf-8'))
    names = {'_outlined_dialogue_glyph', '_outlined_normal_glyph', '_pad_uf_glyph_right'}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(nodes) == len(names)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'isolated_v100_raster_helpers', 'exec'), environment)
    return environment

def main():
    required = set(json.loads((TASK / 'required_characters.json').read_text('utf-8')))
    with TTFont(FONT_PATH) as source:
        cmap = source.getBestCmap()
        source_names = sorted({str(row.toUnicode()) for row in source['name'].names if row.nameID in (1, 2, 5, 6)})
    assert all((ord(char) in cmap for char in required))
    functions = generator_environment()
    sample = '爱说梦学国为过语门风'
    reports = []
    for name, raster_size, baseline, width, height in (('advfont.ffu', 72, 65, 80, 80), ('font_Normal.ffu', 64, 66, 72, 75), ('sysfont.ffu', 28, 27, 30, 33)):
        raw = (TASK / 'v1_0_0_fonts' / name).read_bytes()
        font = read_font(raw)
        glyphs = [(g['width'], g['height'], g['bytes']) for g in font['glyphs']]

        def raster(char):
            if name == 'advfont.ffu':
                value = functions['_outlined_dialogue_glyph'](renderer, char, height, baseline, width, font['prefix'])
                return functions['_pad_uf_glyph_right'](value, 6, font['transparent_index'])
            if name == 'font_Normal.ffu':
                return functions['_outlined_normal_glyph'](renderer, char, height, baseline, width, font['prefix'])
            return uf.glyph(renderer, char, height, baseline, palette=font['prefix'], advance_width=width)
        renderer = ImageFont.truetype(str(FONT_PATH), raster_size)
        sample_matches = []
        for char in sample:
            key = utf8key(char)
            if key not in font['mapping']:
                continue
            generated = raster(char)
            existing = glyphs[font['mapping'][key]]
            sample_matches.append({'char': char, 'equal': generated == existing, 'source_dimensions': list(existing[:2]), 'generated_dimensions': list(generated[:2])})
        missing = [char for char in sorted(required) if utf8key(char) not in font['mapping']]
        mapping = dict(font['mapping'])
        if missing:
            assert any((row['equal'] for row in sample_matches)), ('raster calibration unmatched', name)
        for char in missing:
            mapping[utf8key(char)] = len(glyphs)
            glyphs.append(raster(char))
        output = uf.write_uf(uf.UF(raw[:32], font['prefix'], font['footer'], glyphs, mapping)) if missing else raw
        rebuilt = read_font(output)
        assert rebuilt['prefix'] == font['prefix'] and rebuilt['footer'] == font['footer']
        assert all((rebuilt['mapping'][key] == index for key, index in font['mapping'].items()))
        assert all(((rebuilt['glyphs'][i]['width'], rebuilt['glyphs'][i]['height'], rebuilt['glyphs'][i]['bytes']) == glyph for i, glyph in enumerate(glyphs)))
        assert len(rebuilt['mapping']) == len(font['mapping']) + len(missing)
        out = TASK / 'fonts_final' / name
        out.parent.mkdir(exist_ok=True)
        assert not out.exists() or out.read_bytes() == output
        out.write_bytes(output)
        reports.append({'file': name, 'font_source_sha256': sha(raw), 'output_sha256': sha(output), 'original_glyphs_preserved': len(font['glyphs']), 'original_mapping_indices_preserved': True, 'original_pixels_metrics_palette_footer_preserved': True, 'missing_only_added': missing, 'required_characters': len(required), 'raster_size': raster_size, 'baseline': baseline, 'added_width': width + (6 if name == 'advfont.ffu' else 0), 'added_height': height, 'calibration_samples': sample_matches})
    save('sparse_font_preservation.json', {'source_outline': str(FONT_PATH), 'source_outline_sha256': sha(FONT_PATH.read_bytes()), 'source_outline_names': source_names, 'fonts': reports})
    adv = read_font((TASK / 'fonts_final/advfont.ffu').read_bytes())
    overflow = []
    maximum = variants = 0
    for line in (WRAP / 'planned_pages.jsonl').open(encoding='utf-8'):
        page = json.loads(line)
        for vi, variant in enumerate(page['variants']):
            widths = [max(measure(value, adv), measure(value, adv, True)) for value in variant['lines']]
            maximum = max(maximum, *widths)
            if max(widths) > 872.001:
                overflow.append({'selector': f"{page['file']}:{page['group_index']}:{vi}", 'lines': variant['lines'], 'widths': widths})
            variants += 1
    save('restored_metrics_layout_audit.json', {'variants': variants, 'maximum_width': maximum, 'over_reference_width': overflow})
    record(f"原字库稀疏补齐准备完成：原有字形、索引、度量和调色板逐项保持；新增{[len(r['missing_only_added']) for r in reports]}个字形映射。恢复原字距后{len(overflow)}个分支需重新分行。")
    print(json.dumps({'fonts': [{'file': r['file'], 'missing_added': len(r['missing_only_added']), 'matching_sample_glyphs': sum((v['equal'] for v in r['calibration_samples']))} for r in reports], 'variants': variants, 'maximum_width': maximum, 'overflow': len(overflow)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

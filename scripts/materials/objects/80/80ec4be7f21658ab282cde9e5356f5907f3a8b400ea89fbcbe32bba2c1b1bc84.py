"""Compare decoded ink, so transparent advance padding cannot conceal native glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *
from font_format import decode
from prepare_original_fonts import generator_environment, FONT_PATH
from PIL import ImageFont
import bws_ffu_font as uf

def ink_signature(font, char):
    raster, glyph = decode(font, char)
    box = raster.getbbox()
    if box is None:
        return None
    cropped = raster.crop(box)
    return (cropped.size, cropped.tobytes())

def main():
    required = json.loads((TASK / 'required_characters.json').read_text('utf-8'))
    functions = generator_environment()
    report = []
    for name, size, baseline, full_width, height in (('advfont.ffu', 72, 65, 80, 80), ('font_Normal.ffu', 64, 66, 72, 75), ('sysfont.ffu', 28, 27, 30, 33)):
        original = read_font((BASE / 'original_fonts' / name).read_bytes())
        old = read_font((TASK / 'v1_0_0_fonts' / name).read_bytes())
        renderer = ImageFont.truetype(str(FONT_PATH), size)
        native_ink, source_match, other = ([], [], [])
        comparisons = []
        for char in required:
            if not '㐀' <= char <= '鿿':
                continue
            key = utf8key(char)
            if key not in old['mapping']:
                continue
            glyph = old['glyphs'][old['mapping'][key]]
            native_equal = key in original['mapping'] and ink_signature(old, char) == ink_signature(original, char)
            if name == 'advfont.ffu':
                generated = functions['_outlined_dialogue_glyph'](renderer, char, height, baseline, full_width, old['prefix'])
                generated = functions['_pad_uf_glyph_right'](generated, 6, old['transparent_index'])
            elif name == 'font_Normal.ffu':
                generated = functions['_outlined_normal_glyph'](renderer, char, height, baseline, full_width, old['prefix'])
            else:
                generated = uf.glyph(renderer, char, height, baseline, palette=old['prefix'], advance_width=full_width)
            generated_equal = generated == (glyph['width'], glyph['height'], glyph['bytes'])
            if native_equal:
                native_ink.append(char)
            if generated_equal:
                source_match.append(char)
            if not native_equal and (not generated_equal):
                other.append(char)
            if char in '少女王子物語夢愛希望爱说梦学国为过语门风':
                comparisons.append({'char': char, 'native_ink_identical': native_equal, 'matching_original_chinese_raster': generated_equal, 'width': glyph['width'], 'height': glyph['height']})
        report.append({'font': name, 'required_cjk_native_ink': native_ink, 'required_cjk_matching_chinese_raster': source_match, 'other_cjk': other, 'sample_comparisons': comparisons})
    save('decoded_glyph_origin_audit.json', report)
    dump('实际用字解码来源检查.json', report, REPORT_DIR)
    print(json.dumps([{'font': row['font'], 'native_cjk': len(row['required_cjk_native_ink']), 'matching_chinese_cjk': len(row['required_cjk_matching_chinese_raster']), 'other_cjk': len(row['other_cjk']), 'samples': row['sample_comparisons']} for row in report], ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

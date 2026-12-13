"""Create approved optical-weight font payloads, check outlines and native-size rasters."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from io import BytesIO
import json
from pathlib import Path
import sys
from continue_intake import W, save, sha, progress
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont
import freetype
SAMPLE = '永夜魔界王子心之物語'
EXTRAS = '，。！？「」……—123Aa请与我一起走向明天。'

def mask(data, size):
    image = Image.new('L', (1000, 140), 0)
    font = ImageFont.truetype(BytesIO(data), size)
    ImageDraw.Draw(image).text((4, 100), SAMPLE + EXTRAS, font=font, anchor='ls', fill=255)
    return image.tobytes()

def signature(font, c):
    glyph = font.getBestCmap()[ord(c)]
    g = font['glyf'][glyph]
    coords, ends, flags = g.getCoordinates(font['glyf'])
    return (list(coords), list(ends), list(flags), font['hmtx'][glyph])

def fixed_raster(data, size):
    face = freetype.Face(BytesIO(data))
    face.set_pixel_sizes(0, size)
    rows = []
    for c in SAMPLE + EXTRAS:
        face.load_char(c, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
        g = face.glyph
        rows.append((g.bitmap_left, g.bitmap_top, g.advance.x, g.advance.y, g.bitmap.width, g.bitmap.rows, g.bitmap.pitch, bytes(g.bitmap.buffer)))
    return rows

def build(source, wanted, label, weight):
    f = TTFont(source)
    missing = wanted - set(f.getBestCmap())
    assert not missing, missing
    options = subset.Options()
    options.recalc_bounds = False
    options.recalc_timestamp = False
    options.hinting = True
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes=wanted)
    sub.subset(f)
    if 'fvar' in f:
        f = instantiateVariableFont(f, {'wght': weight}, inplace=True)
    for r in f['name'].names:
        values = {1: 'Makai Sans SC', 2: label, 3: 'MakaiSansSC-' + label, 4: 'Makai Sans SC ' + label, 6: 'MakaiSansSC-' + label, 16: 'Makai Sans SC', 17: label}
        if r.nameID in values:
            r.string = values[r.nameID].encode(r.getEncoding(), errors='replace')
    bio = BytesIO()
    f.save(bio)
    return bio.getvalue()

def main():
    assert json.loads((W / 'font_approval_v3.json').read_text('utf8'))['version'] == 'v3'
    freeze = W / 'reviewed_text_frozen.jsonl'
    assert sha(freeze.read_bytes()) == json.loads((W / 'wording_freeze_summary.json').read_text('utf8'))['frozen_sha256']
    sets = json.loads((W / 'required_character_sets.json').read_text('utf8'))
    s = set(sets['provisional_union'])
    import re

    def visible(text):
        return re.sub('/[a-z_]+/|</?(?:color|b|i|size|material)[^>]*>', '', text)
    for line in freeze.read_text('utf8').splitlines():
        s.update(visible(json.loads(line)['target']))
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    for group in [ledger['csv'], ledger['metadata']]:
        for r in group:
            s.update(visible(r['target']))
    required = {ord(c) for c in s if c.isprintable() and (not c.isspace())}
    extra = set(range(32, 256)) | set(range(12288, 12544)) | set(range(65280, 65519)) | {32, 12288}
    for a in range(161, 248):
        for b in range(161, 255):
            try:
                extra.add(ord(bytes([a, b]).decode('gb2312')))
            except UnicodeDecodeError:
                pass
    provenance = json.loads((W / 'candidate_font_sources.json').read_text('utf8'))
    paths = {r['label']: Path(r['path']) for r in provenance['candidates']}
    variable = paths['Regular'].parent / 'SourceHanSansSC-VF.ttf'
    cmap = set(TTFont(paths['Regular']).getBestCmap())
    wanted = required | extra.intersection(cmap)
    assert required <= cmap
    save(W / 'final_required_characters.json', dict(required=''.join(map(chr, sorted(required))), required_count=len(required), included_repertoire=''.join(map(chr, sorted(wanted))), included_count=len(wanted), custom_name_note='All current fixed text, full GB2312 and mapped Latin/kana/fullwidth punctuation retained; arbitrary custom Unicode input is not promised.'))
    out = W / 'final_font_data'
    out.mkdir(exist_ok=True)
    rows = []
    for label, weight, source in [('Regular', 400, paths['Regular']), ('Normal350', 350, variable), ('ExtraBold', 800, paths['ExtraBold']), ('Heavy900', 900, variable)]:
        dest = out / (label + '.ttf')
        progress(f'正在制作已批准的思源黑体{weight}字重：固定文字{len(required)}字符，包含姓名输入常用字的保留字集{len(wanted)}字符。')
        if dest.exists():
            data = dest.read_bytes()
        else:
            data = build(source, wanted, label, weight)
            dest.write_bytes(data)
        final = TTFont(BytesIO(data))
        preview = (W / 'preview_font_data_v2' / (label + '.ttf')).read_bytes()
        sample = TTFont(BytesIO(preview))
        for c in set(SAMPLE + EXTRAS):
            assert signature(final, c) == signature(sample, c), (label, c, 'outline/metric')
        raster = {str(size): mask(data, size) == mask(preview, size) for size in [18, 24, 26, 30, 32, 36, 42]}
        fixed = {str(size): fixed_raster(data, size) == fixed_raster(preview, size) for size in [18, 24, 26, 30, 32, 36, 42]}
        assert all(fixed.values()), (label, fixed, 'fixed-raster mismatch')
        glyphset = final.getGlyphSet()
        empty = []
        for cp in required:
            glyph = final['glyf'][final.getBestCmap()[cp]]
            if glyph.numberOfContours == 0:
                empty.append(chr(cp))
        assert not empty, empty
        rows.append(dict(label=label, weight=weight, path=str(dest), bytes=len(data), sha256=sha(data), approved_sample_sha256=sha(preview), approved_outlines_metrics_identical=True, default_hinting_raster_equality=raster, fixed_raster_equality=fixed, fixed_raster_flags='FT_LOAD_RENDER | FT_LOAD_NO_HINTING | FT_LOAD_NO_AUTOHINT', cmap_characters=len(final.getBestCmap()), required_missing=[], required_empty=[]))
        print(label, len(data), raster, flush=True)
    save(W / 'full_font_bake_audit.json', dict(fonts=rows, required_character_count=len(required), included_character_count=len(wanted), approved_version='v3', no_body_outline_added=True, all_approved_outlines_metrics_and_fixed_rasters_identical=True, default_hinting_note='Pillow default auto-hinting can select different reference glyphs from the full repertoire. Per-glyph outlines/metrics and all explicitly unhinted pixel rasters are identical; no global-metric normalization or weight change performed.', runtime_tested=False))
    progress(_ptp_config.value('text_data_e62130e901'))
if __name__ == '__main__':
    main()

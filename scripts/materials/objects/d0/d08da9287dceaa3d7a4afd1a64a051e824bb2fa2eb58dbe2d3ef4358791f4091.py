"""Approved A: one CFF serif and four approved optical-weight TrueType faces."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from io import BytesIO
import json
from pathlib import Path
from continue_intake import W, save, sha, file_sha, progress
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.boundsPen import BoundsPen
import freetype
import UnityPy
SAMPLE = '永夜魔界王子心之物語'
PUNCT = '「夜の魔界、王子と共に……」0123'
SANS_EXTRA = '，。！？「」……—123Aa请与我一起走向明天。'
PREVIOUS = W.parent / 'makai_captivation_ns_20261207'
ADORATION = W.parent / 'makai_adoration_ns_20261207'

def signature(font, c):
    gs = font.getGlyphSet()
    g = font.getBestCmap()[ord(c)]
    pen = DecomposingRecordingPen(gs)
    gs[g].draw(pen)
    return (pen.value, font['hmtx'][g])

def raster(data, text, size):
    face = freetype.Face(BytesIO(data))
    face.set_pixel_sizes(0, size)
    out = []
    for c in text:
        face.load_char(c, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
        g = face.glyph
        b = g.bitmap
        out.append((g.bitmap_left, g.bitmap_top, g.advance.x, g.advance.y, b.width, b.rows, b.pitch, bytes(b.buffer)))
    return out

def bake(source, wanted, label, weight, serif=False):
    f = TTFont(source)
    assert wanted <= set(f.getBestCmap())
    opt = subset.Options()
    opt.recalc_timestamp = False
    opt.recalc_bounds = False
    opt.hinting = True
    opt.name_IDs = ['*']
    opt.name_legacy = True
    opt.name_languages = ['*']
    tool = subset.Subsetter(options=opt)
    tool.populate(unicodes=wanted)
    tool.subset(f)
    if 'fvar' in f:
        f = instantiateVariableFont(f, {'wght': weight}, inplace=True)
    family = 'Makai Serif SC' if serif else 'Makai Sans SC'
    ps = family.replace(' ', '') + '-' + label
    values = {1: family, 2: label, 3: ps, 4: family + ' ' + label, 6: ps, 16: family, 17: label}
    for n in f['name'].names:
        if n.nameID in values:
            n.string = values[n.nameID].encode(n.getEncoding(), errors='replace')
    if serif:
        cff = f['CFF '].cff
        cff.fontNames = [ps]
        top = cff.topDictIndex[0]
        top.FamilyName = family
        top.FullName = family + ' ' + label
    buf = BytesIO()
    f.save(buf)
    return buf.getvalue()

def main():
    decision = json.loads((W / 'font_preview_decision.json').read_text('utf8'))
    assert file_sha(Path(decision['preview'])) == decision['preview_sha256']
    approval = dict(choice='A', user_reply='A / a', date='2026-12-07', preview=decision['preview'], preview_sha256=decision['preview_sha256'], primary=decision['candidate_A'], sans_mapping=decision['unchanged_sans_mapping'], runtime_tested=False)
    save(W / 'font_approval_A.json', approval)
    state = json.loads((W / 'project_state.json').read_text('utf8'))
    state.update(phase='building_approved_A_fonts', font_confirmation_pending=False, font_choice='A', remaining=['Five-face font bake', 'Semantic wrapping and sealed ZIP validation', 'Formal delivery and Eden installation'])
    save(W / 'project_state.json', state)
    progress('用户已确认A：筑紫明朝对应思源宋体SC600；新罗丹L/M/B/EB沿用350/400/800/900。开始完整字集制作，不再等待字体确认。')
    required = {ord(c) for c in json.loads((W / 'preview_required_characters.json').read_text('utf8'))['required']}
    frozen = W / 'reviewed_text_frozen.jsonl'
    assert sha(frozen.read_bytes()) == json.loads((W / 'wording_freeze_summary.json').read_text('utf8'))['frozen_sha256']
    oldpaths = {label: PREVIOUS / 'final_font_data' / (label + '.ttf') for label in ['Regular', 'Normal350', 'ExtraBold', 'Heavy900']}
    wanted = required | set(TTFont(oldpaths['Regular']).getBestCmap())
    provenance = json.loads((ADORATION / 'candidate_font_sources.json').read_text('utf8'))
    paths = {r['label']: Path(r['path']) for r in provenance['candidates']}
    variable = paths['Regular'].parent / 'SourceHanSansSC-VF.ttf'
    serif = Path(decision['candidate_A']['source']['path'])
    assert file_sha(serif) == decision['candidate_A']['source']['sha256']
    assert file_sha(variable) == provenance['original_sha256']
    for label in ['Regular', 'ExtraBold']:
        assert file_sha(paths[label]) == next((r['sha256'] for r in provenance['candidates'] if r['label'] == label))
    sample_env = UnityPy.load(decision['candidate_A']['native_sample']['path'])
    preview = next((bytes(o.read_typetree()['m_FontData']) for o in sample_env.objects if o.type.name == 'Font' and o.read_typetree()['m_Name'] == 'FOT-TsukuMinPro-D'))
    assert sha(preview) == decision['candidate_A']['native_sample']['font_sha256']
    out = W / 'final_font_data'
    out.mkdir(exist_ok=True)
    audit = []
    for label, weight, source, is_serif in [('Serif600', 600, serif, True), ('Normal350', 350, variable, False), ('Regular', 400, paths['Regular'], False), ('ExtraBold', 800, paths['ExtraBold'], False), ('Heavy900', 900, variable, False)]:
        progress(f'制作{label}完整字库：固定文本{len(required)}字符，保留实用姓名输入字集；核对批准样本轮廓及像素。')
        dest = out / (label + ('.otf' if is_serif else '.ttf'))
        if dest.exists():
            data = dest.read_bytes()
        else:
            data = bake(source, wanted, label, weight, is_serif)
            dest.write_bytes(data)
        final = TTFont(BytesIO(data))
        cmap = final.getBestCmap()
        assert set(cmap) == wanted
        olddata = preview if is_serif else oldpaths[label].read_bytes()
        old = TTFont(BytesIO(olddata))
        sample = SAMPLE + PUNCT if is_serif else SAMPLE + SANS_EXTRA
        for c in set(sample):
            assert signature(final, c) == signature(old, c), (label, c, 'outline or metric changed')
        pixels = {str(size): raster(data, sample, size) == raster(olddata, sample, size) for size in [18, 24, 26, 30, 32, 36, 42]}
        assert all(pixels.values()), (label, pixels)
        gs = final.getGlyphSet()
        empty = []
        blank = []
        face = freetype.Face(BytesIO(data))
        face.set_pixel_sizes(0, 32)
        for cp in required:
            pen = BoundsPen(gs)
            gs[cmap[cp]].draw(pen)
            if pen.bounds is None:
                empty.append(chr(cp))
            face.load_char(chr(cp), freetype.FT_LOAD_RENDER)
            if not face.get_char_index(cp) or not any(face.glyph.bitmap.buffer):
                blank.append(chr(cp))
        assert not empty and (not blank), (label, empty, blank)
        audit.append(dict(label=label, weight=weight, path=str(dest), bytes=len(data), sha256=sha(data), source_path=str(source), source_sha256=file_sha(source), format='CFF OTF' if is_serif else 'TrueType', approved_sample_sha256=sha(olddata), approved_outlines_metrics_identical=True, explicit_unhinted_raster_equality=pixels, required_missing=[], required_empty=[], native32_blank=[], cmap_characters=len(cmap)))
    save(W / 'final_required_characters.json', dict(required=''.join(map(chr, sorted(required))), required_count=len(required), included_repertoire=''.join(map(chr, sorted(wanted))), included_count=len(wanted), custom_name_note='Retains all prior accepted GB2312/Latin/kana/fullwidth mapping plus current fixed text; arbitrary Unicode names not promised.'))
    save(W / 'full_font_bake_audit.json', dict(fonts=audit, approved_choice='A', required_character_count=len(required), included_character_count=len(wanted), all_approved_outlines_metrics_and_fixed_rasters_identical=True, component_geometry_unchanged=True, explicit_raster_flags='FT_LOAD_RENDER | FT_LOAD_NO_HINTING | FT_LOAD_NO_AUTOHINT', default_hinting_note='No global metric normalization; full repertoires can affect automatic hinter references. Explicit comparison proves same sample outlines and rasters.', runtime_tested=False))
    save(W / 'font_source_provenance.json', dict(serif=decision['candidate_A']['source'], sans=provenance, licenses=[decision['license_path'], str(paths['Regular'].parent / 'LICENSE.txt')]))
    progress('A方案五份完整字库均完成：2866个固定可见字符全部有映射、非空轮廓及32px像素；批准样本多字号显式像素一致。黑体补入卻、裡，冻结译文未改。')
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

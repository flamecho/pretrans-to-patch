"""Freeze exact native typography branches and serialized per-consumer contracts."""
from pathlib import Path
import hashlib, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT
import UnityPy

def main():
    out = ROOT / 'font_layout'
    geometry = json.loads((out / 'geometry.json').read_text('utf8'))
    calls = json.loads((out / 'native_layout_calls.json').read_text('utf8'))
    env = UnityPy.load(str(ROOT / 'romfs_v101/Data/resources.assets'))
    fonts = {}
    for obj in env.objects:
        if obj.path_id not in (63, 64, 65, 66, 67, 68, 72):
            continue
        raw = obj.get_raw_data()
        normal, spacing, bold, bold_spacing, italic, tab = struct.unpack_from('<4f2I', raw, len(raw) - 24)
        fonts[obj.path_id] = dict(normalStyle=normal, normalSpacingOffset=spacing, boldStyle=bold, boldSpacing=bold_spacing, italicStyle=italic, tabSize=tab, serialized_last24_hex=raw[-24:].hex())
    assert all((f['normalSpacingOffset'] == 0 and f['boldSpacing'] == 7 for f in fonts.values()))
    ordinary = [c for c in geometry['components'] if c['game_object'] == 'MessageText']
    assert all((c['is_orthographic'] and c['font_style'] == 0 for c in ordinary))
    ruby, = [c for c in geometry['components'] if c['pid'] == 3872 and c['file'] == 'sharedassets1.assets']
    assert ruby['font_size'] == 12 and ruby['char_spacing'] == 0 and (ruby['font_style'] == 0) and ruby['is_orthographic']
    choice, = [c for c in geometry['components'] if c['pid'] == 3943 and c['file'] == 'sharedassets1.assets']
    assert choice['font_style'] == 1 and choice['font_weight'] == 400
    formula = dict(status='native_static_verified', runtime_tested=False, source_main_sha256=hashlib.sha256((ROOT / 'source_cache/main_v101').read_bytes()).hexdigest(), geometry_sha256=hashlib.sha256((out / 'geometry.json').read_bytes()).hexdigest(), native_draw_function='TextMeshProUGUI.GenerateTextMesh@0x307ad80 (see full native_layout_calls.json)', selected_normal_formula='advance = glyphAdvance30 * currentSize / 30 * faceScale + (componentCharSpacing + font.normalSpacingOffset + (font.boldSpacing if fontStyle & 1 else 0)) * baseSize * .01 + currentCSpacing', base_scale_native=dict(orthographic='0x307b1d4 bool [x19+0x305] true ->0x307b1e0 size*.01', nonorthographic='false ->0x307b2d0 size*.01*.1; glyph scale also*.1', stored='baseScale sp+0xf0; characterSpacing sp+0x114; boldSpacing sp+0xec'), draw_native=dict(glyph='0x307c11c..0x307c178 currentSize / pointSize * FaceInfo.scale', characterSpacing='0x307c648 [x19+0x2a8]; final0x307e694..0x307e6d0', fontNormalSpacing='0x307e694 fontAsset+0x1ac', boldSpacing='0x307c948 checks internal font style bit0;0x307cc10 loads fontAsset+0x1b4 to sp+0xec', wordSpacing='0x307e6d4..0x307e6f8 whitespace or U+200B only; [x19+0x2b4]*baseScale', compression='whole expression*(1-m_charWidthAdjDelta); native auto false in ordinary dialogue and stored max adjustment0', material_bolding='FaceDilate and OutlineWidth adjust SDF pixels only; they do not enable FontStyles.Bold or boldSpacing'), paragraph_font_contracts=fonts, relative_size=dict(formula='base component m_fontSize + signed n; not nested currentSize + n', unit='absolute point-size units unless explicit em/% suffix', tag_parser='TMP_Text.ValidateHtmlTag@0x30c6820', evidence=['0x30c8d74..d84 ConvertToFloat', '0x30c8df4 compares+', '0x30c8e30 compares-', '0x30c8e40 loads base m_fontSize@0x1e4', '0x30c8e44 fadd parsed n', '0x30caf04 stores currentSize@0x1e8', '0x30caed0 percent branch base*n/100;0x30caef4 em branch base*n'], utage='TextMeshProNovelText.MakeTextMeshProString custom dispatch recognizes ruby/cspace/space; ordinary rich tags survive CharData append into TMP string', base_for_body=22), ruby=dict(prefab=ruby, fixed_point_size=12, font='63 sparse primary ->67 Medium fallback', point_size_ratio_to_body=None, field_evidence='TextMeshProRuby metadata fields contain textMeshPro,offsetY,RubyWidth,TextWidth,VisibleIndexList; no rubySizeScale', reader='AddRubyTextObject@0x342bda0 instantiates original prefab; MakeRubyText@0x342ce50 ->0x342d520', no_runtime_font_size_assignment=True, width='native TMP preferredWidth at fontSize12, charSpacing0; actual ruby mesh additionally has prefab localScale.x=.98', native_expansion='if rawRubyPreferredWidth>baseSpanWidth, delta=(RubyWidth-TextWidth)/(end-start+2) added to original body cSpacing at0x342bf3c..0x342bfa4', conservative_measurement='max(base span width, raw ruby preferredWidth at12); no extra .98 reduction in native expansion threshold', half_constants='0x342cf28/0x342d5b4 .5 used for midpoint/pivot and distributed spacing, not font-size scaling'), ordinary_dialogue_contracts=[{k: c[k] for k in ('pid', 'chain', 'usable_width', 'font_size', 'font_style', 'is_orthographic', 'char_spacing', 'word_spacing', 'line_spacing', 'horizontal_scale', 'wrap', 'overflow')} for c in ordinary], choices=choice, all_components=dict(total=len(geometry['components']), font_weight400=sum((c['font_weight'] == 400 for c in geometry['components'])), style_bold=sum((bool(c['font_style'] & 1) for c in geometry['components'])), orthographic=sum((c['is_orthographic'] for c in geometry['components'])), all_word_spacing_zero=all((c['word_spacing'] == 0 for c in geometry['components']))), correction_history='early incomplete branch description .001 is superseded: all ordinary dialogue uses orthographic .01; never use .001 there')
    (out / 'native_formula.json').write_text(json.dumps(formula, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('native formula frozen', formula['all_components'])
if __name__ == '__main__':
    main()

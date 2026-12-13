from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_54f3a0874c as _ptp_config
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_4df209b0d6'))
import hyakki_font_preview as codec
from hyakki_intake import REPORT, WORK, save_json, sha256
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
OUT = REPORT / '字体预览_寒蝉全圆_v1_20261209_run5'
FONTS = Path(_ptp_config.value('input_43c7f98844'))
CURRENT_FONT_DIR = WORK / 'build' / 'font_members'
SAMPLE_MAIN = '睁开眼睛。映入眼帘的'
SAMPLE_SPECIAL = '「羞死人了……啊！」'
assert len(SAMPLE_MAIN) == len(SAMPLE_SPECIAL) == 10
FONT_FACE = {'a': 'bold', 'b': 'regular', 'c': 'regular', 'd': 'bold'}
FONT_PATH = {'regular': FONTS / 'ChillRoundFRegular.otf', 'bold': FONTS / 'ChillRoundFBold.otf'}
LABEL_FONT = ImageFont.truetype(_ptp_config.value('input_6517275c71'), 19)
SMALL_FONT = ImageFont.truetype(_ptp_config.value('input_6517275c71'), 16)
TITLE_FONT = ImageFont.truetype(_ptp_config.value('input_0f43b52add'), 25)

def member_font(name: str) -> Path:
    candidates = list(CURRENT_FONT_DIR.glob(f'*/{name}'))
    assert len(candidates) == 1, (name, candidates)
    return candidates[0]

def font_cmap(path: Path) -> tuple[set[int], dict]:
    font = TTFont(path)
    cmap = font.getBestCmap()
    result = {cp for cp, glyph_name in cmap.items() if glyph_name != '.notdef'}
    info = {'family': font['name'].getDebugName(1), 'subfamily': font['name'].getDebugName(2), 'version': font['name'].getDebugName(5), 'weight': font['OS/2'].usWeightClass, 'cmap_entries': len(cmap), 'missing_required': []}
    font.close()
    return (result, info)

def build_candidate(name: str, text: str) -> tuple[bytes, dict]:
    current_path = member_font(name)
    current_blob = current_path.read_bytes()
    parsed = codec.read_fnt(current_blob)
    assert all((ord(char) in parsed['glyphs'] for char in text)), (name, text)
    face = name[-5] if name[-5] in 'abcd' else 'a'
    weight = FONT_FACE[face]
    source_path = FONT_PATH[weight]
    baseline = json.loads(current_path.with_suffix('.proof.json').read_text('utf-8'))['baseline']
    glyphs_by_cp = {}
    for char in text:
        cp = ord(char)
        old = parsed['glyphs'][cp]
        if cp not in glyphs_by_cp:
            glyphs_by_cp[cp] = codec.raster_glyph(source_path, char, parsed['size'], baseline, old['advance'])
    candidate = codec.write_fnt(parsed['size'], list(glyphs_by_cp.values()))
    readback = codec.read_fnt(candidate)
    assert set(readback['glyphs']) == set(glyphs_by_cp)
    for cp, glyph in glyphs_by_cp.items():
        check = readback['glyphs'][cp]
        assert check['advance'] == parsed['glyphs'][cp]['advance']
        assert check['cp'] == glyph['cp'] and check['payload'] == glyph['payload']
    old_line, old_pos = codec.line_image(current_blob, text)
    new_line, new_pos = codec.line_image(candidate, text)
    assert old_pos['pen_width'] == new_pos['pen_width']
    assert [row['pen'] for row in old_pos['positions']] == [row['pen'] for row in new_pos['positions']]
    assert [row['advance'] for row in old_pos['positions']] == [row['advance'] for row in new_pos['positions']]
    return (candidate, {'file': name, 'face': face, 'weight': weight, 'font_path': str(source_path), 'font_sha256': sha256(source_path.read_bytes()), 'size_px': parsed['size'], 'baseline': baseline, 'text': text, 'character_count': len(text), 'current_fnt_sha256': sha256(current_blob), 'candidate_fnt_sha256': sha256(candidate), 'current_pen_width': old_pos['pen_width'], 'candidate_pen_width': new_pos['pen_width'], 'same_pen_positions': True, 'same_advances': True, 'current_positions': old_pos['positions'], 'candidate_positions': new_pos['positions'], 'preview_scope': 'Native FNT CPU readback, not game/GPU runtime'}, old_line, new_line)

def paste_line_and_scale(canvas: Image.Image, line: Image.Image, x: int, y: int, scale: int=3) -> None:
    canvas.paste(line, (x, y))
    enlarged = line.resize((line.width * scale, line.height * scale), Image.Resampling.NEAREST)
    canvas.paste(enlarged, (x + 250, y))

def main() -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=False)
    src_ids = json.loads((REPORT / 'selected_members_by_id.json').read_text('utf-8'))
    font_names = [row['name'].lower() for row in src_ids if row['name'].lower().endswith('.fnt')]
    assert len(font_names) == 18
    required_text = (REPORT / 'final_required_characters.txt').read_text('utf-8')
    required = {ord(c) for c in required_text if not c.isspace()}
    source_coverage = []
    baseline_repertoire_by_weight = {'regular': set(), 'bold': set()}
    for name in font_names:
        if name.startswith('font28'):
            continue
        parsed_baseline = codec.read_fnt(member_font(name).read_bytes())
        face = name[-5] if name[-5] in 'abcd' else 'a'
        weight = 'bold' if face in 'ad' else 'regular'
        baseline_repertoire_by_weight[weight].update(parsed_baseline['glyphs'])
    missing_by_weight: dict[str, list[int]] = {}
    for weight, path in FONT_PATH.items():
        covered, info = font_cmap(path)
        missing_native = sorted(baseline_repertoire_by_weight[weight] - covered)
        missing_visible = sorted(required - covered)
        missing_by_weight[weight] = missing_native
        info['missing_required'] = [f'U+{cp:04X} {chr(cp)}' for cp in missing_visible]
        info['missing_native_font_repertoire'] = [f'U+{cp:04X} {chr(cp)}' for cp in missing_native]
        info['missing_current_visible_corpus'] = [f'U+{cp:04X} {chr(cp)}' for cp in missing_visible]
        info['native_repertoire_codepoints_tested'] = len(baseline_repertoire_by_weight[weight])
        source_coverage.append({'weight': weight, 'font_path': str(path), 'font_sha256': sha256(path.read_bytes()), **info})
    assert missing_by_weight['regular'] == missing_by_weight['bold'] == [9825, 12532, 13261]
    sample_font_ids = {int(cp) for cp in []}
    report = {'status': 'preview_only', 'game': '百鬼夜行 ～怪談ロマンス～', 'platform': 'PSP', 'baseline_release': 'v0.1.1_20261209', 'requested_family': '寒蝉全圆体', 'font_release': 'v3.200', 'font_license': str(FONTS / 'LICENSE.txt'), 'font_license_sha256': sha256((FONTS / 'LICENSE.txt').read_bytes()), 'sample_text_main': SAMPLE_MAIN, 'sample_text_special': SAMPLE_SPECIAL, 'mapping_policy_preview': 'a/d (previous heavier faces) use ChillRound Bold; b/c use ChillRound Regular', 'font_source_coverage': source_coverage, 'required_nonspace_codepoints': len(required), 'font_samples': [], 'missing_current_required_glyphs': {row['weight']: row['missing_current_visible_corpus'] for row in source_coverage}, 'missing_glyph_disposition': [], 'license_note': 'OFL-1.1 ChillRoundF derivative bitmap previews; package license/source if finalized', 'font_approval_received': False, 'patch_produced': False, 'runtime_tested': False}
    samples_by_name = {}
    fnt_sample_dir = OUT / 'native_fnt_samples'
    fnt_sample_dir.mkdir()
    for name in font_names:
        text = SAMPLE_SPECIAL if name.startswith('font28') else SAMPLE_MAIN
        candidate, evidence, old_line, new_line = build_candidate(name, text)
        sample_path = fnt_sample_dir / name
        sample_path.write_bytes(candidate)
        evidence['candidate_path'] = str(sample_path)
        samples_by_name[name] = (old_line, new_line, evidence)
        report['font_samples'].append(evidence)
    for cp in sorted(set(missing_by_weight['regular']) | set(missing_by_weight['bold'])):
        native_records = []
        for name in font_names:
            if name.startswith('font28'):
                continue
            native = codec.read_fnt(member_font(name).read_bytes())
            glyph = native['glyphs'].get(cp)
            if glyph is not None:
                native_records.append({'file': name, 'advance': glyph['advance'], 'raster_sha256': sha256(glyph['payload'])})
        assert native_records and len(native_records) == 14
        report['missing_glyph_disposition'].append({'codepoint': f'U+{cp:04X}', 'character': chr(cp), 'action_if_finalized': 'retain the v0.1.1 glyph record in each 11/12/14/21px resource; rasterize all other mapped glyphs from ChillRound', 'baseline_records_present_in_all_fonts': len(native_records), 'records': native_records})
    focused = Image.new('RGB', (2050, 930), (239, 242, 246))
    draw = ImageDraw.Draw(focused)
    draw.text((28, 20), '百鬼夜行 PSP｜寒蝉全圆体 21px 正文实际字库预览', font=TITLE_FONT, fill=(22, 34, 48))
    draw.text((28, 58), f'十字样本（{len(SAMPLE_MAIN)}字）：{SAMPLE_MAIN}；左侧1:1原始像素，右侧×3最近邻放大', font=LABEL_FONT, fill=(46, 59, 78))
    draw.text((28, 92), '保留 v0.1.1 字步、基线和笔位；前后行使用当前FNT与寒蝉全圆体回读', font=SMALL_FONT, fill=(73, 83, 99))
    row_y = 145
    for name in ['font21a.fnt', 'font21b.fnt', 'font21c.fnt', 'font21d.fnt']:
        old_line, new_line, ev = samples_by_name[name]
        draw.rounded_rectangle((20, row_y - 7, 2025, row_y + 177), radius=12, fill='white')
        draw.text((34, row_y + 1), f'{name} | 当前字库', font=SMALL_FONT, fill=(32, 46, 62))
        draw.text((34, row_y + 77), f"寒蝉全圆体 {ev['weight']}", font=SMALL_FONT, fill=(32, 46, 62))
        focused.paste(old_line, (260, row_y))
        focused.paste(old_line.resize((old_line.width * 3, old_line.height * 3), Image.Resampling.NEAREST), (650, row_y))
        focused.paste(new_line, (260, row_y + 77))
        focused.paste(new_line.resize((new_line.width * 3, new_line.height * 3), Image.Resampling.NEAREST), (650, row_y + 77))
        row_y += 190
    focused.save(OUT / '01_寒蝉全圆_21px正文十字预览.png')
    matrix = Image.new('RGB', (2700, 3100), (239, 242, 246))
    draw = ImageDraw.Draw(matrix)
    draw.text((28, 20), '寒蝉全圆体｜本作全部原生FNT样式与字号CPU回读', font=TITLE_FONT, fill=(22, 34, 48))
    draw.text((28, 58), '11/12/14/21px：房间天花板映入眼帘。｜28px演出字： 「羞死人了……啊！」', font=SMALL_FONT, fill=(46, 59, 78))
    draw.text((28, 83), '每行10字；左为当前v0.1.1，右为寒蝉全圆；各自1:1与×3最近邻。未做正式补丁。', font=SMALL_FONT, fill=(73, 83, 99))
    row_y = 125
    for name in font_names:
        old_line, new_line, ev = samples_by_name[name]
        scale = 3
        h = max(old_line.height, new_line.height) * scale + 42
        draw.rounded_rectangle((20, row_y - 4, 2025, row_y + h + 4), radius=9, fill='white')
        draw.text((34, row_y + 3), f"{name}  {ev['size_px']}px  {ev['weight']}", font=SMALL_FONT, fill=(32, 46, 62))
        y1 = row_y + 28
        matrix.paste(old_line, (270, y1))
        matrix.paste(old_line.resize((old_line.width * scale, old_line.height * scale), Image.Resampling.NEAREST), (540, y1))
        matrix.paste(new_line, (1370, y1))
        matrix.paste(new_line.resize((new_line.width * scale, new_line.height * scale), Image.Resampling.NEAREST), (1640, y1))
        row_y += h + 10
    matrix.crop((0, 0, matrix.width, min(row_y, matrix.height))).save(OUT / '02_全18套字库字号变体十字预览.png')
    save_json(OUT / 'preview_manifest.json', report)
    print(json.dumps({'preview': str(OUT / '01_寒蝉全圆_21px正文十字预览.png'), 'matrix': str(OUT / '02_全18套字库字号变体十字预览.png'), 'font_count': len(report['font_samples']), 'required_nonspace_codepoints': len(required), 'coverage_missing': report['missing_current_required_glyphs'], 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

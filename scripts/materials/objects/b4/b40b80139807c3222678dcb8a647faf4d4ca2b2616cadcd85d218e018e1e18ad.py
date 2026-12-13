"""Measure complete Naninovel pages using the installed TMP glyph metrics."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import math
import re
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_86764633e5')
FORBID_START = set('，。！？、：；）】》」』％‰…”’')
FORBID_END = set('（【《「『“‘')

def plain_text(text, variables):
    text = re.sub('\\{([^}]+)\\}', lambda m: variables.get(m[1], '汉' * 12), text)
    text = re.sub('<space=1em>', '\u3000', text)
    text = re.sub('<br\\s*/?>', '\n', text)
    return re.sub('<[^>]*>', '', text)

def lines_for(text, size, width, font, bold=True):
    if '_measured_advances' not in font:
        glyphs = {g['m_Index']: g for g in font['m_GlyphTable']}
        font['_measured_advances'] = {c['m_Unicode']: glyphs[c['m_GlyphIndex']]['m_Metrics']['m_HorizontalAdvance'] * glyphs[c['m_GlyphIndex']]['m_Scale'] * c['m_Scale'] for c in font['m_CharacterTable']}
    advances = font['_measured_advances']
    point = font['m_FaceInfo']['m_PointSize']
    scale = size / point * font['m_FaceInfo']['m_Scale']
    spacing = 1 + (font['boldSpacing'] / 100 if bold else 0)
    widths = []
    for ch in text:
        if ch == '\n':
            widths.append(0)
            continue
        if ch == '\u3000':
            widths.append(size * spacing)
            continue
        advance = advances.get(ord(ch))
        if advance is None:
            raise ValueError(f'missing measured glyph: {ch!r}')
        widths.append(advance * scale * spacing)
    result = []
    start = 0
    while start < len(text):
        end, used = (start, 0.0)
        while end < len(text) and text[end] != '\n' and (used + widths[end] <= width + 0.0001):
            used += widths[end]
            end += 1
        if end == start and text[end] != '\n':
            raise ValueError('single glyph exceeds the available width')
        if end < len(text) and text[end] != '\n':
            while end > start + 1 and (text[end] in FORBID_START or text[end - 1] in FORBID_END):
                end -= 1
        result.append({'text': text[start:end], 'width': sum(widths[start:end])})
        start = end + (end < len(text) and text[end] == '\n')
    return result or [{'text': '', 'width': 0.0}]

def measure(variables=None):
    data = json.loads((ROOT / '解析报告/20261122_对白尺寸探针.json').read_text('utf-8'))
    trees = data['trees']
    font = trees[str(-3579775581585838575)]
    rect = trees[str(-6443331356945410623)]
    width, height = (rect['m_SizeDelta']['x'], rect['m_SizeDelta']['y'])
    face = font['m_FaceInfo']
    pages = json.loads((WORK / 'requested_text_pages.json').read_text('utf-8'))['actual_pages']
    if variables is None:
        variables = json.loads((WORK / 'requested_variables.json').read_text('utf-8'))
        variables['g_name'] = '汉' * 10
    resolved = [{**p, 'resolved_text': plain_text(p['text'], variables)} for p in pages]
    scans = []
    for size in range(60, 39, -1):
        maximum = 0.0
        overflow = []
        worst = None
        for p in resolved:
            lines = lines_for(p['resolved_text'], size, width, font)
            extent = len(lines) * face['m_LineHeight'] / face['m_PointSize'] * size
            if extent > maximum:
                maximum = extent
                worst = {k: p[k] for k in ('script', 'rid', 'resolved_text')}
                worst.update(lines=lines, line_count=len(lines), height=extent)
            if extent > height:
                overflow.append({'script': p['script'], 'rid': p['rid'], 'height': extent})
        scans.append({'font_size': size, 'overflow_pages': len(overflow), 'maximum_required_height': maximum, 'worst_page': worst})
    candidates = [s for s in scans if s['overflow_pages'] == 0]
    if not candidates:
        raise ValueError('No enlarged uniform size can contain all complete translated pages')
    chosen = candidates[0]
    result = {'complete_print_commands': len(pages), 'maximum_visible_characters': max((len(p['resolved_text']) for p in resolved)), 'geometry': {'width': width, 'height': height, 'units': '1920x1080 reference canvas'}, 'face_metrics': face, 'bold_advance_multiplier': 1 + font['boldSpacing'] / 100, 'formula': 'advance=glyphAdvance*glyphScale*characterScale*size/pointSize*faceScale*(1+boldSpacing/100); conservative page height=lineCount*faceLineHeight*size/pointSize', 'name_variable_bound': {'g_name': len(variables['g_name']), 'measurement_value': variables['g_name'], 'source': 'TMP_InputField 2992364558758648008 m_CharacterLimit=10'}, 'kinsoku': {'forbid_start': ''.join(sorted(FORBID_START)), 'forbid_end': ''.join(sorted(FORBID_END))}, 'chosen_font_size': chosen['font_size'], 'fullwidth_characters_per_line': math.floor(width / chosen['font_size'] / (1 + font['boldSpacing'] / 100)), 'available_lines': math.floor(height / (face['m_LineHeight'] / face['m_PointSize'] * chosen['font_size'])), 'chosen_scan': chosen, 'larger_sizes_rejected': [s for s in scans if s['font_size'] > chosen['font_size']], 'runtime_tested': False}
    (WORK / 'requested_page_capacity.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('larger_sizes_rejected', 'face_metrics')}, ensure_ascii=False, indent=2), flush=True)
    return result
if __name__ == '__main__':
    measure()

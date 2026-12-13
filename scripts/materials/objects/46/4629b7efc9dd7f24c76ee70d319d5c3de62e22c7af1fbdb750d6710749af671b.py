raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from collections import Counter
import json, re
from pathlib import Path
import sys
sys.path.insert(0, _ptp_config.value('input_dd578efe02'))
import build_release as b
sys.path.insert(0, str(b.EXTRACTION / '_lib'))
from vinculum_csr import parse, clean_text
from PIL import ImageFont
font = ImageFont.truetype(str(b.WORK / 'font_preview/FOT-NewRodinPro-M.otf'), 32)
rx = re.compile('\\{\\{.*?\\}\\}|</?[^>]+>')
files = b.japanese_csr_files()
line_counts = Counter()
line_chars = Counter()
line_widths = []
record_examples = []
for path in files:
    records, labels = parse(path.read_bytes())
    for ordinal, rec in enumerate(records):
        if 'text' not in rec:
            continue
        txt = rec['text']
        lines = b.source_lines(txt)
        if '\x01' in txt:
            line_counts[len(lines)] += 1
            record_examples.append((len(lines), path.name, ordinal, txt))
        for row_idx, line in enumerate(lines):
            visible = rx.sub(lambda m: '名' if m.group(0).startswith('{{') else '', line)
            visible = ''.join((ch for ch in visible if ch not in '\r\n\x00'))
            char_count = len(visible)
            width = font.getlength(line)
            line_chars[char_count] += 1
            line_widths.append((width, char_count, path.name, ordinal, row_idx, line))
line_widths.sort(reverse=True, key=lambda x: x[0])
by_chars = sorted(line_widths, key=lambda x: x[1], reverse=True)
summary = {'source_csr_files': len(files), 'explicit_records_by_line_count': dict(sorted(line_counts.items())), 'all_source_lines': len(line_widths), 'max_visible_characters_per_authored_line': max((x[1] for x in line_widths)), 'max_original_font_width_px_at_32': round(max((x[0] for x in line_widths)), 2), 'lines_over_850px_at_32': sum((x[0] > 850 for x in line_widths)), 'source_line_width_percentiles_px': {str(p): round(sorted((x[0] for x in line_widths))[int((len(line_widths) - 1) * p / 100)], 2) for p in (50, 90, 95, 99)}}
out = b.DURABLE / '日文原文行数与行宽统计.json'
out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
report = b.DURABLE / '日文原文最长行样本.txt'
with report.open('w', encoding='utf-8') as f:
    f.write('按原版 NewRodin Pro M、32 px 排序的日文原文字行样本；字符数将动态姓名宏作为一个单位。\n')
    f.write(json.dumps(summary, ensure_ascii=False, indent=2) + '\n\n')
    for title, rows in [('像素宽度最长', line_widths[:30]), ('可见字符最多', by_chars[:30])]:
        f.write('## ' + title + '\n')
        for width, count, fname, ordinal, row_idx, line in rows:
            f.write(f'{fname}:{ordinal}:{row_idx + 1} chars={count} width32={width:.2f}px :: {line}\n')
        f.write('\n')
print(json.dumps(summary, ensure_ascii=False, indent=2))
print(out)
print(report)

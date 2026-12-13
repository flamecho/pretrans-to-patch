raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from collections import Counter
import json, re, zipfile
from pathlib import Path
import sys
sys.path.insert(0, _ptp_config.value('input_0c1272476c'))
import build_release as b
sys.path.insert(0, str(b.EXTRACTION / '_lib'))
from vinculum_csr import parse, clean_text, verify_flow
from PIL import ImageFont
font_jp = ImageFont.truetype(str(b.WORK / 'font_preview/FOT-NewRodinPro-M.otf'), 32)
zip_path = b.OUTPUT / b.RELEASE_NAME
with zipfile.ZipFile(zip_path) as z:
    all_text = []
    pairs = []
    for src_path in b.japanese_csr_files():
        name = src_path.name
        rel = b.CSR_PREFIX + name
        src_records, src_labels = parse(src_path.read_bytes())
        dst_records, dst_labels = parse(z.read(rel))
        verify_flow(src_records)
        verify_flow(dst_records)
        if len(src_records) != len(dst_records) or list(src_labels) != list(dst_labels):
            raise ValueError('CSR structural mismatch: ' + name)
        for ordinal, (src, dst) in enumerate(zip(src_records, dst_records)):
            if 'text' in src and 'text' in dst:
                all_text.append(clean_text(dst['text']))
                pairs.append((name, ordinal, src['text'], dst['text']))
adv = b.make_width_table(b.SOURCE_FONT, ''.join(all_text))
open_p = set(b.OPEN_PUNCTUATION)
close_p = set(b.CLOSE_PUNCTUATION)
strip_markup = re.compile('\\{\\{.*?\\}\\}|</?[^>]+>')
risks = []
current_tiers = Counter()
explicit = 0
for name, ordinal, source, target in pairs:
    if '\x01' not in source:
        continue
    explicit += 1
    src_lines = b.source_lines(source)
    target_lines = target.split('\x01')
    if len(src_lines) != len(target_lines):
        risks.append((1000, 'line_count', name, ordinal, source, target, []))
        continue
    clean_lines = [line[1:] if line.startswith('\u3000') else line for line in target_lines]
    widths = [sum((adv[ch] for ch in line if ch in adv)) for line in target_lines]
    semantic_counts = []
    for line in clean_lines:
        line = strip_markup.sub(lambda m: '名' if m.group(0).startswith('{{') else '', line)
        line = ''.join((ch for ch in line if not ch.isspace() and ch not in close_p and (ch not in open_p) and (ch not in '—-·')))
        semantic_counts.append(len(line))
    endings = [line.rstrip()[-1] if line.rstrip() else '' for line in clean_lines]
    issue = []
    score = 0
    for i, (cnt, width, end) in enumerate(zip(semantic_counts, widths, endings)):
        is_complete = end in b.SENTENCE_END or clean_lines[i].rstrip().endswith(('……', '——'))
        source_complete = i < len(src_lines) and src_lines[i].rstrip().endswith(('。', '！', '？', '!', '?', '…'))
        if cnt <= 3 and (not (is_complete and source_complete)):
            issue.append(f'short{i + 1}:{cnt}字/{width:.0f}px')
            score += 100
        if clean_lines[i].lstrip().startswith(tuple(close_p)):
            issue.append(f'leading_punct{i + 1}')
            score += 1000
        if clean_lines[i].rstrip().endswith(tuple(open_p)):
            issue.append(f'trailing_open_punct{i + 1}')
            score += 1000
        if clean_lines[i].rstrip() and clean_lines[i].rstrip()[-1] in b.BAD_LINE_END:
            issue.append(f'bad_end{i + 1}:{clean_lines[i].rstrip()[-1]}')
            score += 200
        if clean_lines[i].lstrip() and clean_lines[i].lstrip()[0] in b.BAD_LINE_START:
            issue.append(f'bad_start{i + 1}:{clean_lines[i].lstrip()[0]}')
            score += 200
    positive = [w for w in widths if w > 0]
    ratio = max(positive) / min(positive) if len(positive) > 1 else 1
    if ratio >= 3.0 and min(positive) < 320:
        issue.append(f"imbalance:{ratio:.2f}x widths={','.join((f'{w:.0f}' for w in widths))}")
        score += int(ratio * 20)
    elif ratio >= 2.5 and min(positive) < 160:
        issue.append(f"imbalance:{ratio:.2f}x widths={','.join((f'{w:.0f}' for w in widths))}")
        score += int(ratio * 10)
    cut_offsets = []
    cursor = 0
    flat = clean_text(target)
    for line in clean_lines[:-1]:
        cursor += len(line)
        cut_offsets.append(cursor)
    for cut in cut_offsets:
        c = b.chinese_boundary_cost(flat[:cut], flat[cut:])
        if c is None:
            issue.append('punctuation_attachment')
            score += 500
        elif c[0] >= 3:
            issue.append('phrase_boundary')
            score += 5
        elif c[0] >= 100:
            issue.append('semantic_dependency')
            score += 500
        elif c[0] == 1:
            current_tiers['connector_left'] += 1
        elif c[0] == 2:
            current_tiers['connector_right'] += 1
        elif c[0] == 0:
            current_tiers['punctuation'] += 1
    if issue:
        risks.append((score, ','.join(issue), name, ordinal, source, target, widths))
risks.sort(reverse=True, key=lambda r: r[0])
summary = {'package': str(zip_path), 'explicit_records': explicit, 'risk_records': len(risks), 'risk_types': dict(Counter((t for r in risks for t in r[1].split(',') if t))), 'existing_break_tier_counts': dict(current_tiers), 'top_risks': [{'file': r[2], 'ordinal': r[3], 'flags': r[1], 'widths_px': [round(x, 2) for x in r[6]]} for r in risks[:100]]}
(b.DURABLE / '软换行风险扫描.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
with (b.DURABLE / '软换行风险清单.txt').open('w', encoding='utf-8') as f:
    f.write(json.dumps(summary, ensure_ascii=False, indent=2) + '\n\n')
    for score, flags, name, ordinal, source, target, widths in risks:
        f.write(f"[{score}] {name}:{ordinal} {flags} widths={','.join((f'{w:.1f}' for w in widths))}\n")
        f.write('  JP: ' + source.replace('\x01', ' | ') + '\n')
        f.write('  ZH: ' + target.replace('\x01', ' | ') + '\n')
print(json.dumps({k: v for k, v in summary.items() if k not in ('top_risks',)}, ensure_ascii=False, indent=2))
print(b.DURABLE / '软换行风险清单.txt')

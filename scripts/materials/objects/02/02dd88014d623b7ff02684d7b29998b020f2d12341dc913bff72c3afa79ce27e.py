raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from collections import Counter
import hashlib, json, re, zipfile
from pathlib import Path
import sys
sys.path.insert(0, _ptp_config.value('input_108edb5231'))
import build_release as b
sys.path.insert(0, str(b.EXTRACTION / '_lib'))
from vinculum_csr import parse, clean_text, verify_flow
from PIL import ImageFont
BASE = b.OUTPUT / b.RELEASE_NAME
PROPOSAL = b.WORK / 'build_v4' / 'reflow_proposal.json'
MAX_LINES = 3
MAX_VISIBLE_CHARS = 23
MAX_WIDTH = 850.0
FONT_SIZE = 32
NONSTART_PUNCTUATION = b.CLOSE_PUNCTUATION
DEPENDENT_ENDINGS = set('的地得之和与及在是为把被从对向将让使而却但')
PROTECTED_PHRASES = ('升级考试组',)

def without_markup(text):
    return re.sub('</?[^>]+>', '', re.sub('\\{\\{.*?\\}\\}', '名', text))

def visible_count(text):
    return len(without_markup(text))

def semantic_count(text):
    visible = without_markup(text)
    return sum((1 for ch in visible if not ch.isspace() and ch not in b.OPEN_PUNCTUATION and (ch not in b.CLOSE_PUNCTUATION) and (ch not in '—-·')))

def sentence_end(text, punctuation):
    text = text.rstrip()
    if not text:
        return False
    while text and text[-1] in '”’」』）》】〕〗':
        text = text[:-1]
    return text.endswith(tuple(punctuation)) or text.endswith(('……', '——'))

def source_punctuation_only(text):
    return bool(text) and all((ch.isspace() or ch in b.LINE_PUNCTUATION for ch in text))

def source_starts_punctuation(text):
    visible = text.lstrip('\u3000 \t')
    return bool(visible) and visible[0] in NONSTART_PUNCTUATION

def is_short_orphan(span, row, source_lines, source_widths):
    if source_punctuation_only(source_lines[row]):
        return False
    count = semantic_count(span)
    if count <= 2:
        return True
    if sentence_end(span, b.SENTENCE_END) and sentence_end(source_lines[row], '。！？!?'):
        return False
    if count <= 3 and visible_count(span) <= 5:
        return True
    return False

def line_metrics(span, row, source_lines, source_widths, total_visible, total_width, indent_width, advances):
    chars = visible_count(span)
    width = sum((advances[ch] for ch in span)) + (indent_width if row else 0.0)
    line_count = max(1, len(source_lines))
    expected_chars = max(1.0, total_visible / line_count)
    expected_width = max(1.0, total_width / line_count)
    short = int(is_short_orphan(span, row, source_lines, source_widths))
    ratio = chars / expected_chars
    severe_imbalance = int(not source_punctuation_only(source_lines[row]) and (ratio < 0.55 or ratio > 1.8))
    char_deviation = ((chars - expected_chars) / expected_chars) ** 2
    width_deviation = ((width - expected_width) / expected_width) ** 2
    return (chars, width, short, severe_imbalance, char_deviation, width_deviation)

def boundary_tier(flat, cut, allow_punctuation_start=False):
    left_char = flat[cut - 1] if cut else ''
    right_char = flat[cut] if cut < len(flat) else ''
    if left_char == right_char and left_char in '…—-·':
        return None
    if left_char == '之' or flat[cut:].startswith('之类'):
        return None
    if left_char in b.BAD_LINE_END:
        return None
    left = flat[:cut].rstrip()
    if any((left.endswith(word) for word in b.CONNECTORS)):
        return None
    has_line_start_punctuation = right_char in NONSTART_PUNCTUATION
    if has_line_start_punctuation and (not allow_punctuation_start):
        return None
    cost = b.chinese_boundary_cost(flat[:cut], flat[cut:])
    if cost is None or cost[0] >= 100:
        return None
    if cost[0] == 0:
        tier = 0
    elif cost[0] == 1:
        tier = 1
    elif cost[0] == 2:
        tier = 2
    else:
        tier = 3
    return max(tier, 4) if has_line_start_punctuation else tier

def extract_current_lines(target):
    lines = target.split('\x01')
    clean = [line[1:] if i and line.startswith('\u3000') else line for i, line in enumerate(lines)]
    return clean

def score_partition(flat, lines, cuts, source_lines, source_widths, advances, indent, old_cuts):
    count = len(lines)
    indent_width = advances.get(indent, 0.0) if indent else 0.0
    total_visible = visible_count(flat)
    total_width = sum((advances[ch] for ch in flat)) + indent_width * max(0, count - 1)
    short = severe = over_chars = over_width = hard = tier_sum = changed_cuts = 0
    char_dev = width_dev = 0.0
    if len(lines) != len(source_lines):
        return (10000, 10000, 10000, 10000, 10000, 10000, 10000, 10000)
    for i, line in enumerate(lines):
        chars, width, short_i, severe_i, cdev, wdev = line_metrics(line, i, source_lines, source_widths, total_visible, total_width, indent_width, advances)
        over_chars += int(chars > MAX_VISIBLE_CHARS)
        over_width += int(width > MAX_WIDTH + 0.01)
        short += short_i
        severe += severe_i
        char_dev += cdev
        width_dev += wdev
        if i < count - 1:
            cut = len(''.join(lines[:i + 1]))
            allow_punctuation_start = source_punctuation_only(source_lines[i + 1]) or source_starts_punctuation(source_lines[i + 1])
            tier = boundary_tier(flat, cut, allow_punctuation_start)
            if tier is None:
                hard += 1
                tier_sum += 100
            else:
                tier_sum += tier
            if i >= len(old_cuts) or cut != old_cuts[i]:
                changed_cuts += 1
    return (over_chars, over_width, hard, short, severe, tier_sum, changed_cuts, round(char_dev, 8), round(width_dev, 8))

def plan_fixed(flat, atoms, wanted, source_lines, source_widths, advances, indent):
    if wanted <= 0 or len(atoms) < wanted or len(source_lines) != wanted:
        return None
    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    if positions[-1] != len(flat):
        return None
    char_prefix = [0.0]
    for ch in flat:
        if ch not in advances:
            return None
        char_prefix.append(char_prefix[-1] + advances[ch])
    total_visible = visible_count(flat)
    indent_width = advances.get(indent, 0.0) if indent else 0.0
    total_width = char_prefix[-1] + indent_width * max(0, wanted - 1)
    expected_chars = [max(1.0, total_visible / wanted) for _ in source_widths]
    expected_widths = [max(1.0, total_width / wanted) for _ in source_widths]
    punct_only = [source_punctuation_only(line) for line in source_lines]
    states = {0: ((0, 0, 0, 0, 0, 0, 0, 0.0, 0.0), ())}
    for row in range(wanted):
        remaining = wanted - row - 1
        next_states = {}
        for start, (score, cuts) in states.items():
            maximum = len(atoms) - remaining
            for end in range(start + 1, maximum + 1):
                span = flat[positions[start]:positions[end]]
                if not b.span_valid(span, punct_only[row]):
                    continue
                if source_punctuation_only(span) != punct_only[row]:
                    continue
                chars = visible_count(span)
                if chars > MAX_VISIBLE_CHARS:
                    continue
                width = char_prefix[positions[end]] - char_prefix[positions[start]]
                if row:
                    width += indent_width
                if width > MAX_WIDTH + 0.01:
                    continue
                tier = 0
                if remaining:
                    cut = positions[end]
                    tier = boundary_tier(flat, cut, source_punctuation_only(source_lines[row + 1]) or source_starts_punctuation(source_lines[row + 1]))
                    if tier is None:
                        continue
                actual_chars, actual_width, short_i, severe_i, _, _ = line_metrics(span, row, source_lines, source_widths, total_visible, total_width, indent_width, advances)
                shift = int(remaining and row < len(cuts) and False)
                cut_changed = 0
                if remaining:
                    oldcuts = []
                    oldcuts = plan_fixed.old_cuts
                    cut_changed = int(row >= len(oldcuts) or cut != oldcuts[row])
                deviation_chars = ((actual_chars - expected_chars[row]) / expected_chars[row]) ** 2
                deviation_width = ((actual_width - expected_widths[row]) / expected_widths[row]) ** 2
                candidate = (score[0], score[1], score[2], score[3] + short_i, score[4] + severe_i, score[5] + tier, score[6] + cut_changed, score[7] + deviation_chars, score[8] + deviation_width)
                if end not in next_states or candidate < next_states[end][0]:
                    next_states[end] = (candidate, cuts + ((positions[end],) if remaining else ()))
        states = next_states
        if not states:
            return None
    if len(atoms) not in states:
        return None
    cuts = states[len(atoms)][1]
    ranges = list(zip((0,) + cuts, cuts + (len(flat),)))
    lines = tuple((flat[a:z] for a, z in ranges))
    widths = tuple((char_prefix[z] - char_prefix[a] + (indent_width if row else 0.0) for row, (a, z) in enumerate(ranges)))
    return (lines, widths, cuts, states[len(atoms)][0])
plan_fixed.old_cuts = ()

def current_cut_positions(lines):
    out = []
    cursor = 0
    for line in lines[:-1]:
        cursor += len(line)
        out.append(cursor)
    return tuple(out)

def run():
    if not BASE.is_file():
        raise FileNotFoundError(BASE)
    font_jp = ImageFont.truetype(str(b.WORK / 'font_preview/FOT-NewRodinPro-M.otf'), FONT_SIZE)
    jieba = b.load_jieba()
    for phrase in PROTECTED_PHRASES:
        jieba.add_word(phrase, freq=10 ** 8)
    pairs = []
    all_flat = []
    with zipfile.ZipFile(BASE) as zin:
        for src_path in b.japanese_csr_files():
            src_records, src_labels = parse(src_path.read_bytes())
            dst_records, dst_labels = parse(zin.read(b.CSR_PREFIX + src_path.name))
            if len(src_records) != len(dst_records) or list(src_labels) != list(dst_labels):
                raise ValueError('CSR row/label mismatch: ' + src_path.name)
            for ordinal, (src, dst) in enumerate(zip(src_records, dst_records)):
                for key in ('op', 'target', 'flag', 'name_id', 'payload'):
                    if src.get(key) != dst.get(key):
                        if key == 'payload' and tuple(src['op']) == (7, 2):
                            a = bytes.fromhex(src['payload'])
                            c = bytes.fromhex(dst['payload'])
                            if a[:7] + a[11:] == c[:7] + c[11:]:
                                continue
                        raise ValueError(f'CSR structural mismatch {src_path.name}:{ordinal}:{key}')
                if 'text' not in src or 'text' not in dst:
                    continue
                all_flat.append(clean_text(dst['text']))
                pairs.append((src_path.name, ordinal, src['text'], dst['text']))
    advances = b.make_width_table(b.SOURCE_FONT, ''.join(all_flat))
    summary = Counter()
    changed = []
    unresolved = []
    examples = []
    max_width_after = 0.0
    max_chars_after = 0
    max_lines_after = 0
    for name, ordinal, source, target in pairs:
        if '\x01' not in source:
            continue
        source_lines = b.source_lines(source)
        old_lines = extract_current_lines(target)
        flat = clean_text(target)
        if len(old_lines) != len(source_lines) or len(old_lines) > MAX_LINES:
            unresolved.append({'file': name, 'ordinal': ordinal, 'reason': 'source/target line-count mismatch', 'source': source, 'target': target})
            continue
        if target.count('\x01') != source.count('\x01'):
            unresolved.append({'file': name, 'ordinal': ordinal, 'reason': 'marker count mismatch', 'source': source, 'target': target})
            continue
        indent = '\u3000' if '\x01\u3000' in target else ''
        source_widths = [max(1.0, font_jp.getlength(line)) for line in source_lines]
        old_cuts = current_cut_positions(old_lines)
        plan_fixed.old_cuts = old_cuts
        atoms = b.tokenize(flat, jieba)
        result = plan_fixed(flat, atoms, len(source_lines), source_lines, source_widths, advances, indent)
        if not result:
            unresolved.append({'file': name, 'ordinal': ordinal, 'reason': 'no legal partition under 23 visible chars / 850px / original rows', 'source': source, 'target': target})
            continue
        new_lines, widths, cuts, candidate_score = result
        rebuilt = ('\x01' + indent).join(new_lines)
        if clean_text(rebuilt) != flat:
            raise AssertionError(f'flattened translation changed: {name}:{ordinal}')
        if rebuilt.count('\x01') != source.count('\x01'):
            raise AssertionError(f'line count changed: {name}:{ordinal}')
        if len(rebuilt.encode('utf-8')) != len(target.encode('utf-8')):
            unresolved.append({'file': name, 'ordinal': ordinal, 'reason': 'serialized text byte length changed', 'source': source, 'target': target, 'proposal': rebuilt})
            continue
        old_score = score_partition(flat, old_lines, old_cuts, source_lines, source_widths, advances, indent, old_cuts)
        new_score = score_partition(flat, new_lines, cuts, source_lines, source_widths, advances, indent, old_cuts)
        summary['explicit_records'] += 1
        summary['source_lines_' + str(len(source_lines))] += 1
        summary['max_source_chars_per_line'] = max(summary['max_source_chars_per_line'], max((visible_count(x) for x in source_lines)))
        summary['before_lines_over_23'] += sum((visible_count(x) > MAX_VISIBLE_CHARS for x in old_lines))
        summary['before_short_orphans'] += sum((line_metrics(line, i, source_lines, source_widths, visible_count(flat), sum((advances[ch] for ch in flat)) + (advances.get(indent, 0.0) * (len(source_lines) - 1) if indent else 0), advances.get(indent, 0.0) if indent else 0.0, advances)[2] for i, line in enumerate(old_lines)))
        summary['before_severe_imbalance_records'] += int(old_score[4] > 0)
        summary['before_bad_boundary_records'] += int(old_score[2] > 0)
        apply_candidate = new_score < old_score and (not any((new_score[index] > old_score[index] for index in range(5))))
        if apply_candidate:
            reasons = []
            if old_score[0] > new_score[0]:
                reasons.append('超过原文每行23字上限')
            if old_score[1] > new_score[1]:
                reasons.append('超出文本框宽度')
            if old_score[2] > new_score[2]:
                reasons.append('修复行首/行尾标点或紧密依存结构')
            if old_score[3] > new_score[3]:
                reasons.append('消除过短孤行')
            if old_score[4] > new_score[4]:
                reasons.append('改善明显失衡的行长')
            if old_score[5] > new_score[5]:
                reasons.append('改用更合适的标点断点')
            changed.append({'file': name, 'ordinal': ordinal, 'source': source, 'before': target, 'after': rebuilt, 'before_lines': old_lines, 'after_lines': list(new_lines), 'before_chars': [visible_count(x) for x in old_lines], 'after_chars': [visible_count(x) for x in new_lines], 'before_widths_px': [round(sum((advances[ch] for ch in x)) + (advances.get(indent, 0.0) if i else 0), 2) for i, x in enumerate(old_lines)], 'after_widths_px': [round(x, 2) for x in widths], 'reasons': reasons, 'before_score': old_score, 'after_score': new_score})
            final_lines, final_cuts, final_widths, final_score = (new_lines, cuts, widths, new_score)
        else:
            final_lines, final_cuts = (old_lines, old_cuts)
            final_widths = tuple((sum((advances[ch] for ch in line)) + (advances.get(indent, 0.0) if i else 0.0) for i, line in enumerate(old_lines)))
            final_score = old_score
        summary['after_lines_over_23'] += sum((visible_count(x) > MAX_VISIBLE_CHARS for x in final_lines))
        summary['after_short_orphans'] += sum((line_metrics(line, i, source_lines, source_widths, visible_count(flat), sum((advances[ch] for ch in flat)) + (advances.get(indent, 0.0) * (len(source_lines) - 1) if indent else 0), advances.get(indent, 0.0) if indent else 0.0, advances)[2] for i, line in enumerate(final_lines)))
        summary['after_severe_imbalance_records'] += int(final_score[4] > 0)
        summary['after_bad_boundary_records'] += int(final_score[2] > 0)
        final_tiers = [boundary_tier(flat, cut, source_punctuation_only(source_lines[index + 1]) or source_starts_punctuation(source_lines[index + 1])) for index, cut in enumerate(final_cuts)]
        summary['punctuation_cuts_after'] += sum((tier in (0, 1, 2) for tier in final_tiers))
        summary['phrase_cuts_after'] += sum((tier == 3 for tier in final_tiers))
        summary['max_chars_after'] = max(summary['max_chars_after'], max((visible_count(x) for x in final_lines)))
        summary['max_lines_after'] = max(summary['max_lines_after'], len(final_lines))
        summary['max_width_after_px'] = max(summary['max_width_after_px'], max(final_widths))
    summary['changed_records'] = len(changed)
    summary['unresolved_records'] = len(unresolved)
    summary['max_line_count_allowed'] = MAX_LINES
    summary['max_visible_chars_per_line'] = MAX_VISIBLE_CHARS
    summary['max_text_width_px'] = MAX_WIDTH
    summary['source_baseline'] = str(BASE)
    proposal = {'summary': dict(summary), 'changed_records': changed, 'unresolved_records': unresolved}
    PROPOSAL.parent.mkdir(parents=True, exist_ok=True)
    PROPOSAL.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(summary), ensure_ascii=False, indent=2))
    print('proposal:', PROPOSAL)
if __name__ == '__main__':
    run()

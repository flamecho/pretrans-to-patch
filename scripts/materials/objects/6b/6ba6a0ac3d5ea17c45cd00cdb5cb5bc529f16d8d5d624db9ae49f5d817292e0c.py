from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import argparse
import csv
import io
import json
import logging
import re
import sys
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import build_fix as previous
from build_fix import G, MAX_LINE, RELEASE_DIR, SOURCE_CMP_PATH, SOURCE_CTITLE_PATH, SOURCE_UPDATE_PATH, WORK, decode_ops, encode_pool, parse_map, parse_marked, punctuation_tier, sha256, split_source_weights, text_pool, tokenize, visible_width, width_token
sys.stdout.reconfigure(encoding='utf-8')
BASE_STEM = previous.RELEASE_STEM
RELEASE_STEM = BASE_STEM.removesuffix('_r4') + '_r5'
SUFFIXES = _ptp_config.value('suffixes_c317e1cb88')
BASE_HASHES = ('dfdfe5070450f4eeb71c65f89b10ec0969c7dc4b7bc6fe4a9b6fbab2107c4fab', '0cf8b77ea33caf6b821579f4490e5d87122ea0c504cf53ce05942b01aa93557f')
ROOTS = ('rePatch/PCSG00367', 'app/PCSG00367')
UPDATE_ROOTS = (ROOTS[0], 'patch/PCSG00367')
REVIEW_PATH = WORK / 'phrase_wrap_r5_review.json'
CHOICE_GLOB = 'phrase_wrap_r5_choices_*.txt'
CJK_RUN_RE = re.compile('[\\u3400-\\u4dbf\\u4e00-\\u9fff\\uf900-\\ufaff]+')
SENTENCE_PARTICLES = set('的地得了着过吗呢吧啊呀嘛么啦呐哦喔')
PREPOSITION_WORDS = {'把', '被', '从', '在', '对', '向', '往', '给', '将', '为', '由于', '为了', '关于', '对于', '按照', '通过', '随着', '跟', '向着', '至于'}
CONJUNCTION_WORDS = {'和', '与', '及', '或', '而', '但', '但是', '并', '并且', '所以', '因为', '如果', '虽然', '然后', '或者', '不过', '可是'}
NEGATION_WORDS = {'不', '没', '没有', '未', '别', '无', '莫'}
ATTACHED_TITLES = {'先生', '老师', '学长', '学姐', '学弟', '学妹', '前辈', '同学', '哥哥', '姐姐', '叔叔', '阿姨', '少爷', '小姐', '君', 'さん', 'くん', 'ちゃん', '様'}
GAME_TERMS = _ptp_config.value('text_data_77d4b632a8').split()
JIEBA_DIR = WORK / 'deps'
if not JIEBA_DIR.is_dir():
    raise RuntimeError(f'missing local phrase segmenter dependency: {JIEBA_DIR}')
sys.path.insert(0, str(JIEBA_DIR))
import jieba
import jieba.posseg as jieba_posseg
jieba.setLogLevel(logging.ERROR)
jieba.initialize()
for term in GAME_TERMS:
    jieba.add_word(term, freq=50000, tag='n')

@lru_cache(maxsize=50000)
def chinese_word_spans(text: str) -> tuple[tuple[int, int, str, str], ...]:
    spans = []
    for run_match in CJK_RUN_RE.finditer(text):
        run = run_match.group()
        cursor = run_match.start()
        for item in jieba_posseg.cut(run, HMM=True):
            word = item.word
            spans.append((cursor, cursor + len(word), word, item.flag))
            cursor += len(word)
        if cursor != run_match.end():
            raise ValueError(f'Chinese segmenter changed source text: {run!r}')
    return tuple(spans)

def semantic_cut_tiers(tokens: list[str]) -> list[int]:
    """Classify each possible cut by punctuation, phrase, and word integrity."""
    offsets = [0]
    for token in tokens:
        offsets.append(offsets[-1] + len(token))
    text = ''.join(tokens)
    spans = chinese_word_spans(text)
    starts = {start: (word, flag) for start, _, word, flag in spans}
    ends = {end: (word, flag) for _, end, word, flag in spans}
    result = [3] * (len(tokens) + 1)
    for cut in range(1, len(tokens)):
        tier = punctuation_tier(tokens, cut)
        if tier < 3:
            result[cut] = tier
            continue
        offset = offsets[cut]
        if any((start < offset < end for start, end, _, _ in spans)):
            result[cut] = 5
            continue
        left = ends.get(offset)
        right = starts.get(offset)
        if left is None or right is None:
            result[cut] = 3
            continue
        left_word, left_pos = left
        right_word, right_pos = right
        left_last = left_word[-1]
        right_first = right_word[0]
        dependent = left_word in SENTENCE_PARTICLES or right_word in SENTENCE_PARTICLES or left_word in PREPOSITION_WORDS or (left_word in CONJUNCTION_WORDS) or (left_word in NEGATION_WORDS) or (left_word == '所') or (left_pos == 'p') or (right_pos == 'u') or (right_word in ATTACHED_TITLES and left_last.isalpha()) or (left_pos == 'm' and right_pos in {'q', 'n'}) or (left_pos in {'d', 'ad'} and right_pos in {'v', 'a', 'vn', 'an'}) or (left_pos in {'v', 'vn'} and right_pos in {'n', 'nr', 'ns', 'nt', 'nz'}) or (left_pos in {'a', 'b'} and right_pos in {'n', 'nr', 'ns', 'nt', 'nz', 'vn'}) or (right_first in '的地得了着过吗呢吧啊呀嘛么啦呐')
        result[cut] = 4 if dependent else 3
    return result

def opening_ascii_quotes(tokens):
    quotes = [index for index, token in enumerate(tokens) if token == '"']
    return set(quotes[:len(quotes) // 2 * 2:2])

def cut_is_valid(tokens, cut, opening_quotes):
    left = tokens[cut - 1][-1]
    right = tokens[cut][0]
    if left in previous.OPENING or cut - 1 in opening_quotes:
        return False
    if right in previous.CLOSING and cut not in opening_quotes or right in '”’…—–～~━' or right.isspace():
        return False
    return not (left.isascii() and left.isalnum() and right.isascii() and right.isalnum())

def partition_tokens(tokens: list[str], line_count: int, expected_widths: list[float]) -> tuple[list[str] | None, list[int]]:
    if not tokens:
        return ([''] * line_count, [])
    widths = [width_token(token) for token in tokens]
    prefix = [0]
    for width in widths:
        prefix.append(prefix[-1] + width)
    total = prefix[-1]
    cut_tiers = semantic_cut_tiers(tokens)
    opening_quotes = opening_ascii_quotes(tokens)
    actual_count = min(line_count, len(tokens))
    expected = expected_widths[:actual_count]
    if len(expected) != actual_count:
        expected = [total / actual_count] * actual_count
    if sum(expected) <= 0:
        expected = [total / actual_count] * actual_count
    scale = total / sum(expected)
    expected = [value * scale for value in expected]

    @lru_cache(maxsize=None)
    def solve(start: int, lines_left: int):
        line_no = actual_count - lines_left
        if lines_left == 1:
            width = prefix[-1] - prefix[start]
            if width <= MAX_LINE:
                error = (width - expected[line_no]) ** 2
                return ((0, 0, 0, 0, error, ()), ())
            return None
        best = None
        max_end = min(len(tokens) - lines_left + 1, start + MAX_LINE)
        for end in range(start + 1, max_end + 1):
            width = prefix[end] - prefix[start]
            if width > MAX_LINE:
                break
            if not cut_is_valid(tokens, end, opening_quotes):
                continue
            rest = solve(end, lines_left - 1)
            if rest is None:
                continue
            rest_cost, rest_cuts = rest
            tier = cut_tiers[end]
            fallback = 1 if tier >= 3 else 0
            error = (width - expected[line_no]) ** 2
            cuts = (end,) + rest_cuts
            candidate = ((tier == 5) + rest_cost[0], (tier == 4) + rest_cost[1], fallback + rest_cost[2], tier + rest_cost[3], error + rest_cost[4], cuts)
            if best is None or candidate < best[0]:
                best = (candidate, cuts)
        return best
    result = solve(0, actual_count)
    if result is None:
        return (None, [])
    _, cuts = result
    line_tokens: list[list[str]] = []
    start = 0
    for cut in cuts:
        line_tokens.append(tokens[start:cut])
        start = cut
    line_tokens.append(tokens[start:])
    output = [''.join(line) for line in line_tokens]
    if line_count > actual_count:
        output.extend([''] * (line_count - actual_count))
    tiers = [cut_tiers[cut] for cut in cuts]
    return (output, tiers)

def cut_offsets(group):
    offset = 0
    for line in group[:-1]:
        offset += len(line)
        yield offset

def token_boundaries(tokens):
    offset = 0
    boundaries = {}
    for index, token in enumerate(tokens[:-1], 1):
        offset += len(token)
        boundaries[offset] = index
    return boundaries

def group_tiers(group):
    tokens = tokenize(''.join(group))
    boundaries = token_boundaries(tokens)
    semantic_tiers = semantic_cut_tiers(tokens)
    return [semantic_tiers[boundaries[offset]] if offset in boundaries else 5 for offset in cut_offsets(group)]

def contains_old_fallback(group):
    return any((not left or not right or punctuation_tier(tokenize(left) + tokenize(right), len(tokenize(left))) == 3 for left, right in zip(group, group[1:])))

def validate_choice(before, after):
    if len(before) != len(after) or ''.join(before) != ''.join(after):
        raise ValueError(f'changed wording or number of lines: {before!r} -> {after!r}')
    tokens = tokenize(''.join(after))
    boundaries = token_boundaries(tokens)
    opening_quotes = opening_ascii_quotes(tokens)
    if not all(after) or any((visible_width(line) > MAX_LINE for line in after)):
        raise ValueError(f'blank or overwide line: {after!r}')
    if any((cut not in boundaries or not cut_is_valid(tokens, boundaries[cut], opening_quotes) for cut in cut_offsets(after))):
        raise ValueError(f'invalid cut: {after!r}')

class PhraseReview:

    def __init__(self):
        self.rows = []
        self.by_group = {}
        self.stats = defaultdict(Counter)
        self.choices = {}
        for path in sorted(WORK.glob(CHOICE_GLOB)):
            for record in path.read_text(encoding='utf-8-sig').splitlines():
                if not record.strip() or record.startswith('#'):
                    continue
                key, layout = record.split('\t', 1)
                if not key.isdecimal() or key in self.choices:
                    raise ValueError(f'invalid or duplicate choice in {path.name}: {record!r}')
                self.choices[key] = layout.split('│')

    def format(self, source, target, surface, location):
        source_groups, source_marks = parse_marked(source)
        groups, marks = parse_marked(target)
        if len(source_groups) != len(groups) or source_marks != marks:
            raise ValueError(f'page control mismatch: {surface}:{location}')
        summary = self.stats[surface]
        summary['checked_fields'] += 1
        summary['source_lines'] += sum(map(len, source_groups))
        summary['output_lines'] += sum(map(len, groups))
        result = []
        for source_group, group in zip(source_groups, groups, strict=True):
            if len(source_group) == 1 and visible_width(''.join(group)) <= MAX_LINE or not contains_old_fallback(group):
                result.append(group)
                continue
            key = (tuple(group), tuple(source_group))
            if key not in self.by_group:
                weights = split_source_weights(source_group)
                expected = weights if len(weights) == len(group) else [1] * len(group)
                suggested, _ = partition_tokens(tokenize(''.join(group)), len(group), expected)
                if suggested is None:
                    raise ValueError(f'no legal layout: {surface}:{location} {group!r}')
                row_id = str(len(self.rows) + 1)
                chosen = self.choices.get(row_id, suggested)
                validate_choice(group, chosen)
                row = {'id': row_id, 'old': group, 'suggested': suggested, 'new': chosen, 'source': source_group, 'locations': [], 'old_tiers': group_tiers(group), 'new_tiers': group_tiers(chosen), 'reviewed': row_id in self.choices}
                self.rows.append(row)
                self.by_group[key] = row
            row = self.by_group[key]
            row['locations'].append([surface, location])
            summary['review_groups'] += 1
            for tier in row['old_tiers']:
                summary[f'r4_tier_{tier}'] += 1
            for tier in row['new_tiers']:
                summary[f'r5_tier_{tier}'] += 1
            result.append(row['new'])
        rebuilt = ''.join(((marks[index - 1] if index else '') + '\\'.join(group) for index, group in enumerate(result)))
        summary['max_width'] = max(summary['max_width'], *(visible_width(line) for group in result for line in group))
        summary['changed_fields'] += rebuilt != target
        return rebuilt

    def write_report(self):
        if (unused := (self.choices.keys() - {row['id'] for row in self.rows})):
            raise ValueError(f'review choices without matching text: {sorted(unused)}')
        REVIEW_PATH.write_bytes(json_bytes(self.rows))
        print(json.dumps({'unique_review_groups': len(self.rows), 'reviewed_groups': sum((row['reviewed'] for row in self.rows)), 'surfaces': self.stats}, ensure_ascii=False, indent=2))

def revise_pools(source, baseline, source_binaries, baseline_binaries, surface, review):
    replacements = {}
    for member, source_raw in sorted(source.items()):
        if not re.fullmatch('script/script(?:_\\d+)?\\.txt', member):
            continue
        binary = member.removesuffix('.txt') + '.bin'
        source_pools = text_pool(source_raw)[0]
        target_raw = baseline[member]
        base_pools = text_pool(target_raw)[0]
        target_pools = base_pools[:]
        original_ops = decode_ops(source_binaries[binary])
        baseline_ops = decode_ops(baseline_binaries[binary])
        _, internal_indices, _ = previous.usage_classes(baseline_binaries[binary])
        processed = set()
        for index, (opcode, source_index) in enumerate(original_ops[:-1]):
            next_opcode, display_type = original_ops[index + 1]
            if opcode != 514 or next_opcode != 65540 or display_type not in previous.DISPLAY_TYPES:
                continue
            baseline_index = baseline_ops[index][1]
            if baseline_index in processed:
                continue
            processed.add(baseline_index)
            target = target_pools[baseline_index]
            formatted = review.format(source_pools[source_index], target, surface, f'{member}:{baseline_index}')
            if formatted != target and baseline_index in internal_indices:
                raise ValueError(f'attempt to change resource key: {member}:{baseline_index}')
            target_pools[baseline_index] = formatted
        if target_pools != base_pools:
            replacements[member] = encode_pool(target_raw, target_pools)
    return replacements

def revise_ctitle(source_raw, baseline_raw, review):
    source_rows = list(csv.reader(io.StringIO(source_raw.decode('utf-16-le').removeprefix('\ufeff'))))
    baseline_text = baseline_raw.decode('utf-16-le')
    target_rows = list(csv.reader(io.StringIO(baseline_text.removeprefix('\ufeff'))))
    changed = False
    for row_index, (source, target) in enumerate(zip(source_rows, target_rows, strict=True)):
        if len(source) != len(target):
            raise ValueError(f'ctitle column mismatch: {row_index}')
        for column in range(1, min(3, len(source))):
            formatted = review.format(source[column], target[column], 'ctitle', f'{row_index}:{column}')
            changed |= formatted != target[column]
            target[column] = formatted
    if not changed:
        return baseline_raw
    eol = '\r\n' if '\r\n' in baseline_text else '\n'
    out = io.StringIO(newline='')
    csv.writer(out, lineterminator=eol).writerows(target_rows)
    return (('\ufeff' if baseline_text.startswith('\ufeff') else '') + out.getvalue()).encode('utf-16-le')

def load_baselines():
    packages = []
    for suffix, expected in zip(SUFFIXES, BASE_HASHES, strict=True):
        path = RELEASE_DIR / f'{BASE_STEM}_{suffix}.zip'
        raw = path.read_bytes()
        if sha256(raw) != expected:
            raise ValueError(f'r4 baseline hash mismatch: {path}')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            packages.append({name: archive.read(name) for name in archive.namelist()})
    return packages

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def build_package(out_path, baseline, updates, surface_stats, baseline_name, baseline_hash):
    payloads = {**baseline, **updates}
    readme_path = 'README_安装说明.txt'
    readme = payloads[readme_path].decode('utf-8')
    intro, separator, body = readme.partition('\n\n')
    payloads[readme_path] = (intro + ' r5' + separator + 'r5 调整了句中的软换行。优先沿标点换行，句中断点落在短语之间。本次调整保留日文原有行数、每行 31 个显示单位的宽度限制和 r4 的立绘修复。\n\n' + body).encode('utf-8')
    static = json.loads(payloads['static-verification.json'])
    static.update({'release': out_path.name, 'revision': 'r5', 'baseline': {'path': baseline_name, 'sha256': baseline_hash}, 'phrase_wrap': surface_stats})
    payloads['static-verification.json'] = json_bytes(static)
    manifest = json.loads(payloads.pop('manifest.json'))
    manifest.update({'revision': 'r5', 'baseline': {'path': baseline_name, 'sha256': baseline_hash}, 'phrase_wrap': surface_stats, 'files': [{'path': name, 'bytes': len(data), 'sha256': sha256(data)} for name, data in sorted(payloads.items())]})
    manifest['fixes'].append('Reviewed sentence-internal soft breaks for Chinese phrase boundaries.')
    payloads['manifest.json'] = json_bytes(manifest)
    with zipfile.ZipFile(out_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payloads.items()):
            archive.writestr(name, data)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, help='write the reviewed ZIPs to this staging directory')
    args = parser.parse_args()
    packages = load_baselines()
    baseline = packages[0]
    base_raw = baseline[f'{ROOTS[0]}/cmp.psarc']
    update_raw = baseline[f'{ROOTS[0]}/patch01.psarc']
    ctitle_raw = baseline[f'{ROOTS[0]}/system/ctitle.csv']
    source_base = parse_map(SOURCE_CMP_PATH.read_bytes())[0]
    source_update = parse_map(SOURCE_UPDATE_PATH.read_bytes())[0]
    baseline_base = parse_map(base_raw)[0]
    baseline_update = parse_map(update_raw)[0]
    review = PhraseReview()
    main_pools = revise_pools(source_base, baseline_base, source_base, baseline_base, 'base', review)
    update_pools = revise_pools(source_update, baseline_update, source_base, baseline_base, 'update', review)
    ctitle = revise_ctitle(SOURCE_CTITLE_PATH.read_bytes(), ctitle_raw, review)
    review.write_report()
    if args.output_dir is None:
        return
    if not all((row['reviewed'] for row in review.rows)):
        raise ValueError('there are unreviewed sentence-internal breaks')
    packed_main = G.pack_psarc(base_raw, main_pools) if main_pools else base_raw
    packed_update = G.pack_psarc(update_raw, update_pools) if update_pools else update_raw
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_paths = [args.output_dir / f'{RELEASE_STEM}_{suffix}.zip' for suffix in SUFFIXES]
    if any((path.exists() for path in output_paths)):
        raise FileExistsError(f'staging directory already contains a release: {args.output_dir}')
    for index, (out_path, package) in enumerate(zip(output_paths, packages, strict=True)):
        replacements = {f'{ROOTS[index]}/cmp.psarc': packed_main, f'{UPDATE_ROOTS[index]}/patch01.psarc': packed_update, f'{ROOTS[index]}/system/ctitle.csv': ctitle}
        build_package(out_path, package, replacements, review.stats, f'{BASE_STEM}_{SUFFIXES[index]}.zip', BASE_HASHES[index])
        print(out_path)
if __name__ == '__main__':
    main()

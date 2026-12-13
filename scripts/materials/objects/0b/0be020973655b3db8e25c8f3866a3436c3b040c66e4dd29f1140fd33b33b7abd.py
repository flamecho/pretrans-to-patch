"""Conservative punctuation/semantic reflow of actual shipped dialogue rows."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sys
ROOT = Path(__file__).resolve().parent.parent
OLD = Path(_ptp_config.value('input_9618b8bd95'))
sys.path.insert(0, str(OLD / 'sources'))
from layout_and_write import TOKEN, encode, measure, native_count
import jieba
SENTENCE = set('。！？!?')
CLAUSE = set('，、；：,;:')
OPEN = set('（【「『《〈“‘([{')
CLOSE = set('）】」』》〉”’)]}')
BAD_START = SENTENCE | CLAUSE | CLOSE | set('％%')
FUNCTION_END = set('的地得把被对在向从和与跟不没很更也都就才还又将要会能该')
PARTICLES = set('的地得了呢吧吗啊呀哦呐罢哟嘛')
PAUSE = set('…—―')
SPECIAL = {'script/1003', 'script/1004', 'script/1005'}

def lexical_size(text):
    text = re.sub('#[A-Za-z_]+\\[[^]]*\\]', '姓', text)
    return sum((char.isalnum() for char in text))

def cut_category(left, right):
    end = left.rstrip(''.join(CLOSE))
    if end[-1:] in SENTENCE:
        return 'sentence'
    if end[-1:] in CLAUSE:
        return 'clause'
    if left[-1:] in PAUSE or right[:1] in PAUSE:
        return 'pause'
    return 'phrase'

def short_rows(rows):
    return [index for index, row in enumerate(rows) if 0 < lexical_size(row) <= 3]

def main():
    jieba.setLogLevel(40)
    groups = [json.loads(line) for line in (ROOT / 'reports/baseline_groups.jsonl').read_text('utf-8').splitlines()]
    names = {group['flat'] for group in groups if group['role'] == 'speaker' and 2 <= len(group['flat']) <= 12 and re.fullmatch('[\\u3400-\\u9fff·]+', group['flat'])}
    table = json.loads((OLD / 'reports/table_layout.json').read_text('utf-8'))
    names.update((row['target_frozen'] for row in table if row['role'] == 'glossary_heading' and 2 <= len(row['target_frozen']) <= 12))
    names.update('皇征一郎 征一郎 泉翠巧磨 彩濑七魅 彩瀬七魅 徒狩苍史 卡尔米娜 费莉切 西布斯特 希布斯特 亚历山大变石 长得 搞得 变多 笑得 那家 甜得发腻'.split())
    people = {name for name in names if name in ('阿达玛斯', '艾梅尔', '玛修拉', '亚伦', '泉翠', '彩濑', '彩瀬', '征一郎', '巧磨', '苍史')}
    names.update((name + suffix for name in people for suffix in ('先生', '前辈', '同学', '大人', '君', '酱')))
    for name in names:
        jieba.add_word(name, freq=1000000)
    plan, review, unresolved = ([], [], [])
    stats = Counter()
    for group in groups:
        if group['role'] not in ('body', 'body_variant'):
            continue
        stats['body_groups_audited'] += 1
        old = group['baseline_rows']
        text = group['flat']
        assert ''.join(old) == text
        stats['over_15_visible_chars_evaluated'] += lexical_size(text) > 15
        old_kinds = [cut_category(left, right) for left, right in zip(old, old[1:])]
        old_cuts, cursor = ([], 0)
        for row in old[:-1]:
            cursor += len(row)
            old_cuts.append(cursor)
        bad = 'phrase' in old_kinds or (len(old) > 1 and bool(short_rows(old)))
        if len(old) == 1:
            stats['single_row_already_fits_retained'] += 1
        special = group['member'] in SPECIAL
        if special:
            stats['development_test_groups_retained'] += 1
        proposed = old[:]
        categories = old_kinds
        score = None
        if bad and (not special):
            atoms = TOKEN.findall(text)
            offsets, total = ([0], 0)
            visible, lexical_raw = ('', [])
            for atom in atoms:
                total += len(atom)
                offsets.append(total)
                if atom.startswith('#Name['):
                    visible += '姓'
                elif not atom.startswith('#'):
                    visible += atom
                lexical_raw.append(len(visible))
            lexical = {end for _, _, end in jieba.tokenize(visible, HMM=False)}
            protected = []
            for name in names:
                start = 0
                while (at := text.find(name, start)) >= 0:
                    protected.append((at, at + len(name), name))
                    start = at + 1
            for match in re.finditer('(?:#Name\\[[^]]*\\]){2,}|[A-Za-z0-9]+(?:[.:/\\-][A-Za-z0-9]+)*|[\\u4e00-\\u9fff]·[\\u4e00-\\u9fff]+', text):
                protected.append((match.start(), match.end(), match.group()))
            for token, start, end in jieba.tokenize(visible, HMM=False):
                if len(token) <= 1 or not re.fullmatch('[\\u3400-\\u9fff]+', token):
                    continue
                raw_start = offsets[next((i for i, n in enumerate([0] + lexical_raw) if n == start))]
                raw_end = offsets[next((i for i, n in enumerate([0] + lexical_raw) if n == end))]
                protected.append((raw_start, raw_end, token))

            def category(stop):
                left, right = (''.join(atoms[:stop]), ''.join(atoms[stop:]))
                raw_cut = offsets[stop]
                previous = next((atom for atom in reversed(atoms[:stop]) if not atom.startswith('#')), '')
                following = next((atom for atom in atoms[stop:] if not atom.startswith('#')), '')
                if not previous or not following or following in BAD_START | PAUSE or (previous in OPEN):
                    return None
                if previous in PAUSE and following == previous:
                    return None
                if any((start < raw_cut < end for start, end, _ in protected)):
                    return None
                kind = cut_category(left, right)
                if kind == 'pause':
                    before = re.sub('[\\W_]', '', left.rstrip('…—―'))
                    after = re.sub('^[…—―]+', '', right).lstrip(''.join(OPEN))
                    if not before or not lexical_size(right):
                        return None
                    if previous in PAUSE and before[-1:] == after[:1]:
                        return None
                if kind == 'phrase':
                    if lexical_raw[stop - 1] not in lexical:
                        return None
                    if previous in FUNCTION_END or following in PARTICLES:
                        return None
                    if following == '·' or previous == '·':
                        return None
                return kind
            candidates = {stop: category(stop) for stop in range(1, len(atoms))}
            candidates = {stop: kind for stop, kind in candidates.items() if kind}

            @lru_cache(None)
            def segment(start, stop):
                result = ''.join(atoms[start:stop])
                return (result, measure(result), native_count(result))

            @lru_cache(None)
            def solve(start, remaining):
                possibilities = []
                for stop in [*range(start + 1, len(atoms)), len(atoms)]:
                    if stop < len(atoms) and stop not in candidates:
                        continue
                    row, width, count = segment(start, stop)
                    if width > 414 or count > 46:
                        continue
                    if not lexical_size(row):
                        continue
                    if stop == len(atoms):
                        possibilities.append(((row,), (), ()))
                    elif remaining > 1:
                        suffix = solve(stop, remaining - 1)
                        if suffix:
                            rows, kinds, cuts = suffix
                            possibilities.append(((row,) + rows, (candidates[stop],) + kinds, (offsets[stop],) + cuts))
                if not possibilities:
                    return None

                def key(item):
                    rows, kinds, cuts = item
                    return (kinds.count('phrase'), len(short_rows(rows)), kinds.count('pause'), kinds.count('clause'), len(rows), sum((cut not in old_cuts for cut in cuts)), tuple((-cut for cut in cuts)))
                return min(possibilities, key=key)
            result = solve(0, 3)
            if result:
                proposed, categories, cuts = map(list, result)
                score = dict(phrase_cuts=categories.count('phrase'), short_rows=short_rows(proposed))
            else:
                unresolved.append(dict(id=group['stable_id'], flat=text, old=old, reason='No protected-word-safe partition within native three-row budget'))
        assert ''.join(proposed) == text
        assert len(proposed) <= max(3, len(old))
        for row in proposed:
            assert measure(row) <= 414 and native_count(row) <= 46, (group['stable_id'], row)
        changed = proposed != old
        stats['changed_groups'] += changed
        stats['retained_groups'] += not changed
        row = dict(id=group['stable_id'], member=group['member'], role=group['role'], role_index=group['role_index'], baseline_fields=group['fields'], flat=text, baseline_rows=old, rows=proposed, changed=changed, cut_categories=categories, widths=list(map(measure, proposed)), native_bytes=list(map(native_count, proposed)), score=score)
        plan.append(row)
        if changed:
            review.append(row)
            stats.update(('new_cut_' + kind for kind in categories))
    outputs = {'wrap_plan.jsonl': plan, 'changed_review.jsonl': review, 'unresolved_review.jsonl': unresolved}
    for name, rows in outputs.items():
        (ROOT / 'reports' / name).write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
    stats['unresolved_groups'] = len(unresolved)
    stats['unique_changed_texts'] = len({row['flat'] for row in review})
    (ROOT / 'reports/planning_summary.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(stats, indent=2))
    sample = next((row for row in plan if row['id'] == 'script/101:127bc,12808'))
    print('SCREENSHOT', json.dumps(sample, ensure_ascii=False))
if __name__ == '__main__':
    main()

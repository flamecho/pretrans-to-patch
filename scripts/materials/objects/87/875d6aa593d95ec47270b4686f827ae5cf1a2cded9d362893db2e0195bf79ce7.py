"""Title-specific 23-glyph cap, punctuation-first optional soft wrapping."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_917914e2f9'))
sys.path.insert(0, _ptp_config.value('input_33e98b061c'))
from wrap_common import *
from review_layout import measure, kind, valid_cut, CONTROLS
import collections
import functools
import gzip
import re
import jieba
CAP = 23
MAX_ROWS = 3
DEPENDENT_LEFT = set('的地得不没把被将让给向从对为在以与及或和之所很更最有无会能要想该应可才都正再只已曾常连是这那往朝太')
DEPENDENT_RIGHT = set('的地得了着过吗呢吧啊呀哦嘛于和与及或而却便就才也都又仍正已还很更最不没把被将让给向从对为在以其所之去来起上下内外中前后时')
PROTECTED_TERMS = _ptp_config.value('protected_terms_33fc522c3f')
HONORIFICS = '(?:前辈|学长|同学|小姐|先生|老师|大人|学姐|君|桑|姐|哥|氏)'

def count_glyphs(raw, name='纮可纮可纮可'):
    return sum((c not in CONTROLS for c in raw.replace('&', name)))

def protected_positions(text):
    positions = set()
    patterns = [re.escape(term) for term in PROTECTED_TERMS]
    patterns += [re.escape(term) + HONORIFICS for term in PROTECTED_TERMS]
    patterns += ['[Ａ-Ｚａ-ｚ０-９A-Za-z0-9]+', '……+', '——+', '――+', '\\d+(?:[：:.．]\\d+)+']
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            positions.update(range(match.start() + 1, match.end()))
    return positions

def boundary_positions(text, tokenizer):
    positions = set()
    at = 0
    for word in tokenizer.cut(text, HMM=False):
        at += len(word)
        positions.add(at)
    return positions

def get_cuts(raw):
    at = 0
    result = []
    for line in raw.split('\\')[:-1]:
        at += len(line)
        result.append(at)
    return result

def fits(raw):
    return count_glyphs(raw) <= CAP and measure(raw) <= 815

def plan(text, baseline, tokenizer):
    forbidden = protected_positions(text)
    segmented = boundary_positions(text, tokenizer)
    old = set(get_cuts(baseline))
    candidates = {}
    for cut in range(1, len(text)):
        if cut in forbidden or not valid_cut(text, cut):
            continue
        category = kind(text[:cut], text[cut:])
        if category == 'internal':
            if cut not in segmented:
                continue
            left = text[:cut].rstrip(CONTROLS)
            right = text[cut:].lstrip(CONTROLS)
            if left[-1] in DEPENDENT_LEFT or right[0] in DEPENDENT_RIGHT:
                continue
        elif category == 'special':
            if text[cut - 1] not in '…—―':
                continue
            if text[cut:cut + 1] in '…—―':
                continue
        candidates[cut] = category

    @functools.lru_cache(None)
    def partition(start, remaining):
        if fits(text[start:]):
            return ((0, 0, int(count_glyphs(text[start:]) < 5), 1), (text[start:],), ())
        if remaining == 1:
            return None
        options = []
        for cut, category in candidates.items():
            if cut <= start:
                continue
            segment = text[start:cut]
            if not fits(segment):
                continue
            tail = partition(cut, remaining - 1)
            if tail is None:
                continue
            glyphs = count_glyphs(segment)
            short = int(glyphs < 5)
            tail_score, tail_lines, tail_cuts = tail
            score = (tail_score[0] + int(category == 'internal'), tail_score[1] + int(category in ('other', 'special')), tail_score[2] + short, tail_score[3] + 1)
            lines = (segment,) + tail_lines
            cuts = (cut,) + tail_cuts
            preserve = len(set(cuts) ^ {p for p in old if p > start})
            options.append((score, preserve, tuple((-p for p in cuts)), lines, cuts))
        if not options:
            return None
        best = min(options, key=lambda value: value[:3])
        return (best[0], best[3], best[4])
    return partition(0, MAX_ROWS)

def main():
    rows = json.loads(gzip.decompress((WORK / 'baseline-pages.json.gz').read_bytes()))
    tokenizer = jieba.Tokenizer()
    tokenizer.tmp_dir = str(WORK)
    for term in PROTECTED_TERMS:
        tokenizer.add_word(term, 200000)
        for suffix in ('前辈', '学长', '同学', '小姐', '先生', '老师', '大人', '君'):
            tokenizer.add_word(term + suffix, 200000)
    for row in rows:
        if row['name'] and len(row['name']) <= 12:
            tokenizer.add_word(row['name'], 200000)
    unresolved = []
    fallback = []
    special = []
    changes = []
    new_shorts = []
    counts = collections.Counter()
    cache = {}
    overrides_path = WORK / 'reviewed-23-overrides.json'
    overrides = json.loads(overrides_path.read_text('utf8')) if overrides_path.exists() else []
    override_map = {(r['file'], r['message_index']): r for r in overrides}
    for r in rows:
        flat = r['frozen']
        if all((fits(line) for line in r['baseline'].split('\\'))) and all((valid_cut(flat, cut) for cut in get_cuts(r['baseline']))):
            target = r['baseline']
        else:
            identity = (flat, r['baseline'])
            if identity not in cache:
                cache[identity] = plan(flat, r['baseline'], tokenizer)
            result = cache[identity]
            override = override_map.get((r['file'], r['message_index']))
            if result is None and override is None:
                unresolved.append(r)
                continue
            target = override['target'] if override else '\\'.join(result[1])
        override = override_map.get((r['file'], r['message_index']))
        if override:
            assert override['frozen'] == flat
            target = override['target']
        assert target.replace('\\', '') == flat
        lines = target.split('\\')
        assert 1 <= len(lines) <= MAX_ROWS and all((fits(line) for line in lines))
        cuts = get_cuts(target)
        assert all((valid_cut(flat, cut) and cut not in protected_positions(flat) for cut in cuts))
        info = {**r, 'target': target, 'lines': lines, 'glyph_counts': [count_glyphs(line) for line in lines], 'widths': [measure(line) for line in lines], 'cuts': [{'offset': cut, 'kind': kind(flat[:cut], flat[cut:])} for cut in cuts]}
        if any((c['kind'] == 'internal' for c in info['cuts'])):
            fallback.append(info)
        if any((c['kind'] == 'special' for c in info['cuts'])) and target != r['baseline']:
            special.append(info)
        if target != r['baseline']:
            changes.append(info)
            before = collections.Counter((l for l in r['baseline'].split('\\') if count_glyphs(l) < 5))
            after = collections.Counter((l for l in lines if count_glyphs(l) < 5))
            short = after - before
            if short:
                new_shorts.append({**info, 'new_short_rows': list(short.elements())})
        r['wrapped'] = target
        counts['pages'] += 1
        counts['evaluated_over15'] += count_glyphs(flat) > 15
        counts['changed_pages'] += target != r['baseline']
        counts['rows_' + str(len(lines))] += 1
        counts['soft_breaks'] += len(lines) - 1
        counts['added_breaks'] += len(set(cuts) - set(get_cuts(r['baseline'])))
        counts['removed_breaks'] += len(set(get_cuts(r['baseline'])) - set(cuts))
        for c in info['cuts']:
            counts['cut_' + c['kind']] += 1
    save(REPORT / 'layout-23-unresolved.json', unresolved)
    save(REPORT / 'layout-23-phrase-review.json', fallback)
    save(REPORT / 'layout-23-special-review.json', special)
    save(REPORT / 'layout-23-short-review.json', new_shorts)
    save(REPORT / 'layout-23-summary.json', {'recorded_at': now(), 'counts': dict(counts), 'unresolved': len(unresolved), 'phrase_pages': len(fallback), 'changed_special_pages': len(special), 'new_short_pages': len(new_shorts), 'character_cap': CAP, 'character_definition': 'Each rendered Unicode glyph including punctuation. Ignore native color controls. Expand each & to six glyphs for conservative custom-name budgeting.', 'width_budget': 815, 'max_rows': 3, 'runtime_tested': False})
    with gzip.open(WORK / 'planned-23-pages.json.gz', 'wt', encoding='utf8') as stream:
        json.dump(rows, stream, ensure_ascii=False, separators=(',', ':'))
    with gzip.open(WORK / 'changed-23-pages.json.gz', 'wt', encoding='utf8') as stream:
        json.dump(changes, stream, ensure_ascii=False, separators=(',', ':'))
    for name, group in (('phrase', fallback), ('special', special), ('short', new_shorts), ('unresolved', unresolved)):
        (WORK / f'{name}-23-review.txt').write_text('\n'.join((f"{r['ordinal']} {r['file']} [{r['message_index']}] " + r.get('target', r['baseline']).replace('\\', ' / ') for r in group)), encoding='utf8')
    progress(f"本作新增每行23字上限已应用全篇，标点计字、姓名宏按六字预留；候选调整{counts['changed_pages']}页，待审短语分行{len(fallback)}页、新增省略号/破折号相关排版{len(special)}页，未解页{len(unresolved)}。")
    print(json.dumps({'counts': dict(counts), 'unresolved': len(unresolved), 'phrase': len(fallback), 'special': len(special), 'short': len(new_shorts)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

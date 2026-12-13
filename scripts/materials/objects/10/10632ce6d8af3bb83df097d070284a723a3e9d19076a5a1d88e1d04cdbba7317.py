"""Preserve both native name variants and bind inline styles to translated words."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from audit_mouju import E
HERO_CN = '蒂亚娜'
MARK = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|!\\[\\d+\\]|!e(?![A-Za-z])')
SEMANTIC = re.compile('(#Color\\[1\\])(.*?)(#Color\\[[07]\\])|(!\\[\\d+\\])(.*?)(!e)')
NAME = re.compile('#Name\\[([12])\\]')
TOKENS = re.compile(MARK.pattern + '|[\\s\\S]')

class LayoutCapacityError(ValueError):
    pass
WORDS = _ptp_config.value('words_8be85deef4')
NAME1_FIX = _ptp_config.value('name1_fix_82e1e99a02')
NAME2_FIX = _ptp_config.value('name2_fix_d4bf76aa26')

def once(text, old, new):
    assert text.count(old) == 1, (text, old, new)
    return text.replace(old, new, 1)

def location(row, records=None):
    return (row['archive'], row['file'], (records or row['records'])[0][0])

def without_styles(text):
    return MARK.sub(lambda m: m[0] if NAME.fullmatch(m[0]) else '', text)

def plain(text):
    return MARK.sub('', text)

def name_target(row, events):
    text = row['translation']
    raw = ''.join((r[1] for r in row['records']))
    loc = location(row)
    assert not MARK.search(text) and (not re.search('[\\x00-\\x1f\\u200b]', text)), (loc, text)
    ids = NAME.findall(raw)
    if not ids:
        return text
    assert len(set(ids)) == 1, (loc, ids)
    mark = f'#Name[{ids[0]}]'
    if text.count(HERO_CN) == len(ids):
        return text.replace(HERO_CN, mark)
    original = text
    if ids[0] == '1':
        assert loc in NAME1_FIX and len(ids) == 1, loc
        text = once(text, *NAME1_FIX[loc])
        kind = 'Restore original Name[1] where provided translation used a pronoun or omitted address'
    else:
        key = (row['file'], loc[-1])
        assert key in NAME2_FIX and len(ids) == 1 and (row['archive'] == 'GAME_02'), loc
        text = once(text, *NAME2_FIX[key])
        kind = 'Restore independent original Name[2] input slot omitted by extraction/translation'
    assert NAME.findall(text) == ids
    events.append({'archive': loc[0], 'file': loc[1], 'offset': loc[2], 'kind': kind, 'source': raw, 'provided': original, 'target': text})
    return text

def alternate_target(row, records, base, events):
    source = E.join_lines([r[1] for r in records])
    text = base.replace('#Name[1]', HERO_CN).replace('#Name[2]', HERO_CN)
    loc = location(row, records)
    if source != row['source']:
        if row['file'] == 'SCRIPT/721' and records[0][0] == 157480:
            text = once(text, '嫂子', HERO_CN)
        elif row['file'] == 'SCRIPT/730' and records[0][0] == 133912:
            text = once(text, '「求你了', '「' + HERO_CN + '，求你了')
        elif row['file'] == 'SCRIPT/740' and records[0][0] == 139812:
            text = once(text, '敢动到我头上来', '敢对我的' + HERO_CN + '出手')
        elif row['file'] == 'SCRIPT/803' and records[0][0] == 167728:
            text = once(text, HERO_CN, HERO_CN[0] + '、' + HERO_CN)
        events.append({'archive': loc[0], 'file': loc[1], 'offset': loc[2], 'kind': 'Reviewed alternate source wording against provided primary translation; preserve the separate original branch', 'source': source, 'primary_source': row['source'], 'provided_primary': row['translation'], 'target': text})
    ids = NAME.findall(''.join((r[1] for r in records)))
    if ids:
        assert len(set(ids)) == 1 and text.count(HERO_CN) == len(ids), (loc, text, ids)
        text = text.replace(HERO_CN, f'#Name[{ids[0]}]')
    return text

def render(row, records, text, events, measure=None, source_clean=None, line_weights=None):
    raw = ''.join((r[1] for r in records))
    starts = []
    position = 0
    for r in records:
        starts.append(position)
        position += len(r[1])

    def owner(pos):
        from bisect import bisect_right
        return bisect_right(starts, pos) - 1
    semantic_positions = set()
    active = []
    edits = []
    for match in SEMANTIC.finditer(raw):
        if match[1] is not None:
            op, word, close = match.group(1, 2, 3)
            oa, ca = (match.start(1), match.start(3))
        else:
            op, word, close = match.group(4, 5, 6)
            oa, ca = (match.start(4), match.start(6))
        word = plain(word)
        candidates = WORDS[word]
        candidates = (candidates,) if isinstance(candidates, str) else candidates
        options = [value for value in candidates if value in text]
        assert len(options) == 1, (location(row, records), word, text, options)
        term = options[0]
        assert text.count(term) == 1, (location(row, records), word, text, term)
        at = text.index(term)
        edits.extend(((at, op), (at + len(term), close)))
        semantic_positions.update((oa, ca))
        active.extend(((oa, op, owner(oa)), (ca, close, owner(ca))))
        events.append({'archive': row['archive'], 'file': row['file'], 'offset': records[owner(oa)][0], 'kind': 'Bind original inline style to translated term', 'source_word': word, 'target_word': term, 'open': op, 'close': close})
    for match in NAME.finditer(raw):
        active.append((match.start(), match[0], owner(match.start())))
    active.sort()
    expected = [(mark, j) for _, mark, j in active]
    for at, value in sorted(edits, key=lambda r: r[0], reverse=True):
        text = text[:at] + value + text[at:]
    tokens = TOKENS.findall(text)
    actual = [token for token in tokens if MARK.fullmatch(token)]
    assert actual == [m for m, j in expected], (location(row, records), expected, actual, text)
    anchors = {}
    ix = 0
    for at, token in enumerate(tokens):
        if MARK.fullmatch(token):
            anchors[at] = expected[ix][1]
            ix += 1
    source_clean = source_clean or E.clean
    weights = line_weights or [max(1, len(source_clean(r[1]))) for r in records]
    assert len(weights) == len(records) and all((w > 0 for w in weights))
    total = sum(weights)
    n = len(tokens)
    cuts = [0]
    sofar = 0

    def punctuation(k):
        return 8 * (k < n and tokens[k] in '，。！？；：、」』）》】）…') + 8 * (k > 0 and tokens[k - 1] in '「『（《【')
    if measure is None:
        for j in range(len(records) - 1):
            sofar += weights[j]
            goal = n * sofar / total
            low = max(cuts[-1], 1 + max((at for at, owner in anchors.items() if owner <= j), default=-1))
            high = min((at for at, owner in anchors.items() if owner > j), default=n)
            assert low <= high, (location(row, records), j, low, high, text)
            cuts.append(min(range(low, high + 1), key=lambda k: (abs(k - goal) + punctuation(k), k)))
        cuts.append(n)
    else:
        from functools import lru_cache
        advances = [0]
        for token in tokens:
            advances.append(advances[-1] + measure(token))
        token_starts = {}
        pos = 0
        for k, token in enumerate(tokens):
            token_starts[pos] = k
            pos += len(token)
        forbidden = set()
        for match in SEMANTIC.finditer(text):
            op = match.start(1) if match[1] is not None else match.start(4)
            close = match.start(3) if match[1] is not None else match.start(6)
            forbidden.update(range(token_starts[op] + 1, token_starts[close] + 1))
        goals = []
        sofar = 0
        for weight in weights[:-1]:
            sofar += weight
            goals.append(n * sofar / total)

        @lru_cache(None)
        def solve(j, last):
            if j == len(records) - 1:
                return (n,) if advances[n] - advances[last] <= 1.000001 else None
            candidates = [k for k in range(last, n + 1) if k not in forbidden and advances[k] - advances[last] <= 1.000001 and (advances[n] - advances[k] <= len(records) - j - 1 + 1e-06)]
            for k in sorted(candidates, key=lambda k: (abs(k - goals[j]) + punctuation(k), k)):
                tail = solve(j + 1, k)
                if tail is not None:
                    return (k,) + tail
            return None
        result = solve(0, 0)
        if result is None:
            raise LayoutCapacityError(location(row, records), advances[-1], len(records))
        cuts = [0] + list(result)
    parts = []
    for j, (left, right) in enumerate(zip(cuts, cuts[1:])):
        for at, which in anchors.items():
            if measure is None and left <= at < right:
                assert which == j
        original = records[j][1]
        prefix = []
        suffix = []
        for match in MARK.finditer(original):
            global_at = starts[j] + match.start()
            if NAME.fullmatch(match[0]) or global_at in semantic_positions:
                continue
            if not plain(original[:match.start()]).strip():
                prefix.append(match[0])
            elif not plain(original[match.end():]).strip():
                suffix.append(match[0])
            else:
                raise ValueError((location(row, records), original, match[0]))
        part = ''.join(prefix) + ''.join(tokens[left:right]) + ''.join(suffix)
        if measure is None:
            assert MARK.findall(part) == MARK.findall(original), (location(row, records), j, original, part)
        parts.append(part)
    assert without_styles(''.join(parts)) == without_styles(text)
    assert Counter(MARK.findall(''.join(parts))) == Counter(MARK.findall(raw))
    return parts

def build(work, fit=False):
    events = []
    stats = Counter()
    targets = defaultdict(dict)
    groups = []
    required = set('ティアナ')
    additions = []
    virtual = Counter()
    measure = None
    if fit:
        from bws_ffu_font import read_uf, utf8key
        bounds = json.loads((work / 'width_audit.json').read_text('utf-8'))['bounds']
        assert bounds == {'advfont1.ffu': 1514, 'msgfont.ffu': 2042}
        fonts = {name: read_uf((work / 'fonts_ready' / name).read_bytes()) for name in bounds}

        def measure(token):
            token = token.replace('#Name[1]', 'ティアナ').replace('#Name[2]', 'ティアナ')
            token = MARK.sub('', token)
            return max((sum((font.glyphs[font.mapping[utf8key(c)]][0] for c in token)) / bounds[name] for name, font in fonts.items()))
    originals = {}

    def fit_render(row, records, text):
        if measure is None:
            return (records, render(row, records, text, events), [])
        local = []
        try:
            parts = render(row, records, text, local, measure)
            events.extend(local)
            return (records, parts, [])
        except LayoutCapacityError:
            pass
        from stcm_typed_rewrite import u
        key = (row['archive'], row['file'])
        raw = originals.setdefault(key, (work / 'scripts' / key[0] / key[1]).read_bytes())
        owners = {r[4] for r in records}
        expanded = None
        extra = []
        if len(owners) == 1 and records[0][2] in (4, 8):
            owner = records[0][4]
            n = records[0][2]
            sets = [range(1, 4)] if n == 4 else [range(1, 4), range(5, 8)]
            existing = {r[0] for r in records}
            for indexes in sets:
                fields = [u(raw, owner + 12 + 12 * i) for i in indexes]
                if existing <= set(fields):
                    expanded = []
                    for field in fields:
                        length = u(raw, field + 12)
                        old = raw[field + 16:field + 16 + length].rstrip(b'\x00').decode('utf-8')
                        assert field in existing or not old, (key, field, old)
                        expanded.append([field, old, n, 'BODY', owner])
                    break
            assert expanded is not None
            local = []
            parts = render(row, expanded, text, local, measure)
            events.extend(local)
            events.append({'archive': key[0], 'file': key[1], 'offset': records[0][0], 'kind': 'Use original empty native text parameters for line width; no command insertion', 'original_fields': [r[0] for r in records], 'fields': [r[0] for r in expanded]})
            return (expanded, parts, [])
        assert all((r[2] == 1 and u(raw, r[4]) == 1210 for r in records)), (key, records)
        expanded = list(records)
        owner = records[-1][4]
        assert all((mark == '#Color[0]' or NAME.fullmatch(mark) for r in records for mark in MARK.findall(r[1])))
        while len(expanded) < 4:
            virtual[key] -= 1
            field = virtual[key]
            prefix = '#Color[0]' if records[-1][1].startswith('#Color[0]') else ''
            expanded.append([field, prefix, 1, 'BODY', owner])
            extra.append({'archive': key[0], 'file': key[1], 'owner': owner, 'field': field})
            local = []
            try:
                parts = render(row, expanded, text, local, measure)
            except LayoutCapacityError:
                continue
            events.extend(local)
            events.append({'archive': key[0], 'file': key[1], 'offset': records[0][0], 'kind': 'Add native same-frame BODY lines for width; keep original waits and voices', 'new_fields': [r['field'] for r in extra]})
            return (expanded, parts, extra)
        raise LayoutCapacityError(key, records, text)
    for line in (work / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        text = name_target(row, events)
        records, main, extra = fit_render(row, row['records'], text)
        additions.extend(extra)
        versions = [(records, main, text, 'primary')]
        for records in row['alternates']:
            alt = alternate_target(row, records, text, events)
            records, parts, extra = fit_render(row, records, alt)
            additions.extend(extra)
            versions.append((records, parts, alt, 'alternate'))
            stats['alternate_groups'] += 1
        proof = []
        for records, parts, expected, version in versions:
            stats['dynamic_name_1'] += sum((part.count('#Name[1]') for part in parts))
            stats['dynamic_name_2'] += sum((part.count('#Name[2]') for part in parts))
            for record, part in zip(records, parts):
                key = (row['archive'], row['file'])
                field = record[0]
                if field in targets[key]:
                    assert targets[key][field] == part
                    stats['repeated_physical_fields'] += 1
                else:
                    targets[key][field] = part
                    stats['unique_text_fields'] += 1
                required.update((c for c in plain(part) if ord(c) >= 32))
            proof.append({'version': version, 'fields': [r[0] for r in records], 'expected': expected})
        groups.append({'archive': row['archive'], 'file': row['file'], 'kind': row['kind'], 'versions': proof})
        stats['body_groups' if row['kind'] == 'B' else 'choices'] += 1
    assert stats['body_groups'] == 39544 and stats['choices'] == 441 and (stats['alternate_groups'] == 502)
    counts = Counter((e['kind'] for e in events))
    assert counts['Restore original Name[1] where provided translation used a pronoun or omitted address'] == 8
    assert counts['Restore independent original Name[2] input slot omitted by extraction/translation'] == 11
    assert counts['Reviewed alternate source wording against provided primary translation; preserve the separate original branch'] == 34
    out = work / 'targets'
    out.mkdir(exist_ok=True)
    for (archive, file), values in targets.items():
        p = out / archive / (file + '.json')
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(values, ensure_ascii=False) + '\n', encoding='utf-8')
    stats['inserted_soft_lines'] = len(additions)
    result = {'counts': dict(stats), 'adaptation_counts': dict(counts), 'events': events, 'required_characters': ''.join(sorted(required)), 'layout_fitted': fit, 'additions': additions, 'source_alignment_sha256': hashlib.sha256((work / 'aligned_rows.jsonl').read_bytes()).hexdigest(), 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'groups.json').write_text(json.dumps(groups, ensure_ascii=False) + '\n', encoding='utf-8')
    print('Native target layer PASS', dict(stats), dict(counts), 'characters', len(required), flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--fit', action='store_true')
    a = p.parse_args()
    build(a.work, a.fit)

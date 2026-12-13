"""Rebuild the verified Switch LucaSystem script, retaining control and link IDs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
from audit_yamiiro import pak, instructions, u16, yami, keyword_records
from yamiiro_repack_proof import rewrite
from yamiiro_address_audit import fields
from yamiiro_names import prefix_translation, NAMES as NAMEPLATES
RUBY = re.compile('\\$\\[(.*?)\\$\\]', re.S)
LINK = re.compile('\\$K\\((\\d+)\\)(.*?)\\$K\\(\\)', re.S)
NAME = re.compile('(?<!嘉)莉卡')
CONTROLS = re.compile('\\$I\\d+\\{\\d+\\}|\\$n')
RUBY_WORDS = _ptp_config.value('ruby_words_ea3bb649b0')
LOCAL_SPANS = {1038940: '擅长', 181850: '那么', 217152: '确实有这样一族', 239312: '那就', 1340480: '所以说'}
LINK_ALIASES = {39: '黑魔法使狩猎', 59: '血继', 60: '血读', 40: '科奥地方', 29: '火车', 83: '米修'}

def glossary(source_rows):
    lines = Path(__file__).with_name('yamiiro_glossary_zh.tsv').read_text('utf-8').splitlines()
    localized = {int(i): (word, description) for i, word, description in (s.split('\t') for s in lines if s and (not s.startswith('#')))}
    assert set(localized) == {r['id'] for r in source_rows} == set(range(1, 96))
    output = {}
    for row in source_rows:
        word, desc = localized[row['id']]
        assert CONTROLS.findall(desc) == CONTROLS.findall(row['description'])
        group = _ptp_config.value('text_mapping_8ff33ebe3a')[row['category']]
        output[row['id']] = dict(row, localized_term=word, localized_category=group, localized_description=desc, provenance='2026-11-21：原生 _keyword 记录补译；词名按 NS 人工正文、词条编号和游戏上下文核对。')
    return output

def pieces(target, weights):
    assert len(target) >= len(weights) and all(weights)
    if len(weights) == 1:
        return [target]
    cuts = [0]
    total = sum(weights)
    acc = 0
    for i, n in enumerate(weights[:-1], 1):
        acc += n
        ideal = len(target) * acc / total
        lo = cuts[-1] + 1
        hi = len(target) - (len(weights) - i)

        def cost(k):
            return (abs(k - ideal) + 8 * (target[k] in '，。！？”」』、；：）') + 8 * (target[k - 1] in '（「『“') + 3 * (target[k - 1].isascii() and target[k - 1].isalnum() and target[k].isascii() and target[k].isalnum()) - 3 * (target[k - 1] in '。！？，、；：'), k)
        cuts.append(min(range(lo, hi + 1), key=cost))
    cuts.append(len(target))
    return [target[a:b] for a, b in zip(cuts, cuts[1:])]

def page_targets(data):
    targets = {r['offset']: r['translation'] for r in data['segments']}
    by_offset = {r['offset']: r for r in data['segments']}
    stats = Counter()
    exceptions = []
    for page in data['pages']:
        rows = [by_offset[k] for k in page['segments']]
        old = [targets[r['offset']] for r in rows]
        merged = page['translation']
        if ''.join(old) == merged:
            stats['page_forms_agree'] += 1
            continue
        if any(('$' in r['text'] for r in rows)):
            stats['page_uses_anchored_segments'] += 1
            exceptions.append(page['offset'])
            continue
        partition = pieces(merged, list(map(len, old)))
        assert ''.join(partition) == merged
        targets.update(zip(page['segments'], partition))
        stats['page_uses_merged_translation'] += 1
    return (targets, stats, exceptions)

def canonical_body(text):
    return yami.clean(text.replace('$(3)', '莉卡'))

def body(row, target, dict_zh, stats):
    raw = row['text']
    source = yami.strip_name(raw)
    prefix = raw[:len(raw) - len(source)]
    assert prefix + source == raw and (not re.search('[$@\\r\\n\\u200b\\x00]', target)), (row['offset'], target)
    offset = row['offset']
    spans = []
    name_spans = []
    events = defaultdict(list)

    def locate(names, source_at, base=None, used=()):
        a, b = base if base else (0, len(target))
        goal = len(target) * source_at / max(1, len(source))
        possible = []
        for name in names:
            if not name:
                continue
            for m in re.finditer(re.escape(name), target):
                if a <= m.start() and m.end() <= b and all((m.end() <= x or m.start() >= y for x, y in used)):
                    possible.append((abs(m.start() - goal), -len(name), m.start(), m.end()))
        if not possible:
            raise ValueError((hex(offset), names, source, target))
        return min(possible)[2:]
    original_names = list(re.finditer('\\$\\(3\\)', source))
    matches = list(NAME.finditer(target)) if original_names else []
    assert len(matches) == len(original_names), (hex(offset), len(original_names), len(matches), target)
    for m in matches:
        name_spans.append((m.start(), m.end()))
    if matches:
        stats['dynamic_name_slots'] += len(matches)
    links = []
    for m in LINK.finditer(source):
        kid = int(m[1])
        term = dict_zh[kid]['localized_term']
        aliases = [term, LINK_ALIASES.get(kid)]
        a, b = locate(aliases, m.start(), used=[(x, y) for _, x, y in links])
        links.append((m, a, b))
        spans.append((a, b, f'$K({kid})', '$K()', 0))
        stats['linked_terms'] += 1
    assert re.findall('\\$K\\([^)]*\\)', source) == [s for m, _, _ in links for s in (f'$K({m[1]})', '$K()')]
    for m in RUBY.finditer(source):
        original = m[1]
        label, sep, reading = original.partition('$/')
        container = None
        for link, a, b in links:
            if link.start() < m.start() and m.end() < link.end():
                container = (a, b)
        terms = RUBY_WORDS.get(label, '').split('|') if sep else [LOCAL_SPANS[offset]]
        if offset in LOCAL_SPANS:
            terms = [LOCAL_SPANS[offset]]
        a, b = locate(terms, m.start(), container)
        left = '$[' if sep else '$[$b'
        right = f'$/{reading}$]' if sep else '$]'
        spans.append((a, b, left, right, 1))
        stats['ruby_or_emphasis'] += 1
    for a, b, c, d, depth in spans:
        assert all((not (a < x < b < y or x < a < y < b) for x, y, *_ in spans)), (hex(offset), spans)
        events[a].append((2, depth, -b, c))
        events[b].append((0, -depth, -a, d))
    masked = RUBY.sub(lambda m: ' ' * len(m[0]), source)
    masked = re.sub('\\$K\\([^)]*\\)|\\$\\(3\\)', lambda m: ' ' * len(m[0]), masked)
    lines = list(re.finditer('\\n|\\$[bnN]|\\$', masked))
    last = 0
    for m in lines:
        if not source[m.end():].strip('\n'):
            p = len(target)
        elif not source[:m.start()].strip('\n'):
            p = 0
        else:
            fraction = len(target) * m.start() / len(source)
            candidates = [p for p in range(last, len(target) + 1) if not any((x < p < y for x, y, *_ in spans + name_spans))]
            p = min(candidates, key=lambda p: (abs(p - fraction) + 2 * (p < len(target) and target[p] in '，。！？、」』'), p))
        events[p].append((1, 0, m.start(), m[0]))
        last = p
        stats['layout_controls'] += 1
    name_at = dict(name_spans)
    rendered = []
    i = 0
    while i <= len(target):
        rendered.extend((x[-1] for x in sorted(events[i])))
        if i == len(target):
            break
        if i in name_at:
            rendered.append('$(3)')
            i = name_at[i]
        else:
            rendered.append(target[i])
            i += 1
    output = ''.join(rendered)
    assert canonical_body(output) == target.strip().replace('\xa0', '\u3000'), (hex(offset), output, target)
    assert prefix == raw[:len(prefix)] and output.count('$(3)') == source.count('$(3)')
    assert Counter(re.findall('\\$K\\([^)]*\\)', output)) == Counter(re.findall('\\$K\\([^)]*\\)', source))
    assert len(RUBY.findall(output)) == len(RUBY.findall(source)) and output.count('\n') == source.count('\n')
    localized_prefix = prefix_translation(prefix)
    if prefix:
        stats['nameplate_records'] += 1
        stats['translated_nameplate_records'] += localized_prefix != prefix
    return localized_prefix + output

def keyword_patch(native, records):
    d = pak(native)
    index = d['names'].index('_keyword')
    start, n = d['entries'][index]
    entry = native[start:start + n]
    by_pos = {row['offset'] - start: row for row in records.values()}
    parts = []
    for pos, n, op, flags in instructions(entry):
        row = by_pos.get(pos)
        end = pos + n
        if row is None:
            parts.append(entry[pos:end + (n & 1)])
            continue
        value = bytearray(entry[pos:end][:10])
        for field in ('localized_term', 'localized_category', 'localized_description'):
            encoded = row[field].encode('utf-8')
            value.extend(struct.pack('<h', -len(encoded)))
            value.extend(encoded + b'\x00')
        struct.pack_into('<H', value, 0, len(value))
        parts.append(bytes(value) + b'\x00' * (len(value) & 1))
    return b''.join(parts)

def verify_script(original, patched, by_scene, expected_choices, expected_keywords):
    old = pak(original)
    new = pak(patched)
    assert old['names'] == new['names']
    stats = Counter()
    old_addresses, counts, old_calls, _, old_labels = fields(original)
    new_addresses, new_counts, new_calls, _, new_labels = fields(patched)
    assert counts == new_counts and len(old_addresses) == len(new_addresses)
    moves = {}
    calls = set((tuple(row) for row in new_calls))
    ref_positions = defaultdict(set)
    for name, (p, n), (q, m) in zip(old['names'], old['entries'], new['entries']):
        if name.startswith('_') and (not name.startswith('_varset')):
            continue
        old_pos = [x for x, *_ in instructions(original[p:p + n])]
        new_pos = [x for x, *_ in instructions(patched[q:q + m])]
        assert len(old_pos) == len(new_pos)
        moves[name] = dict(zip([*old_pos, n], [*new_pos, m]))
    for (name, off, target, addr), (n2, off2, target2, addr2) in zip(old_addresses, new_addresses):
        assert (name, target, moves[target][addr]) == (n2, target2, addr2)
        ref_positions[name].add((off, off2))
        stats['verified_jump_targets'] += 1
    assert all(((name, moves[name][off], target) in calls for name, off, target in old_calls))
    for a, b in zip(old_labels, new_labels):
        assert a['member'] == b['member'] and a['label'] == b['label'] and (a['source_line'] == b['source_line'])
        assert moves[a['member']][a['offset']] == b['offset']
        stats['verified_scene_labels'] += 1
    for scene, (name, (p, n), (q, m)) in enumerate(zip(old['names'], old['entries'], new['entries'])):
        a, b = (original[p:p + n], patched[q:q + m])
        if name.startswith('_') and name not in ('_keyword', '_scr_label', '_varset_システムフラグ'):
            assert a == b
            stats['unchanged_metadata_members'] += 1
            continue
        if name in ('_keyword', '_scr_label'):
            continue
        left = list(instructions(a))
        right = list(instructions(b))
        assert len(left) == len(right)
        for (i, na, op, fl), (j, nb, oper, flag) in zip(left, right):
            assert (op, fl) == (oper, flag)
            if p + i + 2 in by_scene:
                target = by_scene[p + i + 2]
                assert (op, fl) == (36, 3)
                ka, kb = (u16(a, i + 10), u16(b, j + 10))
                s = b[j + 12:j + 12 + 2 * kb].decode('utf-16le')
                assert s == target and a[i + 2:i + 10] == b[j + 2:j + 10]
                assert a[i + 12 + 2 * ka:i + na] == b[j + 12 + 2 * kb:j + nb]
                stats['verified_messages'] += 1
            elif p + i in expected_choices:
                rel, text = expected_choices[p + i]
                assert op == 40
                k, k2 = (u16(a, i + rel - 2), u16(b, j + rel - 2))
                assert b[j + rel:j + rel + 2 * k2].decode('utf-16le') == text
                assert a[i + 2:i + rel - 2] == b[j + 2:j + rel - 2] and a[i + rel + 2 * k:i + na] == b[j + rel + 2 * k2:j + nb]
                stats['verified_choice_records'] += 1
            else:
                before = a[i:i + na + (na & 1)]
                after = bytearray(b[j:j + nb + (nb & 1)])
                if op in (15, 16, 18, 19):
                    for old_field, new_field in ref_positions[name]:
                        if i <= old_field < i + na:
                            rel = old_field - i
                            assert new_field - j == rel
                            after[rel:rel + 4] = before[rel:rel + 4]
                assert before == after, (name, hex(i), op)
            stats['verified_instructions'] += 1
    actual = keyword_records(patched, new)
    assert len(actual) == 95
    for row in actual:
        expected = expected_keywords[row['id']]
        assert (row['term'], row['category'], row['description']) == tuple((expected[f'localized_{k}'] for k in ('term', 'category', 'description')))
    stats['verified_dictionary_entries'] = len(actual)
    assert stats['verified_messages'] == 25139 and stats['verified_choice_records'] == 29
    return dict(stats)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    w = p.parse_args().work
    native = (w / 'resources/SCRIPT.PAK').read_bytes()
    d = pak(native)
    data = json.loads((w / 'text_positions.json').read_text('utf-8'))
    names = d['names']
    positions = d['entries']
    edits = []
    keywords = glossary(data['keywords'])
    targets, stats, pages_with_markup = page_targets(data)
    messages = {}
    choices = {}
    for row in data['segments']:
        r = row['offset']
        scene = row['scene']
        text = body(row, targets[r], keywords, stats)
        messages[r] = text
        edits.append((names[scene], r - positions[scene][0], text))
    for row in data['choices']:
        start, size = positions[row['scene']]
        absolute = row['offset']
        r = absolute - start
        owner = max((cmd for cmd, n, op, flag in instructions(native[start:start + size]) if cmd <= r))
        relative = r + 4 - owner
        orig = row['text'].split('$d')
        assert len(orig) == len(row['translations'])
        parts = []
        for s, t in zip(orig, row['translations']):
            label = yami.COND.match(s)
            prefix = label[0] if label else ''
            assert t and (not re.search('[$@\\r\\n\\u200b\\x00]', t))
            parts.append(prefix + t)
            stats['localized_choices'] += 1
        text = '$d'.join(parts)
        choices[start + owner] = (relative, text)
        edits.append((names[row['scene']], r, text, owner, relative))
    raw, proof = rewrite(native, edits, {'_keyword': keyword_patch(native, keywords)})
    proof['prototype_only'] = False
    checked = verify_script(native, raw, messages, choices, keywords)
    out = w / 'script_ready'
    out.mkdir(exist_ok=True)
    (out / 'SCRIPT.PAK').write_bytes(raw)
    (out / 'proof.json').write_text(json.dumps({'scripts': checked, 'markup': stats, 'relocation': proof, 'page_uses_anchored_segments': pages_with_markup, 'script_sha256': hashlib.sha256(raw).hexdigest(), 'runtime_tested': False}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'glossary_sources.json').write_text(json.dumps(list(keywords.values()), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'nameplate_sources.json').write_text(json.dumps([{'source': s, 'translation': t, 'origin': '2026-11-21 用户授权；专名依据同作 NS 人工译文短句核定，泛称按原名札补译'} for s, t in NAMEPLATES.items()], ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    required = set((c for t in (*messages.values(), *(v[1] for v in choices.values()), *(r[k] for r in keywords.values() for k in ('localized_term', 'localized_category', 'localized_description'))) for c in t if ord(c) >= 32))
    (out / 'required_glyphs.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    print('Complete native script verified:', checked, dict(stats), proof, flush=True)
if __name__ == '__main__':
    main()

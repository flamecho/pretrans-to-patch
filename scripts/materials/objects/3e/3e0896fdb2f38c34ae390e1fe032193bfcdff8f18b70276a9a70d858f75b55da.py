"""Compile Water's frozen messages after native-width semantic LF review.

The sibling scalar adapter is configured from Water-only native evidence. Drafts
use actual native metrics with a source double-byte glyph; final output repeats
the same checks with every actual Chinese alias byte pair.
"""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
WORK = Path(_ptp_config.value('input_430b1c4665'))
REPORT = Path(_ptp_config.value('input_4ebb285c5b'))
OWN = REPORT / 'agent_text'
sys.path.insert(0, str(WORK / 'agent_text'))
sys.path.insert(0, _ptp_config.value('input_8baaf6d2c9'))
import jieba
from water_scalar import WaterScalar
FROZEN_SHA = '739e0d1d30c75f30a9a940af6171166ed5edcb310ed895670e12b062eba7fb2d'
TOKEN = re.compile('『莉莉』|@(?:#[0-9a-fA-F]{6}|\\d{2}|[A-Z]{2})|%[sd]|.', re.S)
FORBID_START = set('，。！？；：、…―—～,.!?;:）」』】〕》〉％%')
OPEN = set('（「『【〔《〈')
CLOSE = set('）」』】〕》〉')
PRIMARY = set('，。')
SECONDARY = set('！？；：、')
REASONS = ('period_comma', 'other_punctuation', 'ellipsis_dash_clause', 'phrase_boundary', 'ellipsis_dash_needs_review', 'character_boundary')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def progress(text):
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} 水之章文本：{text}\n"
    for path in (OWN / 'progress.md', Path(_ptp_config.value('input_827083ac30'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--draft', action='store_true')
    args = parser.parse_args()
    frozen = (OWN / 'translation-messages-frozen.json').read_bytes()
    assert sha(frozen) == FROZEN_SHA
    rows = json.loads(frozen)
    mapping = None if args.draft else json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    native = WaterScalar(mapping)
    width_limit = native.contract['width_px']
    row_limit = native.contract['max_rows']
    height_limit = native.contract['height_px']
    columns = native.contract['columns']
    advance = native.contract['font_size']
    assert native.measure('春' * columns) == (width_limit, advance)
    assert native.measure('春' * (columns + 1), columns) == (width_limit, 2 * advance + native.contract['line_spacing'])
    assert native.measure(('春' * columns + '\n') * (row_limit - 1) + '春' * columns, columns) == (width_limit, height_limit)
    override_path = WORK / 'agent_text/wrap_overrides.json'
    overrides = json.loads(override_path.read_text(encoding='utf-8')) if override_path.exists() else {}
    for word in ('所罗门之戒', '所罗门王', '亚米', '安德洛玛利乌斯', '马可西亚斯', '阿莉西娅', '芙罗拉', '路西法', '魔之黑百合', '勒莱耶', '阿斯塔罗特', '派蒙', '不知不觉', '不由自主', '不知道', '不可能', '没想到', '说不定', '无法', '能够', '不能', '正在', '已经', '不会', '不得', '不禁', '不再', '看来', '对于', '关于', '的话', '时候', '为了', '终于', '简直', '也许', '只要', '只剩', '还是', '每次', '一边', '无论', '不管', '但是', '可是', '不过', '只是', '所以', '因为'):
        jieba.add_word(word, freq=1000000)

    def token_width(token):
        if token == '『莉莉』':
            return 9 * advance
        if token.startswith('@') or token in ('%s', '%d'):
            return 0
        return native.advance(token)

    @lru_cache(maxsize=None)
    def wrap(text):
        flat = text.replace('\n', '')
        tokens = TOKEN.findall(flat)
        if not tokens:
            return (flat, [])
        cumulative, positions = ([0], [0])
        for token in tokens:
            cumulative.append(cumulative[-1] + token_width(token))
            positions.append(positions[-1] + len(token))
        boundaries = set()
        cursor = 0
        for phrase in jieba.cut(flat, HMM=False):
            cursor += len(phrase)
            boundaries.add(cursor)

        def priority(end):
            before = tokens[end - 1]
            after = tokens[end] if end < len(tokens) else ''
            if before in OPEN or after in FORBID_START or before.startswith('@') or after.startswith('@'):
                return None
            j = end - 1
            while j > 0 and tokens[j] in CLOSE:
                j -= 1
            mark = tokens[j]
            if mark in PRIMARY:
                return 0
            if mark in SECONDARY:
                return 1
            if mark in ('…', '―', '—'):
                if after in ('…', '―', '—'):
                    return None
                tail = ''.join(tokens[end:end + 6])
                return 2 if tail.startswith(('但', '可', '而', '我', '你', '他', '她', '这', '那', '所', '因', '于', '要', '只', '也', '不', '就')) else 4
            return 3 if positions[end] in boundaries else 5

        @lru_cache(maxsize=None)
        def solve(start, budget):
            if cumulative[-1] - cumulative[start] <= width_limit:
                return ((len(tokens), -1),)
            if budget <= 1:
                return None
            choices = []
            for end in range(start + 1, len(tokens)):
                width = cumulative[end] - cumulative[start]
                if width > width_limit:
                    break
                rank = priority(end)
                if rank is None:
                    continue
                if rank >= 3 and width < 4 * advance:
                    continue
                choices.append((rank, end))
            for rank, end in sorted(choices, key=lambda item: (item[0], -item[1])):
                suffix = solve(end, budget - 1)
                if suffix:
                    return ((end, rank),) + suffix
            return None
        solution = solve(0, row_limit)
        assert solution is not None, (text, cumulative[-1])
        lines, breaks, start = ([], [], 0)
        for end, rank in solution:
            lines.append(''.join(tokens[start:end]))
            if rank >= 0:
                breaks.append({'after': positions[end], 'reason': REASONS[rank], 'native_width_px': cumulative[end] - cumulative[start]})
            start = end
        return ('\n'.join(lines), breaks)
    reviews = []
    width_max = height_max = 0
    counts = Counter()
    for row in rows:
        text = row['target_frozen']
        layout, breaks = wrap(text) if text else ('', [])
        if str(row['index']) in overrides:
            layout = overrides[str(row['index'])]
            breaks = [{'reason': 'manually_reviewed_phrase_or_mark_semantics'}]
        assert layout.replace('\n', '') == text
        assert TOKEN.findall(layout.replace('\n', '')) == TOKEN.findall(text)
        if text:
            assert len(layout.splitlines()) <= row_limit
            assert not any((line[0] in FORBID_START for line in layout.splitlines()[1:] if line)), (row['index'], layout)
            stress = layout.replace(_ptp_config.value('original_text_38da4f8c3e'), _ptp_config.value('replacement_text_128d4aa7d4'))
            width, height = native.measure(stress)
            assert width <= width_limit and height <= height_limit, (row['index'], width, height, layout)
            assert native.measure(stress, columns) == (width, height), (row['index'], layout)
            width_max, height_max = (max(width_max, width), max(height_max, height))
            counts['checked'] += 1
            counts['wrapped' if '\n' in layout else 'unwrapped'] += 1
            if len(text.replace('『莉莉』', '莉莉')) > 15:
                counts['over15_evaluated'] += 1
            line_widths = [native.measure(line.replace(_ptp_config.value('original_text_38da4f8c3e'), _ptp_config.value('replacement_text_128d4aa7d4')))[0] for line in layout.splitlines()]
            fallback = any((b['reason'] not in ('period_comma', 'other_punctuation') for b in breaks))
            short = '\n' in layout and min(line_widths) < 8 * advance
            if fallback or short:
                reviews.append({'index': row['index'], 'source': row['source'], 'target': layout, 'breaks': breaks, 'line_widths': line_widths, 'review_reasons': (['non_primary_break'] if fallback else []) + (['short_wrapped_line'] if short else [])})
        row.update(target_layout=layout, soft_breaks=breaks)
    audit = {'release_messages_checked': counts['checked'], 'max_native_px': [width_max, height_max], **native.contract, 'name_stress_chars': 9, 'native_auto_wrap_adds_no_rows': True, 'layout_flat_text_identical': True, 'line_balance_used': False, 'phrase_or_short_cases_to_review': len(reviews), 'frozen_messages_sha256': sha(frozen), 'counts': dict(counts), 'draft_only': args.draft, 'actual_alias_bytes_used': not args.draft, 'runtime_tested': False}
    if args.draft:
        save(OWN / 'layout-draft.json', rows)
        save(OWN / 'phrase-review-draft.json', reviews)
        save(OWN / 'layout-draft-audit.json', audit)
    else:
        manual = json.loads((OWN / 'manual-wrap-decisions.json').read_text(encoding='utf-8'))
        decisions = {d['index']: d for d in manual['details']}
        assert manual['all_initial_nonstandard_and_short_cases_reviewed']
        for review in reviews:
            assert review['index'] in decisions, ('Unreviewed final case', review)
            decision = decisions[review['index']]
            assert review['target'] == decision['final_target'], ('Review drift', review['index'])
            review.update(review_decision=decision['decision'], review_reason=decision['reason'], review_complete=True)
        audit.pop('phrase_or_short_cases_to_review')
        audit.update(phrase_or_short_cases_reviewed=len(reviews), unreviewed_phrase_or_short_cases=0, manual_override_messages_including_identical_branches=manual['manual_override_messages_including_identical_branches'], unique_manual_layouts=manual['unique_manual_layouts'], manual_review_source=str(OWN / 'manual-wrap-decisions.json'), row_count_distribution=dict(Counter((str(r['target_layout'].count('\n') + 1) for r in rows if r['target_layout']))))
        out = WORK / 'build/text'
        out.mkdir(parents=True, exist_ok=True)
        assert [r['index'] for r in rows] == list(range(10239))
        old = (WORK / 'members/00506_pct_mess.dat').read_bytes()
        n, pad = struct.unpack_from('<II', old)
        assert n == 10238 and pad == 0 and (len(rows) == n + 1) and (not rows[-1]['target_layout'])
        oldbounds = (0,) + struct.unpack_from(f'<{n}I', old, 8)
        base = 8 + n * 4
        assert all((b'\x00' not in old[base + oldbounds[i]:base + oldbounds[i + 1]] for i in range(n)))
        segments = [native.encode(r['target_layout']) for r in rows[:-1]]
        ends, cursor = ([], 0)
        for segment in segments:
            assert b'\x00' not in segment
            cursor += len(segment)
            ends.append(cursor)
        pool = b''.join(segments)
        result = old[:8] + struct.pack(f'<{n}I', *ends) + pool + bytes(-len(pool) % 4)
        output = out / 'pct_mess.dat'
        if output.exists():
            previous = output.read_bytes()
            if previous != result:
                assert sha(previous) == 'ffb318b855d574649dfc293bffe43d804bbb8f69cdc8715644fd92e376cd99e1', 'Unexpected previous native text version'
                backup = out / 'pct_mess.before-r3.dat'
                if backup.exists():
                    assert backup.read_bytes() == previous
                else:
                    backup.write_bytes(previous)
                output.write_bytes(result)
        else:
            output.write_bytes(result)
        back = output.read_bytes()
        assert struct.unpack_from('<II', back) == (n, pad)
        bounds = [0] + list(struct.unpack_from(f'<{n}I', back, 8))
        assert bounds == sorted(bounds)
        reverse = {bytes.fromhex(value['bytes']): key for key, value in mapping.items() if ord(key) > 127}
        assert len(reverse) == sum((ord(key) > 127 for key in mapping))

        def decode(raw):
            chars, i = ([], 0)
            while i < len(raw):
                if raw[i] < 128:
                    chars.append(chr(raw[i]))
                    i += 1
                else:
                    chars.append(reverse[raw[i:i + 2]])
                    i += 2
            return ''.join(chars)
        for i in range(n):
            decoded = decode(back[base + bounds[i]:base + bounds[i + 1]])
            assert decoded == rows[i]['target_layout'], i
            assert decoded.replace('\n', '') == rows[i]['target_frozen'], i
            assert decoded.count('『莉莉』') == rows[i]['source'].count('『リリー』'), i
        tail = back[base + bounds[-1]:]
        assert tail == bytes(-len(pool) % 4) and len(tail) <= 3
        assert len(back) % 4 == 0
        audit.update(message_size_before=len(old), message_size_after=len(back), message_sha256=sha(back), message_slots=len(rows), nonempty_segments=n, terminal_padding_hex=tail.hex(), all_segments_independently_decoded=True, glyph_map_sha256=sha((REPORT / 'glyph-map.json').read_bytes()))
        save(OWN / 'translation-messages-layout.json', rows)
        save(OWN / 'phrase-wrap-review.json', reviews)
        save(OWN / 'layout-build-audit.json', audit)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    print('REVIEW_CASES', json.dumps(reviews, ensure_ascii=False))
    progress(f"{('排版初稿' if args.draft else '原生文本池')}检查{counts['checked']}页，最大{width_max}×{height_max}px；9字姓名压力和展平正文一致；{len(reviews)}条非标准/短行进入语义复核。")
if __name__ == '__main__':
    main()

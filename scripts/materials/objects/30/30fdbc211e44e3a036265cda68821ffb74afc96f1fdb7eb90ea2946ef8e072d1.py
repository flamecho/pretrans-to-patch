"""Semantic native-width soft wraps; never rebalance line lengths or edit prose."""
import _ptp_source_config_b76081052e as _ptp_config
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, _ptp_config.value('input_c6b069bf36'))
import jieba
from native_scalar import NativeScalar
from resume_intake import WORK, REPORT, save, progress
TOKEN = re.compile('『莉莉』|@(?:#[0-9a-fA-F]{6}|\\d{2}|[A-Z]{2})|%[sd]|.', re.S)
FORBID_START = set('，。！？；：、…―—～,.!?;:）」』】〕》〉％%')
OPEN = set('（「『【〔《〈')
CLOSE = set('）」』】〕》〉')
PRIMARY = set('，。')
SECONDARY = set('！？；：、')
REASONS = ('period_comma', 'other_punctuation', 'ellipsis_dash_clause', 'phrase_boundary', 'ellipsis_dash_needs_review', 'character_boundary')

def main():
    rows = json.loads((REPORT / 'translation-frozen.json').read_text(encoding='utf-8'))
    native = NativeScalar()
    overrides_path = WORK / 'wrap_overrides.json'
    overrides = json.loads(overrides_path.read_text(encoding='utf-8')) if overrides_path.exists() else {}
    for word in ('所罗门之戒', '所罗门王', '贝利亚尔', '但他林', '阿斯塔罗特', '阿莉西娅', '芙罗拉', '路西法', '不知不觉', '不由自主', '不知道', '不可能', '没想到', '说不定', '无法', '能够', '不能', '正在', '已经', '不会', '不得', '不禁', '不再', '看来', '对于', '关于'):
        jieba.add_word(word, freq=1000000)

    def token_width(token):
        if token == '『莉莉』':
            return 9 * 14
        if token.startswith('@') or token in ('%s', '%d'):
            return 0
        return native.advance(token)

    def wrap(text):
        flat = text.replace('\n', '')
        tokens = [t for t in TOKEN.findall(flat) if t != '\n']
        if not tokens:
            return (flat, [])
        cumulative = [0]
        positions = [0]
        for token in tokens:
            cumulative.append(cumulative[-1] + token_width(token))
            positions.append(positions[-1] + len(token))
        boundary = set()
        cursor = 0
        for phrase in jieba.cut(flat, HMM=False):
            cursor += len(phrase)
            boundary.add(cursor)

        def priority(end):
            before, after = (tokens[end - 1], tokens[end] if end < len(tokens) else '')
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
            return 3 if positions[end] in boundary else 5

        @lru_cache(maxsize=None)
        def solve(start, budget):
            if cumulative[-1] - cumulative[start] <= 392:
                return ((len(tokens), -1),)
            if budget <= 1:
                return None
            candidates = []
            for end in range(start + 1, len(tokens)):
                width = cumulative[end] - cumulative[start]
                if width > 392:
                    break
                if width < 4 * 14:
                    continue
                rank = priority(end)
                if rank is not None:
                    candidates.append((rank, end))
            for rank, end in sorted(candidates, key=lambda item: (item[0], -item[1])):
                suffix = solve(end, budget - 1)
                if suffix:
                    return ((end, rank),) + suffix
            return None
        solution = solve(0, 3)
        assert solution is not None, (text, cumulative[-1])
        lines, breaks, start = ([], [], 0)
        for end, rank in solution:
            lines.append(''.join(tokens[start:end]))
            if rank >= 0:
                breaks.append({'after': positions[end], 'reason': REASONS[rank], 'native_width_px': cumulative[end] - cumulative[start]})
            start = end
        return ('\n'.join(lines), breaks)
    reviews = []
    max_width = max_height = 0
    body_cases = 0
    for row in rows:
        text = row['target_frozen']
        if row['kind'] == 'message' and row['status'] not in ('empty', 'developer_test'):
            layout, breaks = wrap(text)
            if str(row['index']) in overrides:
                layout = overrides[str(row['index'])]
                breaks = [{'reason': 'manually_reviewed_phrase_or_mark_semantics'}]
            assert len(layout.splitlines()) <= 3
            assert not any((line[0] in FORBID_START for line in layout.splitlines()[1:] if line)), (row['index'], layout)
            stress = layout.replace(_ptp_config.value('original_text_23436d39b9'), _ptp_config.value('replacement_text_53351bb933'))
            width, height = native.measure(stress)
            assert width <= 392 and height <= 50, (row['index'], width, height, layout)
            assert native.measure(stress, columns=28) == (width, height), (row['index'], layout)
            max_width, max_height = (max(max_width, width), max(max_height, height))
            body_cases += 1
            if any((b['reason'] not in ('period_comma', 'other_punctuation') for b in breaks)):
                reviews.append({'index': row['index'], 'source': row['source'], 'target': layout, 'breaks': breaks})
        else:
            layout, breaks = (text, [])
        assert layout.replace('\n', '') == text.replace('\n', ''), row['index']
        assert TOKEN.findall(layout.replace('\n', '')) == TOKEN.findall(text.replace('\n', ''))
        row.update(target_layout=layout, soft_breaks=breaks)
    out = WORK / 'build/text'
    out.mkdir(parents=True, exist_ok=True)
    messages = [r for r in rows if r['kind'] == 'message']
    old = (WORK / 'members/00355_pct_mess.dat').read_bytes()
    n = struct.unpack_from('<I', old)[0]
    assert len(messages) == n + 1 and messages[-1]['target_layout'] == ''
    segments = [native.encode(row['target_layout']) for row in messages[:-1]]
    end_offsets, cursor = ([], 0)
    for segment in segments:
        cursor += len(segment)
        end_offsets.append(cursor)
    pool = b''.join(segments)
    message_out = old[:8] + struct.pack(f'<{n}I', *end_offsets) + pool + bytes(-len(pool) % 4)
    (out / 'pct_mess.dat').write_bytes(message_out)
    shared = [r for r in rows if r['kind'] == 'shared_visible_candidate']
    assert [r['index'] for r in shared] == list(range(192))
    table = bytearray(struct.pack('<4I', 192, 2, 0, 2) + bytes(192 * 4))
    for row in shared:
        start = len(table)
        word = 16 + row['index'] * 4
        struct.pack_into('<I', table, word, start - word)
        encoded = native.encode(row['target_layout']) + b'\x00'
        number_at = start + 8 + len(encoded) + 3 & ~3
        table += struct.pack('<2I', 8, number_at - (start + 4)) + encoded
        table += bytes(number_at - len(table))
        table += struct.pack('<I', row['attribute'])
    (out / 'shared.bin').write_bytes(table)
    save('translation-layout.json', rows)
    save('phrase-wrap-review.json', reviews)
    save('layout-build-audit.json', {'release_messages_checked': body_cases, 'max_native_px': [max_width, max_height], 'width_px': 392, 'columns': 28, 'font_size': 14, 'line_spacing': 4, 'max_rows': 3, 'name_stress_chars': 9, 'native_metrics': '0x66454', 'native_auto_wrap_adds_no_rows': True, 'layout_flat_text_identical': True, 'line_balance_used': False, 'phrase_cases_to_review': len(reviews), 'frozen_sha256': hashlib.sha256((REPORT / 'translation-frozen.json').read_bytes()).hexdigest(), 'message_size_before': len(old), 'message_size_after': len(message_out), 'shared_size_after': len(table), 'runtime_tested': False})
    print({'body_cases': body_cases, 'max_px': [max_width, max_height], 'review_cases': len(reviews), 'message_size': len(message_out), 'shared_size': len(table)})
    print('HARD BREAKS', [x for x in reviews if any((b['reason'] == 'character_boundary' for b in x['breaks']))])
    progress(f'全篇软换行初稿通过原生CPU度量：{body_cases}页，最大{max_width}×{max_height}px；9字姓名压力测试无新增自动换行、正文展平完全一致；{len(reviews)}项短语/省略号/破折号断点进入人工复核。')
if __name__ == '__main__':
    main()

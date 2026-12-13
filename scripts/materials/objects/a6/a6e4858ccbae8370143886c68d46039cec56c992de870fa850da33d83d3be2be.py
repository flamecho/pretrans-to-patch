"""Fire native message pool and semantic LF-only layout, independent of Wind.

Use --draft before glyph-map availability; that writes review/layout drafts only.
The final build requires the exact frozen dataset and the parent's native map.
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
WORK = Path(_ptp_config.value('input_affa414e65'))
REPORT = Path(_ptp_config.value('input_3f32da9555'))
OWN = REPORT / 'agent_text'
sys.path.insert(0, _ptp_config.value('input_1e2dc25bb1'))
sys.path.insert(0, _ptp_config.value('input_2b1a5eb812'))
import jieba
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3, UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_PC, UC_MIPS_REG_V0
FROZEN_SHA = '07e5e16f981665f7971a3daba90863f68750b9e80284f47a4d4b3331e72c6ec5'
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
    with (OWN / 'progress.md').open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} {text}\n")

class FireScalar:

    def __init__(self, glyph_map=None):
        self.mapping = glyph_map
        elf = (WORK / 'original/EBOOT.elf').read_bytes()
        assert sha(elf) == '64acae742577926904474847819cf619f45f7350d5c7f2b35f6c2908d74df827'
        phoff = struct.unpack_from('<I', elf, 28)[0]
        phsize, phnum = struct.unpack_from('<HH', elf, 42)
        ph = [struct.unpack_from('<8I', elf, phoff + i * phsize) for i in range(phnum)]
        self.uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.uc.mem_map(0, 67108864)
        for h in ph:
            if h[0] == 1 and h[4]:
                self.uc.mem_write(h[2], elf[h[1]:h[1] + h[4]])
        self.obj = 50331648
        self.word(739972, self.obj)
        for off, val in ((5048, 513476), (5052, 130), (5056, 513744), (5060, 513874), (5064, 513607), (5032, 18), (5068, 795588), (5072, 795440)):
            self.word(self.obj + off, val)
        self.regs = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3)

    def word(self, address, value):
        self.uc.mem_write(address, struct.pack('<I', value))

    def call(self, address, args):
        for register, value in zip(self.regs, args):
            self.uc.reg_write(register, value)
        self.uc.reg_write(UC_MIPS_REG_SP, 66977792)
        self.uc.reg_write(UC_MIPS_REG_RA, 67043328)
        self.uc.emu_start(address, 67043328, count=500000)
        assert self.uc.reg_read(UC_MIPS_REG_PC) == 67043328
        return self.uc.reg_read(UC_MIPS_REG_V0)

    def encode(self, text):
        assert self.mapping is not None
        return b''.join((c.encode('ascii') if ord(c) < 128 else bytes.fromhex(self.mapping[c]['bytes']) for c in text))

    @lru_cache(maxsize=None)
    def advance(self, char):
        if ord(char) > 127:
            return 14
        if char == '\n':
            return 0
        self.uc.mem_write(50397184, char.encode('ascii') + b'\x00')
        return self.call(211360, (self.obj, 50397184, 14))

    @lru_cache(maxsize=None)
    def measure(self, text, columns=255):
        if self.mapping is None:
            raw = b''.join((c.encode('ascii') if ord(c) < 128 else '春'.encode('cp932') for c in text))
        else:
            raw = self.encode(text)
        self.uc.mem_write(50397184, raw + b'\x00')
        self.uc.mem_write(50462720, bytes(8))
        self.call(363324, (0, 50397184, 4, columns, 14, 50462720, 50462722))
        return struct.unpack('<HH', bytes(self.uc.mem_read(50462720, 4)))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--draft', action='store_true')
    args = parser.parse_args()
    frozen = (REPORT / 'translation-frozen.json').read_bytes()
    assert sha(frozen) == FROZEN_SHA
    rows = json.loads(frozen)
    mapping = None if args.draft else json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    native = FireScalar(mapping)
    assert native.measure('春' * 28) == (392, 14)
    assert native.measure('春' * 29, 28) == (392, 32)
    assert native.measure(('春' * 28 + '\n') * 2 + '春' * 28, 28) == (392, 50)
    override_path = WORK / 'agent_text/wrap_overrides.json'
    overrides = json.loads(override_path.read_text(encoding='utf-8')) if override_path.exists() else {}
    for word in ('所罗门之戒', '所罗门王', '阿斯蒙蒂斯', '格拉希亚', '派蒙', '阿莉西娅', '芙罗拉', '路西法', '不知不觉', '不由自主', '不知道', '不可能', '没想到', '说不定', '无法', '能够', '不能', '正在', '已经', '不会', '不得', '不禁', '不再', '看来', '对于', '关于', '的话', '时候', '为了', '终于', '简直', '也许', '只要', '只剩', '还是', '每次', '一边', '无论', '不管', '但是', '可是', '不过', '只是', '所以', '因为'):
        jieba.add_word(word, freq=1000000)

    def token_width(t):
        if t == '『莉莉』':
            return 126
        if t.startswith('@') or t in ('%s', '%d'):
            return 0
        return native.advance(t)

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
            if cumulative[-1] - cumulative[start] <= 392:
                return ((len(tokens), -1),)
            if budget <= 1:
                return None
            choices = []
            for end in range(start + 1, len(tokens)):
                width = cumulative[end] - cumulative[start]
                if width > 392:
                    break
                if width < 56:
                    continue
                rank = priority(end)
                if rank is not None:
                    choices.append((rank, end))
            for rank, end in sorted(choices, key=lambda x: (x[0], -x[1])):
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
    width_max = height_max = 0
    counts = Counter()
    for row in rows:
        text = row['target_frozen']
        if row['kind'] == 'message' and text:
            layout, breaks = wrap(text)
            if str(row['index']) in overrides:
                layout = overrides[str(row['index'])]
                breaks = [{'reason': 'manually_reviewed_phrase_or_mark_semantics'}]
            assert layout.replace('\n', '') == text.replace('\n', '')
            assert len(layout.splitlines()) <= 3
            assert not any((line[0] in FORBID_START for line in layout.splitlines()[1:] if line)), (row['index'], layout)
            stress = layout.replace(_ptp_config.value('original_text_17d4b28880'), _ptp_config.value('replacement_text_aeae59d609'))
            width, height = native.measure(stress)
            assert width <= 392 and height <= 50, (row['index'], width, height, layout)
            assert native.measure(stress, 28) == (width, height), (row['index'], layout)
            width_max, height_max = (max(width_max, width), max(height_max, height))
            counts['checked'] += 1
            counts['wrapped' if '\n' in layout else 'unwrapped'] += 1
            if len(text.replace('『莉莉』', '莉莉')) > 15:
                counts['over15_evaluated'] += 1
            line_widths = [native.measure(line.replace(_ptp_config.value('original_text_17d4b28880'), _ptp_config.value('replacement_text_aeae59d609')))[0] for line in layout.splitlines()]
            fallback = any((b['reason'] not in ('period_comma', 'other_punctuation') for b in breaks))
            short = '\n' in layout and min(line_widths) < 112
            if fallback or short:
                reviews.append({'index': row['index'], 'source': row['source'], 'target': layout, 'breaks': breaks, 'line_widths': line_widths, 'review_reasons': (['non_primary_break'] if fallback else []) + (['short_wrapped_line'] if short else [])})
        else:
            layout, breaks = (text, [])
        assert layout.replace('\n', '') == text.replace('\n', '')
        assert TOKEN.findall(layout.replace('\n', '')) == TOKEN.findall(text.replace('\n', ''))
        row.update(target_layout=layout, soft_breaks=breaks)
    audit = {'release_messages_checked': counts['checked'], 'max_native_px': [width_max, height_max], 'width_px': 392, 'columns': 28, 'font_size': 14, 'line_spacing': 4, 'max_rows': 3, 'name_stress_chars': 9, 'native_metrics': '0x58B3C', 'native_auto_wrap_adds_no_rows': True, 'layout_flat_text_identical': True, 'line_balance_used': False, 'phrase_or_short_cases_to_review': len(reviews), 'frozen_sha256': sha(frozen), 'counts': dict(counts), 'draft_only': args.draft, 'actual_alias_bytes_used': not args.draft, 'runtime_tested': False}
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
        audit.update(phrase_or_short_cases_reviewed=len(reviews), unreviewed_phrase_or_short_cases=0, manual_override_messages_including_identical_branches=manual['manual_override_messages_including_identical_branches'], unique_manual_layouts=manual['unique_manual_layouts'], manual_review_source=str(OWN / 'manual-wrap-decisions.json'), row_count_distribution=dict(Counter((str(r['target_layout'].count('\n') + 1) for r in rows if r['kind'] == 'message' and r['target_layout']))))
        out = WORK / 'build/text'
        out.mkdir(parents=True, exist_ok=True)
        messages = [r for r in rows if r['kind'] == 'message']
        assert [r['index'] for r in messages] == list(range(11750))
        old = (WORK / 'members/00332_pct_mess.dat').read_bytes()
        n, pad = struct.unpack_from('<II', old)
        assert n == 11749 and pad == 0 and (len(messages) == n + 1) and (not messages[-1]['target_layout'])
        oldbounds = (0,) + struct.unpack_from(f'<{n}I', old, 8)
        oldbase = 8 + n * 4
        assert all((b'\x00' not in old[oldbase + oldbounds[i]:oldbase + oldbounds[i + 1]] for i in range(n)))
        segments = [native.encode(r['target_layout']) for r in messages[:-1]]
        ends, cursor = ([], 0)
        for segment in segments:
            assert b'\x00' not in segment
            cursor += len(segment)
            ends.append(cursor)
        pool = b''.join(segments)
        result = old[:8] + struct.pack(f'<{n}I', *ends) + pool + bytes(-len(pool) % 4)
        (out / 'pct_mess.dat').write_bytes(result)
        back = (out / 'pct_mess.dat').read_bytes()
        back_n, back_pad = struct.unpack_from('<II', back)
        assert (back_n, back_pad) == (n, pad)
        bounds = [0] + list(struct.unpack_from(f'<{n}I', back, 8))
        assert bounds == sorted(bounds)
        reverse = {bytes.fromhex(v['bytes']): k for k, v in mapping.items() if ord(k) > 127}
        assert len(reverse) == sum((ord(k) > 127 for k in mapping))

        def decode(raw):
            chars = []
            i = 0
            while i < len(raw):
                if raw[i] < 128:
                    chars.append(chr(raw[i]))
                    i += 1
                else:
                    chars.append(reverse[raw[i:i + 2]])
                    i += 2
            return ''.join(chars)
        for i in range(n):
            decoded = decode(back[oldbase + bounds[i]:oldbase + bounds[i + 1]])
            assert decoded == messages[i]['target_layout'], i
            assert decoded.replace('\n', '') == messages[i]['target_frozen'].replace('\n', ''), i
        tail = back[oldbase + bounds[-1]:]
        assert tail == bytes(-len(pool) % 4) and len(tail) <= 3
        assert len(back) % 4 == 0
        audit.update(message_size_before=len(old), message_size_after=len(back), message_sha256=sha(back), message_slots=11750, nonempty_segments=11749, terminal_padding_hex=tail.hex(), all_segments_independently_decoded=True, glyph_map_sha256=sha((REPORT / 'glyph-map.json').read_bytes()), compiled_ui_policy='Frozen LF retained unchanged, no typed public-table output for Fire.')
        save(REPORT / 'translation-layout.json', rows)
        save(REPORT / 'phrase-wrap-review.json', reviews)
        save(REPORT / 'layout-build-audit.json', audit)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    print('REVIEW_CASES', json.dumps(reviews, ensure_ascii=False))
    progress(f"火之章{('初稿' if args.draft else '文本池')}软换行检查{counts['checked']}页，最大{width_max}×{height_max}px；9字姓名压力测试、展平文字一致；{len(reviews)}条短语/标点语义/短行待逐项复核。")
if __name__ == '__main__':
    main()

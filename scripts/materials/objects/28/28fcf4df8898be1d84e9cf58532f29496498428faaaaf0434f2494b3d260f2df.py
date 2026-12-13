"""FD-native widths, approved advances, punctuation-first lossless soft wraps."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import collections
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from project import ROOT, load, save, log, sha
from build_translation_audit import TAG_RE, ATTR_RE, MACROS
from audit_inline_structure import clean_comments
sys.path.insert(0, _ptp_config.value('input_3baafc3c7b'))
import jieba
CLOSING = '，。！？；：、,.!?;:）】》」』〕〉”’％%'
OPENING = '（【《「『〔〈“‘'
TOKEN = re.compile('%family%%name%|%name%|%family%|[A-Za-z0-9Ａ-Ｚａ-ｚ０-９]+(?:[\\-_.][A-Za-z0-9Ａ-Ｚａ-ｚ０-９]+)*|…+|[—―─]+|.', re.S)
CONFIGS = {'dialogue': (610, 3, 14), 'call': (610, 3, 14), 'memory_dialogue': (610, 2, 16), 'monologue': (555, 15, 12), 'monologue2': (555, 15, 12), 'memory_monologue': (555, 12, 12), 'mobilephone': (276, 11, 11), 'ifdatetitle': (555, 3, 14), 'book_dialogue': (555, 15, 14)}

class Wrapper:

    def __init__(self, records):
        self.advances = {int(k): v for k, v in load(ROOT / 'build/font_advance_map.json').items()}
        jieba.setLogLevel(40)
        self.protected = set()
        for row in records:
            if row['kind'] == 'nameplate':
                self.protected.add(row['target'])
            elif row['kind'] == 'managed:dictionary':
                self.protected.add(re.match('^【([^】]+)】', row['target'])[1])
        self.protected.update(('本大爷', '两个人', '一个人', '这句话', '那句话', '每一天', '越来越', '不会', '不能', '不要', '不想', '真想', '好像', '这件事', '那件事', '怎么会', '说不定', '不知不觉', '千寻', '心有灵犀', '二之宫', '伊耶须'))
        self.protected = {word for word in self.protected if len(word) >= 2 and '%' not in word}
        for word in self.protected:
            jieba.add_word(word, 10000000)
        self.name_advance = 22.0

    @lru_cache(maxsize=300000)
    def width(self, text, size):
        text = text.replace('%family%', '千' * 5).replace('%name%', '千' * 5)
        return sum((self.advances[ord(c)] for c in text if c not in '\r\n')) * size * 16 / 220

    @lru_cache(maxsize=120000)
    def wrap(self, text, width, maxrows, size, optional=True, minimum_rows=1, punctuation_emergency=False):
        if not text:
            return ([], [])
        if self.width(text, size) <= width and minimum_rows == 1:
            if not optional or maxrows < 2 or len(MACROS.sub('千寻', text)) <= 15:
                return ([text], [])
            if not any((text[i - 1] in '，。！？,.!?' and i >= 5 and (len(text) - i >= 4) for i in range(1, len(text)))):
                return ([text], [])
            minimum_rows = 2
        legal = {match.end() for match in TOKEN.finditer(text)}
        segcuts, position = (set(), 0)
        for word in jieba.cut(text, HMM=False):
            position += len(word)
            segcuts.add(position)
        forbidden = set()
        for word in self.protected:
            start = text.find(word)
            while start >= 0:
                forbidden.update(range(start + 1, start + len(word)))
                start = text.find(word, start + 1)
        boundaries = {0: 0, len(text): 0}
        for index in sorted(legal):
            if not 0 < index < len(text) or index in forbidden:
                continue
            repeated_punctuation = punctuation_emergency and text[index] in '！!？?' and (text[index] == text[index - 1])
            if text[index] in CLOSING and (not repeated_punctuation) or text[index - 1] in OPENING:
                continue
            probe = index - 1
            while probe > 0 and text[probe] in '」』）】》”’':
                probe -= 1
            tail = text[probe]
            if repeated_punctuation:
                boundaries[index] = 2
            elif tail in '，。！？,.!?':
                boundaries[index] = 0
            elif tail in '；：;:、':
                boundaries[index] = 1
            elif text[index - 1] in '…—―─':
                if index >= 3 and len(text) - index >= 3 and (text[index] not in '了的着呢吧吗么啊呀哦、，。！？'):
                    boundaries[index] = 1
            elif index in segcuts:
                repeated_cry = text[index] == text[index - 1] and index >= 3 and (text[index - 3:index] == text[index] * 3)
                if text[index - 1] not in '不没未很太更最第老小把被给从向对在与及和而或但这那每所为的地得之' and (text[index] not in '的地得着过了们啊呢吧嘛哟哦啦呀呦哇诶唉嗯型般' or repeated_cry):
                    boundaries[index] = 2
        cuts = sorted(boundaries)
        measured = {}

        def width_between(a, b):
            if (a, b) not in measured:
                measured[a, b] = self.width(text[a:b], size)
            return measured[a, b]

        @lru_cache(None)
        def solve(start, rows, needed):
            if start == len(text):
                return ((), (0, 0, 0, 0)) if needed <= 0 else None
            if rows <= 0 or rows < needed:
                return None
            best = None
            for end in cuts:
                if end <= start:
                    continue
                if width_between(start, end) > width + 0.001:
                    break
                if end < len(text) and len(text[start:end].strip()) < 3:
                    continue
                rest = solve(end, rows - 1, max(0, needed - 1))
                if rest is None:
                    continue
                ends = (end,) + rest[0]
                iscut = end < len(text)
                score = (rest[1][0] + int(iscut and boundaries[end] == 2), rest[1][1] + int(iscut and boundaries[end] == 1), rest[1][2] + int(len(MACROS.sub('千寻', text[start:end]).strip()) < 5), rest[1][3] + 1)
                skipped = sum((boundaries[c] == 0 and c not in ends for c in cuts if start < c < len(text)))
                key = (score[:2], skipped, score[2], score[3], tuple((-c for c in ends)))
                if best is None or key < best[0]:
                    best = (key, ends, score)
            return None if best is None else (best[1], best[2])
        answer = solve(0, maxrows, minimum_rows)
        if answer is None:
            return (None, [])
        lines, phrase_cuts, start = ([], [], 0)
        for end in answer[0]:
            lines.append(text[start:end])
            if end < len(text) and boundaries[end] == 2:
                phrase_cuts.append({'position': end, 'left': text[max(0, end - 14):end], 'right': text[end:end + 14]})
            start = end
        assert ''.join(lines) == text
        return (lines, phrase_cuts)

def source_contexts(raw, records):
    events = []
    book = records[0]['asset_name'].startswith('book_')
    actual_types = set(CONFIGS) - {'monologue2'}
    state = 'book_dialogue' if book else 'dialogue'
    for match in TAG_RE.finditer(clean_comments(raw)):
        token = match.group()
        name = re.match('</?([\\w]+)', token)[1]
        attrs = dict(ATTR_RE.findall(token))
        closing = token.startswith('</')
        if name == 'monologue' and (not book):
            kind = 'dialogue' if closing else 'monologue'
        elif name == 'mobilephone':
            kind = 'dialogue' if closing else 'mobilephone'
        elif name == 'textboxtype':
            kind = attrs.get('type', 'dialogue')
            if kind not in actual_types or (book and kind != 'dialogue'):
                continue
            if book:
                kind = 'book_dialogue'
        elif name == 'textbox' and attrs.get('visible', 'on') != 'off' and ('monologue' in state):
            kind = 'dialogue'
        else:
            continue
        state = kind
        events.append((match.start(), kind))
    state = 'book_dialogue' if records[0]['asset_name'].startswith('book_') else 'dialogue'
    result, cursor = ({}, 0)
    for record in sorted(records, key=lambda x: x['spans'][0][0]):
        while cursor < len(events) and events[cursor][0] < record['spans'][0][0]:
            state = events[cursor][1]
            cursor += 1
        result[record['record']] = state
    return result

def blank_runs(record, raw):
    result = []
    for (_, end), (start, _) in zip(record['spans'], record['spans'][1:]):
        lines = [line for line in raw[end:start].splitlines() if line and (not line.strip(' \t\u3000')) and ('\u3000' in line)]
        if lines:
            result.append(lines)
    return result

def main():
    records = [json.loads(line) for line in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf-8').splitlines()]
    wrapper = Wrapper(records)
    groups = collections.defaultdict(list)
    for record in records:
        if 'asset_id' in record:
            groups[record['asset_id']].append(record)
    inventory = {x['path_id']: x for x in load(ROOT / 'extract/textasset_inventory_by_id.json')}
    limit_path = ROOT / 'translation/cumulative_row_limits.json'
    row_limits = load(limit_path) if limit_path.exists() else {}
    output, overflows, phrases, blank_review, punctuation_exceptions = ([], [], [], [], [])
    last_log = time.monotonic()
    for group_index, (pid, group) in enumerate(groups.items()):
        raw = Path(inventory[pid]['path']).read_bytes().decode('utf-8')
        contexts = source_contexts(raw, group)
        for record in group:
            if record['kind'] != 'body':
                continue
            kind = contexts[record['record']]
            width, maxrows, size = CONFIGS[kind]
            maxrows = min(maxrows, row_limits.get(str(record['record']), maxrows))
            blanks = blank_runs(record, raw)
            blank_rows = sum((len(run) for run in blanks))
            minimum_rows = len(blanks) + 1
            available = maxrows - blank_rows
            lines, cuts = wrapper.wrap(record['target'], width, available, size, optional=kind not in ('book_dialogue', 'ifdatetitle'), minimum_rows=minimum_rows)
            if lines is None and re.search('([！!？?])\\1{10,}', record['target']):
                lines, cuts = wrapper.wrap(record['target'], width, available, size, optional=False, minimum_rows=minimum_rows, punctuation_emergency=True)
                if lines is not None:
                    punctuation_exceptions.append({'record': record['record'], 'target': record['target'], 'lines': lines, 'reason': 'Original immutable run of >=11 identical fullwidth marks cannot all attach to a word within the native phone column; preserve every mark and word, continue the run on the next line.'})
            if lines is None:
                overflows.append({'record': record['record'], 'kind': kind, 'source': record['source'], 'target': record['target'], 'config': [width, maxrows, size], 'blank_rows': blank_rows, 'blank_runs': len(blanks)})
                continue
            placed_blanks = []
            for index, run in enumerate(blanks):
                placed_blanks.append({'after_line': index, 'lines': run})
            if blanks:
                blank_review.append({'record': record['record'], 'source_runs': blanks, 'chinese_lines': lines, 'placement': placed_blanks})
            output.append({'record': record['record'], 'kind': kind, 'size': size, 'width': width, 'maxrows': maxrows, 'lines': lines, 'blank_lines': placed_blanks, 'measured_widths': [wrapper.width(line, size) for line in lines], 'frozen_sha256': hashlib.sha256(record['target'].encode('utf-8')).hexdigest()})
            for cut in cuts:
                phrases.append({'record': record['record'], 'kind': kind, 'text': record['target'], **cut})
        if time.monotonic() - last_log > 100:
            log(f'软换行已核算{group_index + 1}/{len(groups)}份脚本，{len(output)}页；{len(overflows)}页进入超界专项检查。')
            last_log = time.monotonic()
    save(ROOT / 'build/script_layout_plan.json', output)
    save(ROOT / 'build/script_layout_overflows.json', overflows)
    save(ROOT / 'build/script_phrase_cut_review.json', phrases)
    save(ROOT / 'build/native_blank_line_reflow.json', blank_review)
    save(ROOT / 'build/unavoidable_punctuation_continuations.json', punctuation_exceptions)
    save(ROOT / 'build/native_layout_evidence.json', {'configs': CONFIGS, 'formula': 'Font.advance * logical_size * (16/22) * Font.m_PixelScale(0.1)', 'name_entry': {'family_max': 5, 'given_max': 5, 'measurement_substitution_only': '千' * 5}, 'source_evidence': ['extract/decompiled/Setting/SettingManager.cs', 'extract/decompiled/Objects/Text.cs', 'extract/decompiled/Objects/TextLetter.cs', 'extract/decompiled/mv_Unity/mvUnityTextMesh.cs', 'extract/layouts_decoded.json', 'extract/ui_width_evidence/dialogue_frame_upright.png', 'extract/ui_width_evidence/mobile_frame.png'], 'geometry': {'dialogue': 'native origin x=270; frame inner right ~884; 4px edge allowance =>610', 'monologue': 'native x=206; frame x=61,width846; equal145px inner margins =>556, 1px allowance=>555', 'mobilephone': 'x342; inner panel x324..636; preserve18px horizontal inset =>right618,width276; original size11', 'book_dialogue': 'x207 and same reading column as monologue; original size14,lineSpacing0.65 retained'}, 'no_font_size_position_or_line_spacing_changes': True, 'wording_sha256': sha(ROOT / 'translation/frozen_records.jsonl'), 'runtime_tested': False})
    print('planned', len(output), 'overflows', len(overflows), 'phrase cuts', len(phrases), 'blank pages', len(blank_review))
    for row in overflows[:15]:
        print(row)
    log(f'首轮原生度量软换行完成{len(output)}页；{len(overflows)}页待专项处理。全部计划去软换行与冻结译文一致，保留原版全角空白行的竖向留白。')
if __name__ == '__main__':
    main()

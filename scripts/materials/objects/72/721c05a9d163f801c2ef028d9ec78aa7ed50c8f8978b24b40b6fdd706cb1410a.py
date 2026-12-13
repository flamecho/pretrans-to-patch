"""Freeze explicit corrections then reflow only soft newlines against native budgets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import json
import re
import struct
import hashlib
from collections import Counter
from functools import lru_cache
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from audit_yamiiro import pak, instructions, u16
from yamiiro_repack_proof import rewrite
from coverage_preflight import script_fields
from ruby_supplements import PINYIN
import jieba
from progress import log
BASE = WORK / 'baseline/atmosphere/contents/010024F024250000/romfs'
OUT = WORK / 'scripts_ready'
RUBY = re.compile('\\$\\[([^$]*?)\\$/([^$]*?)\\$\\]')
CLOSE = set('，。！？；：、,.!?;:）)]｝}】〕〉》」』”’％%')
OPEN = set('（([｛{【〔〈《「『“‘')

def flatten(s):
    return s.replace('\n', '')

def atomize(text):
    atoms = []
    p = 0
    while p < len(text):
        if p == 0 and text[p] == '@':
            end = text.index('@', p + 1) + 1
            atoms.append((text[p:end], ''))
        elif text.startswith('$[', p):
            end = text.index('$]', p) + 2
            token = text[p:end]
            base = token[2:-2].split('$/')[0].replace('$b', '')
            atoms.append((token, base))
        elif text.startswith('$(3)', p):
            end = p + 4
            atoms.append((text[p:end], '名' * 5))
        elif text.startswith('$K(', p):
            end = text.index(')', p) + 1
            atoms.append((text[p:end], ''))
        elif text[p] == '$':
            raise AssertionError(('unrecognized control', text, p))
        else:
            end = p + 1
            atoms.append((text[p:end], text[p:end]))
        p = end
    return atoms

def controls(s):
    return re.findall('^@[^@]*@|\\$\\[.*?\\$\\]|\\$K\\([^)]*\\)|\\$\\(3\\)', s, re.S)

class Wrapper:

    def __init__(self, geometry):
        self.geometry = geometry
        self.phrases = []
        self.name_width = 5 * (max((v['advance'] for c, v in geometry.items() if '㐀' <= c <= '鿿')) + 2)
        self.ruby_geometry = json.loads((WORK / 'fonts_ready/size24/proof.json').read_text('utf-8'))['geometry']

    def measure(self, text):
        return sum((self.geometry.get(c, {'advance': 52 if ord(c) > 255 else 30})['advance'] + 2 for c in text))

    def atom_width(self, raw, visible):
        if raw == '$(3)':
            return self.name_width
        normal = self.measure(visible)
        match = RUBY.fullmatch(raw)
        if match:
            reading = sum((self.ruby_geometry.get(c, {'advance': 18})['advance'] + 1 for c in match[2])) * 26 / 24
            return max(normal, reading)
        return normal

    def wrap(self, atoms, width, rows, key, start_width=0):
        visible = ''.join((v for _, v in atoms))
        ends = set()
        offset = 0
        for word in jieba.cut(visible, HMM=False):
            offset += len(word)
            ends.add(offset)
        char_ends = []
        widths = [0]
        n = 0
        for raw, value in atoms:
            n += len(value)
            char_ends.append(n)
            widths.append(widths[-1] + self.atom_width(raw, value))
        total = len(atoms)

        def first(i):
            return next((v[0] for _, v in atoms[i:] if v), '')

        def last(i):
            return next((v[-1] for _, v in reversed(atoms[:i]) if v), '')

        def legal(i):
            return i == total or (i > 0 and atoms[i - 1][1] and (first(i) not in CLOSE) and (last(i) not in OPEN) and (not (last(i) in '…—―' and first(i) == last(i))))

        def kind(i):
            end = last(i)
            if end in '。，,.':
                return 0
            if end in '！？!?；;：:、' or (end in '」』”’' and i >= 2 and (last(i - 1) in '。！？!?')):
                return 1
            if end in '…—―' and len(''.join((v for _, v in atoms[:i])).strip('「『“‘（(…—―')) >= 6:
                return 2
            if char_ends[i - 1] in ends:
                return 3
            return 4

        @lru_cache(maxsize=None)
        def feasible(start, left_rows):
            if start == total:
                return True
            if left_rows <= 0:
                return False
            extra = start_width if start == 0 else 0
            if widths[-1] - widths[start] + extra <= width:
                return True
            return any((legal(i) and kind(i) < 4 and feasible(i, left_rows - 1) for i in range(start + 1, total + 1) if widths[i] - widths[start] + extra <= width))
        assert feasible(0, rows), (key, width, rows, visible, widths[-1])
        breaks = []
        start = 0
        left_rows = rows
        while start < total:
            extra = start_width if start == 0 else 0
            candidates = [i for i in range(start + 1, total + 1) if legal(i) and widths[i] - widths[start] + extra <= width and feasible(i, left_rows - 1)]
            if total in candidates:
                rest = ''.join((v for _, v in atoms[start:]))
                optional = [i for i in candidates if i != total and kind(i) <= 1 and (char_ends[i - 1] - (char_ends[start - 1] if start else 0) >= 8) and (len(rest) > 15) and (sum((c not in CLOSE | OPEN | set('…—―') and (not c.isspace()) for _, value in atoms[start:i] for c in value)) >= 6) and (sum((c not in CLOSE | OPEN | set('…—―') and (not c.isspace()) for _, value in atoms[i:] for c in value)) >= 5)]
                if not optional:
                    break
                chosen = max(optional)
            else:
                assert candidates, (key, 'no safe break')
                best = min((kind(i) for i in candidates))
                chosen = max((i for i in candidates if kind(i) == best))
                if best >= 3:
                    self.phrases.append({'key': key, 'before': ''.join((v for _, v in atoms[start:chosen])), 'after': ''.join((v for _, v in atoms[chosen:])), 'reason': 'Exceeds measured width; no punctuation fits within remaining row budget'})
            breaks.append(chosen)
            start = chosen
            left_rows -= 1
        result = []
        for i, (raw, _) in enumerate(atoms):
            if i in breaks:
                result.append('\n')
            result.append(raw)
        return (''.join(result), breaks)
if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    jieba.setLogLevel(40)
    font_proof = WORK / 'fonts_ready/size52/proof.json'
    assert font_proof.exists(), '52-size native font metrics not built yet'
    font_geometry = json.loads(font_proof.read_text('utf-8'))['geometry']
    wrapper = Wrapper(font_geometry)
    reviewed = json.loads((WORK / 'layout_overrides.json').read_text('utf-8')) if (WORK / 'layout_overrides.json').exists() else {}
    native = (BASE / 'SCRIPT.PAK').read_bytes()
    source = (WORK / 'resources/SCRIPT.PAK').read_bytes()
    directory = pak(native)
    rows = script_fields(BASE / 'SCRIPT.PAK')
    baseline_lookup = {(r['member'], r.get('instruction'), r['kind']): r for r in rows}
    originals = script_fields(WORK / 'resources/SCRIPT.PAK')
    original_by_key = {(r['member'], r.get('instruction'), r['kind']): r for r in originals}
    frozen = []
    corrections = []
    by_key = {}
    for row in rows:
        row = dict(row)
        key = (row['member'], row.get('instruction'), row['kind'])
        text = row['text']
        if key == ('rt_victor_ch1_sec3', 1014, 'message'):
            assert text == '维克多先生从包围圈的缺口把我推出去，想让���逃走。'
            text = text.replace('���', '我')
        if key == ('main_sec1', 34, 'choice_candidate'):
            assert text == 'プロローグから始める$dフィン三章から始める'
            text = '从序章开始$d从菲恩第三章开始'

        def fix_ruby(m):
            assert m[1] in PINYIN, m[0]
            return f'$[{m[1]}$/{PINYIN[m[1]]}$]'
        text = RUBY.sub(fix_ruby, text)
        if text != row['text']:
            corrections.append({'member': key[0], 'instruction': key[1], 'kind': key[2], 'source': original_by_key[key]['text'], 'baseline': row['text'], 'translation': text, 'provenance': '本次直接补译/修正；正文乱码、标题选择或可见中文词语注音'})
        row['text'] = text
        by_key[key] = row
        frozen.append(row)
    (OUT / 'frozen_wording.json').write_text(json.dumps(frozen, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'wording_corrections.json').write_text(json.dumps(corrections, ensure_ascii=False, indent=2), encoding='utf-8')
    edits = []
    page_audit = []
    pending = []
    contexts = {}
    for name, (start, length) in zip(directory['names'], directory['entries']):
        if name.startswith('_'):
            continue
        data = native[start:start + length]
        mode = 0
        for ordinal, (pos, amount, op, flag) in enumerate(instructions(data)):
            if op == 1 and amount in (8, 10):
                variable_at = pos + (6 if flag else 4)
                if u16(data, variable_at) == 30009:
                    mode = u16(data, variable_at + 2)
            if (op, flag) == (36, 3):
                contexts[name, ordinal] = {'mode': mode, 'position': pos}
    messages = [r for r in frozen if r['kind'] == 'message']
    for row in messages:
        pending.append(row)
        if row['page_tail'] != 11:
            continue
        mode = contexts[pending[0]['member'], pending[0]['instruction']]['mode']
        width, budget = (1511, 12) if mode else (1458, 3)
        atoms = []
        owner = []
        for i, segment in enumerate(pending):
            parsed = atomize(flatten(segment['text']))
            atoms.extend(parsed)
            owner.extend([i] * len(parsed))
        key = f"{pending[0]['member']}:{pending[0]['instruction']}"
        text, breaks = wrapper.wrap(atoms, width, budget, key)
        if key in reviewed:
            decision = reviewed[key]
            raw = ''.join((a for a, _ in atoms))
            assert hashlib.sha256(raw.encode('utf-8')).hexdigest() == decision['raw_sha256'], key
            assert ''.join((v for _, v in atoms)) == decision['visible'], key
            breaks = []
            cursor = 0
            for i, (a, v) in enumerate(atoms):
                cursor += len(v)
                if cursor in decision['visible_cuts'] and v:
                    breaks.append(i + 1)
            assert len(breaks) == len(decision['visible_cuts']), key
            assert len(breaks) < budget, key
            text = ''.join((('\n' if i in breaks else '') + a for i, (a, _) in enumerate(atoms)))
            wrapper.phrases = [p for p in wrapper.phrases if p['key'] != key]
        output = [''] * len(pending)
        for i, (raw, _) in enumerate(atoms):
            if i in breaks:
                output[owner[i]] += '\n'
            output[owner[i]] += raw
        assert ''.join(output) == text
        for segment, target in zip(pending, output):
            assert flatten(segment['text']) == flatten(target)
            assert controls(segment['text']) == controls(target)
            key = (segment['member'], segment['instruction'])
            original = baseline_lookup[key[0], key[1], 'message']
            if target != original['text']:
                edits.append((key[0], contexts[key]['position'] + 2, target))
        visible_lines = []
        cursor = 0
        for end in breaks + [len(atoms)]:
            line = ''.join((v for _, v in atoms[cursor:end]))
            visible_lines.append({'text': line, 'width': sum((wrapper.atom_width(a, v) for a, v in atoms[cursor:end]))})
            cursor = end
        assert len(visible_lines) <= budget and all((r['width'] <= width for r in visible_lines)), (key, visible_lines)
        page_audit.append({'key': f"{pending[0]['member']}:{pending[0]['instruction']}", 'mode': mode, 'width': width, 'max_rows': budget, 'lines': visible_lines, 'segments': [(r['member'], r['instruction'], r['page_tail']) for r in pending]})
        pending = []
    assert not pending and len(page_audit) == 23776
    title = by_key['main_sec1', 34, 'choice_candidate']
    p, length = directory['entries'][directory['names'].index('main_sec1')]
    command = list(instructions(native[p:p + length]))[34]
    position, amount, _, _ = command
    payload = native[p + position:p + position + amount]
    marker = payload.index(b'\x00@')
    edits.append(('main_sec1', position + marker, title['text'], position, marker + 4))
    result, relocation = rewrite(native, edits)
    (OUT / 'SCRIPT.PAK').write_bytes(result)
    assert (BASE / 'PARAM.PAK').exists()
    (OUT / 'PARAM.PAK').write_bytes((BASE / 'PARAM.PAK').read_bytes())
    reread = script_fields(OUT / 'SCRIPT.PAK')
    lookup = {(r['member'], r.get('instruction'), r['kind'], r.get('id')): r for r in reread}
    for row in frozen:
        key = (row['member'], row.get('instruction'), row['kind'], row.get('id'))
        assert key in lookup and flatten(lookup[key]['text']) == flatten(row['text']), key
        if row['kind'] != 'message':
            assert lookup[key]['text'] == row['text']
    (OUT / 'page_layout_audit.json').write_text(json.dumps(page_audit, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'phrase_wrap_review.json').write_text(json.dumps(wrapper.phrases, ensure_ascii=False, indent=2), encoding='utf-8')
    proof = {'messages': len(messages), 'pages': len(page_audit), 'edits': len(edits), 'wording_corrections': len(corrections), 'phrase_breaks': len(wrapper.phrases), 'reviewed_page_overrides': len(reviewed), 'relocation': relocation, 'runtime_tested': False, 'flattened_wording_unchanged': True, 'controls_and_segments_preserved': True}
    (OUT / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    log(f'脚本重建及回读完成：{len(messages)}片段、{len(page_audit)}点击页；{len(edits)}处记录更新，软换行正文恒等及跳转重定位通过。')
    print('SCRIPTS READY', proof, flush=True)

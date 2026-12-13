"""Semantic, native-metric soft wrapping with a strict inverse check."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from collections import Counter, defaultdict
from functools import lru_cache
import json
import logging
from pathlib import Path
import re
import sys
import jieba
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'adapters'), _ptp_config.value('input_338290371f')]
from audit_sorayume import sora, archive
from prepare_text_targets import TOKENS
jieba.setLogLevel(logging.ERROR)
jieba.dt.tmp_dir = str(WORK)
for term in ['守永', '皋月', '小皋', '鲁恩', '御剑', '进藤', '铃菜', '山濑', '水洼', '余部', '朝峰', '凉志', '凯特·西', '瓦沙戈', '阿加西翁', '哈耳庇厄', '赫利奥托罗普', '天文部', '鲁恩·埃格兰汀']:
    jieba.add_word(term, freq=100000)
TIGHT_TERMS = _ptp_config.value('tight_terms_d6d823e619')
for term in TIGHT_TERMS:
    jieba.add_word(term, freq=100000)
CLOSE = set('，。！？、；：）》」』】〕〉］｝,.;:!?%％”’')
OPEN = set('（《「『【〔〈［｛“‘(')
PUNCT = set('，。！？、；：,.;:!?')
MACRO_MAX = 7

def no_soft(text):
    return text.replace('\\n', '')

def units(template, names, extra=False):
    spans = iter(names)
    out = []
    pos = 0
    pattern = re.compile('@GameFirst|@u[0-9A-Fa-f]{6}|@[r0y]|\\\\c|%s') if not extra else re.compile('[*@+]')
    for marker in pattern.finditer(template):
        out.extend(({'raw': c, 'text': c, 'macro': False} for c in template[pos:marker.start()]))
        if marker[0] in ('%s', '@GameFirst'):
            _, _, name, slot = next(spans)
            out.append({'raw': marker[0], 'text': name, 'macro': True})
        elif extra:
            name = '守永' if marker[0] == '*' else '皋月' if marker[0] == '@' else '皋'
            out.append({'raw': marker[0], 'text': name, 'macro': True})
        else:
            out.append({'raw': marker[0], 'text': '', 'macro': False})
        pos = marker.end()
    out.extend(({'raw': c, 'text': c, 'macro': False} for c in template[pos:]))
    joined = []
    for atom in out:
        atom['slots'] = 1 if atom['macro'] else 0
        if joined and joined[-1]['macro'] and atom['macro']:
            joined[-1]['raw'] += atom['raw']
            joined[-1]['text'] += atom['text']
            joined[-1]['slots'] += atom['slots']
        else:
            joined.append(atom)
    return joined

def advance(unit, extra=False):
    if not unit['text']:
        return 0
    if unit['macro']:
        return unit.get('slots', 1) * MACRO_MAX * (60 if extra else 58)
    return 60 if extra else 28 if ord(unit['text']) < 128 else 58

@lru_cache(maxsize=65536)
def semantic_boundaries(text):
    boundaries = set()
    pos = 0
    for word in jieba.cut(text, HMM=False):
        pos += len(word)
        boundaries.add(pos)
    for term in TIGHT_TERMS:
        for hit in re.finditer(re.escape(term), text):
            boundaries.difference_update(range(hit.start() + 1, hit.end()))
    for hit in re.finditer('[0-9０-９]+(?:[：:/．.][0-9０-９]+)*(?:[%％]|公里|分钟|小时|岁|点|米|个|年|月|日|号|级)?', text):
        boundaries.difference_update(range(hit.start() + 1, hit.end()))
    return boundaries

def natural_boundary(before, after):
    if not before or not after or before[-1] in OPEN or (after[0] in CLOSE):
        return False
    if before[-1] == after[0] and before[-1] in '…—―─':
        return False
    if before[-1] == '"' or after[0] == '"':
        return False
    if before[-1].isdigit() and after[0].isdigit():
        return False
    if len(before) >= 2 and before[-1] in '：:/．.' and before[-2].isdigit() and after[0].isdigit():
        return False
    if after[0] in '的了着过吗啊吧呢哦呀嘛啦哟咯呐哇～' and (not after.startswith(after[0] * 6)):
        return False
    if before[-1] in '以把被让和与及的在对到是也很更都才就还不没要能会可有给从向跟为而或但又却将于得所之超' and (not before.endswith(before[-1] * 6)):
        return False
    tail = after.rstrip(''.join(CLOSE) + ' ）')
    if tail and set(tail) <= set('…—―─～'):
        return False
    if after.startswith(('出来', '起来', '下去', '下来', '过去', '过来', '回去', '回来', '出去', '进去', '上去', '上来', '不到', '不出', '不起', '不了', '不动', '不住', '不下', '不上', '得出', '得了', '得起', '得住', '得下')):
        return False
    return True

def wrap_segment(segment, width, names, extra=False):
    if not segment or segment == '#':
        return ([segment], [])
    atoms = units(segment, names, extra=extra)
    flat = ''.join((a['text'] for a in atoms))
    semantics = semantic_boundaries(flat)
    offsets, cursor = ([], 0)
    for atom in atoms:
        cursor += len(atom['text'])
        offsets.append(cursor)
    lines, cuts = ([], [])
    start = 0
    while start < len(atoms):
        pen = 0
        end = start
        while end < len(atoms):
            amount = advance(atoms[end], extra)
            if amount:
                extent = pen + amount + (0 if extra else 2)
                if extent > width and end > start:
                    break
                assert extent <= width, (segment, width, atoms[end])
                pen += amount
            end += 1
        if end == len(atoms):
            lines.append(''.join((a['raw'] for a in atoms[start:end])))
            break
        candidates = []
        for boundary in range(start + 1, end + 1):
            before = ''.join((a['text'] for a in atoms[start:boundary]))
            after = ''.join((a['text'] for a in atoms[boundary:]))
            if not natural_boundary(before, after):
                continue
            cost = sum((advance(a, extra) for a in atoms[start:boundary]))
            lexical = offsets[boundary - 1] in semantics
            ending = before.rstrip('」』】）》”’')[-1:]
            punctuation = ending in PUNCT
            if punctuation and cost >= width * 0.62:
                rank = 3
            elif lexical and cost >= width * 0.7:
                rank = 2
            else:
                continue
            candidates.append((rank, cost, boundary, 'punctuation' if punctuation else 'phrase'))
        if not candidates:
            for boundary in range(start + 1, end + 1):
                before = ''.join((a['text'] for a in atoms[start:boundary]))
                after = ''.join((a['text'] for a in atoms[boundary:]))
                if offsets[boundary - 1] in semantics and natural_boundary(before, after):
                    cost = sum((advance(a, extra) for a in atoms[start:boundary]))
                    candidates.append((1, cost, boundary, 'short_complete_phrase'))
        if not candidates:
            for boundary in range(end, start, -1):
                before = ''.join((a['text'] for a in atoms[start:boundary]))
                after = ''.join((a['text'] for a in atoms[boundary:]))
                if natural_boundary(before, after):
                    candidates.append((1, 0, boundary, 'long_phrase_capacity'))
                    break
        assert candidates, segment
        _, _, boundary, reason = max(candidates)
        lines.append(''.join((a['raw'] for a in atoms[start:boundary])))
        cuts.append({'visible_offset': offsets[boundary - 1], 'reason': reason})
        start = boundary
    assert ''.join(lines) == segment
    return (lines, cuts)

def profiles():
    result = {}
    entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    for entry in entries:
        state = {'mode': 'normal_entry_conservative', 'width': 1840, 'height': 384}
        code = archive.unpack_entry(data, entry)
        rows, error = sora.D.disasm(code)
        assert not error
        for offset, op, size, ident, operands in rows:
            if op in (28, 30):
                strings = [v for t, v in operands if t == 3]
                label = strings[-1].upper() if strings else ''
                if label in ('MOJI_NORMAL', 'WORD_LEFTUP_END', 'INIT_TEXT_NORMAL'):
                    state = {'mode': 'normal_explicit', 'width': 1840, 'height': 384}
                elif label in ('MOJI_CENTER', 'MOJI_CENTER_B'):
                    state = {'mode': 'fullscreen_center', 'width': 1800, 'height': 1080}
                elif label == 'WORD_LEFTUP':
                    state = {'mode': 'fullscreen_left', 'width': 1864, 'height': 1080}
            result[entry['name'], offset] = dict(state)
    return result

def main():
    proof = json.loads((WORK / 'native_layout_cpu_proof.json').read_text('utf-8'))
    assert proof['status'] == 'PASS'
    records = [json.loads(line) for line in (WORK / 'text_plan/frozen_records.jsonl').open(encoding='utf-8')]
    surfaces = profiles()
    stats, reasons = (Counter(), Counter())
    wrapped = []
    issues = []
    extras = defaultdict(dict)
    for record in records:
        item = dict(record)
        base = record['template']
        if record['op'] == -1:
            lines, cuts = wrap_segment(base, 1680, [], extra=True)
            item['text'] = '\r\n'.join(lines)
            item['surface'] = {'mode': 'omake_native_two_byte', 'width': 1680, 'left': 32, 'native_soft_pen_limit': 1708, 'native_hard_pen_limit': 1888}
            extras[record['script']][record['line']] = item
        elif record['op'] in (90, 252, 240):
            surface = surfaces[record['script'], record['offset']]
            segments = base.split('\\n')
            names = iter(record.get('name_spans', []))
            all_lines, cuts = ([], [])
            for segment in segments:
                count = segment.count('%s') + segment.count('@GameFirst')
                segment_names = [next(names) for _ in range(count)]
                lines, part_cuts = wrap_segment(segment, surface['width'], segment_names)
                all_lines.extend(lines)
                cuts.extend(part_cuts)
            item['text'] = '\\n'.join(all_lines)
            item['surface'] = surface
            if len(all_lines) * 66 - 6 > surface['height']:
                issues.append({'script': record['script'], 'id': record['id'], 'lines': len(all_lines), 'height': surface['height'], 'template': base, 'text': item['text'], 'surface': surface})
            assert no_soft(item['text']) == no_soft(base)
            stats['pages_evaluated_above_15'] += len(record['frozen_translation']) > 15
        else:
            item['text'], cuts = (base, [])
        if record['op'] == -1:
            assert item['text'].replace('\r\n', '') == base
        else:
            assert no_soft(item['text']) == no_soft(base)
        item['soft_wrap_cuts'] = cuts
        reasons.update((c['reason'] for c in cuts))
        stats['records'] += 1
        stats['records_with_new_soft_breaks'] += bool(cuts)
        wrapped.append(item)
    out = WORK / 'layout_ready'
    out.mkdir(exist_ok=True)
    with (out / 'records.jsonl').open('w', encoding='utf-8') as stream:
        for row in wrapped:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    for script, by_paragraph in extras.items():
        raw = (WORK / 'resources' / script).read_bytes().decode('cp932')
        source_lines = raw.split('\r\n')
        target_lines, position, paragraph = ([], 0, 0)
        while position < len(source_lines):
            if not source_lines[position].strip():
                target_lines.append(source_lines[position])
                position += 1
                continue
            while position < len(source_lines) and source_lines[position].strip():
                position += 1
            target_lines.extend(by_paragraph[paragraph]['text'].split('\r\n'))
            paragraph += 1
        assert paragraph == len(by_paragraph)
        target = '\r\n'.join(target_lines)
        assert target.count('#') == raw.count('#')
        path = out / script
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(target.encode('utf-8'))
    (out / 'height_review.json').write_text(json.dumps(issues, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    summary = {'counts': dict(stats), 'cut_reasons': dict(reasons), 'height_review_count': len(issues), 'wording_and_controls_inverse': 'PASS', 'original_omake_hash_page_markers': 49, 'name_width_guard': {'fullwidth_characters_per_slot': MACRO_MAX, 'basis': 'conservative 16-byte CP932 native name storage, not a claim about UI input length'}, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()

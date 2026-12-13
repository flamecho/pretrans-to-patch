"""Freeze-preserving semantic soft-wrap pass and native text table rebuild."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import json
import re
import struct
import sys
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_f996903d29'))
sys.path.insert(0, str(WORK))
sys.path.insert(0, _ptp_config.value('input_a774c37e5c'))
import jieba
from native_probe import progress
TOKEN = re.compile('『莉莉』|@(?:#[0-9a-f]{6}|\\d{2}|[A-Z]{2})|%[sd]|.', re.S)
FORBID_START = set('，。！？；：、…―—～,.!?;:）」』】〕》〉％%')
OPEN = set('（「『【〔《〈')
PRIMARY = set('，。')
SECONDARY = set('！？；：、')
BODY_UNITS = 28

def width(token, name_length=9):
    if token == '『莉莉』':
        return name_length
    if token.startswith('@') or token in ('%s', '%d'):
        return 0
    return 1 if ord(token) > 127 else 0.95

def wrap(text, cap=28, budget=3, name_length=9):
    tokens = TOKEN.findall(text)
    flat = text.replace('\n', '')
    tokens = [t for t in tokens if t != '\n']
    if sum((width(t, name_length) for t in tokens)) <= 15:
        return (flat, [])
    boundaries = set()
    p = 0
    for word in jieba.cut(flat, HMM=False):
        p += len(word)
        boundaries.add(p)
    positions, p = ([], 0)
    for token in tokens:
        p += len(token)
        positions.append(p)
    lines, breaks, start = ([], [], 0)
    while start < len(tokens):
        total = 0
        limit = start
        while limit < len(tokens) and total + width(tokens[limit], name_length) <= cap:
            total += width(tokens[limit], name_length)
            limit += 1
        if limit == len(tokens):
            lines.append(''.join(tokens[start:]))
            break
        possible = []
        for end in range(start + 1, limit + 1):
            before = tokens[end - 1]
            after = tokens[end] if end < len(tokens) else ''
            if before in OPEN or after in FORBID_START:
                continue
            if before.startswith('@') or after.startswith('@'):
                continue
            if before in PRIMARY:
                priority = 0
            elif before in SECONDARY:
                priority = 1
            elif before in ('…', '―', '—'):
                if before == after:
                    continue
                tail = ''.join(tokens[end:end + 4])
                priority = 2 if tail.startswith(('但', '可', '而', '不', '我', '你', '他', '她', '这', '那', '只', '所', '因', '于', '要', '就', '也')) else 4
            elif positions[end - 1] in boundaries:
                priority = 3
            else:
                priority = 5
            if sum((width(t, name_length) for t in tokens[start:end])) < 4:
                continue
            possible.append((priority, end))
        assert possible, (text, start, limit)
        priority = min((x[0] for x in possible))
        end = max((e for p, e in possible if p == priority))
        remaining = sum((width(t, name_length) for t in tokens[end:]))
        if len(lines) + 1 + int((remaining + cap - 0.01) // cap) > budget:
            workable = [(p, e) for p, e in possible if len(lines) + 1 + int((sum((width(t, name_length) for t in tokens[e:])) + cap - 0.01) // cap) <= budget]
            if workable:
                priority = min((x[0] for x in workable))
                end = max((e for p, e in workable if p == priority))
        lines.append(''.join(tokens[start:end]))
        breaks.append({'after': positions[end - 1], 'reason': ('period_comma', 'other_punctuation', 'ellipsis_dash_clause', 'word_boundary', 'ellipsis_dash_last_resort', 'character_boundary')[priority]})
        start = end
    target = '\n'.join(lines)
    assert target.replace('\n', '') == flat
    assert all((not line or line[0] not in FORBID_START for line in lines[1:])), target
    return (target, breaks)

def encode(text, mapping):
    return b''.join((bytes.fromhex(mapping[c]['bytes']) if c not in '\r\n' else c.encode() for c in text))

def rebuild_shared(rows, mapping):
    count = 214
    result = bytearray(struct.pack('<4I', count, 2, 0, 2) + bytes(4 * count))
    for row in rows:
        if row['kind'] != 'nameplate':
            continue
        i = row['index']
        start = len(result)
        struct.pack_into('<I', result, 16 + 4 * i, start - (16 + 4 * i))
        blob = encode(row['target_layout'], mapping) + b'\x00'
        integer = start + 8 + len(blob)
        integer = integer + 3 & ~3
        result += struct.pack('<2I', 8, integer - (start + 4)) + blob
        result += bytes(integer - len(result))
        result += struct.pack('<I', row['attribute'])
    return bytes(result)

def main():
    out = WORK / 'build/text'
    out.mkdir(parents=True, exist_ok=True)
    rows = json.loads((REPORT / 'translation-frozen.json').read_text(encoding='utf-8'))
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    overrides = json.loads((WORK / 'wrap_overrides.json').read_text(encoding='utf-8'))
    audits = []
    for row in rows:
        text = row['target_frozen']
        if row['kind'] == 'message' and row['status'] not in ('empty', 'developer_test'):
            layout, breaks = wrap(text)
            if str(row['index']) in overrides:
                layout = overrides[str(row['index'])]
                breaks = [{'reason': 'manually_reviewed_semantic_boundary'}]
            assert len(layout.splitlines()) <= 3, (row['index'], layout)
            for line in layout.splitlines():
                assert sum((width(t) for t in TOKEN.findall(line))) <= 28
            if any((b['reason'] not in ('period_comma', 'other_punctuation') for b in breaks)):
                audits.append({'index': row['index'], 'source': row['source'], 'target': layout, 'breaks': breaks})
        else:
            layout, breaks = (text, [])
        row['target_layout'] = layout
        row['soft_breaks'] = breaks
        assert layout.replace('\n', '') == text.replace('\n', '')
        assert re.findall('『莉莉』|@[^\\s\\u3000]{2,8}|%[sd]', layout) == re.findall('『莉莉』|@[^\\s\\u3000]{2,8}|%[sd]', text)
    messages = [r for r in rows if r['kind'] == 'message']
    segments = [encode(row['target_layout'], mapping) for row in messages]
    old = (WORK / 'members/00506_pct_mess.dat').read_bytes()
    count = struct.unpack_from('<I', old)[0]
    assert count + 1 == len(segments)
    pool = b''.join(segments[:-1])
    ends = []
    total = 0
    for s in segments[:-1]:
        total += len(s)
        ends.append(total)
    result = old[:8] + struct.pack(f'<{count}I', *ends) + pool + b'\x00' * (-len(pool) % 4)
    (out / 'pct_mess.dat').write_bytes(result)
    (out / 'shared.bin').write_bytes(rebuild_shared(rows, mapping))
    (REPORT / 'translation-layout.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (REPORT / 'phrase-wrap-review.json').write_text(json.dumps(audits, ensure_ascii=False, indent=2), encoding='utf-8')
    print('sizes', len(old), len(result), 'shared', (out / 'shared.bin').stat().st_size, 'phrase review', len(audits))
    print('phrase samples', audits[:12])
    print('hard character breaks', [r for r in audits if any((b['reason'] == 'character_boundary' for b in r['breaks']))][:20])
    progress(f'剧情软换行初稿完成：28全角字宽、保守3行预算，姓名按9字上限预留；移除软换行正文逐条一致，另列{len(audits)}条短语/省略号断点待复核。')
if __name__ == '__main__':
    main()

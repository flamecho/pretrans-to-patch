"""Reconstruct the delivered NNN reading view without importing its extractor."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import re
import struct
ROOT = Path(_ptp_config.value('input_a7001ac576'))
TITLE = '[JP]贄の町'
EV = ROOT / '解析报告/证据' / TITLE
WORK = ROOT / _ptp_config.value('input_d9cc6ecd23')
APP = WORK / 'outer' / TITLE
TXT = ROOT / '提取结果' / f'{TITLE}.txt'
NOTES = {'ZOMBILiCA_nie_01Common01.spt': {23}, 'ZOMBILiCA_nie_01Common02.spt': {109, 114}, 'ZOMBILiCA_nie_02MIO.spt': {40, 74, 82, 86, 93}, 'ZOMBILiCA_nie_03ASUKU.spt': {40, 41, 64, 65, 82, 89}, 'ZOMBILiCA_nie_04NARUOMI.spt': {85, 87, 97, 100}, 'ZOMBILiCA_nie_05KOKO.spt': {67, 75, 80, 87}}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(name, lines=False):
    data = (EV / name).read_text(encoding='utf8')
    return [json.loads(s) for s in data.splitlines()] if lines else json.loads(data)

def save(name, value):
    with (EV / name).open('x', encoding='utf8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')

def main():
    names = set()
    for line in (EV / 'auxiliary/spt/namecol.xtx').read_text(encoding='cp932').splitlines():
        if line:
            name, r, g, b = line.rsplit(' ', 3)
            assert all((0 <= int(v) <= 255 for v in [r, g, b]))
            names.add(name)
    order = [v for v in (EV / 'auxiliary/spt/project.xtx').read_text(encoding='cp932').splitlines() if v]
    output, identities, excluded, command_ids, pool_ids, original, sequences = ([], [], [], [], [], {}, [])
    retained = 0
    for stem in order:
        member = stem + '.spt'
        raw = (EV / 'members' / member).read_bytes()
        assert raw == (APP / 'spt' / member).read_bytes()
        data = bytes((255 - v for v in raw))
        original[member] = data
        assert bytes((255 - v for v in data)) == raw
        h = struct.unpack_from('<32I', data)
        assert h[:3] == (32, 1717960705, 1431633921) and data[48:58] == b'SPTHEADER0'
        tables = {}
        for kind, n, base, sig in [('messages', h[4], h[5], 1145307138), ('miscellaneous', h[6], h[7], 1145307137)]:
            block = struct.unpack_from('<4I', data, base * 4 - 16)
            assert block[1:] == (1717960705, 1431633922, sig)
            limit = base * 4 - 16 + block[0] * 4
            cursor = (base + n) * 4
            entries = []
            for i in range(n):
                begin = struct.unpack_from('<I', data, (base + i) * 4)[0] * 4
                assert begin == cursor
                end = data.index(0, begin, limit)
                text = data[begin:end].decode('cp932', 'strict')
                entries.append((begin, end, text))
                pool_ids.append((member, kind, i, begin, end, sha(data[begin:end])))
                cursor = (end + 4) // 4 * 4
            assert cursor == limit
            tables[kind] = entries
        pos, instructions = (128, [])
        while pos < h[9] * 4 - 16:
            count = struct.unpack_from('<I', data, pos)[0]
            assert count >= 3 and pos + count * 4 <= h[9] * 4 - 16
            words = struct.unpack_from('<' + str(count) + 'I', data, pos)
            instructions.append((pos, words))
            command_ids.append((member, pos, words, sha(data[pos:pos + count * 4])))
            pos += count * 4
        assert pos == h[9] * 4 - 16
        label_header = struct.unpack_from('<4I', data, pos)
        assert label_header == (h[8] + 4, 1717960705, 1431633922, 1145307139)
        labels = [struct.unpack_from('<I', data, (h[9] + i) * 4)[0] * 4 for i in range(h[8])]
        label_map = {off: i for i, off in enumerate(labels)}
        assert labels == sorted(set(labels)) and labels[0] == 128
        blocks, public = ({}, [])
        current = None
        for off, words in instructions:
            if off in label_map:
                current = label_map[off]
                assert words[1] == 1717960711 and words[2] in {858980432, 858980433}
                blocks[current] = []
                if words[2] == 858980433:
                    public.append(current)
            assert current is not None
            blocks[current].append((off, words))
        assert len(public) == h[10]
        seen, seen_msgs, msg_seq = (set(), set(), [])

        def walk(root, source_role):
            nonlocal retained
            if root in seen:
                return
            stack = [(root, iter(blocks[root]))]
            seen.add(root)
            while stack:
                label, iterator = stack[-1]
                try:
                    off, words = next(iterator)
                except StopIteration:
                    stack.pop()
                    continue
                if words[1:3] == (1717960706, 1431699465):
                    target = words[3]
                    assert target in blocks and target not in [x[0] for x in stack]
                    if target not in seen:
                        seen.add(target)
                        stack.append((target, iter(blocks[target])))
                elif words[1:3] == (1717960710, 572653569):
                    assert len(words) == 6 and words[5] == 0 and (words[3] not in seen_msgs)
                    index = words[3]
                    seen_msgs.add(index)
                    begin, end, text = tables['messages'][index]
                    identity = (member, 'messages', index, begin, end, off)
                    if label in NOTES.get(member, set()):
                        assert source_role == 'unreferenced_source'
                        excluded.append(identity)
                        continue
                    first, separator, body = text.partition('\r\n')
                    speaker = first if first in names else ''
                    reading = speaker + body.replace('\r\n', '') if speaker and separator else text.replace('\r\n', '')
                    output.append(reading)
                    identities.append(identity)
                    msg_seq.append(index)
                    retained += source_role == 'unreferenced_source'
                elif words[1:3] == (1717960710, 572653574):
                    assert len(words) == words[3] + 9 and words[-1] == 0
                    for index in words[4:4 + words[3]]:
                        begin, end, text = tables['miscellaneous'][index]
                        output.append(text)
                        identities.append((member, 'miscellaneous', index, begin, end, off))
                elif words[1] == 1717960710:
                    assert words[2] not in {572653570, 572653571}
        for root in public:
            walk(root, 'public_call_expansion')
        inactive = sorted(set(blocks) - seen)
        assert NOTES.get(member, set()) <= set(inactive)
        for root in inactive:
            walk(root, 'unreferenced_source')
        assert seen_msgs == set(range(h[4])) and seen == set(blocks)
        sequences.append(dict(member=member, messages=h[4], public_roots=public, retained_roots=inactive, included_message_sequence=msg_seq))
    actual_raw = TXT.read_bytes()
    assert actual_raw[:3] == b'\xef\xbb\xbf' and b'\r' not in actual_raw
    actual = actual_raw.decode('utf-8-sig').split('\n')
    assert actual.pop() == '' and all(actual) and (actual == output)
    records = load('records.jsonl', True)
    assert len(records) == len(identities) == len(set(identities))
    for n, (r, identity) in enumerate(zip(records, identities), 1):
        assert (r['member'], r['pool'], r['index'], r['offset'], r['end'], r['command_offset']) == identity
        source = original[r['member']][r['offset']:r['end']]
        assert source.decode('cp932') == r['source_text'] and sha(source) == r['raw_sha256']
        assert r['reading'] == actual[n - 1] and r['output_line'] == n
    excluded_records = load('excluded_records.json')
    assert [(r['member'], r['pool'], r['index'], r['offset'], r['end'], r['command_offset']) for r in excluded_records] == excluded
    for r in excluded_records:
        source = original[r['member']][r['offset']:r['end']]
        assert source.decode('cp932') == r['source_text'] and sha(source) == r['raw_sha256']
    cmds = load('commands.jsonl', True)
    assert [(r['member'], r['offset'], tuple(r['words']), r['raw_sha256']) for r in cmds] == command_ids
    pool_rows = load('pools.jsonl', True)
    assert [(r['member'], r['pool'], r['index'], r['offset'], r['end'], r['raw_sha256']) for r in pool_rows] == pool_ids
    for item in load('byte_coverage.json'):
        cursor, data = (0, original[item['member']])
        for part in item['regions']:
            assert cursor == part['offset'] and part['length'] > 0
            assert sha(data[cursor:cursor + part['length']]) == part['sha256']
            if part['role'].startswith('auxiliary_u32'):
                header = struct.unpack_from('<4I', data, cursor)
                assert header[0] * 4 == part['length'] and header[1:3] == (1717960705, 1431633922)
            cursor += part['length']
        assert cursor == len(data)
    counter = collections.Counter(''.join(actual))
    assert not any((57344 <= ord(c) <= 63743 or c in '�\x00' for c in counter))
    assert not re.search('[#%\\\\]|\\b(?:goto|gosub)\\b', '\n'.join(actual), re.I)
    character_rows = []

    def cjk(c):
        n = ord(c)
        return 12352 <= n <= 12543 or 13312 <= n <= 19903 or 19968 <= n <= 40959 or (12288 <= n <= 12351) or (65281 <= n <= 65376) or (65504 <= n <= 65518)
    for ch, count in counter.most_common():
        if cjk(ch):
            continue
        index = next((i for i, text in enumerate(actual) if ch in text))
        rec = records[index]
        assert ch in original[rec['member']][rec['offset']:rec['end']].decode('cp932')
        character_rows.append(dict(character=ch, codepoint=f'U+{ord(ch):04X}', count=count, first_line=index + 1, selector=rec['id'], sample=actual[index]))
    anomalies = []
    for r in records:
        for left, right in [('「', '」'), ('『', '』'), ('（', '）'), ('(', ')')]:
            counts = [r['source_text'].count(left), r['source_text'].count(right)]
            if counts[0] != counts[1]:
                anomalies.append(dict(id=r['id'], output_line=r['output_line'], pair=left + right, source_counts=counts, source_text=r['source_text'], raw_sha256=r['raw_sha256']))
    censors = [dict(id=r['id'], output_line=r['output_line'], count=r['source_text'].count('■'), source_text=r['source_text'], raw_sha256=r['raw_sha256']) for r in records if '■' in r['source_text']]
    result = dict(passed=True, output_sha256=sha(actual_raw), matched_rows=len(actual), source_scripts=len(order), source_messages=sum((s['messages'] for s in sequences)), included_messages=sum((r['pool'] == 'messages' for r in records)), included_choices=sum((r['kind'] == 'choice' for r in records)), excluded_messages=len(excluded), unreferenced_narrative_messages=retained, matched_commands=len(command_ids), matched_pool_fields=len(pool_ids), source_bytes=sum((len(b) for b in original.values())), whole_file_partitions=True, raw_xor_roundtrip=True, quote_counts={a: [counter[a], counter[b]] for a, b in [('「', '」'), ('『', '』'), ('（', '）'), ('(', ')')]}, zero_pua=True, zero_replacement=True, adjacent_duplicate_rows=sum((a == b for a, b in zip(actual, actual[1:]))), punctuation_anomaly_fields=len(anomalies), source_black_square_characters=counter['■'], runtime_tested=False, method='independent XOR/address-table reading and iterative source-call reconstruction; no extractor imports')
    for name, value in [('verification.json', result), ('character_audit.json', character_rows), ('source_punctuation_audit.json', anomalies), ('source_black_square_audit.json', censors), ('independent_order.json', sequences)]:
        save(name, value)
    charset = ROOT / '解析报告/allow' / f'{TITLE}.charset'
    with charset.open('x', encoding='utf8', newline='\n') as f:
        f.write('# 已逐项由独立读取的 CP932 来源核对；见 character_audit.json\n')
        for row in character_rows:
            f.write(f"{row['character']}\t{row['count']}\t{row['codepoint']}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

"""Independent word-table and reading reconstruction; no extractor imports."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import re
import struct
ROOT = Path(_ptp_config.value('input_efd7a873aa'))
TITLE = '[JP]薔薇ノ木ニ薔薇ノ花咲ク ファンディスク'
WORK = ROOT / _ptp_config.value('input_eb8d3c354f')
EV = ROOT / '解析报告/证据' / TITLE
TXT = ROOT / '提取结果' / f'{TITLE}.txt'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    order = [s for s in (EV / 'auxiliary/NNNDIR/project.txt').read_text(encoding='cp932').splitlines() if s]
    expected, identities, all_commands, source_cache, pool_rows, source_order = ([], [], [], {}, [], [])
    for stem in order:
        member = stem + '.spt'
        raw = (EV / 'members' / member).read_bytes()
        assert raw == (WORK / 'outer' / TITLE / 'spt' / member).read_bytes()
        data = bytes((255 - x for x in raw))
        assert bytes((255 - x for x in data)) == raw
        source_cache[member] = data
        h = struct.unpack_from('<12I', data)
        assert h[:3] == (16, 1717960705, 1431633921)
        assert data[48:64] == b'SPTHEADER0     \x00'
        pools = {}
        for pool_name, count, base, sig in [('messages', h[4], h[5], 1145307138), ('miscellaneous', h[6], h[7], 1145307137)]:
            words = struct.unpack_from('<4I', data, base * 4 - 16)
            assert words[1:] == (1717960705, 1431633922, sig)
            end_of_table = base * 4 - 16 + 4 * words[0]
            cursor, entries = ((base + count) * 4, [])
            for index in range(count):
                address = struct.unpack_from('<I', data, (base + index) * 4)[0] * 4
                assert address == cursor
                end = data.find(b'\x00', address, end_of_table)
                assert address <= end < end_of_table
                value = data[address:end].decode('cp932', 'strict')
                entries.append((address, end, value))
                pool_rows.append((member, pool_name, index, address, end, sha(data[address:end])))
                cursor = (end + 4) // 4 * 4
            assert cursor == end_of_table
            pools[pool_name] = entries
        label_header = struct.unpack_from('<4I', data, h[9] * 4 - 16)
        assert label_header == (h[8] + 4, 1717960705, 1431633922, 1145307139)
        labels = [struct.unpack_from('<I', data, (h[9] + i) * 4)[0] * 4 for i in range(h[8])]
        assert labels == sorted(set(labels)) and labels[0] == 64
        instructions, pos = ([], 64)
        while pos < h[9] * 4 - 16:
            width = struct.unpack_from('<I', data, pos)[0]
            assert width >= 3 and pos + width * 4 <= h[9] * 4 - 16
            words = struct.unpack_from('<' + str(width) + 'I', data, pos)
            instructions.append((pos, words))
            all_commands.append((member, pos, words, sha(data[pos:pos + width * 4])))
            pos += width * 4
        assert pos == h[9] * 4 - 16
        regions = {label: [(o, w) for o, w in instructions if begin <= o < (labels[label + 1] if label + 1 < len(labels) else pos)] for label, begin in enumerate(labels)}
        selector = [label for label in range(h[10]) if any((w[1:3] == (1717960710, 572653574) for _, w in regions[label]))]
        roots = selector + [label for label in range(h[10]) if label not in selector]
        visited, consumed = (set(), set())
        message_sequence = []
        for root in roots:
            if root in visited:
                continue
            visited.add(root)
            stack = [(root, iter(regions[root]))]
            while stack:
                label, it = stack[-1]
                try:
                    off, w = next(it)
                except StopIteration:
                    stack.pop()
                    continue
                if w[1:3] == (1717960706, 1431699465):
                    target = w[3]
                    assert target not in [x[0] for x in stack]
                    if target not in visited:
                        visited.add(target)
                        stack.append((target, iter(regions[target])))
                elif w[1:3] == (1717960710, 572653569):
                    assert len(w) == 5 and w[3] not in consumed
                    consumed.add(w[3])
                    begin, end, value = pools['messages'][w[3]]
                    lines = value.split('\r\n')
                    assert len(lines) >= 2
                    speaker = lines[0]
                    reading = speaker + ''.join(lines[1:])
                    expected.append(reading)
                    identities.append((member, 'messages', w[3], begin, end, off))
                    message_sequence.append(w[3])
                elif w[1:3] == (1717960710, 572653574):
                    assert len(w) == w[3] + 5 and w[3] == 2 and (w[-1] == 0)
                    assert expected[-1] == '誰の視点でお話を読みますか？'
                    for index in w[4:4 + w[3]]:
                        begin, end, value = pools['miscellaneous'][index]
                        assert value.endswith('の視点で読む')
                        expected.append(value)
                        identities.append((member, 'miscellaneous', index, begin, end, off))
        assert visited == set(regions)
        assert consumed == set(range(h[4]))
        source_order.append(dict(member=member, messages=h[4], miscellaneous=h[6], label_blocks=h[8], reading_roots=roots, message_sequence=message_sequence))
    actual_raw = TXT.read_bytes()
    assert actual_raw.startswith(b'\xef\xbb\xbf') and b'\r' not in actual_raw
    actual = actual_raw.decode('utf-8-sig').split('\n')
    assert actual.pop() == '' and all(actual)
    assert actual == expected
    records = [json.loads(x) for x in (EV / 'records.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(records) == len(identities) == len(set(identities))
    for n, (r, identity) in enumerate(zip(records, identities), 1):
        member, pool, index, begin, end, off = identity
        assert (r['member'], r['pool'], r['index'], r['offset'], r['end'], r['command_offset']) == identity
        assert r['reading'] == actual[n - 1] and r['output_line'] == n
        source = source_cache[member][begin:end]
        assert sha(source) == r['raw_sha256'] and source.decode('cp932') == r['source_text']
    cmdrows = [json.loads(x) for x in (EV / 'commands.jsonl').read_text(encoding='utf8').splitlines()]
    assert [(r['member'], r['offset'], tuple(r['words']), r['raw_sha256']) for r in cmdrows] == all_commands
    ledger = [json.loads(x) for x in (EV / 'pools.jsonl').read_text(encoding='utf8').splitlines()]
    assert [(r['member'], r['pool'], r['index'], r['offset'], r['end'], r['raw_sha256']) for r in ledger] == pool_rows
    for item in json.loads((EV / 'byte_coverage.json').read_text(encoding='utf8')):
        cursor, data = (0, source_cache[item['member']])
        for r in item['regions']:
            assert r['offset'] == cursor and r['length'] > 0
            assert sha(data[cursor:cursor + r['length']]) == r['sha256']
            cursor += r['length']
        assert cursor == len(data)
    counter = collections.Counter(''.join(actual))
    assert not any((57344 <= ord(c) <= 63743 or c in '�\x00' for c in counter))
    assert not re.search('@[A-Za-z_]|\\\\[A-Za-z_]|\\b(?:goto|gosub)\\b', '\n'.join(actual), re.I)
    character_rows = []

    def cjk(c):
        n = ord(c)
        return 12352 <= n <= 12543 or 13312 <= n <= 19903 or 19968 <= n <= 40959 or (12288 <= n <= 12351) or (65281 <= n <= 65376) or (65504 <= n <= 65518)
    for ch, count in counter.most_common():
        if cjk(ch):
            continue
        i = next((i for i, s in enumerate(actual) if ch in s))
        r = records[i]
        assert ch in source_cache[r['member']][r['offset']:r['end']].decode('cp932')
        character_rows.append(dict(character=ch, codepoint=f'U+{ord(ch):04X}', count=count, first_line=i + 1, selector=r['id'], sample=actual[i]))
    anomalies = []
    for r in records:
        for left, right in [('「', '」'), ('『', '』'), ('（', '）')]:
            a, b = (r['source_text'].count(left), r['source_text'].count(right))
            if a != b:
                anomalies.append(dict(id=r['id'], output_line=r['output_line'], pair=left + right, counts=[a, b], source_text=r['source_text'], raw_sha256=r['raw_sha256']))
    result = dict(passed=True, output_sha256=sha(actual_raw), matched_rows=len(actual), source_scripts=len(order), source_messages=sum((r['messages'] for r in source_order)), matched_commands=len(all_commands), matched_pool_fields=len(pool_rows), source_bytes=sum((len(d) for d in source_cache.values())), whole_file_partitions=True, raw_xor_roundtrip=True, quote_counts={a: [counter[a], counter[b]] for a, b in [('「', '」'), ('『', '』'), ('（', '）')]}, zero_pua=True, zero_replacement=True, adjacent_duplicate_rows=sum((a == b for a, b in zip(actual, actual[1:]))), punctuation_anomalies=len(anomalies), runtime_tested=False, method='independent XOR/address-table reader and iterative label-call reconstruction; no extractor imports')
    for filename, value in [('verification.json', result), ('character_audit.json', character_rows), ('source_punctuation_audit.json', anomalies), ('independent_order.json', source_order)]:
        with (EV / filename).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    charset = ROOT / '解析报告/allow' / f'{TITLE}.charset'
    with charset.open('x', encoding='utf8', newline='\n') as f:
        f.write('# 已逐项从独立读取的CP932源字段核对；见 character_audit.json\n')
        for r in character_rows:
            f.write(f"{r['character']}\t{r['count']}\t{r['codepoint']}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

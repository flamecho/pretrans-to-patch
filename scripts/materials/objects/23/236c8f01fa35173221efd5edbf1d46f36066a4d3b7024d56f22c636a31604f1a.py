"""Independent byte-table reconstruction, without importing any extraction code."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import collections
import hashlib
import itertools
import json
import re
import struct
ROOT = Path(_ptp_config.value('input_fefa50fa3a'))
TITLE = '[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版'
WORK = ROOT / _ptp_config.value('input_a2bee98754')
EV = ROOT / '解析报告/证据' / TITLE
TXT = ROOT / '提取结果' / f'{TITLE}.txt'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_raw(path):
    original = path.read_bytes()
    data = bytes((x ^ 255 for x in original))
    assert bytes((x ^ 255 for x in data)) == original
    h = struct.unpack_from('<12I', data)
    assert h[:3] == (32, 1717960705, 1431633921) and data[48:58] == b'SPTHEADER0'
    messages, miscellaneous = ([], [])
    for count, base, target in [(h[4], h[5], messages), (h[6], h[7], miscellaneous)]:
        for index in range(count):
            addr = struct.unpack_from('<I', data, (base + index) * 4)[0] * 4
            end = data.find(b'\x00', addr)
            assert addr >= (base + count) * 4 and end >= addr
            if index:
                assert addr == (target[-1][1] + 4) // 4 * 4
            target.append((addr, end, data[addr:end].decode('cp932', 'strict')))
    commands, pos, stop = ([], 128, h[9] * 4 - 16)
    while pos < stop:
        n, group, op = struct.unpack_from('<3I', data, pos)
        assert n >= 3 and pos + n * 4 <= stop
        commands.append((pos, struct.unpack_from('<' + str(n) + 'I', data, pos)))
        pos += n * 4
    assert pos == stop
    assert struct.unpack_from('<4I', data, stop) == (h[8] + 4, 1717960705, 1431633922, 1145307139)
    addresses = [struct.unpack_from('<I', data, h[9] * 4 + i * 4)[0] * 4 for i in range(h[8])]
    starts = [i for i, (_, w) in enumerate(commands) if w[1] == 1717960711 and w[2] in (858980432, 858980433)]
    assert {commands[i][0] for i in starts} == set(addresses)
    blocks = {}
    for n, i in enumerate(starts):
        label = addresses.index(commands[i][0])
        end = starts[n + 1] if n + 1 < len(starts) else len(commands)
        blocks[label] = commands[i:end]
    roots = [addresses.index(commands[i][0]) for i in starts if commands[i][1][2] == 858980433]
    assert len(roots) == h[10]
    return (data, messages, miscellaneous, commands, blocks, roots)

def main():
    source_manifest = json.loads((EV / 'source_manifest.json').read_text(encoding='utf8'))
    order = [x for x in (EV / 'auxiliary/spt/project.xtx').read_text(encoding='cp932').splitlines() if x]
    assert set(order) == {p.stem for p in (EV / 'members').glob('*.spt')}
    expected, identities, excluded, data_cache, all_commands = ([], [], [], {}, [])
    source_usage = {}
    for stem in order:
        member = stem + '.spt'
        original = (EV / 'members' / member).read_bytes()
        live = (WORK / 'install/app/spt' / member).read_bytes()
        assert original == live
        data, messages, misc, commands, blocks, roots = read_raw(EV / 'members' / member)
        data_cache[member] = data
        source = next((r for r in source_manifest if r['member'] == member))
        assert source['sha256'] == sha(original) and source['decoded_sha256'] == sha(data)
        assert source['messages'] == len(messages) and source['miscellaneous'] == len(misc)
        all_commands.extend(((member, off, w, sha(data[off:off + len(w) * 4])) for off, w in commands))
        visited, consumed = (set(), set())
        for root in roots:
            if root in visited:
                continue
            visited.add(root)
            stack = [(root, iter(blocks[root]))]
            while stack:
                label, iterator = stack[-1]
                try:
                    off, w = next(iterator)
                except StopIteration:
                    stack.pop()
                    continue
                if w[1:3] == (1717960706, 1431699465):
                    target = w[3]
                    assert target not in [x[0] for x in stack]
                    if target not in visited:
                        visited.add(target)
                        stack.append((target, iter(blocks[target])))
                elif w[1:3] == (1717960710, 572653569):
                    index = w[3]
                    assert len(w) == 6 and index not in consumed
                    consumed.add(index)
                    start, end, text = messages[index]
                    speaker, rest = text.split('\r\n', 1)
                    assert rest.endswith('\r\n')
                    result = (speaker if speaker.strip() else '') + rest.replace('\r\n', '')
                    identity = (member, 'message', index, start, end, off)
                    if stem == 'ed' or (stem == 'op' and index == 818):
                        excluded.append(identity)
                    else:
                        expected.append(result)
                        identities.append(identity)
                elif w[1:3] == (1717960710, 572653574):
                    assert len(w) == w[3] + 10 and w[-1] == 0 and all((x == 0 for x in w[4 + w[3]:]))
                    for index in w[4:4 + w[3]]:
                        start, end, text = misc[index]
                        identity = (member, 'miscellaneous', index, start, end, off)
                        if stem == 'op':
                            excluded.append(identity)
                        else:
                            expected.append(text)
                            identities.append(identity)
        assert consumed == set(range(len(messages)))
        source_usage[member] = dict(messages=len(consumed), visited_blocks=len(visited))
    raw = TXT.read_bytes()
    assert raw.startswith(b'\xef\xbb\xbf') and b'\r' not in raw
    actual = raw.decode('utf-8-sig').split('\n')
    assert actual.pop() == '' and all(actual)
    assert actual == expected
    records = [json.loads(x) for x in (EV / 'records.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(records) == len(identities) == len(set(identities))
    for number, (rec, identity) in enumerate(zip(records, identities), 1):
        member, pool, index, start, end, off = identity
        assert (rec['member'], rec['pool'], rec['pool_index'], rec['offset'], rec['end'], rec['command_offset']) == identity
        assert rec['output_line'] == number and rec['reading'] == actual[number - 1]
        assert sha(data_cache[member][start:end]) == rec['raw_sha256']
    retained_exclusions = json.loads((EV / 'excluded_records.json').read_text(encoding='utf8'))
    assert [(r['member'], r['pool'], r['pool_index'], r['offset'], r['end'], r['command_offset']) for r in retained_exclusions] == excluded
    command_rows = [json.loads(x) for x in (EV / 'commands.jsonl').read_text(encoding='utf8').splitlines()]
    assert [(r['member'], r['offset'], tuple(r['words']), r['raw_sha256']) for r in command_rows] == all_commands
    for part in json.loads((EV / 'byte_coverage.json').read_text(encoding='utf8')):
        pos, data = (0, data_cache[part['member']])
        for r in part['regions']:
            assert r['offset'] == pos and r['length'] > 0
            assert sha(data[pos:pos + r['length']]) == r['sha256']
            pos += r['length']
        assert pos == len(data)
    counter = collections.Counter(''.join(actual))
    assert not any((57344 <= ord(c) <= 63743 or c in '�\x00' for c in counter))
    assert not re.search('@[A-Za-z_]|\\\\[A-Za-z_]|\\b(?:goto|gosub)\\b', '\n'.join(actual), re.I)

    def cjk(c):
        n = ord(c)
        return 12352 <= n <= 12543 or 13312 <= n <= 19903 or 19968 <= n <= 40959 or (12288 <= n <= 12351) or (65281 <= n <= 65376) or (65504 <= n <= 65518)
    characters = []
    for ch, count in counter.most_common():
        if cjk(ch):
            continue
        i = next((i for i, row in enumerate(actual) if ch in row))
        member, pool, index, start, end, off = identities[i]
        assert ch in data_cache[member][start:end].decode('cp932')
        characters.append(dict(character=ch, codepoint=f'U+{ord(ch):04X}', count=count, first_line=i + 1, selector=records[i]['id'], sample=actual[i]))
    result = dict(passed=True, source_files=len(order), source_messages=sum((v['messages'] for v in source_usage.values())), matched_output_rows=len(actual), matched_commands=len(all_commands), excluded_visible_records=len(excluded), output_sha256=sha(raw), independent_reader='separate XOR/word-table reader and iterative local-call expansion; no extraction imports', raw_roundtrip=True, whole_file_byte_partitions=True, quote_counts={a: [counter[a], counter[b]] for a, b in [('「', '」'), ('『', '』'), ('（', '）')]}, adjacent_duplicates=sum((a == b for a, b in zip(actual, actual[1:]))), zero_pua=True, zero_replacement=True, runtime_tested=False, source_usage=source_usage)
    for filename, value in [('verification.json', result), ('character_audit.json', characters)]:
        with (EV / filename).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    charset = ROOT / '解析报告/allow' / f'{TITLE}.charset'
    with charset.open('x', encoding='utf8', newline='\n') as f:
        f.write('# 已逐项从独立读取的CP932源字段核对；证据见 character_audit.json\n')
        for r in characters:
            f.write(f"{r['character']}\t{r['count']}\t{r['codepoint']}\n")
    print(json.dumps({k: v for k, v in result.items() if k != 'source_usage'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

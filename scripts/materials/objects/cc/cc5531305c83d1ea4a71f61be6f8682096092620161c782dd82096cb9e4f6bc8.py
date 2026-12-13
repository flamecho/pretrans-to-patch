"""Reconstruct every reading row from separately GARbro-decoded original bytes.

Does not import the extractor/message parser or use stored reading/body fields
to build expected output. Includes all loaded sources and the one debug exclusion.
"""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import collections
import hashlib
import itertools
import json
import re
import xml.etree.ElementTree as ET

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--evidence', type=Path, required=True)
    ap.add_argument('--text', type=Path, required=True)
    args = ap.parse_args()
    ev = args.evidence
    independent = args.work / 'independent_garbro'
    records = [json.loads(s) for s in (ev / 'records.jsonl').read_text(encoding='utf8').splitlines()]
    manifest = json.loads((independent / 'independent_manifest.json').read_text(encoding='utf8'))
    for entry in manifest:
        is_settings = entry['selector'] == 'System.bin/Settings.xml'
        source = independent / ('Settings.xml' if is_settings else entry['selector'])
        data = source.read_bytes()
        assert len(data) == entry['bytes'] and sha(data) == entry['sha256']
        target = ev / 'active_settings.xml' if is_settings else ev / 'members' / entry['selector']
        assert data == target.read_bytes(), entry['selector']
    config = (independent / 'Settings.xml').read_text(encoding='utf8')
    root = ET.fromstring('<root>' + re.sub('^<\\?xml[^>]*\\?>', '', config) + '</root>')
    scenarios = [e.text.replace('\\', '/') for e in root.findall('./script/scenario')]
    mark = root.find('./name').attrib['mark']
    names = json.loads((ev / 'names.json').read_text(encoding='utf8'))
    aliases = names['aliases']
    plates = {e.attrib['name']: e.attrib['file'] for e in root.findall('./name/plate')}
    assert aliases == _ptp_config.value('text_mapping_9cc64b1efa')
    for original, visible in aliases.items():
        assert plates[original].casefold() == plates[visible].casefold()
    expected, selectors, excluded, source_roles = ([], [], [], [])
    source_data = {}
    for scenario in scenarios:
        folder, member = scenario.split('/', 1)
        assert folder == 'Script'
        data = (independent / 'install_update11/Script.bin' / member).read_bytes()
        source_data[member] = data
        offset, token = (0, [])

        def flush():
            if not token:
                return
            content = [t[2].lstrip(' \t') for t in token]
            name = voice = None
            if content[0].startswith(mark):
                fields = content.pop(0)[len(mark):].split(',', 1)
                name = fields[0].strip(' \t')
                voice = fields[1].strip(' \t') if len(fields) == 2 else None
            assert content and (not any((s.startswith(mark) for s in content)))
            body = ''.join(content).replace('＠', '')
            start, end = (token[0][0], token[-1][0] + len(token[-1][1]))
            if member == 'debug.txt':
                assert body == 'デバッグモード' and name is None
                excluded.append((member, start, end - start, sha(data[start:end])))
            else:
                expected.append((aliases.get(name, name) or '') + body)
                selectors.append((member, start, end - start, name, voice))
            token.clear()
        for number, raw in enumerate(data.splitlines(keepends=True), 1):
            text = raw.decode('cp932', 'strict').removesuffix('\n').removesuffix('\r')
            t = text.lstrip(' \t')
            if not t:
                role = 'blank'
                flush()
            elif t.startswith(('//', '#')):
                role = 'comment'
                assert not token
            elif t.startswith('@'):
                role = 'macro_call'
                assert not token
            elif re.match('[A-Za-z_:]', t):
                assert not token
                identifier = re.match('[A-Za-z_][A-Za-z_0-9]*', t)
                assert identifier
                tail = t[identifier.end():].lstrip()
                role = 'assignment' if re.match('(?:\\([^\\r\\n]*\\))?\\s*=', tail) else 'command'
            else:
                role = 'speaker' if t.startswith(mark) else 'body'
                token.append((offset, raw, text))
            source_roles.append((member, number, offset, len(raw), sha(raw), role))
            offset += len(raw)
        flush()
        assert offset == len(data)
    output = args.text.read_bytes()
    assert output.startswith(b'\xef\xbb\xbf') and b'\r' not in output
    actual = output.decode('utf-8-sig').split('\n')
    assert actual.pop() == '' and all(actual)
    assert actual == expected
    assert len(selectors) == len(records) == len(set(((m, o) for m, o, _, _, _ in selectors)))
    for number, (selector, rec) in enumerate(zip(selectors, records), 1):
        assert (rec['source_member'], rec['offset'], rec['length'], rec['speaker_key'], rec['voice_key']) == selector
        member, off, length, name, voice = selector
        assert sha(source_data[member][off:off + length]) == rec['raw_sha256']
        assert rec['output_line'] == number and rec['reading'] == actual[number - 1]
    ledger = [json.loads(s) for s in (ev / 'source_lines.jsonl').read_text(encoding='utf8').splitlines()]
    assert [(r['member'], r['line'], r['offset'], r['length'], r['raw_sha256'], r['role']) for r in ledger] == source_roles
    for member, items in itertools.groupby(ledger, key=lambda x: x['member']):
        cursor = 0
        for item in items:
            assert item['offset'] == cursor
            cursor += item['length']
        assert cursor == len(source_data[member])
    retained = json.loads((ev / 'excluded_metadata.json').read_text(encoding='utf8'))
    debug = [r for r in retained if r['role'] == 'debug_message']
    assert [(r['source_member'], r['offset'], r['length'], r['raw_sha256']) for r in debug] == excluded
    assert len(debug) == 1
    counter = collections.Counter(''.join(actual))
    assert not any((57344 <= ord(c) <= 63743 or c in '�\x00' for c in counter))
    assert counter['＠'] == counter['○'] == 0
    assert not re.search('@[A-Za-z_]|(?:system|cg|voice)[\\\\/]|\\b(?:goto|gosub)\\b', '\n'.join(actual), re.I)
    quote_balance = {a: [counter[a], counter[b]] for a, b in [('「', '」'), ('『', '』'), ('（', '）')]}
    assert all((a == b for a, b in quote_balance.values()))
    charrows = []

    def cjk(c):
        n = ord(c)
        return 12352 <= n <= 12543 or 13312 <= n <= 19903 or 19968 <= n <= 40959 or (12288 <= n <= 12351) or (65281 <= n <= 65376) or (65504 <= n <= 65518)
    for ch, count in counter.most_common():
        if cjk(ch):
            continue
        line = next((i for i, s in enumerate(actual) if ch in s))
        member, off, length, name, voice = selectors[line]
        original = source_data[member][off:off + length].decode('cp932')
        assert ch in original or (name in aliases and ch in aliases[name])
        charrows.append(dict(character=ch, codepoint=f'U+{ord(ch):04X}', count=count, first_line=line + 1, source_selector=records[line]['id'], sample=actual[line]))
    changed = []
    for scenario in scenarios:
        member = scenario.split('/', 1)[1]
        a = (independent / 'install_base/Script.bin' / member).read_bytes()
        b = source_data[member]
        if a != b:
            changed.append(member)
    assert set(changed) == {r['member'] for r in json.loads((ev / 'version_diff.json').read_text(encoding='utf8'))}
    version_messages = json.loads((ev / 'version_message_diff.json').read_text(encoding='utf8'))
    assert len(version_messages) == 1 and version_messages[0]['member'] == '生田青年.txt'
    result = dict(passed=True, reading_sha256=sha(output), matched_members=len(manifest), matched_output_rows=len(actual), full_line_ledger=len(ledger), classified_loaded_sources=len(scenarios), excluded_debug_messages=len(debug), quote_balance=quote_balance, zero_pua=True, zero_replacement=True, zero_unresolved_text_macros=True, adjacent_duplicate_rows=sum((a == b for a, b in zip(actual, actual[1:]))), independent_decoder='GARbro DXA + separate reconstruction without extraction imports', runtime_tested=False, image_text_transcribed=False)
    for filename, value in [('character_audit.json', charrows), ('verification.json', result)]:
        with (ev / filename).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    charset = ev.parent.parent / 'allow' / f'{args.text.stem}.charset'
    with charset.open('x', encoding='utf8', newline='\n') as f:
        f.write('# 原文字符均已从独立解包的CP932消息核对；见本作 character_audit.json\n')
        for r in charrows:
            f.write(f"{r['character']}\t{r['count']}\t{r['codepoint']}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

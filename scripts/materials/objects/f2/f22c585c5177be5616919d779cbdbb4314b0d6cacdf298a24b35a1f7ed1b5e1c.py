"""Inspect current NNN declarations, local-call coverage and source partitions."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import struct
import sys
SKILL = Path(_ptp_config.value('input_80d2868a2b'))
sys.path.insert(0, str(SKILL / 'scripts/extraction'))
from _lib.system_nnn import read_script
WORK = Path(_ptp_config.value('input_372f436ca5'))
APP = WORK / 'install/app'

def structure(script):
    declarations = [(i, c) for i, c in enumerate(script.commands) if c.words[1] == 1717960711 and c.words[2] in {858980432, 858980433}]
    labels = struct.unpack_from('<' + str(script.header[8]) + 'I', script.data, script.header[9] * 4)
    assert set((x * 4 for x in labels)) == {c.offset for _, c in declarations}
    assert len(set(labels)) == len(labels) == len(declarations)
    address_to_label = {v * 4: i for i, v in enumerate(labels)}
    blocks = {}
    for k, (start, declaration) in enumerate(declarations):
        end = declarations[k + 1][0] if k + 1 < len(declarations) else len(script.commands)
        label = address_to_label[declaration.offset]
        blocks[label] = dict(label=label, offset=declaration.offset, name=script.strings[declaration.words[4]].text, public=declaration.words[2] == 858980433, commands=script.commands[start:end])
    return blocks

def main():
    summaries = []
    for path in sorted((APP / 'spt').glob('*.spt')):
        script = read_script(path)
        blocks = structure(script)
        visited, message_refs, choice_refs, cycles, calls = (set(), [], [], [], [])

        def visit(label, stack=()):
            if label in stack:
                cycles.append(stack + (label,))
                return
            if label in visited:
                return
            visited.add(label)
            for command in blocks[label]['commands']:
                w = command.words
                if w[1:3] == (1717960706, 1431699465):
                    assert len(w) == 5 and w[3] in blocks
                    calls.append(dict(offset=command.offset, source=label, target=w[3], numeric=w[4]))
                    visit(w[3], stack + (label,))
                elif w[1:3] == (1717960710, 572653569):
                    assert len(w) == 6 and w[3] < len(script.messages)
                    message_refs.append(w[3])
                elif w[1:3] == (1717960710, 572653574):
                    choice_refs.append(command.offset)
        for label, block in blocks.items():
            if block['public']:
                visit(label)
        missed = [dict(label=b['label'], name=b['name'], messages=[c.words[3] for c in b['commands'] if c.words[1:3] == (1717960710, 572653569)]) for label, b in blocks.items() if label not in visited]
        summary = dict(file=path.name, bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), header=script.header, declarations=len(blocks), public=sum((b['public'] for b in blocks.values())), calls=len(calls), cycles=cycles, not_visited=missed, messages=len(script.messages), visited_messages=len(message_refs), unique_visited_messages=len(set(message_refs)), missing_messages=sorted(set(range(len(script.messages))) - set(message_refs)), message_order_is_pool_order=message_refs == list(range(len(script.messages))), choices=choice_refs, first_message_ids=message_refs[:10], calls_manifest=calls)
        summaries.append(summary)
        print(json.dumps({k: v for k, v in summary.items() if k != 'calls_manifest'}, ensure_ascii=False))
    (WORK / 'call_analysis.json').write_text(json.dumps(summaries, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
if __name__ == '__main__':
    main()

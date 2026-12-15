"""Audit decoded RealLive JSONL events and locate text before local jumps to choices."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import struct


def read_events(stream):
    for number, line in enumerate(stream, 1):
        try:
            event = json.loads(line)
            scene, offset = event['scene'], event['offset']
            if type(scene) is not int or not 0 <= scene < 10000 or type(offset) is not int or offset < 0:
                raise ValueError('invalid scene or offset')
            raw = bytes.fromhex(event['raw'])
            kind = event['kind']
            if not raw or not isinstance(kind, str) or not kind:
                raise ValueError('missing bytes or event kind')
            opcode = None
            if raw.startswith(b'#'):
                if len(raw) < 8:
                    raise ValueError('truncated command')
                opcode = struct.unpack_from('<BBH2xB', raw, 1)
                if 'opcode' in event and event['opcode'] != list(opcode):
                    raise ValueError('opcode disagrees with raw bytes')
            if kind in ('func', 'select', 'goto') and opcode is None:
                raise ValueError('command marker missing')
            if kind == 'select' and opcode[:2] != (0, 2):
                raise ValueError('unsupported choice module')
            if kind in ('entry', 'meta') and (len(raw) != 3 or raw[0] not in (b'@!' if kind == 'entry' else b'\n')):
                raise ValueError('invalid metadata')
            yield scene, offset, kind, raw, opcode, event.get('role')
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f'line {number}: {error}') from error


def audit(stream, members=None):
    seen = set()
    counts = Counter()
    candidates = []
    for scene, events in groupby(read_events(stream), key=lambda event: event[0]):
        if scene in seen:
            raise ValueError(f'scene {scene} appears in separate blocks')
        seen.add(scene)
        digest = sha256()
        position = 0
        starts = {}
        kinds = []
        jumps = []
        pending = None
        for _, offset, kind, raw, opcode, role in events:
            if offset != position:
                raise ValueError(f'scene {scene}: expected offset {position}, got {offset}')
            position += len(raw)
            digest.update(raw)
            starts[offset] = len(kinds)
            kinds.append(kind)
            counts['elements'] += 1
            if kind == 'text' and role != 'terminal' and pending is None:
                pending = offset
            if kind == 'select' or opcode in ((0, 3, 17, 0), (0, 3, 210, 0), (0, 3, 151, 0)):
                pending = None
            if opcode == (0, 1, 0, 0):
                if len(raw) != 12 or kind != 'goto':
                    raise ValueError(f'scene {scene} at {offset}: invalid direct goto')
                jumps.append((offset, pending, int.from_bytes(raw[8:], 'little')))
                pending = None
        if members is not None:
            member = members.get(str(scene))
            if not member or member['size'] != position or member['code_sha256'] != digest.hexdigest():
                raise ValueError(f'scene {scene}: missing member, wrong size or digest')
        counts['bytes'] += position
        counts['direct_gotos'] += len(jumps)
        for offset, first_text, target in jumps:
            if target not in starts:
                raise ValueError(f'scene {scene} at {offset}: target {target} is not an element start')
            if first_text is None:
                continue
            index = starts[target]
            while index < len(kinds) and kinds[index] in ('meta', 'entry'):
                index += 1
            if index < len(kinds) and kinds[index] == 'select':
                candidates.append(dict(scene=scene, first_text=first_text, goto=offset, target=target))
    if not seen or members is not None and set(members) != set(map(str, seen)):
        raise ValueError('empty ledger or member set mismatch')
    return dict(scenes=len(seen), **counts, checked_manifest=members is not None, choice_jumps=candidates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('events', type=Path, help='complete per-scene JSONL ledger in decoded byte order')
    parser.add_argument('--manifest', type=Path, help='JSON containing members keyed by scene with size and code_sha256')
    args = parser.parse_args()
    try:
        members = None
        if args.manifest:
            members = json.loads(args.manifest.read_text(encoding='utf-8-sig'))['members']
            if not isinstance(members, dict) or not all(isinstance(member, dict) for member in members.values()):
                raise ValueError('invalid members table')
        with args.events.open(encoding='utf-8-sig') as stream:
            print(json.dumps(audit(stream, members), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()

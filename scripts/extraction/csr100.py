"""Inspect known AdvRun CSR1.00 events and validate local label targets."""
import argparse
import json
import re
import struct
from pathlib import Path

EVENT = re.compile(rb'\x06\x00(?P<role>.)(?:\x01\x1e(?P<voice>.{4}))?\x06(?P<mode>[\x01\x03])(?P<body>[^\0]+)\0|\x04\x10(?P<prompt>[^\0]+)\0|\x04\x11\x00(?P<choice>[^\0]+)\0(?P<target>.{4})', re.S)
TEMPLATE = {'names': {'0': '', '90': '主人公'}, 'indent': True, 'standalone': {}}


def parse(raw, config):
    if len(raw) < 12 or raw[:8] != b'CSR1.00\0':
        raise ValueError('CSR1.00 header required')
    code = struct.unpack_from('<I', raw, 8)[0]
    if not 12 <= code <= len(raw) or (code - 12) % 8:
        raise ValueError('Invalid label table size')
    labels = {}
    for label, offset in struct.iter_unpack('<II', raw[12:code]):
        pos = code + offset
        if label in labels or raw[pos:pos+6] != b'\x06\x02' + struct.pack('<I', label):
            raise ValueError('Invalid or duplicate label')
        labels[label] = pos
    events = []
    for match in EVENT.finditer(raw, code):
        kind = next(key for key in ('body', 'prompt', 'choice') if match[key])
        text = match[kind].decode('utf8')
        role = match['role'][0] if match['role'] else None
        target = int.from_bytes(match['target'], 'little') if match['target'] else None
        if target is not None and target not in labels:
            raise ValueError('Unknown choice target')
        events.append(dict(kind=kind, offset=match.start(), field=match.start(kind), end=match.end(),
                           role=role, speaker=config['names'].get(str(role)), target=target,
                           voice=int.from_bytes(match['voice'], 'little') if match['voice'] else None,
                           mode=match['mode'][0] if match['mode'] else None, raw=text,
                           text=re.sub('\x01　?' if config['indent'] else '\x01', '', text)))
    for key, role in config.get('standalone', {}).items():
        pos = int(key)
        if not code <= pos < len(raw) or raw[pos:pos+2] not in (b'\x06\x01', b'\x06\x03'):
            raise ValueError('Invalid standalone offset')
        end = raw.index(0, pos+2)
        if end == pos+2 or any(item['offset'] <= end and item['end'] > pos for item in events):
            raise ValueError('Empty or overlapping standalone field')
        previous = max((item for item in events if item['end'] <= pos and item['kind'] == 'body'),
                       key=lambda item: item['end'], default=None)
        if previous is None or previous['role'] != role or str(role) not in config['names']:
            raise ValueError('Unconfirmed standalone role')
        text = raw[pos+2:end].decode('utf8')
        events.append(dict(kind='body', offset=pos, field=pos+2, end=end+1, inherited=True,
                           role=role, speaker=config['names'][str(role)], target=None, voice=None,
                           mode=raw[pos+1], raw=text, text=re.sub('\x01　?' if config['indent'] else '\x01', '', text)))
    events.sort(key=lambda item: item['offset'])
    residue = bytearray(raw)
    for item in events:
        residue[item['offset']:item['end']] = bytes(item['end']-item['offset'])
    suspect = [match.start() for match in re.finditer(rb'\x06[\x01\x03][^\0]+\0', residue, re.S)
               if match.start() >= code and re.search(rb'[\xe3-\xef][\x80-\xbf]{2}', match[0])]
    return dict(labels=labels, events=events, review_offsets=suspect)


def self_test():
    label = struct.pack('<I', 7)
    sample = (b'CSR1.00\0' + struct.pack('<III', 20, 7, 0) + b'\x06\x02' + label
              + b'\x06\x00Z\x01\x1e' + label + b'\x06\x03' + '甲\x01　乙\x01丙'.encode()
              + b'\0\x06\0\0\x06\x01A\0\x04\x10Q\0\x04\x11\0B\0' + label + b'\x04\x12')
    events = parse(sample, TEMPLATE)['events']
    if [item['text'] for item in events] != ['甲乙丙', 'A', 'Q', 'B'] or events[0]['voice'] != 7:
        raise ValueError('Event mismatch')
    for broken in (sample[:11], sample[:16] + label + sample[20:], sample[:-6] + bytes(4) + sample[-2:]):
        try:
            parse(broken, TEMPLATE)
        except ValueError:
            continue
        raise ValueError('Accepted invalid fixture')
    extra = sample + b'\x06\x03' + '試\x01験'.encode() + b'\0'
    if parse(extra, TEMPLATE)['review_offsets'] != [len(sample)]:
        raise ValueError('Missed standalone candidate')
    config = dict(TEMPLATE, standalone={str(len(sample)): 0})
    result = parse(extra, config)
    if result['review_offsets'] or result['events'][-1]['text'] != '試験':
        raise ValueError('Standalone text mismatch')
    for offset, role in [(len(sample), 90), (len(sample)+1, 0), (events[1]['field']-2, 0)]:
        try:
            parse(extra, dict(TEMPLATE, standalone={str(offset): role}))
        except ValueError:
            continue
        raise ValueError('Accepted invalid standalone event')
    print('PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--self-test', action='store_true', help='Run synthetic events and malformed labels')
    mode.add_argument('--template', action='store_true', help='Print example JSON speaker configuration')
    mode.add_argument('--input', type=Path, help='Read one CSR and emit JSON to stdout')
    parser.add_argument('--config', type=Path, help='Per-file JSON: names, indent, standalone (confirmed decimal offset to preceding role). Inspect review_offsets before export.')
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.template:
        print(json.dumps(TEMPLATE, ensure_ascii=False))
    else:
        config = json.loads(args.config.read_bytes()) if args.config else {'names': {}, 'indent': True}
        print(json.dumps(parse(args.input.read_bytes(), config), ensure_ascii=False))

"""Read-only SaiSys M-number dialect probe. Python 3.10+, standard library."""
import argparse
import collections
import json
import re
import struct
from pathlib import Path


def kago_line(name, body):
    if not name:
        return body.replace('\r', '')
    if not name.endswith('\r') or name.count('\r') != 1 or body.count('\r') != body.count('\r　'):
        raise ValueError('Unexpected name or continuation layout')
    return (name[:-1] if name.strip() else '') + body.replace('\r　', '')


def inspect_kago(words, pool):
    stats = collections.Counter()
    labels = set()
    names = set()
    group_size = None
    for pos in range(8, len(words)-1):
        if words[pos+1] != 0x8000000c:
            continue
        opcode = words[pos]
        if opcode == 0xa9fa:
            owner, zero, height, first, second, mode, label = words[pos-7:pos]
            name = pool[owner] if owner else ''
            body = pool[first]
            if zero or mode != 17 or body != pool[second] or first == second:
                raise ValueError(f'Invalid message pair at {pos}')
            if not re.fullmatch(r'M[0-9]+', pool[label]) or pool[label] in labels:
                raise ValueError(f'Invalid M identifier at {pos}')
            if height != 1 + bool(owner) + body.count('\r') or not kago_line(name, body).strip():
                raise ValueError(f'Invalid layout at {pos}')
            labels.add(pool[label])
            stats['messages'] += 1
            stats['breaks'] += body.count('\r')
            if name.strip():
                names.add(name[:-1])
                stats['named'] += 1
            elif owner:
                stats['blank_names'] += 1
        elif opcode == 0xabe0:
            if group_size:
                raise ValueError(f'Unclosed story choices at {pos}')
            group_size = 0
        elif opcode == 0xabee and pool.get(words[pos-8], '').startswith('LSTORY'):
            if group_size is None or words[pos-1] != 1 or not pool[words[pos-2]].strip():
                raise ValueError(f'Invalid choice at {pos}')
            group_size += 1
            stats['choices'] += 1
        elif opcode == 0xac18:
            if group_size:
                stats['groups'] += 1
            group_size = None
    if group_size or not labels:
        raise ValueError('Unclosed choices or unsupported script')
    return dict(stats, names=len(names))


def kago_routes(words, pool):
    routes = {}
    current = None
    for pos in range(1, len(words)):
        if words[pos] == 0x80070007:
            label = pool.get(words[pos-1], '')
            if re.fullmatch(r'LSTORY[0-9]+', label):
                if label in routes:
                    raise ValueError(f'Duplicate story label at {pos}')
                current = label
                routes[label] = 0
        if words[pos] == 0x8000000c and words[pos-1] == 0xa9fa:
            if current is None:
                raise ValueError(f'Message before story registration at {pos}')
            routes[current] += 1
    if not routes or not all(routes.values()):
        raise ValueError('Missing or empty story registration')
    return routes


def inspect_special(words, pool):
    result = inspect_kago(words, pool)
    routes = kago_routes(words, pool)
    if list(routes) != ['LSTORY01', 'LSTORY02', 'LSTORY03'] or result.get('choices', 0):
        raise ValueError('Unexpected kagoSP route or choice layout')
    if sum(routes.values()) != result['messages']:
        raise ValueError('Inconsistent message totals')
    return dict(result, routes=routes, choices=0)


def inspect(words, pool):
    counts = collections.Counter()
    names = set()
    for pos, word in enumerate(words):
        if pos < 8 or pos + 1 >= len(words) or words[pos+1] != 0x8000000c:
            continue
        if word == 0xaa2b and words[pos-2] == 17:
            name = pool[words[pos-7]] if words[pos-7] else ''
            first, second = (pool[key] for key in words[pos-4:pos-2])
            if first != second or not re.fullmatch(r'M[0-9]+', pool[words[pos-1]]):
                raise ValueError(f'Unexpected pair at word {pos}')
            if words[pos-5] != 1 + first.count('\r') + bool(name) or (name and not name.endswith('\r')):
                raise ValueError(f'Unexpected layout at word {pos}')
            counts['messages'] += 1
            if name:
                counts['named'] += 1
                names.add(name[:-1])
        elif word == 0xac1f and re.fullmatch(r'LSTORY[0-9]+(?:_[0-9]+)?', pool.get(words[pos-8], '')):
            counts['choices'] += 1
            counts['ascii_choices'] += pool[words[pos-2]].isascii()
    return dict(counts, names=len(names))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script', type=Path, nargs='?', help='SCRIPT folder with Code.ssb and Data.ssb')
    parser.add_argument('--self-test', action='store_true', help='Use synthetic records only')
    parser.add_argument('--dialect', choices=('aa2b', 'kago', 'kagosp'), default='aa2b',
                        help='kago probes A9FA messages, kagosp also checks the three story registrations')
    args = parser.parse_args()
    if args.self_test:
        pool = {1:'甲\r', 2:'あ\rい', 3:'あ\rい', 4:'M1', 5:'LSTORY1_01', 6:'OK'}
        words = [0,1,0,3,2,3,17,4,0xaa2b,0x8000000c,5,0,0,0,0,0,6,1,0xac1f,0x8000000c]
        result = inspect(words, pool)
        if result != dict(messages=1, named=1, choices=1, ascii_choices=1, names=1):
            raise ValueError(result)
        pool = {1:'甲・乙\r', 2:'A B\rい', 3:'A B\rい', 4:'M8', 5:'LSTORY01',
                6:'甲', 7:'M21', 8:'SYSTEM'}
        words = [0,1,0,3,2,3,17,4,0xaa2b,0x8000000c,
                 0,0,0,2,2,3,17,7,0xaa2b,0x8000000c,
                 5,0,0,0,0,0,6,1,0xac1f,0x8000000c,
                 8,0,0,0,0,0,6,1,0xac1f,0x8000000c]
        special = inspect(words, pool)
        if special != dict(messages=2, named=1, choices=1, ascii_choices=0, names=1):
            raise ValueError(special)
        pool = {1:'　\r', 2:'「甲\r　乙」', 3:'「甲\r　乙」', 4:'M7', 5:'LSTORY01_LOOP_02', 6:' OK'}
        words = [0,1,0,3,2,3,17,4,0xa9fa,0x8000000c,0xabe0,0x8000000c,
                 5,0,0,0,0,0,6,1,0xabee,0x8000000c,0xac18,0x8000000c]
        probe = inspect_kago(words, pool)
        if probe != dict(messages=1, breaks=1, blank_names=1, choices=1, groups=1, names=0):
            raise ValueError(probe)
        if kago_line(pool[1], pool[2]) != '「甲乙」' or kago_line('', '甲　\r　乙') != '甲　　乙':
            raise ValueError('Space handling failed')
        if kago_line('?\r', '「甲」\r　') != '?「甲」':
            raise ValueError('Anonymous name handling failed')
        try:
            inspect_kago(words[:-2], pool)
        except ValueError:
            pass
        else:
            raise ValueError('Accepted an unfinished story group')
        pool = {1:'甲\r', 2:'「あ\r　い」', 3:'「あ\r　い」', 4:'『乙』の話', 5:'『乙』の話',
                6:'M13', 7:'M199', 8:'M346', 9:'LSTORY01', 10:'LSTORY02', 11:'LSTORY03'}
        words = [0]*8 + [0xabee,0x8000000c,9,0x80070007,1,0,3,2,3,17,6,0xa9fa,0x8000000c,
                         10,0x80070007,0,0,1,4,5,17,7,0xa9fa,0x8000000c,
                         11,0x80070007,0,0,1,4,5,17,8,0xa9fa,0x8000000c]
        kagosp = inspect_special(words, pool)
        if kagosp != dict(messages=3, names=1, named=1, breaks=1, choices=0,
                          routes={'LSTORY01':1,'LSTORY02':1,'LSTORY03':1}):
            raise ValueError(kagosp)
        if kago_line('', pool[4]) != pool[4]:
            raise ValueError('Unlabelled quotation changed')
        for invalid in (words[:-11], words + [11,0x80070007], words[12:]):
            try:
                inspect_special(invalid, pool)
            except ValueError:
                continue
            raise ValueError('Accepted missing, duplicate or late registration')
        result = dict(aa2b=result, special=special, kago=probe, kagosp=kagosp)
    elif args.script:
        data = (args.script/'Data.ssb').read_bytes().translate(bytes(value ^ 170 for value in range(256)))
        code = (args.script/'Code.ssb').read_bytes()
        pool = {}
        for match in re.finditer(rb'[^\0]+', data):
            if match.start() % 4 or match.end() == len(data):
                raise ValueError('Invalid pool alignment or terminator')
            pool[match.start()//4] = match[0].decode('cp932')
        probe = {'aa2b': inspect, 'kago': inspect_kago, 'kagosp': inspect_special}[args.dialect]
        result = probe(struct.unpack(f'<{len(code)//4}I', code), pool)
    else:
        parser.error('Pass SCRIPT or --self-test')
    print(json.dumps(result))


if __name__ == '__main__':
    main()

from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import re
import struct

parser = argparse.ArgumentParser(description='Probe aligned SaiSys pointer pairs or export verified BLUE TEMPEST scripts.')
parser.add_argument('script', type=Path, help='Directory containing Code.ssb and Data.ssb')
parser.add_argument('--out', type=Path, help='New UTF-8 BOM reading file')
parser.add_argument('--map', type=Path, help='New JSONL source map')
args = parser.parse_args()
if bool(args.out) != bool(args.map):
    parser.error('Supply --out and --map together')
if args.out and (args.out.resolve() == args.map.resolve() or args.out.exists() or args.map.exists()):
    parser.error('Specify two distinct, new files')
encrypted = (args.script / 'Data.ssb').read_bytes()
binary = (args.script / 'Code.ssb').read_bytes()
verified = (hashlib.sha256(encrypted).hexdigest() == 'b69c8eaf984c0e320f97a2d055bd27517abe206f1de84db3ad9a7de20b9950ce'
            and hashlib.sha256(binary).hexdigest() == 'f18e1baa636eb1d250d9ffaa9a1152f8270231efc2ae6a5618506a99355f2c2c')
if args.out and not verified:
    parser.error('Unsupported script pair for export')
if not binary or len(binary) % 4 or not encrypted or encrypted[-1] != 170:
    parser.error('Expected aligned code and a terminated XOR-AA pool')
data = encrypted.translate(bytes(value ^ 170 for value in range(256)))
code = struct.unpack(f'<{len(binary)//4}I', binary)
matches = list(re.finditer(b'[^\x00]+', data))
pool = [match.group().decode('cp932') for match in matches]
index = {match.start() // 4: number for number, match in enumerate(matches)}
if not index or any(match.start() % 4 for match in matches):
    parser.error('Expected a nonempty four-byte aligned string pool')
if not args.out:
    counts = Counter()
    normalized = [text.replace('\\nn', '').replace('\r', '') for text in pool]
    for pos in range(2, len(code)):
        first = index.get(code[pos-2])
        if first is not None and index.get(code[pos-1]) == first + 1 and normalized[first] == normalized[first+1]:
            counts[hex(code[pos])] += 1
    print(json.dumps(dict(verified_blue=verified, records=len(pool), candidate_calls=counts.most_common(20))))
    raise SystemExit(0)
if not __debug__:
    parser.error('Export requires Python assertions enabled')
assert len(matches) == len(index) == 14787 and not set(index).difference(code)
assert all(match.start() % 4 == 0 and data[match.end()] == 0 and text.encode('cp932') == match.group() for match, text in zip(matches, pool))
rows = []
used = set()
scene = None
for pos, word in enumerate(code):
    if word == 0x80070007 and code[pos-1] in index:
        scene = pool[index[code[pos-1]]]
    if word not in (0x4fe3, 0x1e4c) or code[pos-1] not in index:
        continue
    last = index[code[pos-1]]
    if not 596 <= last <= 14649:
        continue
    assert code[pos+1] == 0x8000000c
    speaker = ''
    if word == 0x4fe3:
        first = index[code[pos-2]]
        assert last == first + 1
        assert pool[first].replace('\r', '') == pool[last].replace('\\nn', '').replace('\r', '')
        if code[pos-3] in index:
            assert index[code[pos-3]] == first - 1 and pool[first-1].endswith('\r')
            speaker = pool[first-1][:-1]
            assert speaker == speaker.strip() and '【' not in speaker
        else:
            assert code[pos-3] == 0x8000000c
    else:
        first = last
    ids = list(range(first - int(bool(speaker)), last+1))
    assert not used.intersection(ids)
    used.update(ids)
    body = re.sub('\r[ 　]*', '', pool[first])
    assert body and (not speaker or body == body.lstrip())
    rows.append(dict(line=len(rows)+1,scene=scene,kind='choice' if last == first else 'message',code_word=pos,pool_ids=ids,offsets=[matches[num].start() for num in ids],speaker=speaker,raw=pool[first],display_text=speaker+body))
remaining = [pool[num] for num in range(596,14650) if num not in used]
assert all(text.isascii() for text in remaining)
assert len(rows)==4744 and sum(bool(row['speaker']) for row in rows)==2563
assert [row['pool_ids'][0] for row in rows if row['kind']=='choice']==[6550,6551,8730,8731,12867,12868,12887,12888,13206,13207]
output = args.out
mapping = args.map
lines = [row['display_text'] for row in rows]
with output.open('xb') as reading, mapping.open('xb') as ledger:
    reading.write(''.join(text+'\n' for text in lines).encode('utf-8-sig'))
    ledger.write(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows).encode('utf-8'))
raw = output.read_bytes()
assert raw.startswith(b'\xef\xbb\xbf') and b'\r' not in raw and b'\n\n' not in raw and b'\xef\xbf\xbd' not in raw
assert raw.decode('utf-8-sig').splitlines() == [json.loads(line)['display_text'] for line in mapping.read_text('utf8').splitlines()] == lines
for path in (output,mapping):
    print(path,len(path.read_bytes()),hashlib.sha256(path.read_bytes()).hexdigest())
print(json.dumps(dict(rows=len(lines), choices=sum(row['kind']=='choice' for row in rows), named=sum(bool(row['speaker']) for row in rows))))

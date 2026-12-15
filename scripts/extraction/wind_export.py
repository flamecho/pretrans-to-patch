from pathlib import Path
import re, json, hashlib, collections

import argparse
parser = argparse.ArgumentParser(description='Verify WIND text.ks in memory or export a new reading and source map.')
parser.add_argument('source',type=Path,help='Verified CP932 scenario/text.ks')
parser.add_argument('--out',type=Path,help='New UTF-8 BOM reading file')
parser.add_argument('--map',type=Path,help='New UTF-8 JSONL source map')
args = parser.parse_args()
if not __debug__ or bool(args.out)!=bool(args.map):
    parser.error('Use assertions and supply both output paths or neither')
if args.out and (args.out.resolve()==args.map.resolve() or any(path.exists() or not path.parent.is_dir() for path in (args.out,args.map))):
    parser.error('Choose distinct new files in existing directories')
source = args.source
raw = source.read_bytes()
if hashlib.sha256(raw).hexdigest() != 'f3e931e516bbf6c820a52ca83ee0f4bba0830b0231d216ec5f59bf7bbe61216a':
    parser.error('Unsupported text.ks version')
lines = raw.decode('cp932').splitlines(keepends=True)
assert ''.join(lines).encode('cp932') == raw
offsets = [0]
for line in lines:
    offsets.append(offsets[-1]+len(line.encode('cp932')))
rows = []
pending = []
label = None
group = 0
mono = None
def emit(kind, end, **extra):
    value = ''.join(text for number,text in pending)
    name = re.match('^【([^】]+)】',value)
    speaker = name[1] if name else ''
    body = value[name.end():].lstrip() if name else value
    assert body.strip() and '【' not in body and '[' not in body
    ids = list(dict.fromkeys([number for number,text in pending]+[end]))
    rows.append(dict(line=len(rows)+1,source='data.xp3/scenario/text.ks',label=label,kind=kind,lines=ids,offsets=[offsets[num-1] for num in ids],speaker=speaker,display_text=speaker+body,**extra))
    pending.clear()

for number, original in enumerate(lines,1):
    line = original.rstrip('\r\n').lstrip('\t')
    if not line or line.startswith(';'):
        continue
    if line.startswith('*'):
        assert not pending
        label = line.split('|')[0]
        continue
    if number in (10839,12366):
        assert line.startswith('!' if number==10839 else 'へ') and not pending
        continue
    if line.startswith('[eval exp=tf.mono='):
        mono = (number,re.fullmatch(r'\[eval exp=tf.mono="(.*?)"\]',line)[1])
    if line=='[mono]':
        assert mono and not pending
        pending.append(mono)
        emit('mono',number)
        mono = None
    if '[q]' in line:
        group += 1
    if line.startswith('[link'):
        match = re.fullmatch(r'\[link target=(\*[^\]]+)\](.*?)\[endlink\](?:\[r\])?',line)
        assert not pending and match
        pending.append((number,match[2]))
        emit('choice',number,group=group,target=match[1])
        continue
    if re.search(r'\[(?:cm|clr|jump|q)\b',line):
        assert not pending, (number,pending)
    literal = re.sub(r'\[[^\]]+\]','',line)
    if literal:
        pending.append((number,literal))
    wait = re.search(r'\[(next2?)\]$',line)
    if wait:
        combined = ''.join(lines[num-1] for num,text in pending)
        voice = re.search(r'\[cv fn=([^\]]+)\]',combined)
        emit(wait[1],number,voice=voice[1] if voice else None,ruby=re.findall(r'\[ruby text=([^\]]+)\](.)',combined))
assert not pending and mono is None
counts=collections.Counter(row['kind'] for row in rows)
assert counts==dict(next=1959,next2=2337,mono=28,choice=119) and group==44
assert sum(bool(row['speaker']) for row in rows)==2366
assert sum(bool(row.get('voice')) for row in rows)==2337
assert sum(len(row.get('ruby',[])) for row in rows)==29
reading = ''.join(row['display_text']+'\n' for row in rows).encode('utf-8-sig')
ledger = ''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows).encode('utf8')
assert hashlib.sha256(reading).hexdigest()=='bed38c8332ce7c1bd273bdf781165494ccd886bbc5d55a3cad31f3a6ce9abe96'
assert hashlib.sha256(ledger).hexdigest()=='903a89da3ff34e13c0d0249bb3007271604963653f56823be22a32a6ac54d8c5'
if args.out:
    with args.out.open('xb') as output, args.map.open('xb') as mapping:
        output.write(reading)
        mapping.write(ledger)
print(counts,sum(len(row['display_text']) for row in rows))
print(len(rows),hashlib.sha256(reading).hexdigest(),hashlib.sha256(ledger).hexdigest())

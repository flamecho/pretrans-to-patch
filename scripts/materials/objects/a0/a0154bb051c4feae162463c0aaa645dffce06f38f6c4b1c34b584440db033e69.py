from collections import Counter
from hashlib import sha256
from pathlib import Path
import codecs
import json
import re
import subprocess


root = Path(__file__).resolve().parent
archive, = root.glob('*/*.rar')
output = root.parent / '提取结果' / (archive.parent.name + '.txt')
raw = subprocess.check_output([__import__('os').environ.get('SEVEN_ZIP', '7z'),'e','-so','-r',str(archive),'nscript.dat'])
assert raw == next((root / 'data').rglob('nscript.dat')).read_bytes()
decoded = raw.translate(bytes(byte ^ 0x84 for byte in range(256)))
assert decoded.startswith(b';mode800,value500\n')
expected = {}
original = {}
choices = {}
labels = set()
start = 0
for number, binary in enumerate(decoded.split(b'\n'),1):
    line = binary.decode('cp932')
    if line.startswith('*'):
        labels.add(line)
    if line.startswith('csel') and not line.startswith(('cselbtn','cselgoto')):
        fields = line[4:].strip().split(',')
        for position in range(0,len(fields),2):
            choices[number,position//2+1] = (fields[position].strip('"'), fields[position+1])
    if binary and (binary[0]>=128 or binary[0]==35) and line.strip():
        assert 1093 <= number <= 18122
        cursor = 0
        while cursor < len(binary):
            begin = cursor
            while cursor < len(binary) and binary[cursor] not in (64,92):
                token = binary[cursor]
                cursor += 2 if 0x81<=token<=0x9f or 0xe0<=token<=0xfc else 1
            text = binary[begin:cursor].decode('cp932')
            boundary = chr(binary[cursor]) if cursor < len(binary) else 'linepage'
            original[start+begin] = (number,text,boundary)
            if number < 13484 or number in (13728,14027,14124):
                expected[start+begin] = (number,text,boundary)
            cursor += 1
    start += len(binary)+1
assert len(original)==8507 and len(expected)==6164 and len(choices)==43
assert len(set(key[0] for key in choices))==20
assert all(target in labels for text,target in choices.values())
assert [number for number,text,marker in original.values() if marker=='linepage']==[1093,3854,5632,5917,5929,5931,6798,7784,9216,9663,12414]
replays = json.loads((root/'replays.json').read_text(encoding='utf8'))
remaining = {byte for byte,value in original.items() if value[0]>=13484}
for match in replays:
    remaining.remove(match['replay'])
    primary, copy = original[match['main']], original[match['replay']]
    assert primary[0]<13484 and primary[2]==copy[2]
    assert (primary[1]==copy[1])==match['same']
    assert match['same'] or primary[1].replace('湧','沸')==copy[1]
assert not remaining
data = output.read_bytes()
lines = data.decode('utf-8-sig').splitlines()
assert data.startswith(codecs.BOM_UTF8) and data.endswith(b'\n') and b'\r' not in data
assert len(lines)==data.count(b'\n')==6217
records = json.loads((root/'lines.json').read_text(encoding='utf8'))
counts = Counter()
buttons = ['PM2 59 SUN','PM26 59 SUN','PM50 59 SUN','PM74 59 SUN']
videos = iter(buttons[:2]+buttons[:3]+buttons)
for index,(line,record) in enumerate(zip(lines,records,strict=True),1):
    assert record['line']==index and line==record['text'] and line.strip()
    assert not re.search(r'[@\\#$%\x00-\x1f\ufffd\ufeff]',line)
    kind = record['kind']
    counts[kind] += 1
    if kind in ('story','variant'):
        number,text,marker = expected.pop(record['byte'])
        assert (record['source'],record['raw'],record['boundary'])==(number,text,marker)
        assert line==text.replace('#ff0000','').replace('#ffffff','').replace('#cccccc','').lstrip()
    elif kind=='choice':
        assert choices.pop((record['source'],record['order']))==(line,record['target'])
    elif kind=='tape':
        assert line==next(videos)
    else:
        assert kind=='confirm' and line==decoded.split(b'\n')[11058].decode('cp932').split('"')[1]
assert not expected and not choices and next(videos,None) is None
print('verified',counts,sha256(data).hexdigest())
print('bracket lines',sum('【' in line for line in lines),'multi',sum(total>1 for total in Counter(item['source'] for item in records if item['kind']=='story').values()))
print('replays',sorted(Counter(item['ending'] for item in replays).items()))

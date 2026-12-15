import argparse
from pathlib import Path
parser = argparse.ArgumentParser(description='Use a fresh project with the effective files in input/. Run without --publish first.')
parser.add_argument('project', type=Path)
parser.add_argument('--publish', action='store_true', help='Read back the local candidate and write the project results')
options = parser.parse_args()
if not __debug__:
    parser.error('Python assertions are required')
work = options.project.resolve(strict=True)
if not (work/'input').is_dir():
    parser.error('Missing input directory')
if options.publish:
    for folder in ('results','evidence'):
        (work/folder).mkdir(exist_ok=True)
title = '[NS-JP]にゃんらぶ～私の恋の見つけ方～'
from pathlib import Path
from collections import Counter
import re,struct,json,hashlib,sys

data=work/'input/Data'
meta=(data/'Managed/Metadata/global-metadata.dat').read_bytes()
start,size,pool=struct.unpack_from('<III',meta,8)
def literal(index):
    length,offset=struct.unpack_from('<II',meta,start+8*index)
    return meta[pool+offset:pool+offset+length].decode()

names={0:'',90:literal(62),91:literal(62)+literal(4211),99:literal(4213)}
names.update({index:literal(102+index*2).replace(' ','') for index in range(1,6)})
names.update({index:literal(4087+2*(index-10)) for index in range(10,72)})
pattern=re.compile(rb'\x06\x00(?P<role>.)(?:\x01\x1e(?P<voice>.{4}))?\x06(?P<mode>[\x01\x03])(?P<body>[^\0]+)\0|\x04\x10(?P<prompt>[^\0]+)\0|\x04\x11\x00(?P<choice>[^\0]+)\0(?P<target>.{4})',re.S)
rows=[]
scripts=[]
groups=[]
def sha(raw):return hashlib.sha256(raw).hexdigest()
for path in sorted((data/'StreamingAssets/csr').glob('adv???.CSR')):
    raw=path.read_bytes()
    assert raw[:8]==b'CSR1.00\0'
    code=struct.unpack_from('<I',raw,8)[0]
    labels={key:code+offset for key,offset in struct.iter_unpack('<II',raw[12:code])}
    assert all(raw[pos:pos+6]==b'\x06\x02'+struct.pack('<I',key) for key,pos in labels.items())
    before=len(rows)
    residue=bytearray(raw[code:])
    for match in pattern.finditer(raw,code):
        pos=match.start()
        residue[pos-code:match.end()-code]=bytes(len(match[0]))
        kind=next(key for key in ('body','prompt','choice') if match[key])
        original=match[kind].decode()
        body=re.sub('\x01　?', '',original)
        role=match['role'][0] if match['role'] else 0
        mode=match['mode'][0] if match['mode'] else 0
        voice=int.from_bytes(match['voice'],'little') if match['voice'] else None
        label=max((offset,key) for key,offset in labels.items() if offset<=pos)[1]
        target=int.from_bytes(match['target'],'little') if match['target'] else None
        if kind=='prompt':groups.append([])
        if kind=='choice':
            assert target in labels
            groups[-1].append(target)
        if mode==3:assert role==90
        rendered=body if not role else names[role]+(literal(77)+body+literal(79) if mode==3 else literal(78)+body+literal(80))
        assert rendered.strip() and all(ord(char)>=32 and char!='\ufffd' for char in rendered)
        rows.append(dict(line=len(rows)+1,source=path.name,offset=pos,end=match.end(),field=match.start(kind),kind=kind,label=label,target=target,voice=voice,role=role,speaker=names[role],mode=mode,raw=original,output=rendered))
    assert not re.search(rb'[\xe3-\xef][\x80-\xbf]{2}',residue),path
    scripts.append(dict(name=path.name,bytes=len(raw),sha256=sha(raw),labels=labels,first=before+1,last=len(rows),counts=Counter(row['kind'] for row in rows[before:])))
assert len(scripts)==46 and sum(len(item['labels']) for item in scripts)==209
assert Counter(map(len,groups))=={3:30,2:11} and len(rows)==11855
lines=[row['output'] for row in rows]
raw=('\n'.join(lines)+'\n').encode('utf-8-sig')
chars=Counter(''.join(lines))
stats=dict(title=title,lines=len(lines),bytes=len(raw),sha256=sha(raw),characters=sum(chars.values()),unique=len(chars),longest=max(map(len,lines)),kinds=Counter(row['kind'] for row in rows),voices=sum(bool(row['voice']) for row in rows),soft=sum(row['raw'].count('\x01') for row in rows),speakers=Counter(row['role'] for row in rows))
print(str(stats)[:380],lines[:3])
publish='--publish' in sys.argv
dest=work/'results' if publish else work
out=dest/(title+'.txt')
if publish:
    assert not out.exists() and (work/out.name).read_bytes()==raw
    evidence=work/'evidence'/(title+'_证据')
    evidence.mkdir(exist_ok=False)
    def save(name,obj):
        (evidence/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    save('summary.json',stats)
    save('scripts.json',scripts)
    save('names.json',dict(default_surname=literal(60),default_name=literal(62),names=names,metadata_sha256=sha(meta),dynamic_lines=[row['line'] for row in rows if row['role'] in (90,91)],literal_lines=[row['line'] for row in rows if literal(60) in row['raw']]))
    (evidence/'events.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows),encoding='utf8')
    (evidence/'characters.tsv').write_text('code\tchar\tcount\tutf8\n'+''.join(f'U+{ord(char):04X}\t{char}\t{count}\t{char.encode().hex()}\n' for char,count in sorted(chars.items())),encoding='utf8')
out.write_bytes(raw)
assert out.read_text(encoding='utf-8-sig').splitlines()==lines

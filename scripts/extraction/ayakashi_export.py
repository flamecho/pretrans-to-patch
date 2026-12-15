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
title = '[NS-JP]妖かし恋戯曲'
from collections import Counter
from pathlib import Path
import hashlib,json,re,struct,sys
import csr100

def digest(data):
    return hashlib.sha256(data).hexdigest()

data=work/'input/Data'
meta=(data/'Managed/Metadata/global-metadata.dat').read_bytes()
start,size,pool=struct.unpack_from('<III',meta,8)
def literal(index):
    length,offset=struct.unpack_from('<II',meta,start+8*index)
    return meta[pool+offset:pool+offset+length].decode()

names={0:'',90:literal(62),91:literal(62)+literal(4224),92:literal(62)+literal(4226),99:literal(4228)}
names.update({key:literal(4088+2*key) for key in range(1,6)})
names.update({key:literal(4080+2*key) for key in range(10,74)})
rows=[]
scripts=[]
groups=[]
for path in sorted((data/'StreamingAssets/csr').glob('adv???.CSR')):
    raw=path.read_bytes()
    parsed=csr100.parse(raw,csr100.TEMPLATE)
    labels=parsed['labels']
    events=parsed['events']
    code=struct.unpack_from('<I',raw,8)[0]
    residue=bytearray(raw)
    if path.stem=='adv309':
        pos=6674
        assert raw[pos:pos+2]==b'\x06\x01' and [item for item in events if item['offset']<pos][-1]['role']==0
        end=raw.index(0,pos+2)
        text=raw[pos+2:end].decode()
        events.append(dict(kind='body',role=0,mode=1,offset=pos,field=pos+2,end=end+1,voice=None,target=None,raw=text,text=re.sub('\x01　?','',text),inherited=True))
        events.sort(key=lambda item:item['offset'])
    before=len(rows)
    for event in events:
        pos=event['offset']
        end=event['end']
        residue[pos:end]=bytes(end-pos)
        role=event['role']
        body=event.pop('text')
        speaker=names[role or 0]
        if event['mode']==3:
            body=literal(77)+body+literal(79)
        elif speaker:
            body=literal(78)+body+literal(80)
        if event['kind']=='prompt':groups.append([])
        if event['kind']=='choice':groups[-1].append(event['target'])
        label=max((offset,key) for key,offset in labels.items() if offset<=pos)[1]
        event.update(line=len(rows)+1,source=path.name,label=label,speaker=speaker,output=speaker+body)
        assert body.strip() and not re.search('[\x00-\x1f\ufffd]',body)
        rows.append(event)
    assert not re.search(rb'[\xe3-\xef][\x80-\xbf]{2}',residue[code:]),path
    scripts.append(dict(name=path.name,bytes=len(raw),sha256=digest(raw),labels=labels,first=before+1,last=len(rows),counts=Counter(item['kind'] for item in rows[before:])))
assert len(rows)==16458 and len(scripts)==76 and Counter(map(len,groups))=={3:76,2:7}
lines=[item['output'] for item in rows]
payload=('\n'.join(lines)+'\n').encode('utf-8-sig')
stats=dict(title=title,lines=len(rows),bytes=len(payload),sha256=digest(payload),characters=sum(map(len,lines)),longest=max(map(len,lines)),soft=sum(item['raw'].count('\x01') for item in rows),kinds=Counter(item['kind'] for item in rows),voice=sum(item['voice'] is not None for item in rows),roles=Counter(item['role'] for item in rows))
print(str(stats)[:345],next(item['line'] for item in rows if item.get('inherited')))
candidate=work/(title+'.txt')
if '--publish' not in sys.argv:
    candidate.write_bytes(payload)
else:
    out=work/'results'/candidate.name
    assert candidate.read_bytes()==payload and not out.exists()
    evidence=work/'evidence'/(title+'_证据')
    evidence.mkdir(exist_ok=False)
    def save(name,value):
        (evidence/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
    save('summary.json',stats)
    save('scripts.json',scripts)
    save('names.json',dict(metadata_sha256=digest(meta),family=literal(60),given=literal(62),names=names))
    save('characters.json',Counter(''.join(lines)))
    mapping=evidence/'lines.jsonl'
    mapping.write_bytes(''.join(json.dumps(item,ensure_ascii=False)+'\n' for item in rows).encode())
    with out.open('xb') as stream:stream.write(payload)
    actual=out.read_bytes()
    assert actual==payload
    sources={path.name:path.read_bytes() for path in (data/'StreamingAssets/csr').glob('adv???.CSR')}
    for number,(line,record) in enumerate(zip(actual.decode('utf-8-sig').splitlines(),mapping.read_text(encoding='utf8').splitlines(),strict=True),1):
        item=json.loads(record)
        source=sources[item['source']]
        field=item['field']
        assert source[field:source.index(0,field)].decode()==item['raw'] and item['line']==number and line==item['output']
    print('verified',number)

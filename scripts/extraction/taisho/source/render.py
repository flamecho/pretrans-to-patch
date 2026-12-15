from verify_refs import scripts,inspect_scripts,read_archive,decompress
from pathlib import Path
import collections,hashlib,json,re,sys,unicodedata,difflib,struct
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
title='大正メビウスライン 大全'

archives=['allscr_1st.mrg','allscr.mrg']
allrows=[]
reports={}
replays={}
story=[]
def visible(raw):
    return re.sub(r'@n　　/$|@n|@w[789]|@e|\^','',raw)

for archive in archives:
    path=work/'input'/archive
    report=reports[archive]=inspect_scripts(path)
    report['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    for member,(key,text) in enumerate(scripts(path),3):
        replay=key.startswith(('REP','S_'))
        excluded=key in ('TEST_SCRIPT','ADV_GAME02_S000','STORYLINE','SENBESU_TRIAL','ADV_GAME02_E200')
        name=voice=''
        current=None
        offset=0
        for index,cmd in enumerate(text[:-1].split(';')):
            opcode,_,raw=cmd.partition('(')
            location=[index,offset,cmd]
            offset+=len(cmd.encode('cp932'))+1
            if key=='START' and raw=='*DEBUG_TOP':excluded=True
            if opcode=='_MTLK':name=raw[2:].strip('【】')
            if opcode=='_VPLY':voice=raw
            if opcode=='_WTKY' and current:
                current['records'].append(location)
                current=None
            if not (opcode.startswith('_ZM') or opcode in ('_MSAD','_SELR')):continue
            option=opcode=='_SELR'
            segment=raw.partition(',')[2] if option else visible(raw)
            if opcode=='_MSAD' and current and '@n' in current['records'][-1][2]:
                current['records'].append(location)
                current['body']+=segment
                continue
            current=dict(archive=archive,member=member,script=key,records=[location],name=name if opcode.startswith('_ZM') else '',voice=voice,body=segment,kind='excluded' if excluded else 'option' if option else 'replay' if replay else 'story')
            if opcode.startswith('_ZM'):name=voice=''
            allrows.append(current)
        assert offset==len(text.encode('cp932'))

def sig(row):return row['name'],row['body'].strip()
for row in allrows:
    row['id']=len(story) if row['kind']=='story' else None
    if not row['body'].strip() and row['kind']!='excluded':row['kind']='blank'
    if row['kind']=='replay':replays.setdefault(row['script'],[]).append(row)
    if row['kind']=='story':story.append(row)
lookup=collections.defaultdict(list)
for index,row in enumerate(story):lookup[sig(row)].append(index)
for key,rows in replays.items():
    votes=collections.Counter(candidate-idx for idx,row in enumerate(rows) for candidate in lookup[sig(row)] if len(lookup[sig(row)])<20 and story[candidate]['archive']==row['archive'])
    if not votes:continue
    shift=votes.most_common(1)[0][0]
    start=max(0,shift-150)
    match=difflib.SequenceMatcher(None,list(map(sig,rows)),list(map(sig,story[start:shift+len(rows)+150])),autojunk=False)
    for block in match.get_matching_blocks():
        for delta in range(block.size):
            ref=start+block.b+delta
            row=rows[block.a+delta]
            if row['archive']==story[ref]['archive']:row['ref']=ref
    if any('ref' not in row for row in rows):print(key,len(rows),votes.most_common(2),[(idx,row['body'][:16]) for idx,row in enumerate(rows) if 'ref' not in row][:3])

lines=[]
for row in allrows:
    if row['kind'] in ('excluded','blank') or 'ref' in row:continue
    line=row['name']+row['body'].strip()
    assert line and not re.search(r'[\r\n\ufffd@^]',line),row
    lines.append(line)
    row['line']=len(lines)
for row in allrows:
    if 'ref' in row:row['line']=story[row['ref']]['line']
summary=collections.Counter((row['archive'],row['kind'] if 'ref' not in row else 'matched') for row in allrows)
print(summary,len(lines),sum(bool(row['name']) for row in allrows if 'line' in row and 'ref' not in row),len(set(''.join(lines))))
print('imbalance',[(idx,line[:24]) for idx,line in enumerate(lines,1) if line.count('「')!=line.count('」')][:10]);print('long',sorted([(len(line),idx) for idx,line in enumerate(lines,1)],reverse=True)[:4]);print('extra',[(key,len(rows)) for key,rows in replays.items() if not any('ref' in row for row in rows)])

if '--publish' in sys.argv:
    source={}
    controls=[]
    inventory=[]
    for archive in archives:
        data=(work/'input'/archive).read_bytes()
        members=read_archive(work/'input'/archive)
        count=struct.unpack_from('<H',data,6)[0]
        header=8+count*8
        for member in range(3,count):
            sector,delta=struct.unpack_from('<HH',data,8+8*member)
            start=header+sector*2048+delta
            end=len(data)
            if member+1<count:
                next_sector,next_delta=struct.unpack_from('<HH',data,16+8*member)
                end=header+next_sector*2048+next_delta
            size=struct.unpack_from('<I',data,start+4)[0]
            plain=decompress(members[member])
            assert len(plain)==size
            key=data[header+32*(member-3):header+32*(member-2)].split(b'\0')[0].decode('ascii')
            inventory.append([archive,member,key,start,len(members[member]),size,hashlib.sha256(plain).hexdigest()])
            pending=''
            position=0
            for index,field in enumerate(plain.split(b';')[:-1]):
                command=field.decode('cp932')
                code,_,args=command.partition('(')
                if code=='_MTLK':pending=args.split(',',1)[1].strip('【】')
                if code.startswith('_ZM') or code in ('_SELR','_MSAD'):
                    source[archive,key,index]=(position,command,pending if code.startswith('_ZM') else '')
                    if code.startswith('_ZM'):pending=''
                if code in ('_MTLK','_VPLY','_WTKY','_WTFT','_SELR','_SELD','_GOTS','_JUMP','_ZZ','_FNVM','_SEMD') or code.startswith('_ZZ'):
                    controls.append([archive,key,index,position,command])
                position+=len(field)+1
            assert position==size
    names=collections.Counter()
    output=[]
    for row in allrows:
        chunks=[]
        for index,offset,cmd in row['records']:
            if cmd.startswith('_WTKY'):continue
            pos,actual,speaker=source.pop((row['archive'],row['script'],index))
            assert (pos,actual)==(offset,cmd)
            if actual.startswith('_ZM'):assert row['name']==speaker
            part=actual.split('(',1)[1]
            if actual.startswith('_SELR'):part=part.split(',',1)[1]
            chunks.append(part)
        if 'line' not in row:continue
        body=''.join(chunks).replace('@n　　/','').replace('^','').replace('@n','')
        for wait in ('@w7','@w8','@w9'):body=body.replace(wait,'')
        expected=row['name']+body.strip()
        assert expected==lines[row['line']-1] and expected.strip()
        if 'ref' not in row:
            output.append(expected)
            if row['name']:names[row['name']]+=1
    assert not source and output==lines and len(inventory)==315
    target=work/'results'/(title+'.txt')
    audit=work/'evidence'/(title+'_证据')
    assert not target.exists() and not audit.exists()
    audit.mkdir()
    def store(name,text):
        (audit/name).write_text(text,encoding='utf8',newline='\n')
    def dump(obj):return json.dumps(obj,ensure_ascii=False)
    store('events.jsonl',''.join(dump(row)+'\n' for row in allrows))
    store('scripts.json',dump(inventory))
    store('controls.json',dump(controls))
    store('branches.json',dump(reports))
    chars=collections.Counter(''.join(lines))
    assert not any(unicodedata.category(char).startswith('C') for char in chars)
    store('characters.tsv','code\tchar\tcount\tcp932\n'+''.join(f'U+{ord(char):04X}\t{char}\t{total}\t{char.encode("cp932").hex()}\n' for char,total in sorted(chars.items())))
    content=('\n'.join(lines)+'\n').encode('utf-8-sig')
    stats=dict(sha256=hashlib.sha256(content).hexdigest(),size=len(content),lines=len(lines),speakers=names,unique=len(names),counts=[[list(key),value] for key,value in summary.items()],unbalanced=[idx for idx,line in enumerate(lines,1) if line.count('「')!=line.count('」')])
    store('summary.json',dump(stats))
    with target.open('xb') as stream:stream.write(content)
    assert target.read_bytes()==content and target.read_text(encoding='utf-8-sig').splitlines()==output
    print('PASS',stats['sha256'],stats['size'],stats['unique'],stats['unbalanced'],[reports[name]['sha256'] for name in archives])

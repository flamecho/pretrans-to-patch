import argparse,json,os,re
from pathlib import Path
import sys,unicodedata

def project(text):
    return re.sub(r'<WAIT(?:060|090)>','',text).split('＠')

parser=argparse.ArgumentParser(description='裸執事 FD KCAP 只读校验与新目录导出')
parser.add_argument('--config',type=Path,help='JSON 文件，input 和 output 均为绝对目录')
parser.add_argument('--self-test',action='store_true',help='只使用内置合成样例')
parser.add_argument('--publish',action='store_true',help='新建 TXT 和证据，拒绝覆盖')
args=parser.parse_args()
if not __debug__:
    parser.error('请启用断言')
if args.self_test:
    assert project('甲<WAIT060>乙＠丙＠')==['甲乙','丙','']
    assert project(''.join(['前','＠　後<WAIT090>']))==['前','　後']
    print('PASS')
    sys.exit()
if not args.config:
    parser.error('需要 --config 或 --self-test')
config=json.loads(args.config.read_text(encoding='utf-8-sig'))
output=Path(config['output'])
assert output.is_absolute() and Path(config['input']).is_absolute()
os.environ['HADAKA_FD_INPUT']=config['input']
from packfd import *

title='[JP]裸執事ファンディスク～やらしつじ＆やさしつじ～'
target=output/'提取结果'/(title+'.txt')
audit=output/'解析报告'/(title+'_证据')
pool=list(messages())
keys=[text.upper() for pos,text in strings('SCRIPT_LIST.BIN')]
assert len(keys)==len(set(keys))==232
old=sorted({name[11:-4] for name in entries if name.startswith('SCRIPT_BIN\\')}-set(keys))
assert len(old)==8
events=[]
groups={}
cursor=0
choice=0
edges=[]
def clean(text):
    return re.sub(r'<WAIT(?:060|090)>','',text)

for key in keys:
    commands=list(strings('SCRIPT_BIN\\'+key+'.BIN'))
    rows=[value for pos,value in commands]
    source=read('TXT_SCRIPT\\'+key+'.TXT').decode('cp932').split('\r\n')
    source=[value for value in source if not value.startswith('//')]
    assert rows==source or source==rows+[''],key
    original=read('TXT\\'+key+'.TXT').decode('cp932').split('\r\n')
    start=0
    groups[key]=[]
    pending=[]
    for idx,(offset,value) in enumerate(commands):
        if value.startswith(('#SnrChange','#IF ','#Label ','#Jump ','#OpenMemory','#OpenEnding','#MapSelStart','#OPENSELECT','#DIAL_')):
            edges.append([key,idx,offset,value])
        if value.startswith('#OPENSELECT'):
            assert pending
            choice+=1
            for item in pending:
                item['choice']=choice
                item['open']=idx
                assert any(row.strip().upper()=='#LABEL '+item['target'].upper() for row in rows)
            pending=[]
        if not value.startswith(('#Msg,','#ADDSELECT ')):
            continue
        pos,text=pool[cursor]
        select=value.startswith('#ADDSELECT ')
        assert value==text if select else int(value[5:])==cursor
        start=original.index(text,start)+1
        if select or not idx or not rows[idx-1].startswith('#Msg,') or len(event['records'])==10:
            name=rows[idx-1].split('"')[1] if idx and rows[idx-1].startswith('#SetName ') else ''
            voice=rows[idx-2].split('"')[1] if idx>=2 and rows[idx-2].startswith('#PlayVoice ') else ''
            event=dict(script=key,command=idx,name=name,voice=voice,records=[],lines=[],kind='option' if select else 'story')
            events.append(event)
            groups[key].append(event)
        event['records'].append(dict(id=cursor,pool_offset=pos,bin_offset=offset,txt_line=start,text=text))
        event['next']=rows[idx+1] if idx+1<len(rows) else None
        if select:
            event['label'],event['target']=text[11:].rsplit(',',1)
            pending.append(event)
        cursor+=1
    assert not pending
assert cursor==len(pool)==27010 and choice==23

def signature(event):
    return event['name'],tuple(clean(record['text']) for record in event['records'])

for event in events:
    key=event['script']
    first=event['records'][0]['id']
    if key=='MEMORY_TITLE':event['kind']='menu'
    elif key=='MEMORY_TEST':event['kind']='test'
    elif key.startswith('MEMORY_'):event['kind']='replay'
    elif key.startswith('END_') and int(key[4:])<=23:event['kind']='gallery'
    elif key.startswith(('KAKO_','Y_')) or key in ('SAGA_005C','SAGA_008C','SAGA_013A','SAGA_013B','SAGA_014'):event['kind']='stub'
    elif first==18093:event['kind']='separator'

main=[event for event in events if event['kind']=='story']
signatures=list(map(signature,main))
for key,seq in groups.items():
    if not seq or seq[0]['kind'] not in ('gallery','replay'):continue
    pattern=list(map(signature,seq))
    hits=[idx for idx,sig in enumerate(signatures) if sig==pattern[0] and signatures[idx:idx+len(seq)]==pattern]
    assert len(hits)==1,(key,hits)
    for index,event in enumerate(seq):
        event['ref']=main[hits[0]+index]['records'][0]['id']

lines=[]
mapping=[]
byid={event['records'][0]['id']:event for event in events}
for event in events:
    if event['kind'] not in ('story','option'):continue
    text=event.get('label',clean(''.join(record['text'] for record in event['records'])))
    for part,segment in enumerate(project(text)):
        if not segment:continue
        line=(event['name'] if not part else '')+segment
        assert line.strip() and not re.search(r'[@＠<>#\r\n\ufffd]',line)
        lines.append(line)
        event['lines'].append(len(lines))
        mapping.append([len(lines),event['script'],event['command'],event['records'][0]['id'],part,event['kind'],len(line),hashlib.sha256(line.encode()).hexdigest()])
for event in events:
    if 'ref' in event:event['lines']=byid[event['ref']]['lines']
counts=collections.Counter(event['kind'] for event in events)
rawcounts=collections.Counter(event['kind'] for event in events for record in event['records'])
names=collections.Counter(event['name'] for event in main if event['name'])
chars=collections.Counter(''.join(lines))
assert not any(unicodedata.category(char) in ('Cc','Co','Cs','Cn') for char in chars)
content=('\n'.join(lines)+'\n').encode('utf-8-sig')
stats=dict(events=counts,records=rawcounts,names=names,lines=len(lines),sha256=hashlib.sha256(content).hexdigest(),characters=len(chars),old=old,choices=choice,at=sum(record['text'].count('＠') for event in main for record in event['records']),wait=sum(record['text'].count('<WAIT') for event in main for record in event['records']),longest=max(mapping,key=lambda row:row[6]),voices=sum(bool(event['voice']) for event in main))
print(stats)
if args.publish:
    assert not target.exists() and not audit.exists()
    executable=base/'裸執事～やらしつじ＆やさしつじ～.exe'
    assert executable.is_file() and (base/'members.log').is_file()
    target.parent.mkdir(parents=True,exist_ok=True)
    audit.mkdir(parents=True)
    def save(name,data):
        (audit/name).write_text(data,encoding='utf-8',newline='\n')
    def dump(obj):return json.dumps(obj,ensure_ascii=False)
    save('events.jsonl',''.join(dump(event)+'\n' for event in events))
    save('lines.tsv','line\tscript\tcommand\tfirst_id\tpart\tkind\tlength\tsha256\n'+''.join('\t'.join(map(str,row))+'\n' for row in mapping))
    save('characters.tsv','code\tchar\tcount\tcategory\tcp932\n'+''.join(f'U+{ord(char):04X}\t{char}\t{count}\t{unicodedata.category(char)}\t{char.encode("cp932").hex()}\n' for char,count in sorted(chars.items())))
    save('control.json',dump(edges))
    save('members.json',dump(entries))
    save('outer.log',(base/'members.log').read_text(encoding='utf-8-sig'))
    stats['hashes']={path.name:hashlib.file_digest(path.open('rb'),'sha256').hexdigest() for path in [base/'GameData.Pack',executable]}
    save('summary.json',json.dumps(stats,ensure_ascii=False,indent=2))
    with target.open('xb') as stream:
        stream.write(content)
    assert target.read_bytes()==content

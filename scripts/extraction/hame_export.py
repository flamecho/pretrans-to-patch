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
title = '[NS-JP]乙女ゲームの破滅フラグしかない悪役令嬢に転生してしまった… 〜波乱を呼ぶ海賊〜'
from pathlib import Path
from collections import Counter
import json,hashlib,sys,re
def load(name):
    return json.loads((work/name).read_bytes())
scripts=load('decoded.json')
tables=load('tables.json')
brain={item['Id']:item['Text'] for item in tables['brainmeetingChoice']}
memo=[item['ScriptId'] for item in tables['memoryScenario']]
assert set(scripts)=={item['Id'] for item in tables['advScript']} and len(scripts)==212
order=[name for group in ['Pro','Com','Nor','Geo','Kei','Ala','Nico','Rodz','Sil'] for name in sorted(scripts) if name.startswith(group+'_')]+memo
assert len(order)==len(set(order))==212
exceptions={'Geo_05_08':[551,554,557,560],'Nico_03_01':[427,429,433],'Nor_03_01':[612,616,620,624,630],'Nor_03_03':[423],'Rodz_03_02':[114],'Sil_05_02':[2467]}
rows=[]
catalog=[]
branches=[]
def walk(nodes,path=()):
    for node in nodes or []:
        yield node,path
        yield from walk(node['Elements'],path+(node['Id'],))
def emit(kind,parts,speaker='',**extra):
    output=speaker+''.join(part[1][0].lstrip('　') if kind=='novel_text' else part[1][0] for part in parts)
    assert output.strip() and not re.search('[\x00-\x1f\ufffd]',output)
    rows.append(dict(line=len(rows)+1,script=name,path=path,kind=kind,parts=parts,speaker=speaker,output=output,**extra))
for name in order:
    script=scripts[name]
    before=len(rows)
    speaker=''
    speaker_id=None
    fresh=False
    voices=[]
    parts=[]
    ids=set()
    for node,path in walk(script['Functions']):
        key,args,number=node['Name'],node['Contents'],node['Id']
        assert number not in ids
        ids.add(number)
        if node['Elements'] or key in ('change_file','choices','choices_brainmeeting','get_flag','set_flag','add_flag'):
            branches.append([name,path,number,key,args])
        if key=='change_speaker':
            speaker=args[0]
            speaker_id=number
            fresh=True
        elif key=='hide_speaker':
            speaker=''
            speaker_id=number
            fresh=False
        elif key=='play_voice':voices.append([number,args])
        elif key in ('message','novel_text'):
            if parts:assert kind==key and origin==path
            kind=key
            origin=path
            parts.append([number,args])
        elif key=='batch':
            if parts:
                assert origin==path
                tag=speaker if kind=='message' else ''
                reason='explicit' if tag and fresh else 'inherited' if tag else 'none'
                if number in exceptions.get(name,[]):
                    tag=''
                    reason='narration'
                emit(kind,parts,tag,batch=number,voices=voices,speaker_id=speaker_id,reason=reason)
                fresh=False
            parts=[]
            voices=[]
        elif key in ('choices','choices_brainmeeting'):
            assert not parts
            for index,value in enumerate(args):
                text=brain[value] if key=='choices_brainmeeting' else value
                emit(key,[[number,[text]]],index=index,original=value)
    assert not parts
    catalog.append(dict(script=name,bundle=script['bundle'],sha256=script['sha256'],bundle_sha256=hashlib.sha256((work/'input'/script['bundle']).read_bytes()).hexdigest(),nodes=len(ids),first=before+1 if before<len(rows) else None,last=len(rows) if before<len(rows) else None))
lines=[item['output'] for item in rows]
payload=('\n'.join(lines)+'\n').encode('utf-8-sig')
summary=dict(title=title,lines=len(rows),characters=sum(map(len,lines)),longest=max(map(len,lines)),bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest(),kinds=Counter(item['kind'] for item in rows),names=Counter(item.get('reason') for item in rows),fragments=sum(len(item['parts']) for item in rows if item['kind']=='message'))
print(summary)
print('empty scripts',[item['script'] for item in catalog if not item['first']]);print('inherited',[(item['script'],item['batch']) for item in rows if item.get('reason')=='inherited' and not item['parts'][0][1][0].startswith(('「','（'))]);print('first',lines[:5]);print('unnamed',Counter(item['script'].split('_')[0] for item in rows if item['kind']=='message' and not item['speaker'] and item['output'].startswith('「')))
assert summary['fragments']==61380 and summary['kinds']=={'message':30242,'novel_text':10,'choices':175,'choices_brainmeeting':24}
candidate=work/(title+'.txt')
if '--publish' not in sys.argv:
    candidate.write_bytes(payload)
else:
    target=work/'results'/candidate.name
    evidence=work/'evidence'/(title+'_证据')
    assert not target.exists() and not evidence.exists() and candidate.read_bytes()==payload
    evidence.mkdir()
    for filename,value in [('summary',summary),('scripts',catalog),('characters',Counter(''.join(lines))),('branches',branches),('names',Counter(item['speaker'] for item in rows)),('tables',{key:tables[key] for key in ('advScript','memoryScenario','brainmeetingChoice','chapter','ending','character')})]:
        (evidence/(filename+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
    mapping=evidence/'lines.jsonl'
    mapping.write_bytes(''.join(json.dumps(item,ensure_ascii=False)+'\n' for item in rows).encode())
    with target.open('xb') as stream:stream.write(payload)
    actual=target.read_bytes()
    assert actual==payload
    previous=None
    for number,(line,record) in enumerate(zip(actual.decode('utf-8-sig').splitlines(),mapping.read_text(encoding='utf8').splitlines(),strict=True),1):
        item=json.loads(record)
        if previous!=item['script']:
            previous=item['script']
            lookup={node['Id']:node for node,path in walk(scripts[previous]['Functions'])}
        assert number==item['line'] and line==item['output']
        if 'batch' in item:
            assert lookup[item['batch']]['Name']=='batch'
            for source_id,args in item['parts']:assert lookup[source_id]['Contents']==args
            if item['speaker']:assert lookup[item['speaker_id']]['Contents'][0]==item['speaker']
        else:
            original=lookup[item['parts'][0][0]]['Contents'][item['index']]
            assert line==(brain[original] if item['kind']=='choices_brainmeeting' else original)
    print('verified',number)

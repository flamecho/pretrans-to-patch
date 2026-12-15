from night import *
import sys

title='[NS-JP]Nightshade／百花百狼'
scripts={name for name in assets if re.match(r'0\d_',name) and not name.endswith(('_chn','_eng'))}
localized={name.lower() for name in assets}
assert len(scripts)==111 and all(name.lower()+suffix in localized for name in scripts for suffix in ('_eng','_chn'))
edges={name:re.findall(r'^\s*\[next storage="([^"]+)\.ks"',assets[name],re.M) for name in scripts}
main={name for name in scripts if not re.search('_(ex|DLC)_',name)}
order=[]
while main:
    possible=main-set(target for source in main for target in edges[source])
    current=min(possible)
    order.append(current)
    main.remove(current)
order+=sorted(scripts-set(order),key=lambda name:('_DLC_' in name,name))
records=[]
stats=collections.Counter()
commands=collections.Counter()
branches=[]
for name in order:
    lines=assets[name].split('\n')
    labels={line.strip().split('|')[0]:number for number,line in enumerate(lines) if line.strip().startswith('*')}
    skip=set()
    if name=='01_gek_10':
        begin,end=labels['*name21'],labels['*name22']
        assert '[next target=*name22]' in lines[max(0,begin-6):begin]
        skip.update(range(begin,end))
        branches.append([name,None,begin+1,end+1,lines[begin:end]])
    for number,line in enumerate(lines):
        if 'isDefaultName' not in line or not line.strip().startswith('[next'):continue
        target=re.fullmatch(r'\[next target=(\*\w+) eval="!\(f.isDefaultName\)"\]',line.strip())[1]
        begin=labels[target]
        jump=[idx for idx in range(number+1,begin) if lines[idx].strip().startswith('[next target=')]
        assert len(jump)==1,(name,number,jump)
        end=labels[re.fullmatch(r'\[next target=(\*\w+)\]',lines[jump[0]].strip())[1]]
        assert number<begin<end and not skip.intersection(range(begin,end))
        skip.update(range(begin,end))
        branches.append([name,number+1,begin+1,end+1,lines[begin:end]])
    speaker=None
    block=[]
    def emit(choice=None):
        global speaker,block
        if not block:return
        original=[lines[idx] for idx in block]
        body=choice or ''.join(line.strip() for line in original)
        stats['ruby']+=len(re.findall(r"\[([^\[\]']+)'[^\]]+\]",body))
        stats['macro']+=body.count('[主人公]')
        body=re.sub(r"\[([^\[\]']+)'[^\]]+\]",r'\1',body.replace('[主人公]','槐'))
        badge=speaker[1] if speaker else ''
        display=badge.split('/')[-1]
        if display=='player':display='槐'
        if speaker:stats['empty' if not badge else 'alias' if '/' in badge else badge if badge=='player' else 'normal']+=1
        category='choice' if choice else 'named' if display else 'unnamed'
        stats[category]+=1
        stats[len(block)]+=1
        records.append(dict(line=len(records)+1,asset=name,src=[idx+1 for idx in block],speaker=speaker,raw=original,kind=category,text=display+body))
        speaker=None
        block=[]
    for number,line in enumerate(lines):
        if number in skip:continue
        part=line.strip()
        if part.startswith('[player 槐_照れ]【'):part=part[part.index('【'):]
        if not part or part.startswith((';','@','*')) or part=='【セピア終了】':
            emit()
            continue
        if part.startswith('【'):
            emit()
            assert speaker is None and part.endswith('】'),(name,number,part,speaker)
            speaker=[number+1,part[1:-1]]
            continue
        if part.startswith('[') and not part.startswith('[主人公]') and "'" not in part:
            emit()
            commands[part[1:].split(']')[0].split()[0]]+=1
            if part.startswith('[seladd '):
                assert not speaker
                block=[number]
                emit(re.search('text="([^"]+)"',part)[1].strip())
            continue
        block.append(number)
    emit()
    assert not speaker,(name,speaker)
print(stats,len(records),len(branches),len(order),sum(map(len,edges.values())),commands['select'])
for check in [lambda text:bool(re.search(r'[a-zA-Z\[\]【】;@*]',text)),lambda text:text.count('「')!=text.count('」'),lambda text:text.count('（')!=text.count('）'),lambda text:len(text)>85]:
    found=[(row['asset'],row['src'],row['text']) for row in records if check(row['text'])]
    print(len(found),found[:4])
print(collections.Counter('EX' if '_ex_' in row['asset'] else 'DLC' if '_DLC_' in row['asset'] else 'main' for row in records))
print(collections.Counter(char for row in records for char in row['text'] if not re.match('[ぁ-ヿ一-鿿]',char)))
if args.self_test:
    assert [row['text'] for row in records]==['槐「春だ」','？？？「風」','進む','槐']
    assert len(branches)==2
    print('PASS')
if args.export:
    evidence=args.export
    evidence.mkdir(exist_ok=False)
    output=evidence/(title+'.txt')
    for filename,items in [('lines',records),('branches',branches),('members',manifest)]:
        (evidence/(filename+'.jsonl')).write_text(''.join(json.dumps(item,ensure_ascii=False)+'\n' for item in items),encoding='utf8',newline='\n')
    (evidence/'flow.json').write_text(json.dumps(dict(order=order,edges=edges,commands=commands,counts=stats),ensure_ascii=False,indent=2),encoding='utf8')
    output.write_text(''.join(row['text']+'\n' for row in records),encoding='utf-8-sig',newline='\n')
    print(hashlib.sha256(output.read_bytes()).hexdigest(),output.stat().st_size)

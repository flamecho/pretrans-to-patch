import sys,json,re,collections
from pathlib import Path
sys.path.insert(0,'deps')
import networkx as nx
title='[PC-JP]女神の天秤 1.1'
scripts=json.loads(Path('scan.json').read_text('utf8'))
out=[]
excluded=[]
def pages(name,num,data):
    buffer=''
    start=0
    for pos,tag,val in data+[[data[-1][0]+1 if data else 0,'End','']]:
        if tag=='Char':buffer+=val
        if tag=='Var':
            assert 'NAME="主人公名前"' in val
            buffer+='サーシャ'
        if tag=='End' or tag=='Return' and val!=0 or tag=='Event' and val.split('\r')[0] in ('\x01PAUSE','MESEND'):
            if buffer.strip():
                raw=buffer.strip()
                label=re.match('【([^】]+)】',raw)
                speaker=label[1] if label else ''
                body=raw[label.end():].lstrip() if label else raw
                yield dict(source=name,cmd=num,start=start,end=pos,boundary=str(val),kind='extra' if name=='0000011A.lsb' else 'main',raw=buffer,speaker=speaker,text=speaker+body)
            start=pos+1
            buffer=''
for name in ['00000001.lsb','00000179.lsb','0000026E.lsb']:
    rows=scripts[name]
    graph=nx.DiGraph()
    graph.add_nodes_from(range(len(rows)))
    records={}
    for num,kind,mute,data in rows:
        assert not mute and rows[num][0]==num
        if kind=='Jump' and data.startswith('Jump '+name+':'):graph.add_edge(num,int(data.split(':')[1].split()[0]))
        if num+1<len(rows) and not (kind=='Jump' and data.split(' ',2)[2]=='1' or kind=='Exit' or data=='Wait 1 0 0'):graph.add_edge(num,num+1)
        if kind=='TextIns':records[num]=list(pages(name,num,data))
        if kind=='Calc' and 'AddArray(_tmp,' in data:records[num]=[dict(source=name,cmd=num,kind='choice',text=data.split('"')[1])]
    reach=nx.descendants(graph,0)|{0}
    print(name,len(reach))
    for num in nx.lexicographical_topological_sort(graph.subgraph(reach)):out.extend(records.get(num,[]))
    for num in sorted(set(records)-reach):excluded.extend(records[num])
for num,kind,mute,data in scripts['0000011A.lsb']:
    if kind=='TextIns' and (lines:=list(pages('0000011A.lsb',num,data))):
        index=458+(num-170)//5
        out.append(dict(source='0000011A.lsb',cmd=index,kind='extra_title',text=scripts['0000011A.lsb'][index][3].split('"')[-2]))
        out.extend(lines)
out.extend(json.loads(Path('novel.json').read_text('utf8')))
print('excluded',[(row['cmd'],row['text'][:50]) for row in excluded]);print(collections.Counter(row['kind'] for row in out));print(collections.Counter(row.get('speaker') for row in out));print(collections.Counter(row.get('boundary') for row in out))
for index,row in enumerate(out,1):
    row['line']=index
    text=row['text'];speaker=row.get('speaker','');body=text[len(speaker):]
    if speaker and not body.startswith(('「','（','『')) or '【' in text and row['kind']!='novel_title' or text.count('「')!=text.count('」'):print(index,text[:95])
for filename,items in [('map',out),('excluded',excluded)]:Path(filename+'.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in items),'utf8',newline='\n')
Path('候选').mkdir(exist_ok=True)
Path('候选',title+'.txt').write_text(''.join(row['text']+'\n' for row in out),'utf-8-sig',newline='\n')

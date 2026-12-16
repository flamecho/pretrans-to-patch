from parse import *
from display import render
def save(name,value):Path(name+'.json').write_text(json.dumps(value,ensure_ascii=False,indent=1),'utf8')
def strings(args):
    result=[]
    for key,flag,assign,offset,raw in args:
        if raw.startswith(b'M'):
            assert len(raw)==3+int.from_bytes(raw[1:3],'little')
            if len(raw)>5:result.append(raw[4:-1].decode('cp932'))
    return result
labels=full[r'ysbin\ysl.ybn'];targets={}
for match in re.finditer(rb'jouya_(?:main|(?:senri|mizuki)(?:_out|_other|_best)?)|omake[1-4]|choi[1-6]_(?:af|[abc])|senri_ni',labels):
    if labels[match.start()-1]==len(match[0]):targets[match[0].decode()]=struct.unpack_from('<II',labels,match.end()+4)
save('sources',[original,patched]);save('labels',targets)
save('scope',[dict(id=ident,path=path,cmds=len(scripts.get(ident,[])),text=sum(op==91 for line,op,args in scripts.get(ident,[])),selected=ident>=120) for ident,path in paths.items()])
out=[];excluded=[];names=collections.Counter();choices=[]
default=strings(scripts[123][7][2])[2];assert default=='末莉'
for ident in (123,120,121,122):
    parts=[];rows=scripts[ident];targets_now=[]
    for idx,(line,op,args) in enumerate(rows):
        if op==29 and args[0][-1][4:-1].upper()==b'ES.SEL.GO':targets_now=strings(args)[1:]
        if op==29 and args[0][-1][4:-1].upper()==b'ES.SEL.SET':
            options=strings(args)[1:];assert len(options)==len(targets_now)
            choices.append((ident,line,options,targets_now))
            for text,target in zip(options,targets_now):
                out.append(dict(id=ident,source_line=line,cmd=idx,kind='choice',text=text,target=target,destination=targets[target]))
        if op in (91,86):
            key,flag,assign,offset,raw=args[0]
            if op==91:
                assert flag==0 and len(args)==1
                value=raw.decode('cp932');assert value.encode('cp932')==raw
            elif raw==scripts[123][72][2][0][-1]:value=default
            else:
                assert len(raw)==33 and raw[24] in (240,243),(ident,idx,raw)
                value='\n'
            parts.append(dict(cmd=idx,op=op,offset=offset,raw=raw.hex(),value=value))
        if op!=64:continue
        assert parts
        text,speaker=render(parts)
        item=dict(id=ident,source_line=line,cmd=parts[0]['cmd'],wait=idx,kind='story',speaker=speaker,text=text,parts=parts)
        parts=[]
        if not text or (ident,line) in {(120,2270),(120,2957),(120,3650),(121,2855),(121,4009),(121,4012)}:
            item['reason']='empty' if not text else 'before_target';excluded.append(item);continue
        if ident==122 and text.startswith('☆小話'):
            assert (idx+1,ident) in targets.values();item['kind']='heading'
        if speaker:names[speaker]+=1
        if text.count('「')!=text.count('」'):print(ident,line,text[:80])
        out.append(item)
    assert not parts
for index,item in enumerate(out,1):item['line']=index
print(names,collections.Counter((item['id'],item['kind']) for item in out),len(out),len(excluded));print(targets)
save('excluded',excluded);save('choices',choices)
Path('map.jsonl').write_text(''.join(json.dumps(item,ensure_ascii=False)+'\n' for item in out),'utf8',newline='\n')
Path('候选').mkdir(exist_ok=True);dest=Path('候选',title+'.txt');dest.write_text(''.join(item['text']+'\n' for item in out),'utf-8-sig',newline='\n');print(dest.stat().st_size,sha(dest.read_bytes()))

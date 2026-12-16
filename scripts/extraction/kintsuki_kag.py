from pathlib import Path
import re,json,hashlib,collections,argparse
from dual_reading import interleave
parser=argparse.ArgumentParser(description='yotake-S Ver1.00 reader. Supply xp3_audit_extract output and ZIP inventory [[name,size,sha256], ...].')
parser.add_argument('--self-test',action='store_true',help='Run synthetic cases in memory')
parser.add_argument('--config',type=Path,default=Path(__file__).with_suffix('.json'))
parser.add_argument('--audit',type=Path,help='Directory containing xp3_inventory.json and xp3_text_verified')
parser.add_argument('--zip-list',type=Path,help='UTF-8 JSON ZIP inventory')
parser.add_argument('--out',type=Path,help='New output directory')
args=parser.parse_args()
profile=json.loads(args.config.read_text('utf8'))
title=profile['title']
if Path(title).name!=title or not title:parser.error('Invalid title')
root=(args.audit or Path('.'))/'xp3_text_verified'
def save(name,data):
    (ev/name).write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
names={name:name for name in ['アレイ','ヴラド','リンク','ゴロゴロ','？？？','幽霊']}
names.update({'ロッテ2':'ロッテ','Bアレイ':'アレイ','Bゴロ':'ゴロゴロ','Bリンク':'リンク','Bロッテ':'ロッテ','心の声':'','B心の声':''})
groups=[]; stats=collections.Counter(); scope={}; flags={}
def parse(path,sample=None):
    source=path.relative_to(root).as_posix(); data=path.read_text('cp932') if sample is None else sample; label=''; speaker=''; parts=[]; page=[]; script=False; target=''; enemy=''; badge=False
    def flush(end,more=False):
        nonlocal speaker,parts,page
        body=''.join(item[1] for item in parts).rstrip()
        if body:
            page.append(dict(source=source,label=label,start=parts[0][0],end=num,boundary=end,speaker=speaker,body=body,raw=lines[parts[0][0]-1:num]))
        parts=[]
        if not more:
            if page:
                first=page[0]; opening=first['body'][0]; close={'「':'」','『':'』'}.get(opening,'')
                for row in page:row['text']=row['body']
                first['text']=first['speaker']+first['text']
                if close and ''.join(row['body'] for row in page).count(opening)>''.join(row['body'] for row in page).count(close):page[-1]['text']+=close
                groups.append(page)
            page=[];speaker=''
    lines=data.splitlines(); num=0
    for num,line in enumerate(lines,1):
        if line.startswith(('@endscript','[endscript]')):script=False;continue
        if script or line.startswith(';') or not line:continue
        if line.startswith(('@iscript','[iscript]')):script=True;continue
        if line.startswith('*'):flush('label');label=line;continue
        if line.startswith('@'):raise ValueError(line)
        if line.startswith(('[image ','[trans ')) and line.count('"')%2:
            assert line.endswith(']') and line.count('[')==1
            continue
        for match in re.finditer(r'\[(?:[^"\]]|"[^"]*")*\]|[^\[]+',line):
            token=match[0]
            if not token.startswith('['):
                if token in ('|','*|',']',';'):continue
                if badge:speaker+=token
                else:parts.append((num,token))
                continue
            tag=token[1:-1].split()[0];attrs={key:quoted or plain for key,quoted,plain in re.findall(r'(\w+)=(?:"([^"]*)"|([^\s\]]+))',token)};stats[tag]+=1
            if tag in names or tag in ('名前','白名前','名前枠'):
                flush('name');speaker=names.get(tag,attrs.get('n','？？？' if tag!='名前枠' else ''));badge=tag=='名前枠'
            elif tag=='ウィン':badge=False
            elif tag=='ロッテ' and badge:speaker='ロッテ'
            elif tag in ('「','『','ロッテ'):parts.append((num,tag))
            elif tag in ('l','nl'):flush(tag,True)
            elif tag in ('ED','ep','p','cm','er','waitclick','↑ENDタイトル↑','s','jump','↓ENDタイトル↓','メッセ消す'):flush(tag)
            elif tag=='button':target=attrs.get('target','')
            elif tag=='選択肢':
                flush(tag);parts.append((num,attrs['caption']));flush('choice');groups[-1][0]['target']=target
            elif tag=='link':flush('prompt');target=attrs['target']
            elif tag=='endlink':flush('link');groups[-1][0]['target']=target
            elif tag=='ch' and not attrs['text'].startswith(('▽','▼')):parts.append((num,attrs['text']))
            elif tag in ('小タイ','ptext') and attrs.get('text')=='その頃……':flush(tag);parts.append((num,attrs['text']));flush(tag)
            elif tag=='eval':
                found=re.search("f.enemy='(.*?)'",token)
                if found:enemy=found[1]
                for flag in re.findall(r'sf\.(\w+)\s*=\s*1\b',token):flags.setdefault(flag,[]).append([source,num])
            elif tag=='emb' and '=' not in attrs['exp']:
                val={'f.enemy':enemy,'f.damage':'〈ダメージ〉','f.foo':'〈回復量〉'}[attrs['exp']];assert val;parts.append((num,val))
            elif tag.endswith('章表示') or tag=='終章前タイトル':
                flush(tag);parse(scripts[tag+'.ks'])
    flush('eof')
def order(path):
    stem=path.stem
    if stem=='op':return (0,'')
    if stem[0].isdigit():return (int(stem[:2]),stem)
    return (dict(arebato=1,BT=5,BT2=5,GBT=3,LBT=3,st=8,ED1=10).get(stem,3 if stem.startswith('goro') else 9),stem)
if args.self_test:
    parse(root/'test.ks','[名前][「]甲[nl]乙[ED]\n[心の声]丙[r]丁[ep]\n[名前枠][ロッテ][hr][ウィン][『]戊[ED]\n[選択肢 caption="左"]')
    result,layout=interleave([[row['text'] for row in group] for group in groups])
    if result!=['？？？「甲','乙」','？？？「甲乙」','丙丁','ロッテ『戊』','左'] or len(layout['pages'])!=1:raise ValueError(result)
    print('PASS')
    raise SystemExit
if not all((args.audit,args.zip_list,args.out)):parser.error('Supply --audit --zip-list --out')
inventory=json.loads((args.audit/'xp3_inventory.json').read_text('utf8'))
members=json.loads(args.zip_list.read_text('utf8'))
if inventory['source_sha256']!=profile['sha256'] or [profile['member'],inventory['source_size'],profile['sha256']] not in members:parser.error('Source mismatch')
inventory['source']=profile['member']
scripts={path.name:path for path in root.glob('*/*.ks')}
expected={item['name']:item['sha256'] for item in inventory['text_members'] if item['name'].lower().endswith('.ks')}
if len(scripts)!=119 or {path.relative_to(root).as_posix():hashlib.sha256(path.read_bytes()).hexdigest() for path in root.glob('*/*.ks')}!=expected:parser.error('KS inventory mismatch')
out=args.out
out.mkdir(exist_ok=False)
ev=out/'evidence';ev.mkdir()
save('xp3.json',inventory)
save('zip.json',members)
for path in sorted(root.glob('txt*/*.ks'),key=order)+[root/'AL/kai.ks']:
    if path.name!='コンプ.ks':parse(path)
rows=[]
for group in groups:
    rows.extend(group)
    if len(group)>1:rows.append(dict(text=''.join(row['text'] for row in group),boundary='merged',source=group[0]['source']))
output,layout=interleave([[row['text'] for row in group] for group in groups]);assert output==[row['text'] for row in rows]
with (ev/'lines.jsonl').open('w',encoding='utf8') as stream:
    for index,row in enumerate(rows,1):stream.write(json.dumps(dict(line=index,**row),ensure_ascii=False)+'\n')
counts=collections.Counter(row['source'] for row in rows)
for path in scripts.values():
    key=path.relative_to(root).as_posix();scope[key]=[hashlib.sha256(path.read_bytes()).hexdigest(),counts[key]]
ends=set(re.findall(r'sf\.(\w+)==0',scripts['END.ks'].read_text('cp932')));print(len(ends),ends-flags.keys());save('endings.json',{key:flags.get(key) for key in sorted(ends)})
save('scripts.json',scope);save('layout.json',layout);save('tags.json',stats)
dest=out/(title+'.txt');dest.write_bytes(('\n'.join(output)+'\n').encode('utf-8-sig'))
print(len(rows),len(layout['pages']),hashlib.sha256(dest.read_bytes()).hexdigest(),collections.Counter(row['boundary'] for row in rows))
print('named without quote',[(row['source'],row['start'],row['text'][:30]) for group in groups for row in group[:1] if row['speaker'] and not row['body'].startswith(('「','『'))][:15]);print(output[:5],output[-4:])

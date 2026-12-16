import sys,json,hashlib,collections
from pathlib import Path
sys.path.insert(0,'deps')
from livemaker.archive import LMArchive, LMArchiveDirectory
from livemaker.lsb import LMScript
arc=LMArchive('game.exe')
members=[]
scripts={}
for info in arc.infolist():
    raw=arc.read(info,decompress=False)
    assert len(raw)==info.compressed_size and LMArchiveDirectory.checksum(raw)==info.checksum,info.name
    meta=dict(vars(info),stored_sha256=hashlib.sha256(raw).hexdigest())
    members.append(meta)
    if info.name.lower().endswith(('.lsb','.txt')):
        data=arc.read(info)
        meta.update(size=len(data),sha256=hashlib.sha256(data).hexdigest())
        if info.name.lower().endswith('.txt'):
            print(info.name,data.decode('cp932'))
            continue
        script=LMScript.from_lsb(data,call_name=info.name)
        meta.update(version=script.version,commands=len(script.commands))
        rows=scripts[info.name]=[]
        for cmd in script.commands:
            kind=type(cmd).__name__
            row=[cmd.LineNo,kind,cmd.Mute]
            if kind=='TextIns':
                tokens=[]
                for index,glyph in enumerate(cmd.args['Text'].body):
                    tag=type(glyph).__name__.replace('TWd','').replace('Ope','')
                    if tag=='Char' and tokens and tokens[-1][1]=='Char':
                        tokens[-1][2]+=glyph.ch
                    else:
                        tokens.append([index,tag,getattr(glyph,'event',getattr(glyph,'break_type',str(glyph)))])
                row.append(tokens)
            else:
                row.append(str(cmd))
            rows.append(row)
        if info.name.startswith('0'):print(info.name,len(rows),flush=True)
Path('routes.json').write_text(json.dumps({name:[row[3] if row[1]!='TextIns' else 'TextIns' for row in rows] for name,rows in scripts.items() if name.startswith('0') or name=='ゲームメイン.lsb'},ensure_ascii=False),'utf8')
Path('scan.json').write_text(json.dumps(scripts,ensure_ascii=False),'utf8')
Path('members.json').write_text(json.dumps(members,ensure_ascii=False,indent=1),'utf8')

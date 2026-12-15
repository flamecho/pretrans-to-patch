"""Export and verify the original SZ_GAME scenario. All output paths must be new."""
import argparse
import csv
import hashlib
import io
import json
import re
import struct
from collections import Counter
from pathlib import Path

import disc
from scenario import parse, uint


TITLE = '[JP]桜坂一丁目一番地'
INDENT = {807,808,1179,1184,1185,1188,1189,1191,1197,1199,1200}
PROMPTS = {13715,13722,13728,13736,13744}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode('utf8')


def project(files, manifest):
    entries = manifest['installshield']['files']
    paths = {item['path'].lower() for item in entries}
    for item in entries:
        if item['selected']:
            check(digest(files[Path(item['path']).name.lower()]) == item['sha256'],item['path'])
    stats = {}
    for stem in ['title','main']:
        data = files[stem+'.sd']
        labels = struct.unpack('<4096I',files[stem+'.lb'])
        rows, commands, refs = parse(data, labels)
        stats[stem] = dict(bytes=len(data),sha256=digest(data),commands=len(commands),references=len(refs),
                           counts=Counter(f'{code:02X}' for code in commands.values()),lines=len(rows))
        if stem == 'title':
            check(not rows,'Unexpected title text')
    check(len(commands)==51188 and len(refs)==7911 and all(offset in commands for offset in labels),'SD targets')
    check(labels[620]==0x6f91 and (0x2f4f3,0x6f91) in refs and rows[0]['id']==0,'Conditional message')
    for index in range(512):
        event = uint(files['main.el'],index*4)
        event_id = uint(files['main.ev'],index*8344+8)
        gallery = uint(files['main.cg'],index*8344+8)
        if index < 56:
            check(commands[event]==0x56 and uint(data,event+1)==event_id==index,'Event reference')
        else:
            check(not event and not event_id,'Extra event')
        if index < 70:
            check(commands[gallery-1]==0x5a and uint(data,gallery)==index,'CG reference')
        else:
            check(not gallery,'Extra CG')
    messages = [row for row in rows if 'id' in row]
    check([row['id'] for row in messages]==list(range(13751)),'Message IDs')
    groups = Counter(row['offset'] for row in rows if 'option' in row)
    check(Counter(groups.values())=={2:37,3:1,4:12,5:13},'Options')
    stats['choice_groups'] = Counter(groups.values())
    stats['labels'] = sum(bool(value) for value in labels)
    stats['choice_targets'] = len({row['label'] for row in rows if 'option' in row})
    stats['names'] = Counter(row['name'] for row in messages)
    stats['fragments'] = Counter(len(row['parts']) for row in messages)
    stats['voice_unmatched'] = [row['id'] for row in messages if row['voice'] and row['voice'][2].replace('\\','/').lower() not in paths]
    stats['voice_count'] = sum(bool(row['voice']) for row in messages)
    stats['events'] = 56
    stats['gallery'] = 70
    stats['extra_empty_wait'] = [pos for pos,code in commands.items() if code==0x29]
    rows.sort(key=lambda row: 0x2f4f3 if row.get('id')==0 else row['offset'])
    removed = 0
    for line,row in enumerate(rows,1):
        ident = row.get('id')
        parts = row['parts'].copy()
        row['line'] = line
        row['source'] = 'main/main.sd'
        row['kind'] = 'option' if ident is None else 'prompt' if ident in PROMPTS else 'named' if row['name'] else 'unnamed'
        row['strip_indent'] = [index for index,text in enumerate(parts) if text.startswith('　') and ident in INDENT]
        for index in row['strip_indent']:
            parts[index] = parts[index][1:]
            removed += 1
        row['display_text'] = row['name']+''.join(parts)
        row['source_hex'] = data[row.get('field',row['offset']):row['end']].hex()
    check(removed==24,'Indentation')
    stats['types'] = Counter(row['kind'] for row in rows)
    stats['special_lines'] = {str(row['id']):row['line'] for row in messages if row['id'] in {0,1,1441,2890,2909,8236,8246,10976,13706,13713,13750}|PROMPTS}
    stats['lines'] = len(rows)
    return rows, stats


def ledger(rows):
    text = ''.join(row['display_text'] for row in rows)
    counts = Counter(text)
    first = {}
    for row in rows:
        for column,char in enumerate(row['display_text'],1):
            first.setdefault(char,(row['line'],column,row['offset']))
    output = io.StringIO(newline='')
    writer = csv.writer(output,lineterminator='\n')
    writer.writerow(['字符','Unicode','CP932','出现次数','首次行','首次列','脚本偏移'])
    for char in sorted(counts):
        check(ord(char)>127 and char!='\ufffd' and not 0xe000<=ord(char)<=0xf8ff and not 0xff61<=ord(char)<=0xff9f,repr(char))
        writer.writerow([char,f'U+{ord(char):04X}',char.encode('cp932').hex(),counts[char],*first[char]])
    return output.getvalue().encode('utf-8-sig')


def verify(data, labels, txt, mapping, table):
    check(txt.startswith(b'\xef\xbb\xbf') and txt.endswith(b'\n') and b'\r' not in txt,'TXT encoding')
    lines = txt.decode('utf-8-sig').splitlines()
    mapped = [json.loads(line) for line in mapping.decode('utf8').splitlines()]
    check(len(lines)==len(mapped)==13941 and all(line.strip() for line in lines),'Line count')
    source = []
    for match in re.finditer(rb'\x27([\x00-\xff]{2}\0\0)([^\0]{0,30})\0([\x01-\x06])', data):
        ident = int.from_bytes(match[1],'little')
        check(ident==len(source),'ID sequence')
        fields = data[match.end():match.end()+1024].split(b'\0',match[3][0])
        check(len(fields)==match[3][0]+1 and fields[-1].startswith(b'\x29'),'Message end')
        text = match[2].decode('cp932')+''.join(field.decode('cp932').removeprefix('　') for field in fields[:-1])
        source.append((match.start(),ident,None,text))
    check(len(source)==13751,'Source messages')
    for match in re.finditer(rb'\x32([\x02-\x05])(?=(?:..\0\0){2})',data,re.S):
        count = match[1][0]
        values = struct.unpack_from(f'<{count}I',data,match.end())
        if not all(0<value<898 for value in values):
            continue
        fields = data[match.end()+count*4:match.end()+1024].split(b'\0',count)
        if len(fields)!=count+1 or not fields[-1].startswith(b'\x33'):
            continue
        for index,field in enumerate(fields[:-1],1):
            source.append((match.start(),None,index,field.decode('cp932')))
    source.sort(key=lambda item:0x2f4f3 if item[1]==0 else item[0])
    check(len(source)==len(lines),'Source choices')
    for number, (original,row,line) in enumerate(zip(source,mapped,lines),1):
        check(original==(row['offset'],row.get('id'),row.get('option'),line) and line==row['display_text'] and number==row['line'],number)
        check(bytes.fromhex(row['source_hex'])==data[row.get('field',row['offset']):row['end']],number)
        if 'option' in row:
            label = uint(data,row['offset']+2+4*(row['option']-1))
            check(label==row['label'] and uint(labels,label*4)==row['target'],number)
    check(ledger(mapped)==table,'Character ledger')
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('text_dir',type=Path)
    parser.add_argument('report_dir',type=Path)
    parser.add_argument('--verify-only',action='store_true')
    args = parser.parse_args()
    files = disc.load(args.image)
    manifest = json.loads(args.manifest.read_bytes())
    rows, stats = project(files,manifest)
    txt = ''.join(row['display_text']+'\n' for row in rows).encode('utf-8-sig')
    mapping = ''.join(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n' for row in rows).encode('utf8')
    table = ledger(rows)
    lines = verify(files['main.sd'],files['main.lb'],txt,mapping,table)
    stats['characters'] = sum(map(len,lines))
    stats['unique'] = len(set(''.join(lines)))
    paths = [args.text_dir/(TITLE+'.txt')]+[args.report_dir/(TITLE+suffix) for suffix in ('_逐行映射.jsonl','_字符台账.csv','_结构核验.json')]
    stats['hashes'] = {path.name:digest(content) for path,content in zip(paths,[txt,mapping,table])}
    stats['hashes'][args.manifest.name] = digest(args.manifest.read_bytes())
    payloads = [txt,mapping,table,encoded(stats)]
    if not args.verify_only:
        check(all(path.parent.is_dir() and not path.exists() for path in paths),'Destination not empty or missing')
        for path,content in zip(paths,payloads):
            with path.open('xb') as output:
                output.write(content)
    actual = [path.read_bytes() for path in paths]
    check(actual==payloads,'Output comparison')
    verify(files['main.sd'],files['main.lb'],*actual[:3])
    print(json.dumps({key:value for key,value in stats.items() if key not in ('main','title','names')},ensure_ascii=False))


if __name__=='__main__':
    main()

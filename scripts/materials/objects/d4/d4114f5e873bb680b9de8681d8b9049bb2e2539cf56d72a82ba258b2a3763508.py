import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter

from read_ai import GAME, ROOT, LMArchive, save


commands = json.loads((ROOT / 'main.json').read_text(encoding='utf-8'))
assert all(row['line'] == index and not row['mute'] for index, row in enumerate(commands))
replays = {660:382, 672:547, 684:492, 696:596, 708:634}
exceptions = {(340,58):'ダイト', (404,7):'ゼン'}
pages = {}
counts = Counter()
for row in commands:
    if row['kind'] != 'TextIns':
        continue
    source = row['line']
    assert row['version'] == 102 and not row['conditions'] and not row['ruby']
    parts = []
    page_index = 0
    for offset, kind, value, condition in row['tokens']:
        assert condition is None
        if kind == 'TWdChar':
            parts.append((offset,value))
        elif kind == 'TWdOpeEvent':
            if value[0] in ('\x01PAUSE','\x01WAIT','MESEND'):
                assert not parts
                counts[value[0]] += 1
        elif kind == 'TWdOpeReturn' and value == '<BR>':
            counts['BR'] += 1
        else:
            assert kind == 'TWdOpeReturn' and value == '<PG>'
            counts['PG'] += 1
            raw = ''.join(text for pos, text in parts)
            if raw:
                match = re.match(r'^【([^】」]+)】', raw)
                name = match[1] if match else exceptions.get((source,page_index))
                if name and not match:
                    assert raw.startswith('【' + name + '」「')
                display = name + raw[len(name)+2:] if name else raw
                assert display.strip() and not re.search(r'[【】\r\n\x00-\x1f]', display)
                pages.setdefault(source,[]).append(dict(source=source, page=page_index, parts=parts,
                    pg_offset=offset, raw=raw, speaker=name, text=display))
            else:
                counts['empty'] += 1
            parts = []
            page_index += 1
    assert not parts

menus = {}
button_labels = {'ゼンルート':'ZenRoot', 'ダイトルート':'DaitoRoot'}
with LMArchive(GAME) as archive:
    for source in (392,526,567):
        resource = re.search(r'"([^"]+\.lpm)"',commands[source]['code'])[1]
        tree = ET.fromstring(archive.read(resource,skip_checksum=False).decode('cp932'))
        choices = []
        for index, item in enumerate(tree.findall('Button/Item')):
            text = item.findtext('Name')
            top = int(item.findtext('Top'))
            assert item.findtext('Path') == text + '.gal'
            assert not choices or top > choices[-1]['top']
            jump = commands[source+6+index]
            match = re.fullmatch(r'Jump 00000001\.lsb:(\d+) 選択値 == "(.+?)"',jump['code'])
            assert match[2] == text
            choices.append(dict(source=source,resource=resource,top=top,key=text,text=button_labels.get(text,text),
                                jump=jump['line'],target=int(match[1])))
        menus[source] = choices

visited = set()
order = []
def visit(label):
    if label == 26 or label in visited:
        return
    assert commands[label]['kind'] == 'Label'
    visited.add(label)
    for row in commands[label+1:]:
        if row['kind'] == 'Label':
            break
        if row['line'] in pages or row['line'] in menus:
            order.append(row['line'])
        if row['kind'] == 'Jump':
            visit(int(re.match(r'Jump 00000001\.lsb:(\d+)',row['code'])[1]))

visit(int(re.fullmatch(r'Jump 00000001\.lsb:(\d+) 選択値 == "スタート"',commands[41]['code'])[1]))
assert len(set(order)) == len(order) == 52
assert set(order) == (set(pages) - set(replays)) | set(menus)
for copy, original in replays.items():
    for copied, retained in zip(pages[copy],pages[original],strict=True):
        assert copied['raw'] == retained['raw']
        retained['replay'] = [copy,copied['page'],copied['pg_offset']]

records = []
for source in order:
    for record in (pages | menus)[source]:
        record['line'] = len(records)+1
        records.append(record)
assert len(records) == 3907
save('line_map.json',records)
story = [item for item in records if 'raw' in item]
data = (''.join(item['text']+'\n' for item in records)).encode('utf-8-sig')
output = ROOT.parent / '提取结果' / (GAME.parent.name+'.txt')
if output.exists() and output.read_bytes() != data:
    assert hashlib.sha256(output.read_bytes()).hexdigest() == '9348c12d06a1f7b24a53807dcf7f93fd813e209b07694e91b64177126c0bc799'
output.write_bytes(data)
print(order, counts)
print(Counter(item['speaker'] for item in story))
print(len(story),sum(len(item['raw']) for item in story),sum(len(item['text']) for item in records),len(data),hashlib.sha256(data).hexdigest())
print([(item['line'],item['text']) for item in records if 'resource' in item or (item['source'],item.get('page')) in exceptions])
print([(source, len(pages[source])) for source in replays])
print([(item['line'],len(item['raw'])) for item in pages[174]],max(len(item['raw']) for item in story if item['source']!=174))

import codecs
import hashlib
import io
import json
import xml.etree.ElementTree as ET
from collections import defaultdict

from read_ai import GAME, ROOT, LMArchive, LMScript


order = [174,18,146,152,180,186,204,210,158,220,226,236,246,252,258,268,274,280,286,292,
         298,308,314,392,404,417,423,429,435,492,410,567,578,584,590,596,164,612,622,628,
         634,320,330,340,350,356,526,537,547,362,372,382]
pages = defaultdict(list)
with LMArchive(GAME) as archive:
    stream = io.BytesIO(archive.read('00000001.lsb',skip_checksum=False))
    stream.name = '00000001.lsb'
    script = LMScript.from_file(stream)
    for command in script.commands:
        if command.type.name != 'TextIns':
            continue
        buffer = []
        for glyph in command['Text'].body:
            if glyph.type.name == 'TWdChar':
                buffer.append(glyph.ch)
            elif glyph.type.name == 'TWdOpeReturn':
                assert glyph.break_type in (0,1)
                if glyph.break_type == 1:
                    if buffer:
                        pages[command.LineNo].append(''.join(buffer))
                    buffer.clear()
            else:
                assert glyph.type.name == 'TWdOpeEvent'
                if glyph.event.split('\r')[0] in ('\x01PAUSE','\x01WAIT'):
                    assert not buffer
        assert not buffer
    for number, source in zip('１２３',(392,526,567)):
        data = archive.read('グラフィック\\選択肢\\選択肢'+number+'.lpm',skip_checksum=False)
        items = ET.fromstring(data.decode('cp932')).findall('Button/Item')
        pages[source] = [item.findtext('Path').removesuffix('.gal') for item in sorted(items,key=lambda obj:int(obj.findtext('Top')))]
        if source == 567:
            assert pages[source] == ['ゼンルート','ダイトルート']
            pages[source] = ['ZenRoot','DaitoRoot']
for copy, source in zip((660,672,684,696,708),(382,547,492,596,634)):
    assert pages.pop(copy) == pages[source]
assert set(order) == set(pages)
output = ROOT.parent/'提取结果'/(GAME.parent.name+'.txt')
data = output.read_bytes()
assert data.startswith(codecs.BOM_UTF8) and b'\r' not in data and data.endswith(b'\n')
lines = data.decode('utf-8-sig').splitlines()
records = json.loads((ROOT/'line_map.json').read_text(encoding='utf-8'))
assert len(lines) == len(records) == data.count(b'\n') == 3907
expected = [(source,text) for source in order for text in pages[source]]
for index, ((source, raw), text, record) in enumerate(zip(expected,lines,records,strict=True),1):
    assert record['source'] == source and record['line'] == index and record['text'] == text
    assert text.strip() and not any(char in text for char in '【】\ufeff\ufffd')
    if raw.startswith('【'):
        assert (raw[1:].replace('】','',1) if '】' in raw else raw[1:].replace('」「','「',1)) == text
    else:
        assert raw == text
    if 'parts' in record:
        assert raw == record['raw'] == ''.join(part[1] for part in record['parts'])
print('Verified', len(lines),hashlib.sha256(data).hexdigest())

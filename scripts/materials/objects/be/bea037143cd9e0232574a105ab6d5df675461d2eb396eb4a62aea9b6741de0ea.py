from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import json
import re
import struct


ROOT = Path(__file__).resolve().parent
TITLE = '[JP]暗い日曜日－Sombre Dimanche－'
SOURCE, = (ROOT / 'data').rglob('nscript.dat')
OUTPUT = ROOT.parent / '提取结果' / (TITLE + '.txt')
RANGES = [(1294,1461),(1584,1702),(2776,3002),(3341,3635),(3963,4088),
          (5966,6145),(7086,7296),(7600,7689),(8568,8865),(8081,8550),
          (9853,9956),(10187,10416),(10751,11043),(12668,12852),(11078,11185),
          (11570,11719),(11738,11910),(12053,12232),(12444,12649),(12972,13445)]


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding='utf8')


def media():
    archive = SOURCE.with_name('arc.nsa').read_bytes()
    count, base = struct.unpack_from('>HI', archive)
    cursor, end = 6, base
    index = {}
    for number in range(count):
        stop = archive.index(0, cursor)
        name = archive[cursor:stop].decode('cp932')
        mode, offset, size, unpacked = struct.unpack_from('>BIII',archive,stop+1)
        cursor = stop + 14
        assert name not in index and base + offset == end
        index[name] = dict(number=number, mode=mode, offset=end, size=size, unpacked=unpacked,
                           sha256=sha256(archive[end:end+size]).hexdigest())
        end += size
    assert cursor == base and end == len(archive) and count == 610
    save('media.json',index)
    return index


def extract():
    raw = SOURCE.read_bytes()
    assert sha256(raw).hexdigest() == '71866520ccc7c479ff402fa3e98946088358653f7f8fd4c10741d56d3fdb890e'
    plain = bytes(byte ^ 0x84 for byte in raw)
    script = plain.decode('cp932')
    assert script.encode('cp932') == plain
    lines = [''] + script.splitlines()
    assert len(lines) == 18412 and lines[102].strip() == 'linepage'
    offsets = [0]
    cursor = 0
    for line in plain.splitlines(keepends=True):
        offsets.append(cursor)
        cursor += len(line)
    assert cursor == len(raw)
    index = media()
    labels = {line: number for number,line in enumerate(lines) if line.startswith('*')}
    assert len(labels) == 205
    rows = []
    story = []
    replays = defaultdict(list)
    pictures = []
    choices = []
    chapter = 0
    stage = 0
    for number, line in enumerate(lines):
        if line.startswith('*'):
            label = line
        if number < 1049 or not line.strip():
            continue
        if line.startswith('*ending_'):
            chapter = int(line[8:])
        if line.startswith('*log_'):
            stage = int(line[5:])
        if line.startswith('*cg_mode'):
            break
        base = dict(source=number, label=label, offset=offsets[number])
        if line.startswith('csel'):
            pairs = re.findall(r'"([^"]+)",(\*\w+)',line)
            assert pairs and ','.join(f'"{text}",{target}' for text,target in pairs) == line[4:].strip()
            for order,(text,target) in enumerate(pairs,1):
                record = dict(**base,kind='choice',order=order,text=text,target=target,jump=labels[target])
                rows.append(record)
                choices.append(record)
        elif line.startswith('btn '):
            button = int(line.split(',')[0][4:])
            match, = [re.fullmatch(r'if %0=\d+ (?:go(?:to|sub)) (\*video_0_\d)',code) for code in
                      lines[number+1:number+18] if code.startswith(f'if %0={button} ')]
            target = match[1]
            tape = int(target[-1])
            name = f'system\\log{stage}.jpg'
            assert name in index and tape <= stage
            rows.append(dict(**base,kind='tape',button=button,image=name,target=target,jump=labels[target],
                             text=f'PM{2+24*(tape-1)} 59 SUN'))
        elif line.startswith('yesnobox '):
            assert number == 11059
            rows.append(dict(**base,kind='confirm',text=line.split('"')[1],targets=[labels['*yes'],labels['*no']]))
        elif line.startswith('#') or not line[0].isascii():
            assert re.fullmatch(r'(?:[^\x00-\x7f]|[@\\ ]|#[0-9a-f]{6})+',line)
            start = 0
            for marker in re.finditer(r'[@\\]|\Z',line):
                fragment = line[start:marker.start()]
                if not fragment and marker.start() == len(line):
                    break
                text = re.sub(r'#[0-9a-f]{6}','',fragment).lstrip('　 ')
                assert text and not re.search(r'[@\\#$%\r\n]',text)
                record = dict(**base,kind='story',start=start,raw=fragment,text=text,
                              boundary=marker.group() or 'linepage',byte=offsets[number]+len(line[:start].encode('cp932')))
                if chapter:
                    replays[chapter].append(record)
                else:
                    story.append(record)
                    rows.append(record)
                start = marker.end()
        elif line.startswith('bg') and 'text\\' in line:
            name = line.split('"')[1]
            assert name in index
            pictures.append(dict(**base,image=name,ending=chapter))
        elif not line.isascii():
            assert line.startswith('mov $scene_name,')
    assert len(story) == 6161 and len(choices) == 43 and len(replays) == 20
    matches = []
    for ending,(first,last) in enumerate(RANGES,1):
        original = [item for item in story if first <= item['source'] <= last]
        for item,copy in zip(original,replays[ending],strict=True):
            assert item['boundary'] == copy['boundary']
            same = item['raw'] == copy['raw']
            if not same:
                assert item['raw'].replace('湧','沸') == copy['raw']
                copy.update(kind='variant',original=item['source'])
                rows.append(copy)
            matches.append(dict(ending=ending,main=item['byte'],replay=copy['byte'],same=same))
    assert len(matches) == 2346 and sum(item['same'] for item in matches) == 2343
    positions = {1067:3843,1068:3843,2127:2334,10744:11068}
    rows.sort(key=lambda item:positions.get(item['source'],item['source']))
    for number,item in enumerate(rows,1):
        item['line'] = number
    counts = Counter(item['kind'] for item in rows)
    assert counts == dict(story=6161,choice=43,tape=9,confirm=1,variant=3)
    save('lines.json',rows)
    save('replays.json',matches)
    save('pictures.json',pictures)
    text = ''.join(item['text']+'\n' for item in rows)
    data = text.encode('utf-8-sig')
    assert not OUTPUT.exists() or OUTPUT.read_bytes() == data
    OUTPUT.write_bytes(data)
    print(counts, len(rows), len(text)-len(rows), len(data), sha256(data).hexdigest())
    print(Counter(item['boundary'] for item in story),sum(item['start']>0 for item in story))
    print('longest',max((len(item['text']),item['line'],item['source']) for item in story))
    print('special',[(item['line'],item['source']) for item in rows if item['kind'] in ('variant','confirm','tape') or item['source'] in (1641,2986,3400,2135,2127,10744,6798,12414)])
    print('images',len([item for item in pictures if not item['ending']]),len(set(item['image'] for item in pictures if not item['ending'])))


if __name__ == '__main__':
    extract()

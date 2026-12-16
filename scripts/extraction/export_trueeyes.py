"""Read Littlebird TrueEyes PC 2.0 data.sgbpack and create five new evidence and reading files."""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import re
import runpy

from _lib.safeio import preflight_targets, write_new

PACK = '3690f95591e286cdd3ff36ee5ca1d121213bcca6e0011d066c8dec0e318d8328'
TEXT = '6a58a0be7c7fcf984c128b048d3ce2964e8e1d34aa2d3fa51e4aabf6ad78b268'
LIB = '034f4840c1e78b2f620f837d53dfb48357444e8fe43f6882b36f962f8b8f7743'
CHOICES = {
    'map/Map_013.sgr': {2113}, 'map/Map_021.sgr': {12193, 48225, 50946, 110518},
    'map/Map_022.sgr': {21341, 26095}, 'map/Map_023.sgr': {23364},
    'map/Map_025.sgr': {19721, 23517}, 'map/Map_028.sgr': {10658},
}
SYSTEM = ('ゲームを終了してタイトル画面に戻りますか？', 'このシーンをスキップしますか？',
          'リトライしますか？', 'このバトルステージを最初からやり直しますか？',
          'このバトルステージを終了してメニュー画面に戻りますか？', 'このバトルステージをスキップしますか？',
          'セーブしますか？', 'ゲームを中断してエクストラルームに戻りますか？', 'エンドロールをスキップしますか？')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def library():
    path = Path(__file__).resolve().parents[1]/'materials'/'objects'/LIB[:2]/(LIB+'.py')
    if digest(path.read_bytes()) != LIB:
        raise ValueError('SGB reader digest mismatch')
    return runpy.run_path(str(path))


def render(raw):
    return re.sub(r'\\r\[[^\]]+\]', '', raw.replace(r'\h[000]', 'アトリ').replace(r'\i', ''))


def project(filename, index, command):
    opcode, attrs = command['op'], command['attrs']
    strings = [attr['v'] for attr in attrs if attr['t'] == 3]
    if opcode == 30 and command['offset'] in CHOICES.get(filename, set()):
        if len(strings) != attrs[0]['v']:
            raise ValueError('Choice count mismatch')
        return 'choice', list(enumerate(strings, 1))
    if opcode == 44 and filename == 'map/Map_032.sgr':
        return 'telop', [(1, render(strings[0]).replace('\r\n', ''))]
    if opcode == 29:
        raw, = strings
        if not raw.strip():
            return 'blank', []
        if (index >= 825 or index in (19, 126, 127, 128, 130, 132)) and not raw.startswith(SYSTEM):
            lines = render(raw).split('\r\n')
            pages = []
            for start in range(0, len(lines), 3):
                text = ''.join(line.strip('　 ') for line in lines[start:start+3])
                if text:
                    pages.append((start//3+1, text))
            return 'message', pages
    return 'interface', []


def extract(path):
    if digest(path.read_bytes()) != PACK:
        raise ValueError('Unsupported data.sgbpack SHA-256')
    reader = library()
    archive = reader['Archive'](path)
    members = [dict(name=item.filename, size=item.file_size, crc32=f'{item.CRC:08X}',
                    offset=item.header_offset) for item in archive.zip.infolist()]
    result = reader['parse_archive'](archive, event_direction=True, resource_versions=(7, 8, 9))
    files = {name: archive.read(name) for name in result['files']}
    events = {sheet['script']: (event, sheet) for event in result['events'] for sheet in event['sheets']}
    if len(events) != 1832 or [hero['name'] for hero in result['heroes']] != ['アトリ']:
        raise ValueError('Unexpected event or hero table')
    rows, audit, stats = [], [], Counter()
    for index, script in enumerate(result['scripts']):
        event, sheet = events[script['guid']]
        filename = script['file']
        for command in script['commands']:
            opcode, offset = command['op'], command['offset']
            if opcode not in (26, 29, 30, 44):
                continue
            stream = reader['Reader'](files[filename])
            stream.pos = offset
            if (stream.integer(), stream.integer(), stream.attrs()) != (opcode, command['indent'], command['attrs']):
                raise ValueError('Command replay mismatch')
            category, parts = project(filename, index, command)
            stats[f'{opcode}_{category}'] += 1
            ref = dict(file=filename, event=event['name'], event_guid=event['guid'], sheet=sheet['name'],
                       script=script['guid'], index=command['index'], offset=offset, op=opcode)
            audit.append(dict(**ref, category=category, attrs=command['attrs'],
                              raw_hex=files[filename][offset:stream.pos].hex(),
                              lines=list(range(len(rows)+1, len(rows)+1+len(parts)))))
            for ordinal, text in parts:
                rows.append(dict(**ref, line=len(rows)+1, kind=category, part=ordinal, text=text))
    output = ''.join(row['text']+'\n' for row in rows).encode('utf-8-sig')
    if (len(members), len(files), len(audit), len(rows), digest(output)) != (2302, 61, 4875, 4787, TEXT):
        raise ValueError('Unexpected display coverage or text hash')
    manifest = dict(pack_sha256=PACK, txt_sha256=TEXT, size=len(output), lines=len(rows), counts=stats,
                    commands=result['command_counts'], hero=result['heroes'], maps=result['maps'],
                    sgr={name: dict(sha256=digest(data), version=int.from_bytes(data[11:13], 'little'))
                         for name, data in files.items()})
    return output, rows, audit, members, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('directory', type=Path, help='Existing output directory for new files only')
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error('Output directory must exist')
    names = ('[PC-JP]Littlebird TrueEyes.txt', 'lines.jsonl', 'display.jsonl', 'members.json', 'manifest.json')
    paths = preflight_targets([args.directory/name for name in names], [args.pack])
    for path, value in zip(paths, extract(args.pack)):
        if path.suffix == '.jsonl':
            value = ''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in value).encode()
        elif path.suffix == '.json':
            value = json.dumps(value, ensure_ascii=False, indent=2).encode()
        write_new(path, value)


if __name__ == '__main__':
    main()

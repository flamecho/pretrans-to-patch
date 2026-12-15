import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from livemaker.archive import LMArchive
from livemaker.lsb import LMScript
from loguru import logger


ROOT = Path(__file__).resolve().parent
GAME = ROOT / '[JP]哀紡ぎ、哀映し' / '哀紡ぎ、哀映し.exe'
logger.remove()


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding='utf-8')


def scan():
    scripts = {}
    inventory = {}
    kinds = Counter()
    samples = {}
    with LMArchive(GAME) as archive:
        entries = archive.infolist()
        print(archive.version, archive.archive_offset, entries[0]._offset, len(entries), flush=True)
        for index, entry in enumerate(entries):
            name = entry.name
            finish = entry._offset + entry.compressed_size
            expected = entries[index+1]._offset if index+1 < len(entries) else GAME.stat().st_size - archive.archive_offset - 6
            assert finish == expected, (name, finish, expected)
            raw = archive.read(name, skip_checksum=False)
            inventory[name] = {'offset':entry._offset, 'size':len(raw), 'packed':entry.compressed_size,
                               'sha256':hashlib.sha256(raw).hexdigest()}
            if not name.endswith('.lsb'):
                continue
            stream = io.BytesIO(raw)
            stream.name = name
            script = LMScript.from_file(stream)
            assert stream.tell() == len(raw)
            commands = []
            for cmd in script.commands:
                item = dict(line=cmd.LineNo, kind=cmd.type.name, indent=cmd.Indent, mute=cmd.Mute)
                if cmd.type.name != 'TextIns':
                    item['code'] = str(cmd)
                else:
                    text = cmd['Text']
                    item['params'] = [str(cmd[key]) for key in ('Target','Hist','Wait','StopEvent')]
                    item['version'] = text.version
                    item['conditions'] = [str(cond) for cond in text.conditions or []]
                    item['ruby'] = [dec.ruby for dec in text.decorators if dec.ruby]
                    tokens = []
                    for glyph_index, glyph in enumerate(text.body):
                        kind = glyph.type.name
                        if kind not in samples:
                            samples[kind] = str(vars(glyph))[:350]
                        kinds[kind] += 1
                        if kind == 'TWdChar':
                            value = glyph.ch
                        elif kind == 'TWdOpeEvent':
                            value = glyph.event.split('\r\n')
                        else:
                            value = str(glyph)
                        condition = getattr(glyph, 'condition', None)
                        if kind == 'TWdChar' and tokens and tokens[-1][1] == kind and tokens[-1][3] == condition:
                            tokens[-1][2] += value
                        else:
                            tokens.append([glyph_index,kind,value,condition])
                    item['tokens'] = tokens
                commands.append(item)
            scripts[name] = commands
            inventory[name].update(version=script.version, commands=len(commands), rebuilt=script.to_lsb()==raw)
            if name == '00000001.lsb':
                save('main.json', commands)
                print(kinds,samples,flush=True)
    save('inventory.json', inventory)
    save('scripts.json', scripts)
    print(len(inventory),len(scripts), kinds, [key for key, info in inventory.items() if info.get('rebuilt') is False][:6])


if __name__ == '__main__':
    scan()

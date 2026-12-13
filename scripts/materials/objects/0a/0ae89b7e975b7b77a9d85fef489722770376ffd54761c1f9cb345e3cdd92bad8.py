"""Inspect GAME.cpk metadata through the original encrypted RomFS."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import re
from night_ns_resources import ResourceReader
from prepare_bws_translation import CPK
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_0d5a09348e')

def main():
    source = next(Path(_ptp_config.value('input_9124fe5f18')).glob('*BLACK WOLVES SAGA*.xci'))
    rr = ResourceReader(source, WORK / 'dictionary_v0.2.1/source_probe')
    try:
        offset, length = rr.entries['CONTENTS/GAME.cpk']
        prefix = WORK / 'dictionary_v0.2.1/GAME.cpk.prefix'
        prefix.write_bytes(rr.fs.read(offset, min(length, 4 * 1024 * 1024)))
        archive = CPK(str(prefix))
        rows = [{k: v for k, v in row.items() if k in ('name', 'offset', 'FileSize', 'ExtractSize')} for row in archive.entries]
        print('MEMBERS', len(rows))
        print('MATCHES', [r for r in rows if re.search('dict|word|tips|diction|gloss|yougo', r['name'], re.I)])
        print('SYSTEM', [r for r in rows if re.search('system|window|ui/', r['name'], re.I)][:80])
        (WORK / 'dictionary_v0.2.1/game_members.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
        archive.f.close()

        class RangeFile:

            def __init__(self):
                self.pos = 0

            def seek(self, pos, whence=0):
                self.pos = pos if whence == 0 else self.pos + pos if whence == 1 else length + pos
                assert 0 <= self.pos <= length
                return self.pos

            def read(self, size=-1):
                size = length - self.pos if size < 0 else min(size, length - self.pos)
                data = rr.fs.read(offset + self.pos, size)
                self.pos += len(data)
                return data

            def close(self):
                pass
        archive.f = RangeFile()
        for row in archive.entries:
            if re.search('(?:glossary|word_(?:00|01|02|title))\\.tid$', row['name']):
                blob = archive.raw(row)
                destination = WORK / 'dictionary_v0.2.1/game_source' / row['name']
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(blob)
                print('EXTRACT', row['name'], len(blob), blob[:128].hex())
    finally:
        rr.close()
if __name__ == '__main__':
    main()

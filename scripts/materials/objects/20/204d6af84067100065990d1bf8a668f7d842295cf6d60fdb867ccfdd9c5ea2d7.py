"""Extract only structured UI text resources from the title's verified LIBP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from collections import Counter
import hashlib
import json
import mmap
import struct
import sys
import time
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import GAME, REPORT, save, progress
sys.path.insert(0, _ptp_config.value('input_d3094f4c08'))
import malie_extract as codec

def main():
    inventory = json.loads((REPORT / 'game-archive-inventory.json').read_text('utf8'))
    entries = inventory['entries']
    selected = [row for row in entries if Path(row[0]).suffix.lower() in ('.svg', '.csv', '.txt', '.ini', '.dat')]
    result = []
    previous = time.monotonic()
    with (GAME / 'data/game.dat').open('rb') as stream:
        archive = mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ)
        for name, offset, size in selected:
            assert 0 <= offset <= offset + size <= len(archive)
            path = WORK / 'structured-resources' / name
            assert path.resolve().is_relative_to((WORK / 'structured-resources').resolve())
            raw = codec.read_decrypt(archive, inventory['key_index'], offset, size)
            assert len(raw) == size
            if name.endswith('.svg'):
                assert b'<svg' in raw or b'<SVG' in raw, (name, raw[:100])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            result.append({'member': name, 'offset': offset, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest(), 'path': str(path)})
            if time.monotonic() - previous > 45:
                print(f'Extracted {len(result)}/{len(selected)} structured resources', flush=True)
                previous = time.monotonic()
    save(REPORT / 'structured-resource-extraction.json', result)
    progress(f'已独立解密并校验LIBP内{len(entries)}项目录，提取{len(result)}项SVG/CSV等结构化资源；开始分别追踪正文、名札、回看、系统及图鉴的实际字体与文字。')
    print(json.dumps({'status': 'PASS', 'archive_members': len(entries), 'structured_resources': len(result), 'types': dict(Counter((Path(row['member']).suffix for row in result)))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

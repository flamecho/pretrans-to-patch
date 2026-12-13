raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_224c18a21d'))
from revision_common import *
import struct, re
data = (WORK / 'original_CORE.dec').read_bytes()
for i in range(64):
    r = data[i * 64:(i + 1) * 64]
    name = r[16:].split(b'\x00', 1)[0].decode('ascii')
    if name not in ('EVENTTITLE.BIN', 'STORYFLOW.BIN', 'BGDESC.BIN', 'ITEM_LIST.BIN', 'QT_LIST.BIN', 'CHOICE.BIN'):
        continue
    off, size = struct.unpack_from('<II', r, 4)
    asset = data[off:off + size]
    (WORK / f'original_{name}').write_bytes(asset)
    strings = []
    for match in re.finditer(b'(?:[\\x20-\\x7e]|[\\xc2-\\xdf][\\x80-\\xbf]|[\\xe0-\\xef][\\x80-\\xbf]{2}){3,}', asset):
        try:
            text = match.group().decode('utf8')
        except UnicodeDecodeError:
            continue
        if re.search('[ぁ-ヿ一-鿿]', text):
            strings.append({'offset': match.start(), 'text': text})
    save(REPORT / f'core-text-{name}.json', {'bytes': len(asset), 'candidate_strings': strings})
    print(name, len(asset), len(strings), json.dumps(strings[:12], ensure_ascii=False))
    if name == 'EVENTTITLE.BIN':
        print(asset[:240].hex())

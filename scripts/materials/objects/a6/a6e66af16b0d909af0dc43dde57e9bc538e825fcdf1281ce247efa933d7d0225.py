"""Read-only locate the installed Switch standard-font archive; no game launch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import contextlib
from io import StringIO
import json
from pathlib import Path
import struct
import sys
W = Path(__file__).resolve().parent
S = Path(_ptp_config.value('input_7a0e291960'))
sys.path[:0] = [str(W / 'deps'), str(S)]
import switch_nca as sn
keys = sn.load_keys(_ptp_config.value('input_32c692a625'))
header = bytes.fromhex(keys['header_key'])
folder = Path(_ptp_config.value('input_a1be82b6dd'))
found = []
failed = 0
for p in sorted(folder.glob('*.nca')):
    if p.name.endswith('.cnmt.nca'):
        continue
    with p.open('rb') as f:
        raw = f.read(1024)
    try:
        d = raw if raw[512:516] in (b'NCA3', b'NCA2') else sn.xts_decrypt(header[:16], header[16:], 0, raw)
        if d[512:516] not in (b'NCA3', b'NCA2'):
            failed += 1
            continue
        title = struct.unpack_from('<Q', d, 528)[0]
        if 72057594037930000 <= title <= 72057594037930015:
            found.append(dict(path=str(p), title_id=f'{title:016X}', content_type=d[517], bytes=p.stat().st_size, key_index=d[519]))
    except Exception:
        failed += 1
(W / 'system_font_archive_inventory.json').write_text(json.dumps(dict(font_archives=found, failed_headers=failed), ensure_ascii=False, indent=2), 'utf-8')
print(json.dumps(found, ensure_ascii=False, indent=2))
print('failed_headers', failed)

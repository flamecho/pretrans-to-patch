raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_0eea8b3d2b'))
from revision_common import *
import native_font_preview as native
from fontTools.ttLib import TTFont
import struct, gzip
manifest = json.loads((REPORT / 'font-preview-manifest-r2-bold700.json').read_text('utf-8'))
frozen = json.loads(gzip.decompress((WORK / 'frozen-reviewed-messages.json.gz').read_bytes()))
for profile in manifest['profiles']:
    cmap = TTFont(profile['font_metadata']['path']).getBestCmap()
    all_chars = []
    bad = []
    for k in native.read_rows(WORK / f"original_{profile['map']}"):
        try:
            c = k.to_bytes(4, 'big')[1:].rstrip(b'\x00').decode('utf8')
        except UnicodeDecodeError:
            c = ''
        if len(c) != 1:
            bad.append(hex(k))
        else:
            all_chars.append(c)
    print(profile['id'], 'native', len(all_chars), 'bad', bad, 'missing', [(c, hex(ord(c))) for c in all_chars if ord(c) not in cmap])

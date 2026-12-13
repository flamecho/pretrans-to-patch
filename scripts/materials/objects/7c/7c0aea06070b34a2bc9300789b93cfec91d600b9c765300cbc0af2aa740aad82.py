raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import struct, json, hashlib
from PIL import Image
work = Path(_ptp_config.value('input_2cb5508f07'))
for label, source in [('original', work / 'original_CORE.dec'), ('patch', work / 'patch_CORE.dec')]:
    data = source.read_bytes()
    assert len(data) >= 4096
    assets = {}
    for i in range(64):
        row = data[i * 64:(i + 1) * 64]
        name = row[16:64].split(b'\x00', 1)[0].decode('ascii')
        if not name:
            continue
        off, size = struct.unpack_from('<II', row, 4)
        assert 4096 <= off and off + size <= len(data), (name, off, size, len(data))
        if name in ('KERNING.BIN', 'FONT.DDS', 'KERNING_ENTRY.BIN', 'FONT_ENTRY.DDS', 'KERNING_NAME.BIN', 'FONT_NAME.DDS', 'KERNING_NAME_W.BIN', 'FONT_NAME_W.DDS'):
            path = work / f'{label}_{name}'
            path.write_bytes(data[off:off + size])
            assets[name] = {'offset': off, 'size': size, 'sha256': hashlib.sha256(data[off:off + size]).hexdigest()}
    for name in ('FONT.DDS', 'FONT_ENTRY.DDS', 'FONT_NAME.DDS', 'FONT_NAME_W.DDS'):
        im = Image.open(work / f'{label}_{name}')
        print(label, name, 'PIL', im.format, im.size, im.mode, im.getpixel((0, 0)))
    print(json.dumps({label: {'bytes': len(data), 'assets': assets}}, ensure_ascii=False))

"""Inventory shipped regression candidates and recoverable work, without mutation."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import shutil
import struct
import zipfile
ROOT = Path(_ptp_config.value('input_4cd885b47f'))
OUT = Path(_ptp_config.value('input_b737e7d57e'))
KEYS = _ptp_config.value('keys_37f6f547d7')

def main():
    print('DISK', shutil.disk_usage(ROOT))
    for p in OUT.glob('*.zip'):
        if not any((k in p.name for k in KEYS)):
            continue
        with zipfile.ZipFile(p) as z:
            print('\nZIP', p.name, p.stat().st_size)
            print('PAYLOAD', [(i.filename, i.file_size) for i in z.infolist() if i.filename.startswith('atmosphere/')])
            if '校验报告.json' in z.namelist():
                r = json.loads(z.read('校验报告.json'))
                for key in ('source', 'source_manifest', 'title_id', 'application_version', 'update_version', 'version', 'patch_version'):
                    if key in r:
                        val = r[key]
                        if isinstance(val, dict):
                            val = {k: v for k, v in val.items() if k in ('romfs', 'resources', 'fonts', 'application_id', 'effective_version')}
                        print(key, json.dumps(val, ensure_ascii=False))
    print('\nRECYCLED WORK')
    for sid in Path(_ptp_config.value('input_2acb1ef510')).iterdir():
        if not sid.is_dir():
            continue
        try:
            files = list(sid.glob('$I*'))
        except PermissionError:
            continue
        for p in files:
            try:
                b = p.read_bytes()
                ver = struct.unpack_from('<Q', b)[0]
                text = b[28 if ver == 2 else 24:].decode('utf-16-le').rstrip('\x00')
                if _ptp_config.value('input_8a4270795a') not in text and _ptp_config.value('input_4cdf00350a') not in text:
                    continue
                actual = p.with_name('$R' + p.name[2:])
                print(text, str(actual), actual.exists())
            except (OSError, UnicodeError, struct.error):
                continue
if __name__ == '__main__':
    main()

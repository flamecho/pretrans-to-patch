import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import PurePosixPath
import json
import zipfile
from project import *

def main():
    folder = FONTS / 'TYB_MAIN_ChillRound_official_20261204'
    package = folder / 'ChillRoundF_v3.200.zip'
    assert package.stat().st_size == 16641262
    files = []
    out = folder / 'v3.200'
    out.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        for item in archive.infolist():
            path = PurePosixPath(item.filename)
            assert not path.is_absolute() and '..' not in path.parts
            print(item.filename, item.file_size, flush=True)
            if path.suffix.lower() != '.otf' and path.name.lower() not in {'license.txt', 'license', 'ofl.txt'}:
                continue
            data = archive.read(item)
            target = out / path.name
            if target.exists():
                assert target.read_bytes() == data
            else:
                target.write_bytes(data)
            files.append({'member': item.filename, 'local_path': str(target), 'bytes': len(data), 'sha256': sha(target)})
    record = {'repository': 'https://github.com/Warren2060/ChillRound', 'version': 'v3.200', 'release_download': 'https://github.com/Warren2060/ChillRound/releases/download/v3.200/ChillRoundF_v3.200.zip', 'archive_path': str(package), 'archive_sha256': sha(package), 'archive_bytes': package.stat().st_size, 'members': files}
    save(folder / 'FONT_PROVENANCE_v3.200.json', record)
    save(DURABLE / '拟用字体v3.200来源.json', record)
    log(_ptp_config.value('text_data_863c0b3745'))
if __name__ == '__main__':
    main()

"""Validate licensed shared fonts against official repository metadata."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import base64
import json
import shutil
import sys
import urllib.request
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
SHARED = Path(_ptp_config.value('input_3b019c8ac8'))
DEST = SHARED / 'GrimmDC_PC_candidates_20261206'

def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Local-font-provenance-audit', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(request, timeout=25) as response:
        return response.read()

def main():
    selections = [('source-han-sans', '6c709ca72d3d7c46ab42ebecc1a26e7d69595a37', SHARED / 'Akuyaku-SourceHanSans-2.005R-20261205/SourceHanSansSC-Regular.otf', '8113ad53da18b6a08b133c6c460ae1d818a0f865'), ('source-han-serif', '2.003R', SHARED / 'DigitCandidates_20261206/SourceHanSerifSC-Regular.otf', 'cb41635674be23029e98469f729eded6ebc54611')]
    rows = []
    for repository, revision, source, expected in selections:
        relative = 'OTF/SimplifiedChinese/' + source.name
        url = f'https://api.github.com/repos/adobe-fonts/{repository}/contents/{relative}?ref={revision}'
        meta = json.loads(fetch(url))
        assert meta['sha'] == expected
        raw = source.read_bytes()
        blob = hashlib.sha1(f'blob {len(raw)}\x00'.encode('ascii') + raw).hexdigest()
        assert blob == expected and meta['size'] == len(raw)
        folder = DEST / repository
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / source.name
        if target.exists():
            assert target.read_bytes() == raw
        else:
            shutil.copyfile(source, target)
        license_url = f'https://api.github.com/repos/adobe-fonts/{repository}/contents/LICENSE.txt?ref={revision}'
        license_meta = json.loads(fetch(license_url))
        assert license_meta['encoding'] == 'base64'
        license_raw = base64.b64decode(license_meta['content'])
        assert b'SIL OPEN FONT LICENSE' in license_raw
        (folder / 'LICENSE.txt').write_bytes(license_raw)
        (folder / 'official-file-metadata.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        rows.append({'font': source.name, 'path': str(target), 'repository': f'https://github.com/adobe-fonts/{repository}', 'revision': revision, 'official_metadata_url': url, 'official_download_url': meta['download_url'], 'license': 'SIL Open Font License 1.1', 'license_url': license_url, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'git_blob_sha1': blob, 'acquisition': 'Verified existing shared official-font download against live official metadata.', 'checked_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')})
    save(DEST / 'font-provenance.json', {'files': rows, 'preview_approved': False})
    save(REPORT / 'font-candidates-provenance.json', rows)
    progress(_ptp_config.value('text_data_2c97550f75'))
    print(json.dumps(rows, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

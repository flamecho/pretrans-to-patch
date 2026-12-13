"""Fetch version-pinned font candidates and retain author licenses/provenance."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile
WORK = Path(__file__).resolve().parent
OUT = Path(_ptp_config.value('input_5afa7a91fa'))

def fetch(item):
    name, record = item
    if name == 'round_release':
        record = record['assets'][0]
        url, expected_size = (record['url'], record['size'])
        filename = record['name']
    else:
        url, expected_size = (record['download_url'], record['size'])
        filename = record['name']
    request = urllib.request.Request(url, headers={'User-Agent': 'Senjou-font-source-audit'})
    with urllib.request.urlopen(request, timeout=45) as response:
        data = response.read()
        length = response.headers.get('Content-Length')
        if length is not None:
            assert len(data) == int(length)
        final_url = response.url
    assert len(data) == expected_size
    if 'sha' in record:
        git_hash = hashlib.sha1(f'blob {len(data)}\x00'.encode('ascii') + data).hexdigest()
        assert git_hash == record['sha']
    else:
        git_hash = None
    with (OUT / filename).open('xb') as stream:
        stream.write(data)
    row = {'name': filename, 'url': url, 'resolved_url': final_url, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'git_blob_sha1': git_hash}
    if filename.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            assert archive.testzip() is None
            for expected in ('ChillRoundFRegular.otf', 'LICENSE.txt'):
                member, = [member for member in archive.infolist() if Path(member.filename).name == expected and (not member.filename.startswith('__MACOSX/'))]
                content = archive.read(member)
                target = OUT / ('LICENSE-ChillRoundF.txt' if expected == 'LICENSE.txt' else expected)
                with target.open('xb') as stream:
                    stream.write(content)
                row.setdefault('unpacked', []).append({'name': target.name, 'member': member.filename, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()})
    return (name, row)

def main():
    assert not OUT.exists(), 'Inspect existing candidates instead of replacing them'
    OUT.mkdir()
    metadata = json.loads((WORK / 'reports/font_remote_metadata.json').read_text('utf-8'))
    results = {}
    errors = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {name: pool.submit(fetch, (name, record)) for name, record in metadata.items()}
        for name, future in futures.items():
            try:
                _, results[name] = future.result()
                print('Font download verified', results[name]['name'], results[name]['bytes'], flush=True)
            except Exception as error:
                errors[name] = repr(error)
    if not errors:
        license_url = 'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/2.003R/LICENSE.txt'
        with urllib.request.urlopen(license_url, timeout=45) as response:
            license_data = response.read()
        assert b'SIL OPEN FONT LICENSE' in license_data
        (OUT / 'LICENSE-SourceHanSerif.txt').write_bytes(license_data)
        results['serif_license'] = {'url': license_url, 'sha256': hashlib.sha256(license_data).hexdigest()}
    provenance = {'downloaded_utc': datetime.now(timezone.utc).isoformat(), 'purpose': 'Senjou native-font comparison, pending user approval', 'author_repositories': ['https://github.com/Warren2060/ChillRound', 'https://github.com/adobe-fonts/source-han-serif'], 'fonts': results, 'errors': errors, 'license': 'SIL Open Font License 1.1; retain family-specific notices'}
    (OUT / 'FONT_PROVENANCE.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if errors:
        raise RuntimeError(errors)
if __name__ == '__main__':
    main()

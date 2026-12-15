raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
import urllib.request
from fontTools.ttLib import TTFont
from concurrent.futures import ThreadPoolExecutor
import re
dest = ROOT / 'resources/fonts/lxgw-xihei'
dest.mkdir(exist_ok=True)
url = 'https://github.com/lxgw/LxgwXiHei/releases/download/v1.003/LxgwXiHeiMN.ttf'
fontpath = dest / 'LxgwXiHeiMN-v1.003.ttf'
if not fontpath.exists():
    request = urllib.request.Request(url, headers={'User-Agent': 'Codex-font-resource-intake', 'Range': 'bytes=0-0'})
    with urllib.request.urlopen(request, timeout=40) as response:
        assert response.status == 206
        content_range = response.headers['Content-Range']
        expected = int(content_range.rsplit('/', 1)[1])
        etag = response.headers.get('ETag')
        assert content_range == f'bytes 0-0/{expected}' and etag
    block = 512 * 1024
    parts = dest / 'v1.003_download_parts'
    parts.mkdir(exist_ok=True)

    def fetch_range(start):
        stop = min(start + block, expected) - 1
        part = parts / f'{start:09d}.part'
        error = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Codex-font-resource-intake', 'Range': f'bytes={start}-{stop}', 'If-Range': etag})
                with urllib.request.urlopen(req, timeout=55) as response:
                    got_etag = response.headers.get('ETag')
                    got_range = response.headers.get('Content-Range', '')
                    data = response.read()
                    assert response.status == 206 and got_etag == etag
                    assert got_range == f'bytes {start}-{stop}/{expected}'
                    assert len(data) == stop - start + 1
                part.write_bytes(data)
                print('verified range', start, stop, flush=True)
                return part
            except Exception as exc:
                error = exc
        raise RuntimeError((start, stop, error))
    starts = list(range(0, expected, block))
    with ThreadPoolExecutor(max_workers=3) as pool:
        downloaded = list(pool.map(fetch_range, starts))
    partial = dest / 'LxgwXiHeiMN-v1.003.ttf.partial'
    with partial.open('wb') as stream:
        for path in downloaded:
            stream.write(path.read_bytes())
    assert partial.stat().st_size == expected
    TTFont(partial)
    partial.replace(fontpath)
else:
    etag = None
font = TTFont(fontpath)
records = dict(family=font['name'].getDebugName(1), subfamily=font['name'].getDebugName(2), version=font['name'].getDebugName(5), weight=font['OS/2'].usWeightClass, units_per_em=font['head'].unitsPerEm, hhea=[font['hhea'].ascent, font['hhea'].descent, font['hhea'].lineGap], typo=[font['OS/2'].sTypoAscender, font['OS/2'].sTypoDescender, font['OS/2'].sTypoLineGap], cmap_count=len(font.getBestCmap()), path=str(fontpath), sha256=sha(fontpath), url=url, source_repository='https://github.com/lxgw/LxgwXiHei', readme_revision='cd5d0d7284f05397e3c5b498ddead79e3a45d199', release_version='v1.003', response_etag=etag, source_font_status='official release, unmodified single Regular face', license='IPA Font License 1.0; retained in LICENSE.md and LICENSE_CHT.md')
save(dest / '来源与校验.json', records)
save(DURABLE / '霞鹜晰黑来源.json', records)
print(json.dumps(records, ensure_ascii=False, indent=2), flush=True)
log(_ptp_config.value('text_data_184ee36a8e'))

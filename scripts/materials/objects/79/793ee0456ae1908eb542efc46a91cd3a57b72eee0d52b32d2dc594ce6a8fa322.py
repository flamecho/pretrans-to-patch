"""Fetch primary font project metadata for a reproducible candidate comparison."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import concurrent.futures
import hashlib
import json
import urllib.request
from datetime import datetime
WORK = Path(__file__).resolve().parent
OUT = WORK / 'font_research'
OUT.mkdir(exist_ok=True)
URLS = {'source_han_sans_light_2005R': 'https://api.github.com/repos/adobe-fonts/source-han-sans/contents/OTF/SimplifiedChinese/SourceHanSansSC-Light.otf?ref=2.005R', 'source_han_serif_regular_2003R': 'https://api.github.com/repos/adobe-fonts/source-han-serif/contents/OTF/SimplifiedChinese/SourceHanSerifSC-Regular.otf?ref=2.003R', 'chill_round_release_3200': 'https://api.github.com/repos/Warren2060/ChillRound/releases/tags/v3.200'}

def fetch(item):
    key, url = item
    record = {'url': url, 'access_date': '2026-12-05'}
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'VN-local-font-research', 'Accept': 'application/vnd.github+json' if 'api.github' in url else 'text/plain'})
        with urllib.request.urlopen(request, timeout=25) as response:
            data = response.read()
            record.update(status=response.status, final_url=response.url, etag=response.headers.get('ETag'), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        suffix = '.json' if data[:1] in (b'{', b'[') else '.md'
        path = OUT / (key + suffix)
        path.write_bytes(data)
        record['saved'] = str(path)
    except Exception as error:
        record['error'] = str(error)
    return (key, record)
if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        result = dict(pool.map(fetch, URLS.items()))
    ledger_path = OUT / 'source_checks.json'
    ledger = json.loads(ledger_path.read_text('utf-8')) if ledger_path.exists() else {}
    ledger.update(result)
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))

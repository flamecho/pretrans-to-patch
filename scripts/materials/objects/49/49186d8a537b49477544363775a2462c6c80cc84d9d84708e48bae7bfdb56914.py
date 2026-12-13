"""Cache primary format sources via the GitHub blob API; no game mutation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import base64
import concurrent.futures
import hashlib
import json
import urllib.request
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
OUT = WORK / 'intake' / 'format_sources'

def fetch(entry):
    path = entry['path']
    target = OUT / path
    if not target.exists():
        request = urllib.request.Request(entry['url'], headers={'User-Agent': 'VN-format-research'})
        with urllib.request.urlopen(request, timeout=35) as response:
            obj = json.load(response)
        data = base64.b64decode(obj['content'])
        actual = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
        assert actual == entry['sha']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return path

def main():
    tree = json.loads((WORK / 'intake' / 'toolbox_tree.json').read_text(encoding='utf-8'))
    selected = [entry for entry in tree['tree'] if entry['type'] == 'blob' and (entry['path'].startswith('File_Format_Library/FileFormats/Font/BXFNT/') or entry['path'].endswith('TegraX1Swizzle.cs') or entry['path'] == 'File_Format_Library/FileFormats/Texture/BNTX.cs' or entry['path'].lower().startswith('license'))]
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch, entry): entry['path'] for entry in selected}
        for future in concurrent.futures.as_completed(futures):
            try:
                results.append({'path': future.result(), 'ok': True})
            except Exception as exc:
                results.append({'path': futures[future], 'ok': False, 'error': str(exc)})
    (OUT / 'fetch_results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(results, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

"""Check official font metadata and preserve verified local font sources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import shutil
import urllib.request
from resume_intake import REPORT, save, progress
SOURCE = Path(_ptp_config.value('input_b675a61192'))
DEST = Path(_ptp_config.value('input_2109f7c144'))

def fetch(url):
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'Solomon-Wind-font-provenance', 'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(request, timeout=15) as response:
            return {'url': url, 'status': response.status, 'data': json.load(response)}
    except Exception as error:
        return {'url': url, 'error': str(error)}

def main():
    provenance = json.loads((SOURCE / 'provenance.json').read_text(encoding='utf-8'))
    revision = provenance['revision']
    base = 'https://api.github.com/repos/adobe-fonts/source-han-sans/contents/'
    urls = ['https://api.github.com/search/repositories?q=source-han-sans+in:name+user:adobe-fonts']
    urls += [base + path + '?ref=' + revision for path in ('OTF/SimplifiedChinese/SourceHanSansSC-Regular.otf', 'OTF/SimplifiedChinese/SourceHanSansSC-Medium.otf', 'LICENSE.txt')]
    with ThreadPoolExecutor(max_workers=4) as executor:
        responses = list(executor.map(fetch, urls))
    save('official-font-online-check.json', responses)
    DEST.mkdir(exist_ok=True)
    selected = []
    for record in provenance['files']:
        source = SOURCE / Path(record['path']).name
        data = source.read_bytes()
        checksum = hashlib.sha256(data).hexdigest()
        git_blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
        assert checksum == record['sha256'] and git_blob == record['git_blob_computed']
        online = next((x for x in responses if x.get('data', {}).get('name') == source.name), None)
        if online:
            assert online['data']['sha'] == git_blob
        destination = DEST / source.name
        if destination.exists():
            assert destination.read_bytes() == data
        else:
            shutil.copy2(source, destination)
        selected.append({**record, 'path': str(destination), 'copied_from': str(source), 'online_git_blob_verified': bool(online)})
    (DEST / 'provenance.json').write_text(json.dumps({'repository': provenance['repository'], 'revision': revision, 'files': selected, 'license': provenance['license'], 'acquisition': 'Reused byte-verified official source cache; current online attempts recorded separately.', 'online_evidence': str(REPORT / 'official-font-online-check.json')}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'destination': str(DEST), 'network': [{k: v for k, v in r.items() if k != 'data'} for r in responses], 'files': [{'name': Path(x['path']).name, 'online_git_blob_verified': x['online_git_blob_verified']} for x in selected]}, ensure_ascii=False, indent=2))
    progress('候选字体源文件及许可已存入风之章共享字体目录，SHA256/Git blob均核对缓存记录；在线官方元数据请求结果单独留档。')
if __name__ == '__main__':
    main()

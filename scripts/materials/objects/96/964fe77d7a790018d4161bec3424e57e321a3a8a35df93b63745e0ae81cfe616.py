"""Verify pinned official releases and retain reusable fonts with provenance."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from concurrent.futures import ThreadPoolExecutor
import shutil
from urllib.request import Request, urlopen
from fontTools.ttLib import TTFont
from project import *
CACHE = ROOT / 'resources/fonts/Tsukikage_Moratorium_candidates_20261206'
PRIOR = ROOT / 'resources/fonts/Tsukikage_Paranoia_candidates_20261206'
FONTS = [{'resource': 'FONTMARU', 'family': '霞鹜975圆体 SC 400W', 'file': 'LXGW975YuanSC-400W.ttf', 'license_file': '975Yuan_OFL_v2.txt', 'repo': 'lxgw/975Yuan', 'tag': '26.07.26', 'metadata': 'https://api.github.com/repos/lxgw/975Yuan/releases/tags/26.07.26', 'sha256': 'd14f5a453a221525f0db4887412712cbc03a84d0dc44ce2d22d51d1c136ed9a1'}, {'resource': 'FONTKIRO', 'family': '悠哉手写体 Medium', 'file': 'Yozai-Medium.ttf', 'license_file': 'Yozai_OFL_v2.txt', 'repo': 'lxgw/yozai-font', 'tag': 'v0.868', 'metadata': 'https://api.github.com/repos/lxgw/yozai-font/releases/tags/v0.868', 'sha256': '05f50f252b45197d0d6148a4abc3e37c7cd4cfdf03c955b57c25d53d924f835f'}, {'resource': 'FONTMIN', 'family': '思源宋体 SC Light', 'file': 'SourceHanSerifSC-Light.otf', 'license_file': 'SourceHanSerif-LICENSE.txt', 'repo': 'adobe-fonts/source-han-serif', 'tag': '2.003R', 'metadata': 'https://api.github.com/repos/adobe-fonts/source-han-serif/contents/OTF/SimplifiedChinese/SourceHanSerifSC-Light.otf?ref=2.003R', 'sha256': 'b1bdb1a3581ae143ba3c7a27fc351ec66d2161b057262936e2c65348b0b058fa'}]

def fetch_metadata(item):
    with urlopen(Request(item['metadata'], headers={'User-Agent': 'VN-font-audit'}), timeout=40) as response:
        raw = response.read()
    value = json.loads(raw)
    save(CACHE / (item['resource'] + '_official_metadata.json'), value)
    return value

def main():
    CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(fetch_metadata, item) for item in FONTS]
        metadata = []
        for item, future in zip(FONTS, futures):
            try:
                metadata.append(future.result())
            except Exception as error:
                metadata.append({'query_error': str(error)})
    records = []
    for item, official in zip(FONTS, metadata):
        source = PRIOR / item['file']
        assert file_sha(source) == item['sha256']
        target = CACHE / item['file']
        if target.exists():
            assert file_sha(target) == item['sha256']
        else:
            shutil.copy2(source, target)
        license_path = CACHE / item['license_file']
        if license_path.exists():
            assert license_path.read_bytes() == (PRIOR / item['license_file']).read_bytes()
        else:
            shutil.copy2(PRIOR / item['license_file'], license_path)
        license_text = license_path.read_text('utf-8-sig')
        assert 'SIL OPEN FONT LICENSE' in license_text.upper()
        if item['resource'] == 'FONTMIN':
            blob = target.read_bytes()
            git_blob = hashlib.sha1(b'blob ' + str(len(blob)).encode() + b'\x00' + blob).hexdigest()
            assert git_blob == '5507eeb8dfc25b5e384999c7baff7870fbd336bc'
            if 'sha' in official:
                assert git_blob == official['sha']
            download = official.get('download_url', 'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/2.003R/OTF/SimplifiedChinese/SourceHanSerifSC-Light.otf')
            verified = 'official Git blob SHA-1 plus pinned local SHA-256'
        else:
            assets = [a for a in official.get('assets', []) if a['name'] == item['file']]
            if assets:
                asset, = assets
                assert asset['size'] == target.stat().st_size
                if asset.get('digest'):
                    assert asset['digest'] == 'sha256:' + item['sha256']
                download = asset['browser_download_url']
            else:
                download = f"https://github.com/{item['repo']}/releases/download/{item['tag']}/{item['file']}"
            verified = 'retained prior published digest evidence; current official release metadata' if assets else 'retained prior pinned source evidence; online query unavailable'
        with TTFont(target) as font:
            names = sorted({n.toUnicode() for n in font['name'].names if n.nameID in (1, 2, 5)})
            weight = font['OS/2'].usWeightClass
        records.append({**item, 'path': str(target), 'bytes': target.stat().st_size, 'source': f"https://github.com/{item['repo']}", 'download': download, 'font_names': names, 'weight_class': weight, 'license': 'SIL Open Font License 1.1', 'license_path': str(license_path), 'license_sha256': file_sha(license_path), 'verification': verified, 'official_query_error': official.get('query_error'), 'reused_verified_shared_download': True})
    save(WORK / 'candidate-font-sources.json', records)
    save(REPORT / '候选字体来源与授权.json', records)
    progress('三套候选字体已核对官方固定版本及OFL授权，已将验证过的共享字体和授权保存到本作候选目录；仍处于预览准备阶段。')
    print(json.dumps([{k: r[k] for k in ('family', 'path', 'weight_class', 'official_query_error')} for r in records], ensure_ascii=False))
if __name__ == '__main__':
    main()

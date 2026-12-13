"""Online official-source checks and title-specific font preview inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
from io import BytesIO
import hashlib
import base64
import json
from pathlib import Path
import shutil
import struct
import sys
import urllib.request
W = Path(__file__).resolve().parent
S = Path(_ptp_config.value('input_8c872a2d0c'))
sys.path[:0] = [str(W / 'deps'), str(S / 'cp313-win_amd64'), str(S / 'py3-none-any')]
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
SHARED = Path(_ptp_config.value('input_59cb17253e'))
REV = '6c709ca72d3d7c46ab42ebecc1a26e7d69595a37'
REPO = 'adobe-fonts/source-han-sans'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def download(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Local-font-provenance/1.0', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=45) as response:
        data = response.read()
        return (data, dict(final_url=response.url, status=response.status, etag=response.headers.get('ETag'), bytes=len(data)))

def main():
    SHARED.mkdir(parents=True, exist_ok=True)
    source_bfttf = W / 'font_sources/system/nintendo_udsg-r_std_003.bfttf'
    raw = source_bfttf.read_bytes()
    assert raw[:4].hex() == '36f81a1e' and len(raw) % 4 == 0
    mask = 102261321
    decoded = b''.join((struct.pack('<I', word[0] ^ mask) for word in struct.iter_unpack('<I', raw[8:])))
    declared = int.from_bytes(bytes((a ^ b for a, b in zip(raw[4:8], struct.pack('<I', mask)))), 'big')
    assert declared == len(decoded) and decoded[:4] == b'\x00\x01\x00\x00'
    system_font = W / 'font_sources/system/Switch_STD_NintendoUDSG_R.ttf'
    system_font.write_bytes(decoded)
    tt = TTFont(BytesIO(decoded), checkChecksums=2)
    system = dict(path=str(system_font), sha256=digest(decoded), bytes=len(decoded), names={str(i): tt['name'].getDebugName(i) for i in [1, 2, 4, 6]}, weight=tt['OS/2'].usWeightClass, cmap_characters=len(tt.getBestCmap()), bfttf_sha256=digest(raw), provenance='Read-only installed firmware FontStandard 0100000000000811; Switch_Font_STD fallback lead. Not an agent-run game capture.')
    (W / 'system_font_readback.json').write_text(json.dumps(system, ensure_ascii=False, indent=2), 'utf-8')
    print('SYSTEM FONT', json.dumps(system, ensure_ascii=False), flush=True)
    tree_url = f'https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1'
    cached_tree = SHARED / 'official_tree.json'
    if cached_tree.exists():
        tree_raw = cached_tree.read_bytes()
        tree_fetch = dict(route='successful official API response saved during first attempt; reused after raw-host DNS failure', url=tree_url, sha256=digest(tree_raw))
    else:
        tree_raw, tree_fetch = download(tree_url)
    tree = json.loads(tree_raw)
    assert not tree.get('truncated')
    (SHARED / 'official_tree.json').write_bytes(tree_raw)
    candidates = [r for r in tree['tree'] if r['path'].endswith('/SourceHanSansSC-VF.ttf')]
    assert len(candidates) == 1, candidates
    entry = candidates[0]
    local = Path(_ptp_config.value('input_b4d3c20ad8'))
    data = local.read_bytes()
    blob = hashlib.sha1(f'blob {len(data)}\x00'.encode() + data).hexdigest()
    source_url = f"https://raw.githubusercontent.com/{REPO}/{REV}/{entry['path']}"
    if blob == entry['sha'] and len(data) == entry['size']:
        fetch = dict(route='existing shared download verified against live official Git tree', source=str(local), git_blob_sha1=blob)
    else:
        data, fetch = download(source_url)
        blob = hashlib.sha1(f'blob {len(data)}\x00'.encode() + data).hexdigest()
        assert blob == entry['sha'] and len(data) == entry['size']
    original = SHARED / 'SourceHanSansSC-VF.ttf'
    if original.exists():
        assert original.read_bytes() == data, 'Existing font differs; preserve and inspect'
    else:
        original.write_bytes(data)
    notices = []
    for name in ['LICENSE.txt', 'README.md']:
        expected = next((r for r in tree['tree'] if r['path'] == name))
        blob_json, url_fetch = download(f"https://api.github.com/repos/{REPO}/git/blobs/{expected['sha']}")
        notice = base64.b64decode(json.loads(blob_json)['content'])
        assert hashlib.sha1(f'blob {len(notice)}\x00'.encode() + notice).hexdigest() == expected['sha']
        (SHARED / name).write_bytes(notice)
        notices.append(dict(name=name, sha256=digest(notice), fetch=url_fetch))
    fonts = []
    for label, weight in [('Light', 300), ('Regular', 400), ('Medium', 500), ('Bold', 700), ('ExtraBold', 800)]:
        f = TTFont(BytesIO(data))
        assert 'fvar' in f
        f = instantiateVariableFont(f, {'wght': weight}, inplace=True)
        dest = SHARED / f'MakaiSourceHanSansSC-{label}.ttf'
        f.save(dest)
        checked = TTFont(dest)
        assert 'fvar' not in checked and checked['OS/2'].usWeightClass == weight
        fonts.append(dict(label=label, weight=weight, path=str(dest), bytes=dest.stat().st_size, sha256=digest(dest.read_bytes()), names={str(i): checked['name'].getDebugName(i) for i in [1, 2, 4, 6]}, cmap_characters=len(checked.getBestCmap())))
        print('candidate', label, weight, dest.stat().st_size, flush=True)
    provenance = dict(checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), repository=f'https://github.com/{REPO}', revision=REV, online_tree_check=tree_fetch, original_url=source_url, original_bytes=len(data), original_sha256=digest(data), source_route=fetch, license='SIL OFL 1.1; keep notices; rename modified subset family where required by reserved names', source_variation_instance_only=True, notices=notices, candidates=fonts)
    (SHARED / '来源与校验.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), 'utf-8')
    (W / 'candidate_font_sources.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), 'utf-8')
if __name__ == '__main__':
    main()

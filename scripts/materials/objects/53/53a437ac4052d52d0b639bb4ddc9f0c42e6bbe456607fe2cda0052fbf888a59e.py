"""Fetch a second set of official font candidates; preserve provenance."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import base64
import hashlib
import json
from pathlib import Path
import sys
import time
import urllib.request
import zipfile
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from inspect_baseline import progress
DEST = WORK.parent / 'resources/fonts/Kamigami_NS_candidates_20261206'
HEADERS = {'User-Agent': 'Codex-font-reselection', 'Accept': 'application/vnd.github+json'}
DEST.mkdir(parents=True, exist_ok=True)
LOG = DEST / '来源与校验.json'
records = json.loads(LOG.read_text(encoding='utf-8')) if LOG.exists() else {'retrieved_date': '2026-12-06', 'files': []}

def api(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as source:
                return json.load(source)
        except OSError:
            if attempt == 2:
                raise

def record(url, target, **extra):
    payload = target.read_bytes()
    row = {'url': url, 'path': str(target), 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), **extra}
    records['files'] = [item for item in records['files'] if item['path'] != str(target)] + [row]
    LOG.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')

def github_file(repo, path, ref, target):
    url = f'https://api.github.com/repos/{repo}/contents/{path}?ref={ref}'
    item = api(url)
    if target.exists():
        payload = target.read_bytes()
    elif item.get('content'):
        payload = base64.b64decode(item['content'])
    else:
        blob = api(f"https://api.github.com/repos/{repo}/git/blobs/{item['sha']}")
        assert blob['encoding'] == 'base64'
        payload = base64.b64decode(blob['content'])
    git_sha = hashlib.sha1(f'blob {len(payload)}\x00'.encode() + payload).hexdigest()
    assert git_sha == item['sha']
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(payload)
    record(url, target, git_blob_sha1=git_sha, source_ref=ref)
    return item

def release_download(url, target, expected_size=None):
    if not target.exists():
        request = urllib.request.Request(url, headers=HEADERS)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=25) as source:
                    content = bytearray()
                    started = time.monotonic()
                    while (chunk := source.read(1024 * 1024)):
                        content.extend(chunk)
                        if time.monotonic() - started > 45:
                            progress(f'字体官方下载中：{target.name} 已接收{len(content) // 1048576} MiB。')
                            started = time.monotonic()
                if expected_size is not None and len(content) != expected_size:
                    raise ValueError('Incomplete font download')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                break
            except OSError:
                if attempt == 2:
                    raise
    if expected_size is not None:
        assert target.stat().st_size == expected_size
    record(url, target)

def main():
    progress('新一轮字体比较：已否定漫黑方案，改查方正柔和黑体；下载IBM Plex Sans SC与未来荧黑官方字库和许可，并保留新晰黑作对照。')
    commit = api('https://api.github.com/repos/IBM/plex/commits/master')['sha']
    folder = 'packages/plex-sans-sc'
    listing = api(f'https://api.github.com/repos/IBM/plex/contents/{folder}/fonts/complete/ttf/unhinted?ref={commit}')
    for item in listing:
        if item['name'] in ('IBMPlexSansSC-Light.ttf', 'IBMPlexSansSC-Regular.ttf', 'IBMPlexSansSC-Text.ttf'):
            target = DEST / 'IBMPlexSansSC' / item['name']
            github_file('IBM/plex', item['path'], commit, target)
            progress(f"新候选已校验：{item['name']}。")
    for name in ('LICENSE.txt', 'README.md', 'package.json'):
        github_file('IBM/plex', f'{folder}/{name}', commit, DEST / 'IBMPlexSansSC' / name)
    version = 'v0.93'
    release = api(f'https://api.github.com/repos/welai/glow-sans/releases/tags/{version}')
    selected = {item['name']: item for item in release['assets']}
    font_name = 'GlowSansSC-Normal-v0.93.zip'
    glow = DEST / 'GlowSans'
    for name in (font_name, 'md5-v0.93.txt'):
        item = selected[name]
        release_download(item['browser_download_url'], glow / name, item['size'])
    hashes = (glow / 'md5-v0.93.txt').read_text(encoding='utf-8-sig')
    matching = [line for line in hashes.splitlines() if font_name in line]
    assert len(matching) == 1
    expected = matching[0].split()[0].lower()
    actual = hashlib.md5((glow / font_name).read_bytes()).hexdigest()
    assert actual == expected
    record(selected[font_name]['browser_download_url'], glow / font_name, upstream_md5=expected, upstream_md5_checked=True)
    with zipfile.ZipFile(glow / font_name) as archive:
        assert archive.testzip() is None
        for member in archive.infolist():
            if member.is_dir():
                continue
            target = (glow / 'release' / member.filename).resolve()
            assert target.is_relative_to((glow / 'release').resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(archive.read(member))
    commit = api('https://api.github.com/repos/welai/glow-sans/commits/master')['sha']
    for name in ('OFL.txt', 'LICENSE', 'README.md'):
        github_file('welai/glow-sans', name, commit, glow / name)
    progress('第二轮字体下载与官方校验完成；开始比较原版同字号字形，不制作完整补丁。')
    print(json.dumps({'font_files': [str(path) for path in DEST.rglob('*') if path.suffix.lower() in ('.ttf', '.otf')]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()

"""Unpack a fresh, isolated copy of the recorded MAIN source; never deploy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import base64
import hashlib
import json
import os
import subprocess
import sys
W = Path(__file__).resolve().parent
R = Path(_ptp_config.value('input_8af75971b1'))
S = Path(_ptp_config.value('input_1104e0fca9'))
sys.path.insert(0, _ptp_config.value('input_e78f6eedde'))
import keyflate

def log(text):
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for p in [R / '进度.md', Path(_ptp_config.value('input_1eca362a74'))]:
        with p.open('a', encoding='utf8') as stream:
            stream.write(f'\n- {now} TYB MAIN实机存档排查：{text}\n')
    print(text, flush=True)
pkg = next(S.glob('*.pkg'))
with pkg.open('rb') as stream:
    assert hashlib.file_digest(stream, 'sha256').hexdigest() == 'e254cbb6edfa2df6238085f40c6168477949628c0833222f9cf2cf57a87a1bf8'
link = W / 'input.pkg'
if not link.exists():
    os.link(pkg, link)
assert link.stat().st_size == pkg.stat().st_size
rif = (S / 'work.bin').read_bytes()
assert len(rif) == 512
local_license = base64.b64encode(keyflate.deflate_key(rif)).decode('ascii').rstrip('=')
target = W / 'pkg'
target.mkdir(exist_ok=True)
log('原始PKG哈希与历史记录一致；解包到隔离工作区以检查原生存档插件，不重装游戏或触及存档。')
if not (target / 'app/PCSG01048/archive.psarc').exists():
    with (W / 'pkg-unpack.log').open('w', encoding='utf8') as stream:
        result = subprocess.run([_ptp_config.value('input_21f38ca3d5'), '-x', str(link), local_license], cwd=target, stdout=stream, stderr=subprocess.STDOUT)
    assert result.returncode == 0, 'Inspect local unpack log; do not retry blindly'
dec = W / 'original'
if not (dec / 'archive.psarc').exists():
    with (W / 'pfs-unpack.log').open('w', encoding='utf8') as stream:
        result = subprocess.run([_ptp_config.value('input_246dfae972'), '-i', str(target / 'app/PCSG01048'), '-o', str(dec), '-z', local_license, '-f', 'cma.henkaku.xyz'], cwd=W, stdout=stream, stderr=subprocess.STDOUT)
    assert result.returncode == 0, 'Inspect local PFS log; do not retry blindly'
assert (dec / 'archive.psarc').read_bytes()[:4] == b'PSAR'
log('原版资源独立解包完成；下一步逐方法比较存档链、原生插件及汉化修改位置。')

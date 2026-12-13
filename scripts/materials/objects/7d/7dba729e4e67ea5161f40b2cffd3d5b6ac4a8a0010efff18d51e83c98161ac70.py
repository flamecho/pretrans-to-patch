import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import base64
import json
import os
import subprocess
import sys
from project import *
UTIL = Path(_ptp_config.value('input_329129d653'))
sys.path.insert(0, str(UTIL))
import keyflate

def main():
    pkg = next(SOURCE.glob('*.pkg'))
    ascii_pkg = WORK / 'input.pkg'
    if not ascii_pkg.exists():
        os.link(pkg, ascii_pkg)
    assert ascii_pkg.stat().st_size == pkg.stat().st_size
    rif = (SOURCE / 'work.bin').read_bytes()
    assert len(rif) == 512
    zrif = base64.b64encode(keyflate.deflate_key(rif)).decode('ascii').rstrip('=')
    extraction = WORK / 'pkg'
    extraction.mkdir(exist_ok=True)
    if not (extraction / 'app/PCSG01048/archive.psarc').exists():
        log('开始解出用户提供的PSV PKG；工具通过ASCII硬链接读取同一原始文件，避免日文参数路径乱码。许可证仅在本地使用，不写入报告或补丁。')
        with (WORK / 'pkg_unpack.log').open('w', encoding='utf-8') as out:
            proc = subprocess.run([_ptp_config.value('input_1862adc8bd'), '-x', str(ascii_pkg), zrif], cwd=extraction, stdout=out, stderr=subprocess.STDOUT)
        if proc.returncode:
            raise RuntimeError(f'PKG extraction failed; inspect local log (code {proc.returncode})')
    decrypted = WORK / 'dec'
    if not (decrypted / 'archive.psarc').exists():
        log('PKG资源已解出，继续进行PFS资源解密；只处理本次工作副本。')
        with (WORK / 'pfs_unpack.log').open('w', encoding='utf-8') as out:
            proc = subprocess.run([_ptp_config.value('input_9ea21b02a1'), '-i', str(extraction / 'app/PCSG01048'), '-o', str(decrypted), '-z', zrif, '-f', 'cma.henkaku.xyz'], cwd=WORK, stdout=out, stderr=subprocess.STDOUT)
        if proc.returncode:
            raise RuntimeError(f'PFS extraction failed; inspect local log (code {proc.returncode})')
    target = decrypted / 'archive.psarc'
    assert target.read_bytes()[:4] == b'PSAR'
    log('源资源解包完成，已确认archive.psarc为有效PSARC；开始读取Unity实际字体、脚本与界面载体。')
    save(DURABLE / '源资源解包核验.json', {'title_id': 'PCSG01048', 'archive': str(target), 'bytes': target.stat().st_size, 'sha256': sha(target), 'source_pkg_sha256': sha(pkg), 'license_distributed': False, 'runtime_tested': False})
if __name__ == '__main__':
    main()

"""Stage this title's supplied packages and existing patch without modifying inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
import hashlib
import json
import subprocess
import sys
import zipfile
ROOT = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_eeb2b1e97f'))
GAME = Path(_ptp_config.value('input_f4ac316eda'))
PATCH = Path(_ptp_config.value('input_1698003bf9'))
DONOR = Path(_ptp_config.value('input_53a9a39200'))
SEVENZIP = Path(_ptp_config.value('input_3f9d77fd80'))
SCRIPTS = Path(_ptp_config.value('input_e1646418e6'))
sys.path.insert(0, str(SCRIPTS))
from _lib import bezel_voltage as bezel

def identity(path):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'path': str(path), 'size': path.stat().st_size, 'sha256': digest}

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in [REPORT / '进度.md', Path(_ptp_config.value('input_39679bb0ee'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp} 《星之王子 誓愿院篇 NS》：{message}\n')

def stage_zip(source, output):
    assert not output.exists(), f'Stage already exists: inspect {output}'
    members = []
    with zipfile.ZipFile(source) as archive:
        assert archive.testzip() is None
        for item in archive.infolist():
            relative = PurePosixPath(item.filename)
            if relative.is_absolute() or '..' in relative.parts or '\\' in item.filename:
                raise ValueError('unsafe ZIP path')
            if item.is_dir():
                continue
            target = output.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))
            members.append(identity(target))
    return {'source': identity(source), 'files': members}

def main():
    baseline = stage_zip(PATCH, ROOT / 'baseline_patch')
    donor = stage_zip(DONOR, ROOT / 'donor')
    save(REPORT / '现有补丁与译库身份.json', {'baseline_patch': baseline, 'donor': donor})
    print('Baseline and donor staged', flush=True)
    font = ROOT / 'baseline_patch/atmosphere/contents/01005EB00EA10000/romfs/Archive/font.nxonnx32.jaJP.bea'
    data = font.read_bytes()
    font_info = []
    for member in bezel.members(data):
        raw = bezel.unpack(data, member)
        target = ROOT / 'baseline_font_members' / Path(member[0]).name
        target.parent.mkdir(exist_ok=True)
        assert not target.exists()
        target.write_bytes(raw)
        info = {'name': member[0], 'compressed_size': member[1], 'size': len(raw), 'header': raw[:48].hex(), 'file': str(target)}
        font_info.append(info)
        print('FONT', info, flush=True)
    save(REPORT / '现有字库成员.json', font_info)
    packages = ROOT / 'packages'
    assert not packages.exists(), 'Package stage exists; inspect first'
    packages.mkdir()
    records = []
    for archive in sorted(GAME.glob('*.rar')):
        progress('现有补丁与译库已只读核对并暂存；正在解出用户提供的本体/更新安装包，以核定实际资源与原字库。')
        command = [str(SEVENZIP), 'x', '-sccUTF-8', *(['-p' + __import__('os').environ['PRETRANS_ARCHIVE_PASSWORD']] if __import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD') else []), '-bsp0', '-bb0', '-o' + str(packages), str(archive), '*.nsp']
        result = subprocess.run(command, capture_output=True, timeout=600)
        log = ROOT / (archive.stem + '_extract.log')
        log.write_bytes(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(f'Archive extraction failed: {log}')
        records.append(identity(archive))
        print('PACKAGE ARCHIVE', archive.name, 'extracted', flush=True)
    records.extend((identity(path) for path in sorted(packages.glob('*.nsp'))))
    save(REPORT / '原始安装包身份.json', {'files': records})
    progress('本体/更新NSP与现有补丁、译库已暂存并记录SHA256；准备核对CNMT和合并后的文本、布局、字体依赖。')
if __name__ == '__main__':
    main()

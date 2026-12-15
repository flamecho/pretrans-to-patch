"""Isolated MAIN/FAN font recheck; original games and releases are read-only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import ast
import hashlib
import importlib.util
import json
import struct
import sys
import zlib
W = Path(__file__).resolve().parent
DOC = Path(_ptp_config.value('input_b59ae92832'))
DOC.mkdir(exist_ok=True)
SKILL = Path(_ptp_config.value('input_712afe3d33'))
CASE = SKILL / 'project-cases/yamanote-psv-main-fan-20261205'
MAIN_WORK = Path(_ptp_config.value('input_a3123e5d1c'))
RELEASES = Path(_ptp_config.value('input_1ddf600728'))
PACKAGES = {'main_v022': dict(name='TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.2_字库偏色修正_待复测_20261205.zip', sha256='265ab3f6359b6e42c4b989d7e626ec70015165274be749428f1f91a5b0b7de5a', title_id='PCSG01048'), 'main_v023': dict(name='TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.3_字库内存优化_待实机复测_20261207.zip', sha256='40a6f912b6c5a1ad075f1a1448d49a2f3beda592a001bb9c8e75e472a7d35b16', title_id='PCSG01048'), 'fan_v020': dict(name='TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.0_MAIN标准重制_待复测_20261205.zip', sha256='e29285b105104f02e0c0fecd6a0be31a4b2c6558151e19e6692713497b1ce9fb', title_id='PCSG01049')}
RUNTIME = ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx']
sys.path[:0] = [str(SKILL / 'dependencies/python/cp313-win_amd64'), str(SKILL / 'dependencies/python/py3-none-any'), str(CASE / 'sources/fan')]
from title_psarc import Psarc

def sha(value):
    if isinstance(value, Path):
        with value.open('rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()
    return hashlib.sha256(value).hexdigest()

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf8')

def log(text):
    at = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in [DOC / '进度.md', Path(_ptp_config.value('input_f7f032d1df'))]:
        with path.open('a', encoding='utf8') as f:
            f.write(f'\n- {at} TYB MAIN/FAN字库复查：{text}\n')
    print(text, flush=True)

def get_zip_verifier():
    spec = importlib.util.spec_from_file_location('dual_zip_verifier', SKILL / 'scripts/verify_patch_zip.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def independent_psarc(path):
    tree = ast.parse((MAIN_WORK / 'verify_and_publish.py').read_text('utf8'))
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'independently_read_psarc'))
    ns = {'struct': struct, 'zlib': zlib}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), '<reviewed strict PSARC read-only parser>', 'exec'), ns)
    return ns['independently_read_psarc'](Path(path))

def runtime_dir(key):
    return W / key / 'app' / PACKAGES[key]['title_id']

def raw_rgba(tree, stream):
    from PIL import Image
    width, height = (tree['m_Width'], tree['m_Height'])
    data = bytes(tree['image data'])
    external = tree['m_StreamData']
    if external['size']:
        assert not data and external['path'] == 'resources.assets.resS'
        data = stream[external['offset']:external['offset'] + external['size']]
        assert len(data) == external['size']
    if tree['m_TextureFormat'] == 4:
        assert len(data) == width * height * 4
        image = Image.frombytes('RGBA', (width, height), data)
    elif tree['m_TextureFormat'] == 9:
        assert len(data) == width * height * 2
        a, l = Image.frombytes('LA', (width, height), data).split()
        image = Image.merge('RGBA', (l, l, l, a))
    else:
        raise ValueError('Need an independently proven PSV texture decoder')
    return image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

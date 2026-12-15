"""Inspect this source's native Unity texture-format selection, without running it."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_fdbd0264e7 as _ptp_config
from pathlib import Path
import ast
import hashlib
import json
import struct
import sys
import types
import zlib
W = Path(__file__).resolve().parent
OLD = Path(_ptp_config.value('input_e1aac1fe9f'))
S = Path(_ptp_config.value('input_9e2466468f'))
CASE = S / 'project-cases/yamanote-psv-main-fan-20261205/sources/main'
records = json.loads(Path(_ptp_config.value('input_7942131ecc')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in records['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path[:0] = [str(deps), str(S / 'dependencies/python/cp313-win_amd64'), _ptp_config.value('input_aea474e3fa')]
moves = types.ModuleType('six.moves')
moves.range = range
sys.modules['six.moves'] = moves
import sceutils
from scetypes import SceHeader, SelfHeader, AppInfoHeader, SceRIF
from Crypto.Cipher import AES
from Crypto.Util import Counter
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
tree = ast.parse((CASE / 'decode_original_native_modules_20261205.py').read_text('utf8'))
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'decode'))
exec(compile(ast.Module(body=[fn], type_ignores=[]), '<inspected title decoder>', 'exec'), globals())
license_bytes = SceRIF((Path(_ptp_config.value('input_d0415dfbe1')) / 'work.bin').read_bytes()).klicense
source = OLD / 'original/eboot.bin'
assert hashlib.sha256(source.read_bytes()).hexdigest() == 'bc7ddd563813e973ec884209b4a140c1c5d5f521bf651cdb70e62e81df7d0c94'
if not (W / 'eboot.elf').exists():
    decoded, segments = decode(source, license_bytes)
    (W / 'eboot.elf').write_bytes(decoded)
    (W / 'eboot-decode.json').write_text(json.dumps(dict(segments=segments, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), elf_sha256=hashlib.sha256(decoded).hexdigest(), runtime_tested=False), indent=2), 'utf8')
raw = (W / 'eboot.elf').read_bytes()
hits = []
for offset in range(0, len(raw) - 256, 4):
    values = struct.unpack_from('<64I', raw, offset)
    if values[0] == 201326592 and any((v in [33554432, 33558528, 33562624, 33566720] for v in values)):
        hits.append(dict(offset=offset, values=[hex(v) for v in values[:28]]))
(W / 'gxm-table-candidates.json').write_text(json.dumps(hits, indent=2), 'utf8')
print('ELF', len(raw), 'candidates', len(hits))
for h in hits[:20]:
    print(hex(h['offset']), h['values'])

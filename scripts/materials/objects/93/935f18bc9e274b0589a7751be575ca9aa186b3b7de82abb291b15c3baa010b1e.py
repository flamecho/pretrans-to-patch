"""Read native sources and compare exact save methods; no deployment/run."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import ast
import hashlib
import json
import re
import struct
import sys
import types
import zlib
W = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_19f8970c2e'))
CASE = SKILL / 'project-cases/yamanote-psv-main-fan-20261205/sources/main'
old = json.loads(Path(_ptp_config.value('input_df78f6220f')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in old['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path[:0] = [str(deps), str(SKILL / 'scripts'), str(SKILL / 'dependencies/python/cp313-win_amd64'), _ptp_config.value('input_2c84a0fcb1')]
moves = types.ModuleType('six.moves')
moves.range = range
sys.modules['six.moves'] = moves
import sceutils
from scetypes import SceHeader, SelfHeader, AppInfoHeader, SceRIF
from Crypto.Cipher import AES
from Crypto.Util import Counter
from read_vita_fself import decode_fself
tree = ast.parse((CASE / 'decode_original_native_modules_20261205.py').read_text('utf8'))
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'decode'))
exec(compile(ast.Module(body=[fn], type_ignores=[]), '<inspected archived decode>', 'exec'), globals())
license_bytes = SceRIF((Path(_ptp_config.value('input_3dfb0abfad')) / 'work.bin').read_bytes()).klicense
out = W / 'native'
out.mkdir(exist_ok=True)
rows = []
for name in ['SavedGames.suprx', 'LteVitaNativePlugin.suprx', 'CommonDialog.suprx']:
    raw, segments = decode(W / 'original/Media/Plugins' / name, license_bytes)
    (out / (name + '.elf')).write_bytes(raw)
    rows.append(dict(name=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), segments=segments))
    strings = [x.decode('ascii') for x in re.findall(b'[\\x20-\\x7e]{5,}', raw) if re.search(b'[Ee]rror|[Ss]ave|[Mm]emory|[Ss]lot|[Ii]con|[Mm]alloc', x)]
    (out / (name + '-diagnostic-strings.json')).write_text(json.dumps(strings, indent=2), 'utf8')
    print(name, len(raw), 'decoded')
original, segments = decode(W / 'original/Media/Modules/MonoAssembliesPSP2.suprx', license_bytes)
(out / 'original-MonoAssemblies.elf').write_bytes(original)
patched, proof = decode_fself((W / 'accepted-v022/app/PCSG01048/Media/Modules/MonoAssembliesPSP2.suprx').read_bytes())
(out / 'patched-MonoAssemblies.elf').write_bytes(patched)
plans = json.loads((W / 'planned_native_literal_loads_v2.json').read_text('utf8'))
if not isinstance(plans, list):
    plans = next((v for v in plans.values() if isinstance(v, list)))
comparisons = []
for item in plans:
    if item.get('type') != 'mv_UnityVita.mvUnityVitaSaveLoadManager':
        continue
    start, end = (item['native_start'], item['native_end'])
    changed = [i for i in range(start, end, 4) if original[i:i + 4] != patched[i:i + 4]]
    load_offsets = {x['literal_file_offset'] for x in item['loads']}
    comparisons.append(dict(method=item['method'], start=start, end=end, changed_word_offsets=changed, all_code_changes_within_literal_data_words=set(changed) <= load_offsets, unexpected_offsets=sorted(set(changed) - load_offsets)))
result = dict(native_plugins=rows, save_methods=comparisons, accepted_fself=proof, runtime_tested=False, license_or_key_data_exported=False)
(out / 'native-readback-and-save-comparison.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf8')
print(json.dumps(comparisons, ensure_ascii=False, indent=2))

"""Decode source EBOOT for static inspection only; suppress private diagnostics."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from dual_common import *
import contextlib
import io
import types
receipt = json.loads(Path(_ptp_config.value('input_5f223444ee')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in receipt['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path[:0] = [str(deps), _ptp_config.value('input_52c38f4d7a')]
moves = types.ModuleType('six.moves')
moves.range = range
sys.modules['six.moves'] = moves
import sceutils
from scetypes import SceHeader, SelfHeader, AppInfoHeader, SceRIF
from Crypto.Cipher import AES
from Crypto.Util import Counter
tree = ast.parse((CASE / 'sources/main/decode_original_native_modules_20261205.py').read_text('utf8'))
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'decode'))
exec(compile(ast.Module(body=[fn], type_ignores=[]), '<inspected static SELF decoder>', 'exec'), globals())
source = W / 'fan_original/original/eboot.bin'
assert sha(source) == '74ae3e19bb4d47c64bb5571d21f200210125876c6e3e711e39d1d979eaee1f36'
out = W / 'fan_native'
out.mkdir(exist_ok=True)
target = out / 'eboot.elf'
if not target.exists():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        license_bytes = SceRIF((Path(_ptp_config.value('input_add2be7f50')) / 'work.bin').read_bytes()).klicense
        elf, segments = decode(source, license_bytes)
    target.write_bytes(elf)
    save(out / 'eboot-decode.json', dict(source_sha256=sha(source), elf_sha256=sha(elf), segments=segments, runtime_tested=False, license_or_key_exported=False))
else:
    proof = json.loads((out / 'eboot-decode.json').read_text('utf8'))
    assert sha(target) == proof['elf_sha256']
raw = target.read_bytes()
main = (MAIN_WORK / 'eboot.elf').read_bytes()
regions = [('format9_table', 16293704 + 9 * 12, 12), ('row_bytes9', 15775772 + 224 + 9 * 4, 4), ('texture_initialization_and_upload', 5652224, 5632), ('native_row_stride_function', 1485794, 18)]
comparisons = [dict(name=name, offset=offset, bytes=size, equal=raw[offset:offset + size] == main[offset:offset + size], fan_sha256=sha(raw[offset:offset + size]), main_sha256=sha(main[offset:offset + size])) for name, offset, size in regions]
same = all((i['equal'] for i in comparisons))
assert same, 'Different native texture code; inspect FAN before building any patch.'
assert struct.unpack_from('<3I', raw, 16293704 + 9 * 12) == (9, 117452800, 9)
assert struct.unpack_from('<I', raw, 15775772 + 224 + 9 * 4)[0] == 2
report = dict(status='PASS_FAN_NATIVE_TEXTURE_PATH_INDEPENDENTLY_RECONFIRMED', source_sha256=sha(source), elf_sha256=sha(raw), entire_eboot_elf_identical_to_main=raw == main, texture_paths=comparisons, serialized_format=9, native_gxm_format='0x07003000 / U8U8_RGGG', bytes_per_pixel=2, source_game_modified=False, runtime_tested=False)
save(out / 'native-texture-compatibility.json', report)
save(DOC / 'FAN原生纹理路径独立复核.json', report)
log('FAN自身EBOOT静态解码并逐字节核对：原生9号格式、每像素2字节的跨度函数及纹理初始化/上传路径均与已核定MAIN路径一致；具备同样的无损双通道条件。')
print(json.dumps(report, ensure_ascii=False, indent=2))

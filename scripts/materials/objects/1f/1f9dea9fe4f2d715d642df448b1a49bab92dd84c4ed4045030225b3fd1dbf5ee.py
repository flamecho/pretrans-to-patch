raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from common import *
import struct
import urllib.request
receipt = json.loads(Path(_ptp_config.value('input_6b8f543935')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in receipt['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path.insert(0, str(deps))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
raw = (W / 'eboot.elf').read_bytes()
delta = 2164260864 - 224
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.skipdata = True
lines = []
for address, size, mnem, op in md.disasm_lite(raw[5652224:5657856], 5652224 + delta):
    lines.append(f'{address - delta:08x} {address:08x}: {mnem:9s} {op}')
(W / 'native-texture-upload-full.txt').write_text('\n'.join(lines), 'utf8')
table = []
for i in range(34):
    a, b, c = struct.unpack_from('<III', raw, 16293704 + i * 12)
    table.append(dict(index=i, format=a, gxm=hex(b), fallback=c))
save(W / 'native-texture-table.json', table)
print('Native selected formats', [table[i] for i in [1, 2, 4, 9, 13]])
ref = W / 'references'
ref.mkdir(exist_ok=True)
index = ref / 'vita3k-source-index.json'
if not index.exists():
    try:
        req = urllib.request.Request('https://api.github.com/repos/Vita3K/Vita3K/git/trees/master?recursive=1', headers={'User-Agent': 'Local font format investigation'})
        with urllib.request.urlopen(req, timeout=25) as response:
            data = json.load(response)
        candidates = [x for x in data.get('tree', []) if ('texture' in x['path'].lower() or 'gxm' in x['path'].lower()) and x['path'].endswith(('.cpp', '.h'))]
        save(index, dict(tree_sha=data.get('sha'), files=candidates))
    except Exception as e:
        print('reference lookup unavailable', type(e).__name__, str(e))
if index.exists():
    data = json.loads(index.read_text('utf8'))
    print('\n'.join((x['path'] for x in data['files'])))
    from concurrent.futures import ThreadPoolExecutor
    paths = ['vita3k/gxm/src/textures.cpp', 'vita3k/renderer/src/texture/format.cpp', 'vita3k/renderer/src/gl/texture_formats.cpp', 'vita3k/renderer/src/vulkan/gxm_to_vulkan.cpp']

    def fetch(path):
        target = ref / Path(path).name
        if not target.exists():
            import base64
            blob = next((i['sha'] for i in data['files'] if i['path'] == path))
            url = f"https://raw.githubusercontent.com/Vita3K/Vita3K/{data['tree_sha']}/{path}"
            try:
                with urllib.request.urlopen(url, timeout=15) as response:
                    content = response.read()
            except Exception:
                url = f'https://api.github.com/repos/Vita3K/Vita3K/git/blobs/{blob}'
                req = urllib.request.Request(url, headers={'User-Agent': 'Local font format investigation'})
                with urllib.request.urlopen(req, timeout=25) as response:
                    content = base64.b64decode(json.load(response)['content'])
            assert hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\x00' + content).hexdigest() == blob
            target.write_bytes(content)
            save(target.with_suffix(target.suffix + '.provenance.json'), dict(url=url, git_blob_sha1=blob, sha256=sha(content), purpose='Read-only native channel semantics; not hardware runtime testing'))
        return target.name
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name in pool.map(fetch, paths):
            print('source saved', name)
log('完成Unity原生纹理初始化与上传路径的有界Thumb反汇编；格式2→GXM 0x02001000，格式13→0x02002000，继续核对16位分量顺序。')

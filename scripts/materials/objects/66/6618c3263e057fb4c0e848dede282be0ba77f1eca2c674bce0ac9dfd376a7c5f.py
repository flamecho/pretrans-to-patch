raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80d1e9befa as _ptp_config
import sys, json, urllib.request, hashlib, re, struct
from pathlib import Path
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(W / 'pydeps'))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from fontTools.ttLib import TTFont

def fetch(url, leaf):
    dst = W / 'research' / leaf
    dst.parent.mkdir(exist_ok=True)
    if not dst.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Local-Patch-Research'})
        with urllib.request.urlopen(req, timeout=45) as response:
            raw = response.read()
        dst.write_bytes(raw)
    print('FETCH', url, dst.stat().st_size)
    return dst.read_bytes()

def main():
    docs = [('https://raw.githubusercontent.com/vitasdk/vita-headers/master/db/360/ScePvf.yml', 'ScePvf.yml'), ('https://raw.githubusercontent.com/vitasdk/vita-headers/master/include/psp2/pvf.h', 'pvf.h'), ('https://raw.githubusercontent.com/Vita3K/Vita3K/master/vita3k/modules/ScePvf/ScePvf.cpp', 'Vita3K_ScePvf.cpp')]
    for url, leaf in docs:
        try:
            fetch(url, leaf)
        except Exception as ex:
            print('FETCH_FAILED', url, type(ex).__name__, str(ex))
    blob = (W / 'main.elf').read_bytes()
    phoff = struct.unpack_from('<I', blob, 28)[0]
    n = struct.unpack_from('<H', blob, 44)[0]
    ph = [struct.unpack_from('<8I', blob, phoff + 32 * i) for i in range(n)]
    print('SEGMENTS', ph)
    yml = (W / 'research/ScePvf.yml').read_text()
    for name, nid in re.findall('(scePvf\\w+): (0x[0-9A-Fa-f]+)', yml):
        needle = struct.pack('<I', int(nid, 16))
        hits = [hex(m.start()) for m in re.finditer(re.escape(needle), blob)]
        if hits:
            print(name, nid, hits)
    faces = []
    root = Path(_ptp_config.value('input_07a462dc22'))
    for p in sorted(root.glob('jpn*.pvf')):
        f = TTFont(p)
        names = {i: next((x.toUnicode() for x in f['name'].names if x.nameID == i), None) for i in (1, 2, 5, 6)}
        faces.append(dict(file=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest(), names=names, glyphs=len(f.getBestCmap()), weight=f['OS/2'].usWeightClass))
        f.close()
    print('FACES', json.dumps(faces, ensure_ascii=False))
    (W / 'native_font_faces.json').write_text(json.dumps(faces, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()

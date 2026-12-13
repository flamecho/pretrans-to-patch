from pathlib import Path
import struct, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import aligned_string
import UnityPy

def locations(b):
    name, p = aligned_string(b, 28)
    version, p = aligned_string(b, p)
    family, p = aligned_string(b, p + 4)
    style, p = aligned_string(b, p)
    face = p
    guid, p = aligned_string(b, p + 84)
    creation, p = aligned_string(b, p + 4)
    cs = p
    sequence, p = aligned_string(b, p + 36)
    post = p
    p += 48
    gs = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 52
    chars = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 16
    atlases = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 12
    suffix = p
    p += 32
    used = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 16
    free = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 16
    feature = p
    return dict(name=name, face=face, cs=cs, post=post, glyphs=gs, chars=chars, atlases=atlases, suffix=suffix, used=used, free=free, feature=feature)
if __name__ == '__main__':
    env = UnityPy.load(str(ROOT / 'romfs_v102/Data/resources.assets'))
    for i in (66, 68, 70):
        o = next((o for o in env.objects if o.path_id == i))
        b = o.get_raw_data()
        q = locations(b)
        print('FONT', i, q)
        print('FEATURE', i, q['feature'], [struct.unpack_from('<I', b, q['feature'] + k)[0] for k in range(0, min(80, len(b) - q['feature']), 4)])
        for area, lo, hi in [('creation', q['cs'], q['post']), ('post', q['post'], q['glyphs']), ('suffix', q['suffix'], min(q['suffix'] + 300, len(b)))]:
            for off in range(lo, hi, 4):
                print(area, off, struct.unpack_from('<I', b, off)[0], struct.unpack_from('<f', b, off)[0], b[off:off + 4].hex())

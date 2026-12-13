from pathlib import Path
import json
import struct
from collections import Counter
import numpy as np
from PIL import Image
WORK = Path(__file__).resolve().parent

def unswizzle(data, row_bytes, height):
    arr = np.frombuffer(data, dtype=np.uint8).reshape(height // 8, row_bytes // 16, 8, 16)
    return arr.transpose(0, 2, 1, 3).reshape(height, row_bytes).copy()

def main():
    data = (WORK / 'common/02.bin').read_bytes()
    print('TX tail', data[-256:].hex(' '))
    chars = (WORK / 'common/01.bin').read_bytes().decode('cp932')
    print('mapping lines', len(chars.splitlines()), Counter(map(len, chars.splitlines())), len(chars.replace('\n', '')))
    print('mapping first', chars[:350])
    table = struct.unpack('<65536H', (WORK / 'common/00.bin').read_bytes())
    print('mapping table', [(c, c.encode('cp932').hex(), table[int.from_bytes(c.encode('cp932'), 'big')]) for c in '春夏秋冬花月天地心夢あいうえお、。'])
    print('table values', Counter(table).most_common(8), max(table))
    for off in (48, 64, 112, 128):
        for sw in (False, True):
            raw = data[off:off + 512 * 1536 // 2]
            rows = unswizzle(raw, 256, 1536) if sw else np.frombuffer(raw, dtype=np.uint8).reshape(1536, 256)
            pixels = np.empty((1536, 512), dtype=np.uint8)
            pixels[:, ::2] = rows & 15
            pixels[:, 1::2] = rows >> 4
            image = Image.fromarray(pixels * 17)
            image.crop((0, 0, 512, 300)).resize((1024, 600), Image.Resampling.NEAREST).save(WORK / f'font-probe-{off}-{sw}.png')
if __name__ == '__main__':
    main()

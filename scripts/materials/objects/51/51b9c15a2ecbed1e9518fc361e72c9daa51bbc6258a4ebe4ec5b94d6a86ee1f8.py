import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import struct
import json
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_c34801728d'))

def parse(blob):
    n, cols = struct.unpack_from('<II', blob)
    types = struct.unpack_from(f'<{cols}I', blob, 8)
    base = 8 + 4 * cols
    result = []
    for i in range(n):
        off = base + 4 * i
        row = off + struct.unpack_from('<I', blob, off)[0]
        fields = []
        for j, typ in enumerate(types):
            field = row + 4 * j
            position = field + struct.unpack_from('<I', blob, field)[0]
            if typ == 0:
                value = blob[position:blob.index(0, position)].decode('cp932')
            else:
                value = struct.unpack_from({1: '<f', 2: '<I', 3: '<H', 4: '<B'}[typ], blob, position)[0]
            fields.append(value)
        result.append(fields)
    return (types, result)
if __name__ == '__main__':
    out = {}
    for index in range(2, 10):
        path = next((WORK / 'members').glob(f'{index:05}_*'))
        types, rows = parse(path.read_bytes())
        out[index] = {'types': types, 'rows': rows}
        print(index, types, rows[:3])
        if index in (3, 5):
            print('geometry31', rows[27:35])
    (REPORT / 'native-typed-tables.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')

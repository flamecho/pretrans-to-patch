"""Locate actual BWS dictionary display registrations and native consumers."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
from bws_repair_stcm import literals
from bws_stcm_rewrite import layout
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_10dafefa41')

def main():
    ops = Counter()
    samples = defaultdict(list)
    all_rows = []
    skipped = []
    for path in (WORK / 'scripts').rglob('*.DAT'):
        blob = path.read_bytes()
        if not blob.startswith(b'STCM2L'):
            continue
        try:
            _, commands, _ = layout(blob)
        except AssertionError:
            skipped.append(path.relative_to(WORK / 'scripts').as_posix())
            continue
        for row in literals(blob, commands):
            if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', row['text']) and row['op'] not in (1210, 1212):
                ops[row['op']] += 1
                data = {'file': path.relative_to(WORK / 'scripts').as_posix(), **row}
                all_rows.append(data)
                if len(samples[row['op']]) < 12:
                    samples[row['op']].append(data)
    for op, count in ops.most_common(45):
        print(hex(op), count, samples[op])
    print('SKIPPED', skipped)
    blob = (WORK / 'main.flat').read_bytes()
    for match in re.finditer(b'[ -~]{4,}', blob):
        text = match.group().decode()
        if any((q in text.lower() for q in ('dictionary', 'dictword', 'tips', 'wordentry'))):
            print('NATIVE', hex(match.start()), text)
    for leaf in ('SCRIPT/0.DAT', 'SCRIPT/1.DAT', 'SCRIPT_fd/0.DAT', 'SCRIPT_fd/1.DAT'):
        blob = (WORK / 'scripts' / leaf).read_bytes()
        export, count = struct.unpack_from('<II', blob, 32)
        print('EXPORT', leaf, [(blob[p + 4:p + 36].rstrip(b'\x00').decode(errors='replace'), hex(struct.unpack_from('<I', blob, p + 36)[0])) for p in range(export, export + 40 * count, 40)])
    (WORK / 'dictionary_display_inventory.json').write_text(json.dumps(all_rows, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()

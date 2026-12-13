import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_1cfd6a71ae'))
from revision_common import *
import gzip, re, struct, unicodedata, zipfile, sqlite3
from collections import Counter
from digit_scd import decompress_lzs, parse_container, iter_commands, parse_message

def main():
    source = json.loads(gzip.decompress((WORK / 'source_messages.json.gz').read_bytes()))
    baseline = json.loads(gzip.decompress((WORK / 'baseline_messages.json.gz').read_bytes()))
    metadata = {}
    for path in sorted((WORK / 'romfs/Data/SCD').glob('*.lzs')):
        plain = decompress_lzs(path.read_bytes())
        _, off, size = parse_container(plain)
        for pos, end, op, payload in iter_commands(plain[off:off + size]):
            if op in (16, 17):
                metadata[path.name, pos] = {'mode': struct.unpack_from('<H', payload, 8)[0] & 15, 'flags': struct.unpack_from('<H', payload, 8)[0]}
    visible = [{**a, 'baseline': b['text'], 'translated_name': b['name'], **metadata[a['file'], a['offset']]} for a, b in zip(source, baseline, strict=True) if a['opcode'] == 16]
    save(WORK / 'visible-revision-input.json', visible)
    counts = Counter((c for r in visible for c in r['text'] if ord(c) < 128))
    oldcounts = Counter((c for r in visible for c in r['baseline'] if ord(c) < 128))
    print('SOURCE_ASCII', counts, 'BASELINE_ASCII', oldcounts)
    print('MODE_COUNTS', Counter((r['mode'] for r in visible)))
    for r in visible:
        if any((c.isascii() and c.isalnum() for c in r['baseline'])):
            print('ASCII_TEXT', r['ordinal'], repr(r['text']), repr(r['baseline']))
    print('MAX_LENGTH', max((len(r['baseline'].replace('\\', '')) for r in visible)))
    print('SAMPLE_NAMES', sorted(set((r['translated_name'] for r in visible))))
    selected = [r for r in visible if '#' in r['text']]
    save(REPORT / 'emphasis-review-candidates.json', selected)
    progress(_ptp_config.value('text_data_c714458861'))
if __name__ == '__main__':
    main()

"""Haruka1 Ultimate (PSV) script -> token stream.
Script = CDAR entry 2087 (5.4MB, raw).
Encoding: kanji / full-width kana are plain Shift-JIS (2 bytes).
          hiragana & punctuation are single-byte custom codes (unknown map).
Opcodes skipped: 07 <2>, 77 <2>, 7c <2>, 76 <1>, 0b <2>.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections, pickle
sys.path.insert(0, _ptp_config.value('input_92cac4a6b7'))
from cdar import CDAR
SKIP = {7: 2, 119: 2, 124: 2, 118: 1, 11: 2}

def tokenize(data, out):
    """out: list of tokens; token = ('s', ch) for known SJIS char, ('c', code) for unknown."""
    i, n = (0, len(data))
    while i < n:
        b = data[i]
        if b in SKIP:
            i += 1 + SKIP[b]
            continue
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                try:
                    out.append(('s', data[i:i + 2].decode('cp932')))
                except Exception:
                    out.append(('c', b))
                i += 2
            else:
                i += 1
            continue
        if b == 0 or b == 255:
            i += 1
            continue
        out.append(('c', b))
        i += 1

def main():
    c = CDAR(_ptp_config.value('input_e86309c01c'))
    o, d, s = c.entries[2087]
    c.f.seek(o)
    blob = c.f.read(s)
    toks = []
    tokenize(blob, toks)
    print('tokens', len(toks))
    codes = collections.Counter((t for k, t in toks if k == 'c'))
    chars = collections.Counter((t for k, t in toks if k == 's'))
    print('code types', len(codes), 'occurrences', sum(codes.values()))
    print('known char types', len(chars), 'occurrences', sum(chars.values()))
    print('--- top 60 codes')
    for v, k in codes.most_common(60):
        print('  %02x %-8d' % (v, k))
    pickle.dump({'toks': toks}, open(_ptp_config.value('input_7c8db239da'), 'wb'), -1)
if __name__ == '__main__':
    main()

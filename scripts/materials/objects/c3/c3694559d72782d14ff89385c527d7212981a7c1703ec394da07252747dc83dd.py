raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, sys
d = open(_ptp_config.value('input_c4d075216c'), 'rb').read()

def jp(s):
    n = sum((1 for c in s if 12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65439 or (c in '…─―「」『』、。！？ー・')))
    return n / len(s) if s else 0

def collect():
    u = []
    i = 656
    while True:
        j = d.find(b'!\x03', i)
        if j < 0 or j + 10 > len(d):
            break
        i = j + 1
        A, B, C, n = struct.unpack('<4H', d[j + 2:j + 10])
        if not 1 <= n <= 2000 or j + 10 + 2 * n + 2 > len(d):
            continue
        try:
            s = d[j + 10:j + 10 + 2 * n].decode('utf-16le')
        except Exception:
            continue
        if jp(s) < 0.55:
            continue
        u.append((j, A, B, C, n, s))
    return u
if __name__ == '__main__':
    u = collect()
    print('units', len(u))
    print('start_bt', sum((1 for x in u if x[5].startswith('`'))))
    print('has_at', sum((1 for x in u if '@' in x[5])))
    print('at_not_bt', sum((1 for x in u if '@' in x[5] and (not x[5].startswith('`')))))
    print('bt_no_at', sum((1 for x in u if x[5].startswith('`') and '@' not in x[5])))
    ctrl = collections.Counter((c for x in u for c in x[5] if ord(c) < 32 or 65520 <= ord(c) <= 65535 or 57344 <= ord(c) <= 63743))
    print('special', ctrl.most_common(8))
    print('dollar', sum((1 for x in u if '$' in x[5])))
    print('multi_at', [x[5][:60] for x in u if x[5].count('@') > 1][:3])
    print('bt_no_at_samples', [x[5][:40] for x in u if x[5].startswith('`') and '@' not in x[5]][:3])
    print('at_not_bt_samples', [x[5][:50] for x in u if '@' in x[5] and (not x[5].startswith('`'))][:3])
    print('dollar_samples', [x[5][:60] for x in u if '$' in x[5]][:5])

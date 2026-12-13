raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
s = open(_ptp_config.value('input_24133b4e2c'), encoding='utf-8sig'.replace('utf-8sig', 'utf-8-sig')).read()
lines = s.splitlines()
import collections
cnt = collections.Counter()
ex = collections.defaultdict(list)
for ln in lines:
    for ch in ln:
        o = ord(ch)
        if 65280 <= o <= 65295 or ch in '￠￡〓♪①②③':
            cnt[ch] += 1
            if len(ex[ch]) < 4:
                ex[ch].append(ln[:44])
for ch, n in cnt.most_common():
    print(f'{ch!r} U+{ord(ch):04X} x{n}')
    for e in ex[ch]:
        print('    ', e)

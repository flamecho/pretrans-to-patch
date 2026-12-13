raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, collections
s = open(_ptp_config.value('input_6bae1cdee1'), encoding='utf-8-sig').read()
ok = set('「」『』（）〜ー々ゝゝ')
weird = collections.Counter()
ctx = {}
for ch in s:
    o = ord(ch)
    if ch in '\n\r':
        continue
    if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or ch in ok or ('！' <= ch <= '～') or (ch in '、。！？…―‥'):
        continue
    if ch.isascii():
        continue
    weird[ch] += 1
for ch, n in weird.most_common(30):
    print(f'{ch!r} U+{ord(ch):04X} x{n}')
    c = []
    idx = s.find(ch)
    while idx >= 0 and len(c) < 3:
        c.append(s[max(0, idx - 12):idx + 12].replace('\n', '⏎'))
        idx = s.find(ch, idx + 1)
    for x in c:
        print('    …' + x + '…')

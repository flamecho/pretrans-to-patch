"""测试假设: gap 全部 1 字节 1 字, 用 code2.json 解码, 看可读性"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
code = {int(k): v for k, v in json.load(open('code2.json')).items()}
P = json.load(open('pairs.json'))
n = 0
for pre, g, post in P:
    gb = bytes.fromhex(g)
    if len(gb) > 4:
        continue
    dec = ''.join((code.get(b, '?') for b in gb))
    print('%s [%s -> %s] %s' % (pre, g, dec, post))
    n += 1
    if n >= 45:
        break

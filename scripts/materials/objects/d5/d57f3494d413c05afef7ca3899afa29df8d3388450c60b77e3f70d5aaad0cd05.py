raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io
p = _ptp_config.value('input_e3ae3fc85d')
s = io.open(p, encoding='utf-8').read()
old = "    def resolve(k):\n        for j in range(k - 1, max(-1, k - 14), -1):\n            sj = lines[j]\n            for nm in GIVEN:\n                i2 = sj.find(nm)\n                if i2 < 0: continue\n                tail = sj[i2 + len(nm): i2 + len(nm) + 2]\n                if any(tail.startswith(h) for h in HON) or 'ありがとう' in sj:\n                    return nm, j, sj\n        return PARTNER, None, ''\n"
new = "    VOC = '、。！？…〜～'\n    def resolve(k):\n        for j in range(k - 1, max(-1, k - 14), -1):\n            sj = lines[j]\n            for nm in GIVEN:\n                i2 = sj.find(nm)\n                if i2 < 0: continue\n                tail = sj[i2 + len(nm): i2 + len(nm) + 2]\n                if not any(tail.startswith(h) for h in HON): continue\n                nxt = sj[i2 + len(nm) + len(HON[0]) - 1:i2 + len(nm) + len(HON[0])]\n                voc = (sj[i2 + len(nm) + 1:i2 + len(nm) + 2] in VOC)\n                if voc or 'ありがとう' in sj:\n                    return nm, j, sj\n        return PARTNER, None, ''\n"
assert old in s, 'resolve'
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('patched resolve')

raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io
p = _ptp_config.value('input_bd9ac51e9b')
s = io.open(p, encoding='utf-8').read()
old = "PROTAGONIST = '元宮あかね'\nVAR = '〓'"
new = "# 0x67 <form> = protagonist-name variable\nNAMEFORM = {0x01: '元宮', 0x02: 'あかね',\n            0x03: '元宮あかね', 0x04: '元宮あかね'}\nNAME_DEFAULT = 'あかね'\n# 1-byte word macros (verified against in-script spelling variants)\nMACRO = {0x6f: '思い出'}\n# 0x7a = companion variable (value depends on game state)\nPARTNER = '【同行者】'\nSLOT = '\\x01'\nVAR = '〓'"
assert old in s, 'A'
s = s.replace(old, new, 1)
old = 'def decode(b):\n    out = []; m = 0; n = len(b); unk = []\n    while m < INPUT_PATH        x = b[m]\n        if x == 0x7e:'
new = 'def decode(b, partner=None):\n    out = []; m = 0; n = len(b); unk = []\n    while m < INPUT_PATH        x = b[m]\n        if x == 0x7a:\n            out.append(partner if partner else SLOT)\n            m += 2 if m + 1 < n else 1\n            continue\n        if x in MACRO:\n            out.append(MACRO[x]); m += 1; continue\n        if x == 0x7e:'
assert old in s, 'B'
s = s.replace(old, new, 1)
old = '        if x == 0x67 and m + 1 < n and b[m + 1] == 0x02:\n            out.append(PROTAGONIST); m += 2; continue\n        if x == 0x67:\n            out.append(VAR); m += 1; continue'
new = '        if x == 0x67:\n            nf = b[m + 1] if m + 1 < n else None\n            if nf in NAMEFORM:\n                out.append(NAMEFORM[nf]); m += 2; continue\n            out.append(NAME_DEFAULT); m += 1; continue'
assert old in s, 'C'
s = s.replace(old, new, 1)
old = "    with io.open(OUT, 'w', encoding='utf-8-sig', newline='\\n') as f:"
new = "    GIVEN = ['頼久', '天真', '詩紋', '鷹通',\n             '友雅', '永泉', '泰明', 'イノリ']\n    HON = ('さん', 'くん', '殿', 'さま', '樣', 'ちゃん')\n    audit = []\n    def resolve(k):\n        for j in range(k - 1, max(-1, k - 14), -1):\n            sj = lines[j]\n            for nm in GIVEN:\n                i2 = sj.find(nm)\n                if i2 < 0: continue\n                tail = sj[i2 + len(nm): i2 + len(nm) + 2]\n                if any(tail.startswith(h) for h in HON) or 'ありがとう' in sj:\n                    return nm, j, sj\n        return PARTNER, None, ''\n    for k in range(len(lines)):\n        while SLOT in lines[k]:\n            nm, j, ev = resolve(k)\n            lines[k] = lines[k].replace(SLOT, nm, 1)\n            audit.append((k, nm, j, ev))\n    from collections import Counter as _C\n    print('--- partner audit ---')\n    for k, nm, j, ev in audit:\n        print('  [%d] %s <= %s' % (k, nm, ev[:60]))\n    print('  counts:', _C(a[1] for a in audit).most_common())\n    with io.open(OUT, 'w', encoding='utf-8-sig', newline='\\n') as f:"
assert old in s, 'D'
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('patched ok')

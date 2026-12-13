"""重算成品与 DATA.BIN 的日文字符覆盖度"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, hashlib
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_47c4eeefa9'))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)

def jp(t):
    return sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
seen = set()
tot = 0
recs = 0
for lab, d in E.load(_ptp_config.value('input_19f5fd8b33')):
    h = hashlib.md5(d).digest()
    if h in seen:
        continue
    seen.add(h)
    i, n = (0, len(d))
    while True:
        i = d.find(b'\x04', i)
        if i < 0 or i >= n - 3:
            break
        ln = struct.unpack_from('<H', d, i + 1)[0]
        if 2 <= ln <= 4000 and i + 3 + ln <= n and (d[i + 3 + ln - 1] == 0):
            b = d[i + 3:i + 3 + ln - 1]
            if b'\x00' not in b and all((x >= 32 or x in (9, 10, 27) for x in b)):
                tot += jp(E.decode_rec(b))
                recs += 1
            i = i + 3 + ln
            continue
        i += 1
main = open(_ptp_config.value('input_2c7871b99d'), encoding='utf-8-sig').read().splitlines()
gl = open(_ptp_config.value('input_f0ae9619d5'), encoding='utf-8-sig').read().splitlines()
vm = sum((jp(l) for l in main))
vg = sum((jp(l) for l in gl))
print('唯一叶条目', len(seen), '| 合法04记录', recs, '| DATA.BIN日文总数', tot)
print('成品正文', vm, '| 辞典', vg, '| 合计', vm + vg, '| 差(滤除噪声补齐)', tot - (vm + vg))

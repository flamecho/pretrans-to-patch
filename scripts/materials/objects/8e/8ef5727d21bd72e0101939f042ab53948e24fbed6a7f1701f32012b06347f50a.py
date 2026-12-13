"""扫描 sideZ 全部 Addressables bundle，统计含日文的 TextAsset / MonoBehaviour。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sidez_nca as Z
import UnityPy
NCA = _ptp_config.value('input_2387c5a75c')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')

def main():
    hdr, secs, tk, keys = Z.open_nca(NCA)
    sec = Z.Sec(NCA, secs[1][0], 1, tk)
    lvl5 = 7405568
    tab = int.from_bytes(hdr[1536 + 376:1536 + 384], 'little')
    rom = Z.CompRomfs(sec, lvl5, tab)
    files, _ = Z.parse_romfs(rom)
    bundles = [f for f in files if f[0].endswith('.bundle')]
    print('[i] bundles=%d' % len(bundles), flush=True)
    res = []
    for n, (name, off, sz) in enumerate(bundles):
        try:
            data = rom.read(off, sz)
            env = UnityPy.load(data)
        except Exception as e:
            print('!! %s %s' % (name, e), flush=True)
            continue
        for o in env.objects:
            if o.type.name not in ('TextAsset', 'MonoBehaviour'):
                continue
            try:
                raw = o.get_raw_data()
            except Exception:
                continue
            txt = raw.decode('utf-8', 'replace')
            n_jp = len(JP.findall(txt))
            if n_jp > 20:
                nm = ''
                try:
                    nm = o.read().m_Name
                except Exception:
                    pass
                res.append({'bundle': name.split('/')[-1], 'type': o.type.name, 'name': nm, 'jp': n_jp, 'size': len(raw)})
        if n % 50 == 0:
            print('[%d/%d] %s hits=%d' % (n, len(bundles), name.split('/')[-1][:12], len(res)), flush=True)
    json.dump(res, open(_ptp_config.value('input_7a10885c41'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('[+] hits=%d' % len(res))
    for r in res[:40]:
        print('   %-46s %-14s %-26s jp=%d size=%d' % (r['bundle'][:44], r['type'], r['name'][:24], r['jp'], r['size']))
if __name__ == '__main__':
    main()

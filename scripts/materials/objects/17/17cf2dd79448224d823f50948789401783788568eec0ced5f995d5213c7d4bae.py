raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os, glob
sys.path.insert(0, 'tools')
import nsp_plainromfs as W
n = [p for p in glob.glob(_ptp_config.value('input_42c327eacf'))][0]
print('NSP:', n)
keys = W.SN.load_keys('_sw/merged.keys')
tik = open('_w_upd1_yaoi/tik.bin', 'rb').read()
f = open(n, 'rb')
for name, off, sz in W.pfs0(n):
    if not name.endswith('.nca') or sz < 1000:
        continue
    f.seek(off)
    open('_w_upd1_yaoi/t.nca', 'wb').write(f.read(sz))
    try:
        nca = W.Nca('_w_upd1_yaoi/t.nca', 0, keys, tik)
        tot = nca.secs[nca.sid][1] - nca.secs[nca.sid][0]
        r = nca.read(0, min(tot, 400000))
        print('%s %dB sec%d=%dB still_dlc=%s BIN_=%d PFS0@%s' % (name[:12], sz, nca.sid, tot, b'still_dlc' in r, r.count(b'BIN_'), r.find(b'PFS0')))
    except Exception as e:
        print(name[:12], sz, '失败', type(e).__name__, e)

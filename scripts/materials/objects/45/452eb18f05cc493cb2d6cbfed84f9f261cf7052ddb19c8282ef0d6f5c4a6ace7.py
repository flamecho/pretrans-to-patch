raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
D = bytes((b ^ 255 for b in open(_ptp_config.value('input_4bb9065095'), 'rb').read()))

def dec(a, b):
    try:
        return D[a:b].decode('cp932')
    except UnicodeDecodeError:
        return None

def show(off, n=160):
    print('== ', hex(off))
    for p in range(off, off + n, 16):
        c = D[p:p + 16]
        print('%06x  %s  %s' % (p, c.hex(' '), c.decode('cp932', 'replace')))
show(119968, 288)
show(133376, 72)

raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
sys.path.insert(0, _ptp_config.value('input_3743cdd223'))
exec(open(_ptp_config.value('input_481ce6fc5c')).read().replace("if __name__ == '__main__':\n    main()", ''))
PATS = {'面会に来た': '面会に来た'.encode('cp932'), '203': '203'.encode('cp932')}
c = CDAR(_ptp_config.value('input_e7720762a0'))
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if PATS['面会に来た'] not in dd:
        continue
    print(f'=== entry {i} len={len(dd)} ===')
    ins = walk_safe(dd)
    for k in range(len(ins)):
        o, op, v, t = ins[k]
        if t is not None:
            s = t.rstrip(b'\x00').decode('cp932', 'replace')
            if '面会' in s or '203' in s:
                print(f'  --- hit @0x{o:x} ---')
                for m in range(max(0, k - 3), min(len(ins), k + 4)):
                    o2, op2, v2, t2 = ins[m]
                    mk = ' <<<' if m == k else ''
                    if t2 is not None:
                        print(f"    @0x{o2:x} op={op2:#04x} TEXT {t2.rstrip(bytes([0])).decode('cp932', 'replace')!r}{mk}")
                    else:
                        print(f'    @0x{o2:x} op={op2:#04x} v={v2:#010x}{mk}')

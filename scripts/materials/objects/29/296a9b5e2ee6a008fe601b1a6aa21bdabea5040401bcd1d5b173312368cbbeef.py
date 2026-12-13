"""Dump e914 用語表之后的尾部区域，抽取可读串。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)
start = 127488
end = len(d)

def strings(dat, s, e, minlen=3):
    out = []
    i = s
    while i < e:
        j = i
        buf = bytearray()
        while j < e:
            b = dat[j]
            if b == 0:
                break
            if 129 <= b <= 159 or 224 <= b <= 252:
                if j + 1 < e:
                    buf.append(b)
                    buf.append(dat[j + 1])
                    j += 2
                    continue
                else:
                    break
            elif 32 <= b < 127:
                buf.append(b)
                j += 1
                continue
            else:
                break
        if len(buf) >= minlen:
            try:
                t = buf.decode('cp932')
                out.append((i, len(buf), t))
            except Exception:
                pass
            i = j
        else:
            i += 1
    return out
print(f'=== e914 [{start:#x}:{end:#x}] readable strings ===')
for off, ln, t in strings(d, start, end):
    print(f'{off:#08x} ({ln:3d}) {t}')

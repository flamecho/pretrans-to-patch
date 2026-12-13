raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
pass
import os, re, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAR = _ptp_config.value('input_f53a488b03')
EXE = os.path.join(HERE, 'Area-X/Area-X/area-x.exe')
OUT = os.path.join(ROOT, '提取结果/[PC-EN]Area-X.txt')

def find_swf_in_exe(path):
    d = open(path, 'rb').read()
    for m in re.finditer(b'FWS', d):
        i = m.start()
        if i + 8 > len(d):
            continue
        ver = d[i + 3]
        ln = struct.unpack_from('<I', d, i + 4)[0]
        if 5 < ver < 40 and ln > 1000000 and (i + ln <= len(d) + 16):
            return (d[i:i + ln], i)
    raise SystemExit('embedded FWS not found')

def main():
    if not os.path.exists(EXE):
        subprocess.run(['7z', 'x', '-y', RAR, '-o' + HERE], check=True)
    swf, off = find_swf_in_exe(EXE)
    open(os.path.join(HERE, 'main.swf'), 'wb').write(swf)
    print(f'main.swf {len(swf)} bytes @0x{off:x}')
    sys.path.insert(0, HERE)
    from swfedit import parse_tags
    d, tags = parse_tags(os.path.join(HERE, 'main.swf'))
    hdr = d[:21]
    out = bytearray(hdr)
    n = 0
    for code, o, ln in tags:
        if code in (11, 33, 48, 62, 75, 10, 13):
            body = d[o:o + ln]
            if ln < 63:
                out += struct.pack('<H', code << 6 | ln) + body
            else:
                out += struct.pack('<H', code << 6 | 63) + struct.pack('<I', ln) + body
            n += 1
    out += struct.pack('<H', 0)
    struct.pack_into('<I', out, 4, len(out))
    open(os.path.join(HERE, 'texts.swf'), 'wb').write(bytes(out))
    print('texts.swf tags', n)
    subprocess.run(['node', 'dump.js', '../texts.swf'], cwd=os.path.join(HERE, 'nodework'), check=True)
    subprocess.run([sys.executable, 'build.py'], cwd=HERE, check=True)
    lines = [l.strip() for l in open(os.path.join(HERE, 'built.txt'), encoding='utf8') if l.strip()]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8-sig', newline='\n').write('\n'.join(lines) + '\n')
    print('written', OUT, len(lines), 'lines')
if __name__ == '__main__':
    main()

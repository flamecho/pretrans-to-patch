# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Siesta ～すすき野原の夢物語～ 文本提取（AVG32 / AMEDEO）

源链路：rar(外部提供的归档密码) -> ISO -> DAT/SEEN.TXT (PACL) -> PACK/LZ -> TPC32 字节码
字节码语义来源：avg32 crate 0.1.0（archive.rs / scene.rs / scenario.rs）

L0 版式判据：
  - 0x01 = click_wait + line_feed（每次点击结束一个文本框）
  - 0x03 = click_wait 不含 line_feed（同框内再多点一次）—— 本作全库 0 次
  - 0x04 = text_window（子命令 1/2/3/5 清屏；4 等待后清屏）
  - 0x02 = 段内 CR 软换行（合并，不拆）
  - 0x58 = 选项（sub 1/2 文本项，sub 4 读档选择器）
  - 0xfe/0xff = 文本包（v1714 带 4 字节前缀 int）
  - #NVL_SYSTEM=000（非 NVL）⇒ mes_line_feed 在非 novel 模式清缓冲重绘
    ⇒ 一次点击 = 一个文本框 = 一行 ⇒ 单版
"""
import os
import re
import struct
import collections
BASE = __import__('os').environ.get('PRETRANS_PATH_32E09A5A85CF', 'work')
SRC = os.path.join(BASE, 'iso', 'DAT', 'SEEN.TXT')
INI = os.path.join(BASE, 'iso', 'GAMEEXE.INI')
OUT = __import__('os').environ.get('PRETRANS_PATH_36BADA736823', 'input/[PC-JP]Siesta ～すすき野原の夢物語～.txt')
REPORT = __import__('os').environ.get('PRETRANS_PATH_4F07110974E8', 'input/[PC-JP]Siesta ～すすき野原の夢物語～_解析报告.md')
VER = 1714

def parse_pacl(data):
    if data[:4] != b'PACL':
        raise SystemExit('not PACL')
    count = struct.unpack_from('<I', data, 16)[0]
    out = []
    for i in range(count):
        at = 32 + i * 32
        name = data[at:at + 16].split(b'\x00')[0].decode('cp932')
        off, psz, usz = struct.unpack_from('<III', data, at + 16)
        out.append((name, off, psz, usz))
    return out

def unpack_lz(inp, outlen):
    ip = 0
    out = bytearray()
    while len(out) < outlen:
        flags = inp[ip]
        ip += 1
        for bit in range(8):
            if len(out) == outlen:
                break
            if flags & 128 >> bit:
                out.append(inp[ip])
                ip += 1
                continue
            token = inp[ip] | inp[ip + 1] << 8
            ip += 2
            cnt = (token & 15) + 2
            dist = (token >> 4) + 1
            for _ in range(cnt):
                if len(out) == outlen:
                    break
                out.append(out[len(out) - dist])
    return bytes(out)

def entry_bytes(data, off, psz, usz):
    packed = data[off:off + psz]
    if psz == usz:
        return packed
    if packed[:4] != b'PACK':
        raise SystemExit('PACK magic missing')
    dec_un, dec_pk = struct.unpack_from('<II', packed, 8)
    if dec_un != usz:
        raise SystemExit('PACK size mismatch')
    return unpack_lz(packed[16:], dec_un)

def header_code_offset(b):
    if b[:5] != b'TPC32':
        raise ValueError('not TPC32')
    label_count = struct.unpack_from('<i', b, 24)[0]
    pad = label_count * 4 + 80
    pad2 = 4 if struct.unpack_from('<i', b, pad)[0] == 5 else 0
    menu_count = struct.unpack_from('<i', b, pad - 36)[0]
    c = pad
    n_strings = 0
    for _ in range(menu_count):
        sc = b[c + 1]
        c += 2
        n_strings += 1
        for _ in range(sc):
            rp = b[c + 1]
            c += 2
            n_strings += 1
            for _ in range(rp):
                conds = b[c]
                c += 1 + conds * 3
    for _ in range(n_strings):
        length = b[c]
        c += length + 1
    return c + pad2 + 19

def read_value(buf, pos):
    if pos >= len(buf):
        return (0, False, pos + 1)
    first = buf[pos]
    ln = first >> 4 & 7
    if ln == 0 or pos + ln > len(buf):
        return (0, False, pos + 1)
    value = 0
    for k in range(ln - 1, 0, -1):
        value = value << 8 | buf[pos + k]
    value = value << 4 | first & 15
    return (value, bool(first & 128), pos + ln)

def read_text(buf, pos):
    end = buf.find(b'\x00', pos)
    if end < 0:
        end = len(buf)
    return (buf[pos:end], end + 1)

class Scene:

    def __init__(self, name, code, names):
        self.name = name
        self.b = code
        self.pos = 0
        self.names = names
        self.boxes = []
        self.cur = None
        self.unknown = []
        self.strvars = {}

    def dec(self, raw):
        return raw.decode('cp932', errors='replace')

    def subst_names(self, s):
        out = []
        i = 0
        while i < len(s):
            ch = s[i]
            if ch == '＊' and i + 1 < len(s):
                nxt = s[i + 1]
                if 'Ａ' <= nxt <= 'Ｚ':
                    out.append(self.names.get(ord(nxt) - ord('Ａ'), ''))
                    i += 2
                    continue
                if '０' <= nxt <= '９' and i + 2 < len(s) and ('０' <= s[i + 2] <= '９'):
                    i += 3
                    continue
            out.append(ch)
            i += 1
        return ''.join(out)

    def push(self, s):
        if self.cur is None:
            self.cur = ''
        self.cur += s

    def close(self):
        if self.cur is not None:
            t = self.cur.strip('\x00')
            if t != '':
                self.boxes.append(t)
        self.cur = None

    def byte(self):
        v = self.b[self.pos] if self.pos < len(self.b) else 0
        self.pos += 1
        return v

    def peek(self):
        return self.b[self.pos] if self.pos < len(self.b) else 0

    def val(self):
        v, _isv, self.pos = read_value(self.b, self.pos)
        return v

    def int32(self):
        v = struct.unpack_from('<i', self.b, self.pos)[0] if self.pos + 4 <= len(self.b) else 0
        self.pos += 4
        return v

    def text(self):
        if self.peek() == 64:
            self.pos += 1
            return ('var', self.val())
        raw, self.pos = read_text(self.b, self.pos)
        return raw

    def text_str(self):
        t = self.text()
        if isinstance(t, tuple):
            return self.strvars.get(t[1], '')
        return self.subst_names(self.dec(t))

    def rect(self):
        for _ in range(4):
            self.val()

    def colour(self):
        for _ in range(3):
            self.val()

    def conditions(self):
        depth = 0
        while self.pos < len(self.b):
            c = self.byte()
            if c == 40:
                depth += 1
            elif c == 41:
                depth -= 1
                if depth <= 0:
                    break
            elif c in (38, 39):
                pass
            elif c == 88:
                kind = self.byte()
                if kind in (32, 34):
                    self.val()
            elif 54 <= c <= 85:
                self.val()
                self.val()
            elif self.pos >= len(self.b):
                break

    def formatted_text(self):
        out = []
        while self.pos < len(self.b):
            c = self.byte()
            if c == 0:
                break
            if c in (254, 255):
                out.append(self.text_str())
            elif c == 253:
                idx = self.val()
                out.append(self.strvars.get(idx, ''))
            elif c == 40:
                self.pos -= 1
                self.conditions()
            elif c == 16:
                sub = self.byte()
                if sub == 1:
                    out.append(str(self.val()))
                elif sub == 2:
                    v = self.val()
                    w = self.val()
                    out.append(str(v).zfill(max(0, min(32, w))))
                elif sub == 3:
                    idx = self.val()
                    out.append(self.strvars.get(idx, ''))
                elif sub == 17:
                    self.val()
        return ''.join(out)

    def run(self):
        while self.pos < len(self.b):
            cmd = self.byte()
            try:
                self.op(cmd)
            except Exception as e:
                self.unknown.append((self.pos, cmd, repr(e)))
                break
        self.close()

    def op(self, cmd):
        if cmd == 1:
            self.close()
        elif cmd == 2:
            self.byte()
        elif cmd == 3:
            pass
        elif cmd == 4:
            sub = self.byte()
            if sub in (1, 2, 3, 5):
                self.close()
            elif sub == 4:
                self.close()
        elif cmd == 5:
            self.val()
        elif cmd in (6, 26, 101) or 34 <= cmd <= 41:
            pass
        elif cmd == 8:
            sub = self.byte()
            if sub in (16, 17):
                self.val()
        elif cmd == 11:
            self.graphics_load()
        elif cmd == 12:
            self.animation()
        elif cmd == 14:
            self.sound()
        elif cmd == 16:
            sub = self.byte()
            if sub == 1:
                self.push(str(self.val()))
            elif sub == 2:
                v = self.val()
                w = self.val()
                self.push(str(v).zfill(max(0, min(32, w))))
            elif sub == 3:
                idx = self.val()
                self.push(self.strvars.get(idx, ''))
        elif cmd == 19:
            self.fade()
        elif cmd == 21:
            self.conditions()
            self.int32()
        elif cmd == 22:
            self.byte()
            self.val()
        elif cmd == 23:
            if self.byte() == 1:
                self.val()
        elif cmd == 24:
            if self.byte() == 1:
                self.val()
        elif cmd == 25:
            self.wait()
        elif cmd == 27:
            self.int32()
        elif cmd == 28:
            self.int32()
        elif cmd in (29, 30):
            n = self.byte()
            self.val()
            for _ in range(n):
                self.int32()
        elif cmd == 32:
            self.byte()
        elif 44 <= cmd <= 49:
            self.legacy(cmd)
        elif cmd in (55, 57) or 59 <= cmd <= 67 or 73 <= cmd <= 81:
            self.val()
            self.val()
        elif cmd == 86:
            self.val()
        elif cmd == 87:
            self.val()
            self.val()
            self.val()
        elif cmd == 88:
            self.choice()
        elif cmd == 89:
            self.strings()
        elif cmd == 91:
            self.byte()
            self.val()
            while self.peek() != 0:
                self.val()
            self.pos += 1
        elif cmd in (92, 93):
            self.byte()
            self.val()
            self.val()
            self.val()
        elif cmd == 94:
            self.byte()
            self.val()
        elif cmd == 95:
            self.multi_add()
        elif cmd == 96:
            self.system_command()
        elif cmd == 97:
            self.name_control()
        elif cmd == 99:
            sub = self.byte()
            if sub == 1:
                self.rect()
                self.val()
            elif sub == 2:
                self.val()
                self.val()
                self.val()
            elif sub == 32:
                self.byte()
                self.val()
        elif cmd in (100, 103, 104, 105, 106):
            self.graphics(cmd)
        elif cmd == 102:
            self.byte()
            self.val()
            self.val()
            self.val()
            self.colour()
            self.push(self.formatted_text())
        elif cmd == 108:
            sub = self.byte()
            if sub == 2:
                self.text()
                self.text()
            elif sub in (4, 5):
                self.val()
                self.val()
            elif sub in (16, 17):
                self.val()
            elif sub == 21:
                self.val()
                self.val()
                self.val()
            elif sub == 32:
                self.val()
                self.val()
        elif cmd == 109:
            sub = self.byte()
            if sub in (1, 2):
                self.val()
                self.val()
                self.val()
        elif cmd == 110:
            sub = self.byte()
            if sub in (1, 2, 3, 4):
                self.val()
            elif sub == 5:
                self.val()
                self.val()
                self.val()
        elif cmd == 111:
            for _ in range(4):
                self.val()
        elif cmd == 112:
            sub = self.byte()
            if sub == 1:
                for _ in range(4):
                    self.val()
            elif sub == 2:
                self.val()
                self.colour()
            elif sub in (3, 4, 5, 6, 16, 17):
                self.val()
        elif cmd == 114:
            sub = self.byte()
            if 1 <= sub <= 5 or 17 <= sub <= 21:
                self.val()
                self.val()
        elif cmd == 115:
            sub = self.byte()
            if sub in (1, 2, 5, 6, 49):
                self.val()
                self.val()
            elif 16 <= sub <= 43 or 44 <= sub <= 52:
                self.val()
        elif cmd == 116:
            sub = self.byte()
            if sub in (1, 2):
                self.val()
            elif sub in (3, 4):
                self.val()
                self.val()
        elif cmd == 117:
            self.byte()
            self.val()
        elif cmd == 118:
            sub = self.byte()
            if sub in (1, 2):
                self.val()
        elif cmd == 127:
            self.val()
        elif cmd in (254, 255):
            self.text_packet()
        elif cmd == 0:
            pass
        else:
            self.unknown.append((self.pos - 1, cmd, 'unknown'))

    def text_packet(self):
        while True:
            if VER >= 1714:
                self.int32()
            self.push(self.text_str())
            nxt = self.peek()
            if nxt in (254, 255):
                self.pos += 1
                continue
            break

    def fade(self):
        sub = self.byte()
        if sub == 1:
            self.val()
        elif sub == 2:
            self.val()
            self.val()
        elif sub in (3, 4):
            self.colour()
            if sub == 4:
                self.val()
        elif sub == 16:
            self.val()
        elif sub == 17:
            self.colour()

    def wait(self):
        sub = self.byte()
        if sub in (1, 2):
            self.val()
            if sub == 2:
                self.val()
        elif sub in (4, 5):
            self.val()
            if sub == 5:
                self.val()
        elif sub == 6:
            self.val()

    def legacy(self, cmd):
        sub = self.byte()
        key = (cmd, sub)
        if key in ((44, 1), (45, 1), (45, 2), (49, 1), (46, 1)):
            self.val()
        elif key in ((45, 3), (45, 4), (46, 2)):
            self.val()
            self.val()
        elif key == (47, 1):
            self.val()
            self.val()
            self.val()

    def graphics_load(self):
        sub = self.byte()
        if sub in (1, 3, 5):
            self.text()
            self.val()
        elif sub in (2, 4, 6):
            self.text()
            for _ in range(15):
                self.val()
        elif sub in (9, 16, 84):
            self.text()
            self.val()
        elif sub == 17:
            self.text()
        elif sub in (34, 36):
            count = self.byte()
            if sub == 34:
                self.text()
            else:
                self.val()
            self.val()
            for _ in range(count):
                method = self.byte()
                self.text()
                if method == 2:
                    self.val()
                elif method in (3, 4):
                    self.rect()
                    self.val()
                    self.val()
                    if method == 4:
                        self.val()
        elif sub in (49, 50, 51, 82):
            self.val()

    def animation(self):
        sub = self.byte()
        if sub == 16:
            self.text()
            self.val()
        elif sub in (22, 24):
            self.text()
            if sub != 24:
                self.val()
            self.val()
            self.val()
        elif sub in (18, 48):
            self.text()
            while self.peek() != 0:
                self.val()
            self.pos += 1
        elif sub in (32, 36):
            self.text()
            while self.peek() != 0:
                self.val()
            self.pos += 1

    def sound(self):
        sub = self.byte()
        if sub in (1, 2, 3):
            self.text()
        elif sub in (5, 6, 7):
            self.text()
            self.val()
        elif sub == 16:
            self.val()
        elif sub in (32, 33, 34):
            self.val()
            if sub == 34:
                self.val()
        elif 48 <= sub <= 53:
            self.text()
            if sub in (49, 51, 53):
                self.val()
        elif sub in (55, 57, 64, 68):
            self.val()
        elif 80 <= sub <= 85:
            self.text()
            if sub >= 84:
                self.text()
            self.rect()

    def choice(self):
        sub = self.byte()
        if sub in (1, 2):
            self.val()
            self.close()
            if self.byte() == 34:
                if self.peek() == 0:
                    self.pos += 1
                while True:
                    t = self.formatted_text()
                    self.boxes.append(('OPT', t))
                    if self.peek() == 35 or self.pos >= len(self.b):
                        break
                self.pos += 1
        elif sub == 4:
            self.val()

    def strings(self):
        sub = self.byte()
        idx = self.val()
        if sub == 1:
            self.strvars[idx] = self.text_str()
        elif sub == 2:
            self.val()
        elif sub == 3:
            self.val()
            self.val()
        elif sub == 4:
            src = self.val()
            self.strvars[idx] = self.strvars.get(idx, '') + self.strvars.get(src, '')
        elif sub == 5:
            src = self.val()
            self.strvars[idx] = self.strvars.get(src, '')
        elif sub in (6,):
            self.val()
            self.val()
        elif sub == 8:
            self.val()
        elif sub == 7:
            pass

    def multi_add(self):
        sub = self.byte()
        if sub == 1:
            self.val()
            while True:
                code = self.byte()
                if code in (1, 17):
                    self.val()
                elif code in (2, 18):
                    self.val()
                    self.val()
                if code == 0 or self.peek() == 0:
                    if code != 0:
                        self.pos += 1
                    break
        elif sub == 16:
            self.val()
            self.val()
            self.val()
        elif sub == 32:
            count = self.byte()
            self.val()
            self.val()
            for _ in range(count):
                self.val()

    def system_command(self):
        sub = self.byte()
        if sub in (2, 3):
            self.val()
        elif sub == 4:
            self.formatted_text()
        elif sub in (48, 53, 49, 54, 55):
            self.val()
            self.val()

    def name_control(self):
        sub = self.byte()
        if sub == 1:
            self.rect()
            self.colour()
            self.colour()
        elif sub in (2, 3):
            self.val()
        elif sub in (16, 18):
            name = self.val()
            idx = self.val()
            self.strvars[idx] = self.names.get(name, '')
        elif sub == 17:
            name = self.val()
            idx = self.val()
            self.names[name] = self.strvars.get(idx, '')
        elif sub == 32:
            self.val()
        elif sub == 33:
            self.val()
            self.text()
            for _ in range(9):
                self.val()
        elif sub == 36:
            count = self.byte()
            for _ in range(count):
                self.val()
                self.formatted_text()

    def graphics(self, cmd):
        if cmd == 100:
            sub = self.byte()
            if sub in (2, 4, 16):
                self.rect()
                self.val()
                self.colour()
            elif sub == 21:
                self.rect()
                self.val()
                self.colour()
                self.val()
            elif sub in (7, 17, 18, 32):
                self.rect()
                self.val()
            elif sub == 48:
                self.rect()
                self.val()
                self.rect()
                self.val()
            elif sub == 50:
                for _ in range(16):
                    self.val()
        elif cmd == 103:
            sub = self.byte()
            if sub == 0:
                self.rect()
                self.val()
                self.val()
            elif sub in (1, 2, 8):
                self.rect()
                self.val()
                self.val()
                self.val()
                self.val()
                if sub == 8 or (sub == 1 and VER >= 1704) or (sub == 2 and VER >= 1613):
                    self.val()
            elif sub == 3:
                self.rect()
                self.val()
                self.val()
                self.val()
                self.val()
                self.colour()
            elif sub == 5:
                self.rect()
                self.val()
                self.val()
                self.val()
                self.val()
            elif sub in (17, 18):
                self.val()
                self.val()
                if sub == 17 and VER >= 1704 or (sub == 18 and VER >= 1613):
                    self.val()
            elif 32 <= sub <= 34:
                self.val()
                for _ in range(14):
                    self.val()
                if sub == 33:
                    self.val()
                elif sub == 34:
                    self.colour()
        elif cmd == 104:
            sub = self.byte()
            if sub == 1:
                self.val()
                self.colour()
            elif sub == 16:
                self.colour()
                self.val()
                self.val()
        elif cmd == 105:
            self.byte()
            self.byte()
            self.rect()
            self.val()
            self.val()
        elif cmd == 106:
            mode = self.byte()
            if mode in (16, 32, 48):
                self.byte()
                count = self.byte()
                self.val()
                self.val()
                self.val()
                if mode == 48:
                    self.val()
                for _ in range(count):
                    self.text()
                    self.val()
                self.pos += 1
            elif mode in (3, 4):
                count = self.byte()
                self.val()
                self.val()
                for _ in range(count):
                    self.text()
                    self.val()
                self.pos += 1
PLATE = re.compile('^【([^】]{0,20})】')

def strip_plates(s):
    """名札包装剥成「名」；空名札（【】）直接去掉。"""
    if '【】' in s:
        s = s.replace('【】', '')
    m = PLATE.match(s)
    if not m:
        return s
    name = m.group(1)
    rest = s[m.end():]
    return name + rest

def load_names():
    names = {}
    with open(INI, 'rb') as f:
        txt = f.read().decode('cp932', errors='replace')
    for line in txt.splitlines():
        m = re.match('#NAME\\.([A-Z])\\s*=\\s*\\"(.*)\\"', line)
        if m:
            names[ord(m.group(1)) - ord('A')] = m.group(2)
    return names

def main():
    data = open(SRC, 'rb').read()
    entries = parse_pacl(data)
    names = load_names()
    lines = []
    stats = collections.Counter()
    unk = []
    pages = 0
    for name, off, psz, usz in entries:
        raw = entry_bytes(data, off, psz, usz)
        co = header_code_offset(raw)
        sc = Scene(name, raw[co:], dict(names))
        sc.run()
        if sc.unknown:
            unk.append((name, sc.unknown[:3]))
        for bx in sc.boxes:
            if isinstance(bx, tuple):
                lines.append(('OPT', bx[1], name))
                stats['opt'] += 1
            else:
                lines.append(('TXT', strip_plates(bx), name))
                stats['txt'] += 1
        stats['scenes'] += 1
    print('scenes', stats['scenes'], 'txt', stats['txt'], 'opt', stats['opt'])
    print('unknown:', unk)

    def is_debug(kind, s, name):
        if name == 'SEEN777.TXT':
            return True
        if s.startswith('※警告※'):
            return True
        if s.startswith('S[') and '〕' in s:
            return True
        return False
    kept = [(k, s, n) for k, s, n in lines if not is_debug(k, s, n)]
    dropped = [(k, s, n) for k, s, n in lines if is_debug(k, s, n)]
    print('dropped debug/system:', len(dropped))
    for d in dropped:
        print('   ', d[2], d[1][:70])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        for k, s, n in kept:
            f.write(s + '\n')
    print('wrote', OUT, 'lines', len(kept))
    return kept
if __name__ == '__main__':
    main()

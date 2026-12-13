"""TKG binary command-stream dumper (mirrors Assembly-CSharp TkgData)."""
import sys, struct
CMD = {0: 'EXIT', 1: 'LABEL', 16: 'MSG_PARAM', 17: 'MSG_PARAM_RWD', 18: 'MSGWIN_CLR', 32: 'FADE_IN', 33: 'FADE_OUT', 48: 'WAIT', 49: 'BTN_WAIT', 50: 'SCRN_VIB', 51: 'SCRN_VIB_START', 52: 'SCRN_VIB_END', 53: 'SCRN_EFF', 54: 'SCRN_FLT_START', 55: 'SCRN_FLT_END', 64: 'EFFECT_NONE', 65: 'EFFECT_FLASH', 66: 'EFFECT_KAISOU', 96: 'JUMP', 97: 'CHOICE_JUMP', 98: 'IF_JUMP', 99: 'IF_JUMP2', 112: 'FLG', 113: 'SCENE', 114: 'CREDIT', 115: 'CHAPTER', 116: 'SETFLG_ON_ASYNC', 117: 'SETFLG_OFF_ASYNC', 128: 'TC_SET', 129: 'TC_CLR', 130: 'TC_EYE', 144: 'BG_SET', 145: 'CG_SET', 146: 'BCG_CLR', 147: 'BCG_ANIM', 148: 'BCG_ANIM_ENDWAIT', 160: 'BGM', 161: 'SE', 162: 'NONE'}

def i16(b, o):
    return struct.unpack_from('<h', b, o)[0]

def u16(b, o):
    return struct.unpack_from('<H', b, o)[0]

def i32(b, o):
    return struct.unpack_from('<i', b, o)[0]

def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]

class Tkg:

    def __init__(self, b):
        self.b = b
        self.cmd = 0
        self.prm = 0

    def cmdv(self):
        return i16(self.b, self.cmd)

    def size(self):
        return i16(self.b, self.cmd + 2)

    def end(self):
        return self.cmd >= len(self.b)

    def s32(self):
        v = i32(self.b, self.cmd + self.prm + 4)
        self.prm += 4
        return v

    def f32(self):
        v = struct.unpack_from('<f', self.b, self.cmd + self.prm + 4)[0]
        self.prm += 4
        return v

    def utf8(self):
        ln = i16(self.b, self.cmd + self.prm + 4)
        self.prm += 2
        st = self.cmd + self.prm + 4
        s = self.b[st:st + ln].decode('utf-8', 'replace')
        self.prm += ln
        return s

    def align(self, ea):
        self.prm += (self.cmd + self.prm) % ea

    def nxt(self):
        self.cmd += self.size()
        self.prm = 0

def main(path, limit=60):
    b = open(path, 'rb').read()
    t = Tkg(b)
    n = 0
    ok = True
    while not t.end() and n < limit:
        cmd = t.cmdv()
        sz = t.size()
        extra = ''
        if cmd in (16, 17):
            names = [t.s32() for _ in range(6)]
            v = t.utf8()
            t.align(2)
            m1 = t.utf8()
            t.align(2)
            m2 = t.utf8()
            t.align(2)
            extra = ' nums=%s voice=%r m1=%r m2=%r' % (names, v, m1, m2)
        print('%7d  %-16s sz=%-5d%s' % (t.cmd, CMD.get(cmd, '?%d' % cmd), sz, extra))
        if sz <= 0:
            print('  !! size<=0 -> abort')
            ok = False
            break
        t.nxt()
        n += 1
    print('pos=%d len=%d' % (t.cmd, len(b)))
    print('OK tiles' if t.cmd == len(b) or t.end() else 'MISALIGNED')
if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 60)

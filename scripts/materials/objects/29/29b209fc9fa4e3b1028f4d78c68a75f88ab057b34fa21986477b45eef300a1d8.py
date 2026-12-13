"""P4: 手写 msgpack 走查器，报告每个 chunk 边界处的解析状态。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, msgpack
p = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_bb33db3506')
a = msgpack.unpackb(open(p, 'rb').read(), raw=True, strict_map_key=False)
bins = [x for x in a if isinstance(x, (bytes, bytearray))]
print('chunks', len(bins), 'lens', [len(c) for c in bins])

class Walker:

    def __init__(self, s):
        self.s = s
        self.i = 0

    def u(self, n):
        v = int.from_bytes(self.s[self.i:self.i + n], 'big')
        self.i += n
        return v

    def val(self, depth=0):
        s = self.s
        b = s[self.i]
        self.i += 1
        if b <= 127:
            return b
        if b >= 224:
            return b - 256
        if 128 <= b <= 143:
            return {self.val(depth + 1): self.val(depth + 1) for _ in range(b & 15)}
        if 144 <= b <= 159:
            return [self.val(depth + 1) for _ in range(b & 15)]
        if 160 <= b <= 191:
            n = b & 31
            v = s[self.i:self.i + n]
            self.i += n
            return v
        if b == 192:
            return None
        if b == 194:
            return False
        if b == 195:
            return True
        if b in (196, 217):
            n = self.u(1)
            v = s[self.i:self.i + n]
            self.i += n
            return v
        if b in (197, 218):
            n = self.u(2)
            v = s[self.i:self.i + n]
            self.i += n
            return v
        if b in (198, 219):
            n = self.u(4)
            v = s[self.i:self.i + n]
            self.i += n
            return v
        if b == 199:
            n = self.u(1)
            self.i += 1
            v = s[self.i:self.i + n]
            self.i += n
            return ('ext', v)
        if b == 200:
            n = self.u(2)
            self.i += 1
            v = s[self.i:self.i + n]
            self.i += n
            return ('ext', v)
        if b == 201:
            n = self.u(4)
            self.i += 1
            v = s[self.i:self.i + n]
            self.i += n
            return ('ext', v)
        if b == 202:
            v = struct.unpack('>f', s[self.i:self.i + 4])[0]
            self.i += 4
            return v
        if b == 203:
            v = struct.unpack('>d', s[self.i:self.i + 8])[0]
            self.i += 8
            return v
        if b == 204:
            return self.u(1)
        if b == 205:
            return self.u(2)
        if b == 206:
            return self.u(4)
        if b == 207:
            return self.u(8)
        if b == 208:
            return int.from_bytes(s[self.i:self.i + 1], 'big', signed=True) if not self.i else self._s(1)
        if b == 209:
            return self._s(2)
        if b == 210:
            return self._s(4)
        if b == 211:
            return self._s(8)
        if b == 220:
            n = self.u(2)
            return [self.val(depth + 1) for _ in range(n)]
        if b == 221:
            n = self.u(4)
            return [self.val(depth + 1) for _ in range(n)]
        if b == 222:
            n = self.u(2)
            return {self.val(depth + 1): self.val(depth + 1) for _ in range(n)}
        if b == 223:
            n = self.u(4)
            return {self.val(depth + 1): self.val(depth + 1) for _ in range(n)}
        raise ValueError('bad byte 0x%02x at %d' % (b, self.i - 1))

    def _s(self, n):
        v = int.from_bytes(self.s[self.i:self.i + n], 'big', signed=True)
        self.i += n
        return v
s = b''.join((c[2:] for c in bins))
marks = []
o = 0
for c in bins:
    marks.append(o)
    o += len(c) - 2
print('marks', marks[:6], '...total', len(s))
w = Walker(s)
prev = 0
top = []
while w.i < len(s):
    try:
        top.append(w.val())
    except Exception as e:
        print('DESYNC at offset', w.i, 'err', e)
        print('near chunk idx', [m for m in marks if m <= w.i][-1:], 'ctx', s[max(0, w.i - 24):w.i + 24].hex())
        break
print('items parsed', len(top))

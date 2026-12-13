"""线性遍历脚本指令流：op(1)+u32 定长5B，04 op 后跟 u16 len + 数据"""
import struct, zlib, sys, collections

class CDAR:

    def __init__(self, path):
        with open(path, 'rb') as f:
            self.d = f.read()
        data = self.d
        self.unk1, self.count, self.unk2 = struct.unpack_from('<III', data, 4)
        after = 16 + self.count * 4
        for base in (after, after + 15 & ~15):
            if base + 12 * self.count > len(data):
                continue
            ok = True
            prev = -1
            ents = []
            for i in range(self.count):
                o, ds, s = struct.unpack_from('<III', data, base + 12 * i)
                if o < prev or o > len(data) or s > len(data) or (o + s > len(data)):
                    ok = False
                    break
                prev = o
                ents.append((o, ds, s))
            if ok:
                self.entries = ents
                self.base = base
                break

    def raw(self, i):
        o, ds, s = self.entries[i]
        return self.d[o:o + s]

    def data(self, i):
        blob = self.raw(i)
        if len(blob) >= 2 and blob[0] == 120:
            try:
                return zlib.decompress(blob)
            except Exception:
                try:
                    return zlib.decompressobj().decompress(blob)
                except Exception:
                    pass
        return blob

def walk(d, limit=None):
    """返回指令列表 [(off, op, val, text)] text!=None 表示 04 文本指令"""
    instrs = []
    i = 0
    L = len(d) if limit is None else min(len(d), limit)
    loses = 0
    while i < L:
        op = d[i]
        if op == 4 and i + 3 <= L:
            ln = struct.unpack_from('<H', d, i + 1)[0]
            txt = d[i + 3:i + 3 + ln]
            instrs.append((i, op, ln, txt))
            i += 3 + ln
        elif op == 0 and i + 5 <= L and (d[i + 1:i + 5] == b'\x00\x00\x00\x00'):
            instrs.append((i, 0, 0, None))
            i += 5
        else:
            if i + 5 > L:
                break
            val = struct.unpack_from('<I', d, i + 1)[0]
            instrs.append((i, op, val, None))
            i += 5
    return instrs
if __name__ == '__main__':
    c = CDAR(sys.argv[1])
    idx = int(sys.argv[2])
    d = c.data(idx)
    ins = walk(d)
    print(f'entry {idx}: {len(ins)} instrs, {sum((1 for x in ins if x[3] is not None))} texts')
    cnt = collections.Counter((x[1] for x in ins))
    print('op hist:', cnt.most_common(20))
    pat3 = collections.Counter()
    for k, (off, op, val, txt) in enumerate(ins):
        if txt is None:
            continue
        pre = []
        for j in range(max(0, k - 3), k):
            pre.append(ins[j][1])
        pat3[tuple(pre)] += 1
    print('pre-3 op patterns before text:')
    for p, n in pat3.most_common(15):
        print('   ', p, n)
    pat_after = collections.Counter()
    for k, (off, op, val, txt) in enumerate(ins):
        if txt is None:
            continue
        if k + 1 < len(ins):
            pat_after[ins[k + 1][1],] += 1
    print('op right after text:', pat_after.most_common(10))

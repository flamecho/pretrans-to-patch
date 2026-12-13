# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""SiglusEngine (罪ナル螺旋ノ檻 / Tsuminaru) Scene.pck text extractor.

Pipeline
  1. Scene.pck index (plaintext)  -> per-scene encrypted LZSS blobs
  2. blob XOR SCENE_KEY(256)      -> masked
  3. masked XOR EXE_KEY(16)       -> [u32 arc_size][u32 org_size][LZSS]
  4. LZSS decompress              -> .ss scene chunk (33 x i32 header)
  5. string table at str_list_ofs, each string XOR (28807 * index) % 65536 (u16)
  6. walk op stream; a string push  PUSH(0x02) FM_STR(20) str_id(i32)
     is classified by the op byte that follows:
        0x31 TEXT   -> text-box segment, operand = read-flag index
        0x32 NAME   -> speaker name for the following box
        0x22 OPERATE_2 with operator 0x01 (concat) -> choice-button label
        other       -> resource / internal argument (dropped)
     read_flag_list[flag] = source line no; TEXT ops sharing a line belong to the
     same box (needed for ruby: reading is a concat arg, base kanji is the TEXT).

Usage:
    python siglus_scene_extract.py <GameData dir> [out.txt]
GameData dir must contain Scene.pck (Gameexe.dat optional).
"""
import struct, os, sys, re, glob
EXE_KEY = bytes.fromhex(__import__('os').environ.get('PRETRANS_SECRET_54B8206B3E0E', ''))
SCENE_KEY = bytes([112, 248, 166, 176, 161, 165, 40, 79, 181, 47, 72, 250, 225, 233, 75, 222, 183, 79, 98, 149, 139, 224, 3, 128, 231, 207, 15, 107, 146, 1, 235, 248, 162, 136, 206, 99, 4, 56, 210, 109, 140, 210, 136, 118, 167, 146, 113, 143, 78, 182, 141, 1, 121, 136, 131, 10, 249, 233, 44, 219, 103, 219, 145, 20, 213, 154, 78, 121, 23, 35, 8, 150, 14, 29, 21, 249, 165, 160, 111, 88, 23, 200, 169, 70, 218, 34, 255, 253, 135, 18, 66, 251, 169, 184, 103, 108, 145, 103, 100, 249, 209, 30, 228, 80, 100, 111, 242, 11, 222, 64, 231, 71, 241, 3, 204, 42, 173, 127, 52, 33, 160, 100, 38, 152, 108, 237, 105, 244, 181, 35, 8, 110, 125, 146, 246, 235, 147, 240, 122, 137, 94, 249, 248, 122, 175, 232, 169, 72, 194, 172, 17, 107, 43, 51, 167, 64, 13, 220, 125, 167, 91, 207, 200, 49, 209, 119, 82, 141, 130, 172, 65, 184, 115, 165, 79, 38, 124, 15, 57, 218, 91, 55, 74, 222, 164, 73, 11, 124, 23, 163, 67, 174, 119, 6, 100, 115, 192, 67, 163, 24, 90, 15, 159, 2, 76, 126, 139, 1, 159, 45, 174, 114, 84, 19, 255, 150, 174, 11, 52, 88, 207, 227, 0, 120, 190, 227, 245, 97, 228, 135, 124, 252, 128, 175, 196, 141, 70, 58, 93, 208, 54, 188, 229, 96, 119, 104, 8, 79, 187, 171, 226, 120, 7, 232, 115, 191])
SSHDR = 132
PUSH, TEXT, NAME, OPERATE2 = (2, 49, 50, 34)

def xor_cycle(buf, key):
    return bytes((b ^ key[i % len(key)] for i, b in enumerate(buf)))

def lzss_decompress(src, out_size):
    out = bytearray()
    i = 0
    n = len(src)
    while len(out) < out_size and i < n:
        ctl = src[i]
        i += 1
        s = 8
        while s > 0 and len(out) < out_size:
            if ctl & 1:
                if i >= n:
                    break
                out.append(src[i])
                i += 1
            else:
                if i + 1 >= n:
                    break
                v = src[i] | src[i + 1] << 8
                i += 2
                for _ in range((v & 15) + 2):
                    out.append(out[len(out) - (v >> 4)])
            s -= 1
            ctl >>= 1
    return bytes(out)

def load_scene_blobs(pck_path):
    d = open(pck_path, 'rb').read()
    assert struct.unpack('I', d[0:4])[0] == 92, 'not a SiglusEngine Scene.pck'
    P = lambda i: struct.unpack('2I', d[4 + i * 8:12 + i * 8])
    sni_o, sni_c = P(6)
    sn_o, _ = P(7)
    si_o, si_c = P(8)
    sd_o, _ = P(9)
    names = []
    for k in range(sni_c):
        no, nl = struct.unpack('2I', d[sni_o + k * 8:sni_o + k * 8 + 8])
        names.append((no, nl))
    p = sn_o
    nlist = []
    for no, nl in names:
        nlist.append(d[p:p + nl * 2].decode('utf-16-le'))
        p += nl * 2
    infos = [struct.unpack('2I', d[si_o + k * 8:si_o + k * 8 + 8]) for k in range(si_c)]
    blobs = []
    for k, (off, size) in enumerate(infos):
        raw = d[sd_o + off:sd_o + off + size]
        masked = xor_cycle(raw, SCENE_KEY)
        plain = xor_cycle(masked, EXE_KEY)
        arc, org = struct.unpack('2I', plain[:8])
        blobs.append((nlist[k], lzss_decompress(plain[8:], org)))
    return blobs

class Scene:

    def __init__(self, name, chunk):
        self.name = name
        self.d = chunk
        h = struct.unpack('33I', chunk[:SSHDR])
        self.h = h
        self.scn_ofs, self.scn_size = (h[1], h[2])
        self.stridx_ofs, self.stridx_cnt = (h[3], h[4])
        self.strdat_ofs, self.str_cnt = (h[5], h[6])
        self.rf_ofs, self.rf_cnt = (h[31], h[32])
        self.words = [self._word(i) for i in range(self.str_cnt)]
        self.rf = list(struct.unpack('<%di' % self.rf_cnt, chunk[self.rf_ofs:self.rf_ofs + self.rf_cnt * 4])) if self.rf_cnt and self.rf_ofs + self.rf_cnt * 4 <= len(chunk) else []

    def _word(self, i):
        off, ln = struct.unpack('2I', self.d[self.stridx_ofs + i * 8:self.stridx_ofs + i * 8 + 8])
        raw = self.d[self.strdat_ofs + off * 2:self.strdat_ofs + off * 2 + ln * 2]
        lk = 28807 * i % 65536
        out = bytearray()
        for j in range(ln):
            out += struct.pack('<H', struct.unpack('<H', raw[j * 2:j * 2 + 2])[0] ^ lk)
        return out.decode('utf-16-le', 'replace')

    def boxes(self):
        d = self.d
        st = self.scn_ofs
        en = min(st + self.scn_size, len(d))
        items = []
        cur = None
        p = st
        while p < en - 9:
            if d[p] == PUSH and d[p + 1:p + 5] == b'\x14\x00\x00\x00':
                i = struct.unpack('<i', d[p + 5:p + 9])[0]
                if 0 <= i < self.str_cnt:
                    nxt = d[p + 9]
                    if nxt == NAME:
                        cur = self.words[i]
                        p += 9
                        continue
                    if nxt == TEXT:
                        fl = struct.unpack('<i', d[p + 10:p + 14])[0] if p + 14 <= en else -1
                        line = self.rf[fl] if 0 <= fl < len(self.rf) else None
                        txt = self.words[i]
                        if items and items[-1]['kind'] == 'text' and (line is not None) and (items[-1].get('line') == line):
                            items[-1]['text'] += txt
                        else:
                            items.append({'kind': 'text', 'text': txt, 'line': line, 'name': cur})
                        p += 14
                        continue
                    if nxt == OPERATE2 and p + 19 <= en and (d[p + 18] == 1) and self.words[i]:
                        items.append({'kind': 'choice', 'text': self.words[i], 'name': cur})
                        p += 9
                        continue
                    p += 9
                    continue
            p += 1
        return items

def scene_sort_key(name):
    m = re.match('scene(\\d+)$', name)
    return (0, int(m.group(1))) if m else (1, name)

def main():
    gd = sys.argv[1] if len(sys.argv) > 1 else '.'
    out = sys.argv[2] if len(sys.argv) > 2 else 'scene_text.txt'
    blobs = load_scene_blobs(os.path.join(gd, 'Scene.pck'))
    scenes = [Scene(n, c) for n, c in blobs]
    story = sorted([s for s in scenes if not s.name.startswith('_')], key=lambda s: scene_sort_key(s.name))
    lines = []
    for s in story:
        for it in s.boxes():
            if it['text']:
                lines.append(it['text'])
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('%d scenes -> %d lines -> %s' % (len(story), len(lines), out))
if __name__ == '__main__':
    main()

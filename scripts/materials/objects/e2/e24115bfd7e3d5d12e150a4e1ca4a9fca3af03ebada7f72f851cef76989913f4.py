"""分析 TextData.bin / TextDataEx.bin — 系统文本, 格式可能更简单。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
for path in ['out1/text/TextData.bin', 'out1/text/TextDataEx.bin']:
    d = open(path, 'rb').read()
    print('===', path, len(d), 'bytes ===')
    print('头 64 字节:', ' '.join(('%02x' % b for b in d[:64])))
    print('前 200 字节 cp932:', repr(d[:200].decode('cp932', 'replace')))

    def islead(c):
        return 129 <= c <= 159 or 224 <= c <= 252

    def istrail(c):
        return 64 <= c <= 126 or 128 <= c <= 252
    i = 0
    s = 0
    c = 0
    while i < len(d):
        if islead(d[i]) and i + 1 < len(d) and istrail(d[i + 1]):
            s += 2
            i += 2
        else:
            c += 1
            i += 1
    print('SJIS:%d code:%d  占比 %.1f%%' % (s, c, 100 * s / (s + c)))
    print('0x00 数量:', d.count(0))
    print()

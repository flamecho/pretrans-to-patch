# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """冬園サクリフィス [NS-JP] UTXT 文本提取（代码级切分：仅用 0x00 换行码，无括号启发式）

容器 UTXT (16B 头):
    +0x00 magic 'UTXT'
    +0x04 u32 version = 1
    +0x08 u32 常量 0x0037DB21（三份 .bytes 共有，非长度/偏移）
    +0x0C u32 字符流绝对偏移          <- 两份文件互相印证
字符流:
    0x00                -> '
'（引擎换行码；其后紧跟的 U+3000 由
                           RemoveZenkakuSpaceAfterNewLine 剥掉）
    0x01..0x7F          -> chartable[b-1]
    0x81..0xBA + trail  -> chartable[trail + 128*(b-0x81) + 127]
行内标记:
    $...$  辞書語（引擎用以致辞书链接，剥壳）
    %      主人公名占位
"""
    import sys
    CHART = __import__('os').environ.get('PRETRANS_PATH_99A4630435AF', 'input/chartable.bin')
    ROOT = __import__('os').environ.get('PRETRANS_PATH_69E60DE806CE', 'input/StreamingAssets')
    OUT = __import__('os').environ.get('PRETRANS_PATH_58066E9EC68D', 'input/[NS-JP]冬園サクリフィス.txt')
    HEROINE = 'レティシア'
    T = open(CHART, 'rb').read().decode('utf-8')

    def load(fn):
        d = open(ROOT + fn, 'rb').read()
        assert d[:4] == b'UTXT', 'not UTXT: %r' % d[:4]
        off = int.from_bytes(d[12:16], 'little')
        chars, i = ([], off)
        while i < len(d):
            b = d[i]
            if b == 0:
                chars.append('\n')
                i += 1
            elif b < 128:
                chars.append(T[b - 1])
                i += 1
            else:
                chars.append(T[d[i + 1] + 128 * (b - 129) + 127])
                i += 2
        return ''.join(chars)

    def build(talk):
        lines = []
        for row in talk.split('\n'):
            row = row.lstrip('\u3000')
            if not row.strip():
                continue
            row = row.replace('$', '').replace('%', HEROINE)
            lines.append(row)
        return lines
    if __name__ == '__main__':
        talk = load('uma_talk_2.bytes')
        text = load('uma_text_2.bytes')
        lines = build(talk)
        print('talk chars %d / text chars %d / lines %d' % (len(talk), len(text), len(lines)))
        with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        print('written', OUT)
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)

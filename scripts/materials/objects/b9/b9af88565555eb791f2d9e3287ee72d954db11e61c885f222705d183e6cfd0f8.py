# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """[PC-JP]すみれの蕾（PC / MADOKA GScript・GSCE 编译剧本）全文本提取 v2。

用法: python sumire_extract.py <すみれの蕾.sce> <out.txt>
<archive password supplied by caller>
        → 解包得 すみれの蕾.sce（魔数 GSCE，14,360,066 B）。

v2 修正（2026-11-07）：
  ① 叙事区扩到 [prologue_start..epilogue_end)=[11529727..14359134]（补序章/尾声，
     原 v1 误用 VOICE 首末 [11530402..13907322] 当边界而砍掉两端）。
  ② 框模型：一个 S 段＝一个框（一次点击）；相邻 S 段绝不合并。
  ③ 0x08＝一框内多视觉行分隔符（不剥离）；仅 ≥2 有内容视觉行才出双版。
     171 个「全角空格缩排帧+正文」空白帧内联合并为单行（避免空行告警、不丢内容）。
  ④ 名字宏 NM=05 80 80 80 + d0 e6=姓 早坂／d0 e7=名 サツキ，均只输出名字、不带引号。
控制字节: 01 XX=2B命令(剥) / 10,11,12=1B内联(剥) / 8e XX=cp932 引导按有效性分流。
成品 53,284 行／双版 1 框／品检 check_text.py --dual --expect-dual --name サツキ PASS。
详见 <caller-supplied output> ／ 日报 2026-11-07.md §[PC-JP]すみれの蕾。
"""
    import re
    import argparse
    ap = argparse.ArgumentParser(description='[PC-JP]すみれの蕾 (MADOKA GSX / GSCE) extractor v2')
    ap.add_argument('sce', help='解包得到的 すみれの蕾.sce 路径')
    ap.add_argument('out', help='输出 txt 路径')
    _args = ap.parse_args()
    SCE = _args.sce
    OUT = _args.out
    data = open(SCE, 'rb').read()
    POOL = 11509772
    END = len(data)
    VOICE = re.compile(b'^[A-Z]{1,4}-[A-Z]{2,4}-\\d{3}-\\d{3}$')
    JAP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60]')
    CTRL1 = bytes([16, 17, 18])
    NM = b'\x05\x80\x80\x80'
    SYS = ['存在しないキャラクターID', 'ルール画像', '存在しません', '名前が入力されていません', '名前に使用できない記号', 'プレイ情報', '工事中', 'ループしています', '専用ルートが解放されました', 'Congratulation', 'クイックセーブデータが存在しません', '巻き戻し用データが存在しません', 'マップターン数が不正です', 'ＭＳ ゴシック', 'ＭＳ 明朝', '達成率', 'ドラッグで移動', '＊データなし', 'マップへ', 'データベースが開けませませんでした', 'クイック設定', '通常の設定でゲームを開始します', 'IF_MU選択時', 'ｵﾜﾀ', 'シーン名', 'チャプター番号', 'なし\u3000']
    ENDGAME = ['このゲームには', '女性同士の愛情表現', 'データベースが開けませんでした']
    DN = 'サツキ'.encode('cp932')
    SEI = '早坂'.encode('cp932')
    OPEN = '「'.encode('cp932')
    CLOSE = '」'.encode('cp932')

    def handle_name(raw):
        out = bytearray()
        i = 0
        n = len(raw)
        while i < n:
            if raw[i:i + 4] == NM:
                nx = raw[i + 4:i + 6]
                if nx == b'\xd0\xe6':
                    out += SEI
                    i += 6
                    continue
                elif nx == b'\xd0\xe7':
                    out += DN
                    i += 6
                    continue
                else:
                    out += DN
                    i += 4
                    continue
            out.append(raw[i])
            i += 1
        return bytes(out)
    LEAD_LO = set(range(129, 160))
    LEAD_HI = set(range(224, 253))

    def is_lead(b):
        return b in LEAD_LO or b in LEAD_HI

    def tok(raw):
        if NM in raw:
            raw = handle_name(raw)
        out = bytearray()
        i = 0
        n = len(raw)
        while i < n:
            b = raw[i]
            if b in CTRL1:
                i += 1
                continue
            if b == 1:
                i += 2
                continue
            if is_lead(b):
                if i + 1 < n:
                    pair = raw[i:i + 2]
                    try:
                        ch = pair.decode('cp932')
                        if b == 142 and 'ｦ' <= ch <= 'ﾟ':
                            i += 2
                            continue
                        out += pair
                        i += 2
                        continue
                    except:
                        i += 2
                        continue
                else:
                    i += 1
                    continue
            out.append(b)
            i += 1
        return bytes(out)

    def dec(b):
        try:
            return b.decode('cp932')
        except:
            return None

    def is_sys(t):
        return any((s in t for s in SYS))

    def classify(raw):
        if not raw:
            return 'E'
        if VOICE.match(raw):
            return 'V'
        t = dec(tok(raw))
        if t is not None and JAP.search(t):
            return 'S'
        return 'M'
    p = POOL
    first_v = last_v = None
    while p < END:
        z = data.index(b'\x00', p)
        if VOICE.match(data[p:z]):
            if first_v is None:
                first_v = p
            last_v = p
        p = z + 1
    prologue_start = None
    pos = first_v
    while pos > POOL:
        z = data.rfind(b'\x00', POOL, pos)
        raw = data[z + 1:pos]
        if classify(raw) == 'S':
            t = dec(tok(raw))
            if is_sys(t):
                break
            prologue_start = z + 1
        pos = z
    epilogue_end = END
    pos = last_v
    while pos < END:
        z = data.index(b'\x00', pos)
        raw = data[pos:z]
        if classify(raw) == 'S':
            t = dec(tok(raw))
            if any((s in t for s in ENDGAME)):
                epilogue_end = pos
                break
        pos = z + 1
    lines = []
    nS = 0
    nDual = 0
    nSys = 0
    p = prologue_start
    while p < epilogue_end:
        z = data.index(b'\x00', p)
        raw = data[p:z]
        k = classify(raw)
        if k in ('E', 'V', 'M'):
            p = z + 1
            continue
        t = dec(tok(raw))
        if t is None or not JAP.search(t):
            p = z + 1
            continue
        if is_sys(t):
            nSys += 1
            p = z + 1
            continue
        nS += 1
        parts = [x for x in raw.split(b'\x08')]
        sub = [dec(tok(x)) for x in parts]
        sub = [s for s in sub if s]
        nonempty = [s for s in sub if s.strip()]
        if len(nonempty) <= 1:
            if nonempty:
                lines.append(''.join(sub))
        else:
            for s in nonempty:
                lines.append(s)
            lines.append(''.join(nonempty))
            nDual += 1
        p = z + 1
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        for l in lines:
            f.write(l + '\n')
    print('region [%d..%d]  first_v=%d last_v=%d' % (prologue_start, epilogue_end, first_v, last_v))
    print('S-frames=%d  dual(08)=%d  sys-excluded=%d  TOTAL_lines=%d' % (nS, nDual, nSys, len(lines)))
    print('=> ' + OUT)
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)

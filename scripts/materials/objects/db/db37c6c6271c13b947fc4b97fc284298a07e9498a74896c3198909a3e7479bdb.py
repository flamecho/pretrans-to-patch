def decode(data, use_slot=True, use_kana=True):
    """事件脚本 -> 文本。
    规则:
      * 2 字节 SJIS(cp932) 正常字符
      * 0x82 0x40..0x91  = 字库重绘槽 -> 假名 0x82(S+0x60)
      * 0x02 <B> (B in 0xA1..0xDF) = 插入假名 0x82B
    """
    out = []
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if i + 1 < n and (129 <= c <= 159 or 224 <= c <= 252):
            t = data[i + 1]
            if 64 <= t <= 126 or 128 <= t <= 252:
                if use_slot and c == 130 and (64 <= t <= 145):
                    try:
                        out.append(bytes([130, t + 96]).decode('cp932'))
                        i += 2
                        continue
                    except Exception:
                        pass
                try:
                    out.append(data[i:i + 2].decode('cp932'))
                    i += 2
                    continue
                except Exception:
                    pass
        if use_kana and c == 2 and (i + 1 < n) and (161 <= data[i + 1] <= 223):
            try:
                out.append(bytes([130, data[i + 1]]).decode('cp932'))
                i += 2
                continue
            except Exception:
                pass
        i += 1
    return ''.join(out)

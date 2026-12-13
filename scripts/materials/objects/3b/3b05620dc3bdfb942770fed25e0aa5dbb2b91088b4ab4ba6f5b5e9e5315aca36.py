# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
《フォルティッシモ》 (PS Vita / PCSG01131 / KADOKAWA x Otomate / 2018-03-08) 全文本提取

完整管线
--------
  1) 解 PKG (PSN 原始包, 含 NoNpDrm 结构):
       tools/pkg2zip.exe -x <pkg> <zRIF>
       zRIF 取自 tools/psvdec_tmp/psvdec-main/games.json 的 "PCSG01131"
       ⚠ 日文路径会让 pkg2zip 失败 -> 用 8.3 短路径 (_PSV-J~2/JP0031~1.PKG)
  2) 解密 PFS:
       tools/psvdec_tmp/psvdec-main/bin/win64/psvpfsparser.exe            -i app/PCSG01131 -o dec -z "<zRIF>" -f cma.henkaku.xyz
       ⚠ 需要放行网络 cma.henkaku.xyz:80 (否则报 "expected value" 假错误)
       成功标志: keystone: matched retail hmac
  3) 解 CPK (CRI CPK, 头部/ITOC 被 CRI UTF-XOR 加密):
       python tools/cpk_v1.py dec/USRDIR/sc.cpk cpk_sc
       ⚠ cpk.py 里的 utf_decrypt 用的是 (m>>8)&0xFF —— 本作须用 cpk_v1.py 的 m&0xFF
  4) 本脚本:
       python tools/fortissimo_extract.py cpk_sc <outdir> [--keep-custom-name]
  5) ★ 外部核对 (强制, 不得省略):
       提取完成后, 用 vndb 核对全部**人名**, 用官方站/攻略 wiki 核对**歌名/乐队/品牌**。
       「读得通」≠「字对」—— 字体替换槽会让通顺的句子里藏错字。
       本地解出「武居拓仭」「赤星英佗奈」, 读起来毫无破绽; 查 vndb v18212 才知道应为
       「武居拓**眞**」「赤星英**莉**奈」, 两处都是替换槽 (合计 ~3,400 字)。
       做法: ① 先出说话人姓名表 → 逐条贴 vndb 比对; ② 命中替换槽/非日文字符的行逐条比对;
             ③ 以外部资料为准 → 补进 EXC 重跑; ④ 查不到就保留原码 + 报告单列, 不硬猜;
             ⑤ 反向校验: 外部资料给的字若在输出里找不到 → 还有未发现的槽位。

文本格式 (逆向结论)
------------------
 * 剧本全部在 sc.cpk 的 152 个文件里 (其余 CPK 均为图/音/影, 无文本)。
 * 文件 ID 顺序 = 剧本顺序 (0000 = 序章, ... 0151)。
 * 文本块 = u16(LE) 码流, 一个块 = 一个文本框 = 一次点击:
       ... [可选 0xff95 + 3 操作数] ... [可选 姓名] 0xffff [正文] (0xfffe [正文])* 0xfffb
   0xfffe = 框内换行 (合并掉) ; 0xffff = 姓名/正文 分隔 ; 0xfffb = 块结束。
 * 字库 = JIS X 0208 (EUC-JP kuten 序), 码 -> 字:
       码 < 0x1EB : 索引 = 码 (<0x08F) 或 码+1
       码 >= 0x1EB: 索引 = 码+33
   (与 Bad Apple Wars 同一套表, 已验证)
 * 主人公名占位: 0xffe6 = 姓 (藤咲) ; 0xffe7 = 名 (ふたば)
       二者相邻 = 全名「藤咲ふたば」; 游戏中默认名即此。
 * 姓名分支: 每处按称呼分叉的台词都有**紧邻两条**:
       前一条 = 默认名版 (直接写死「藤咲…」)
       后一条 = 自定义名版 (写成 0xffe6/0xffe7 占位)
   主角名既已统一按默认名还原 -> 后一条属重复 -> 默认丢弃
   (--keep-custom-name 可两版都保留)。
"""
import os
import re
import sys
import struct
SURNAME = '藤咲'
GIVEN = 'ふたば'
LINE_SEP_KEEP = False
FF_LB = 65534
FF_END = 65531
FF_SEP = 65535
FF_SUR = 65510
FF_GIV = 65511
FF_BOX = 65429
LOWSHIFT = 143
EXC = {3457: '乳', 3458: '凛', 3459: '認', 3461: '咤', 3462: '裏', 3463: '泣', 3464: '喩', 3465: '嗅', 3467: '埒', 3468: '通', 3469: '奢', 3470: '媚', 3471: '揺', 3474: '諦', 3475: '剣', 3477: '梳', 3478: '藝', 3479: '鬱', 3480: '殷', 3481: '淹', 3483: '淡', 3484: '璧', 3485: '痺', 3488: '眞', 3489: '産', 3491: '箋', 3492: '華', 3493: '隋', 3494: '撫', 3496: '莉', 3497: '藪', 3498: '詭', 3499: '強', 3501: '慮', 3502: '遠', 3503: '沈', 3504: '辣', 3505: '遽', 3508: '颯', 3509: '毒'}
JIS = []
for _k1 in range(33, 127):
    for _k2 in range(33, 127):
        try:
            JIS.append(bytes([_k1 + 128, _k2 + 128]).decode('euc_jp'))
        except Exception:
            pass

def ch(code):
    if code == FF_LB:
        return '\n'
    if code == FF_SUR:
        return SURNAME
    if code == FF_GIV:
        return GIVEN
    if code >= 65280:
        return None
    if code in EXC:
        return EXC[code]
    i = code if code < LOWSHIFT else code + 1
    if code >= 491:
        i = code + 33
    return JIS[i] if 0 <= i < len(JIS) else None

def u16(b, i):
    return struct.unpack_from('<H', b, i)[0]

def block_texts(b):
    """返回 [(offset, text, had_name_placeholder), ...] —— 一个元素 = 一个文本框。"""
    out = []
    start = 0
    n = len(b)
    i = 0
    while i + 2 <= n:
        if u16(b, i) == FF_END:
            seg_start = start
            seg = [u16(b, k) for k in range(start, i, 2)]
            start = i + 2
            while seg and seg[-1] == FF_LB:
                seg.pop()
            idx = None
            for k in range(len(seg) - 1, -1, -1):
                if seg[k] == FF_SEP:
                    idx = k
                    break
            tail = seg[idx + 1:] if idx is not None else seg
            p = 0
            if p < len(tail) and tail[p] == FF_BOX:
                p += 4
            while p < len(tail) and tail[p] >= 65280 and (tail[p] not in (FF_SUR, FF_GIV)):
                p += 1
            tail = tail[p:]
            if not tail:
                continue
            had = any((v in (FF_SUR, FF_GIV) for v in tail))
            parts = []
            bad = False
            for v in tail:
                c = ch(v)
                if c is None:
                    bad = True
                    break
                parts.append(c)
            if bad:
                continue
            out.append((seg_start, ''.join(parts), had))
        i += 2
    return out

def norm(t):
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    if not LINE_SEP_KEEP:
        t = t.replace('\n', '')
    return t

def cpk_files(path):
    """解 CRI CPK, 返回 [(id, name, bytes), ...] 按 ID 顺序。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from cpk_v1 import CPK
    cpk = CPK(path)
    ents = [e for e in cpk.entries if e.get('id') is not None]
    ents.sort(key=lambda e: e['id'])
    out = []
    for e in ents:
        out.append((e['id'], e.get('name'), cpk.raw(e)))
    return out

def speaker_table(files):
    """姓名牌 (名札) 文本 —— 玩家在画面上能看到的话者称呼。"""
    names = {}
    for _name, data in files:
        st = 0
        for i in range(0, len(data) - 1, 2):
            if u16(data, i) != FF_END:
                continue
            seg = [u16(data, k) for k in range(st, i, 2)]
            st = i + 2
            idx = None
            for k in range(len(seg) - 1, -1, -1):
                if seg[k] == FF_SEP:
                    idx = k
                    break
            if idx is None:
                continue
            run = []
            for v in reversed(seg[:idx]):
                if v >= 65280:
                    break
                c = ch(v)
                if c is None:
                    break
                run.append(c)
            run = list(reversed(run))
            if len(run) > 1:
                run = run[1:]
            s = ''.join(run)
            if s:
                names[s] = names.get(s, 0) + 1

    def ok(s):
        if len(s) < 2:
            return False
        return all(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' or c == '\u3000' for c in s))
    return sorted(((k, v) for k, v in names.items() if ok(k)), key=lambda x: -x[1])

def main():
    if len(sys.argv) < 3:
        sys.stderr.write(__doc__)
        sys.exit(2)
    srcdir = sys.argv[1]
    outdir = sys.argv[2]
    keep_custom = '--keep-custom-name' in sys.argv
    os.makedirs(outdir, exist_ok=True)
    files = []
    if os.path.isdir(srcdir):
        for name in sorted(os.listdir(srcdir)):
            p = os.path.join(srcdir, name)
            if os.path.isfile(p):
                files.append((name, open(p, 'rb').read()))
    elif srcdir.lower().endswith('.cpk'):
        files = [('%04d' % i, d) for i, _, d in cpk_files(srcdir)]
    else:
        sys.stderr.write('需要 CPK 文件或已解包的目录\n')
        sys.exit(2)
    lines = []
    stats = []
    for name, data in files:
        blocks = block_texts(data)
        kept = []
        ncustom = 0
        for off, raw, had in blocks:
            t = norm(raw)
            if not t:
                continue
            if had and (not keep_custom) and kept and (kept[-1] == t):
                ncustom += 1
                continue
            kept.append(t)
        lines.extend(kept)
        stats.append((name, len(blocks), len(kept), ncustom))
    story_path = os.path.join(outdir, 'フォルティッシモ_全文本.txt')
    with open(story_path, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    spk = speaker_table(files)
    spk_path = os.path.join(outdir, 'フォルティッシモ_話者名一覧.txt')
    with open(spk_path, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(('%s\t%d' % (k, v) for k, v in spk)) + '\n')
    tot_b = sum((s[1] for s in stats))
    tot_k = sum((s[2] for s in stats))
    tot_c = sum((s[3] for s in stats))
    print('== 每个脚本: [文件, 块数, 保留, 丢弃的自定义名重复] ==')
    for name, nb, nk, nc in stats:
        if nb:
            print('  %-8s %5d %5d %4d' % (name, nb, nk, nc))
    print('  TOTAL 块=%d 保留=%d 丢重复=%d' % (tot_b, tot_k, tot_c))
    print('正文行数: %d -> %s' % (len(lines), story_path))
    print('话者名: %d 条 -> %s' % (len(spk), spk_path))
if __name__ == '__main__':
    main()

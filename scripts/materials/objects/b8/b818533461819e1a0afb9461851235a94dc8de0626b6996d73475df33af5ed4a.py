# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[NS-JP]十鬼の絆 (Bond Of Ten Oni) STCM2L 文本提取。

【2026-10-28 实证结构】
容器：XCZ -> nsz -D -> XCI -> HCA(romfs; keygen=18, KAEK_17 槽2) -> common/stcm2/vol{1,2}/N
脚本：STCM2L（CP932；"STCM2L Apr 12 2018 ..."）
  文本记录 = [u32 0][u32 cnt][u32 1][u32 cnt*4][cp932 文本，尾 NUL 补足 cnt*4]
           sizeof = 16 + cnt*4，紧跟 16 字节 tag [a][tag][b][0x10]
  tag: 0x43 / 0x44 / 0x46 = 正文；0x01 = 标签「色変化判定」；0x3b/0x3e = 调试「処理開始」
  两条记录之间的 gap（不含后一条的 tag）：
    [0][0xD2][1][len][ptr][0xffffffff][0xffffffff]  => 同框续行（框内换行）
    [0][0xD3][0][0x20][2]...                        => 新框（= 一次点击）
  名札：新框首条记录、短、无人名标点、下一条为 d2 续行 => 独立名字窗 => 剔除
  富文本：#Color[n] / #Ruby[..] / #Name[0]（主角名内联）=> 剥标记、换名
用法:
  python tools/oni_extract.py --dump          # 打印中间统计/抽样
  python tools/oni_extract.py --out <caller-supplied output>
"""
import argparse
import collections
import os
import re
import struct
import sys
SRC = __import__('os').environ.get('PRETRANS_PATH_51FA8979845B', 'work')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
HERO = '雪奈'
NAME_TAB = {0: '雪奈', 1: '千歳', 2: '千耶', 3: '千岳', 4: '秦', 5: '汐見爺', 6: '琴浦爺', 7: '月島爺', 8: '千鬼丸', 9: '酒呑童子', 10: '八千代', 11: '秀', 12: '千羽', 13: '徳川家康', 14: '石田三成', 15: '本多正信', 17: '島津豊久', 18: '島津義弘', 19: '毛利元康', 20: '嶋左近', 21: 'その他'}
RE_TAG = re.compile('#(?:Color|Ruby|Kana|Name)\\[[^\\]]*\\]')
RE_COLOR = re.compile('#Color\\[\\d+\\]')
RE_RUBY = re.compile('#Ruby\\[([^,\\]]*),([^\\]]*)\\]')
RE_NAME0 = re.compile('#Name\\[(\\d+)\\]')
TAG_TEXT = {67, 68, 70}
RES = re.compile('^[0-9A-Za-z_\\-\\.]+$')
RE_CHAP_ID = re.compile('^(?=.*[\\d０-９])(?=.*章).{1,10}$')
RE_FLAG = re.compile('(?:フラグ|ルート判定|画廊|解放$)|(?:end|ed|open)$|ルート$')
SKIP_REC = {('vol1/100', 107032)}
CONT = 210
NEW = 211

def load(path):
    """读全部文本记录，两种操作数形态都要收。

    A) 常规：前缀 `[slot][tag][seq][0x10]` + 串 `[0][cnt][1][cnt*4][cp932]`
    B) 引用：前缀 + `[0][1][1][4][串ID]` + 串 + **续行串** `[0][0][cnt][1][len][cp932]`（可多条）
       —— 早先只认 A，导致 B 形态的整框丢失（实测 vol1/105 @0x1aa7c：
       `「よう#Name[0]、\u3000このクソ暑いのに…\u3000薪割り、はかどってるか？」` 三行整框不见了）。
    返回 (串起点, cnt等价, 文本, tag, 是否自成整框)。
    """
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i + 48 <= n:
        z, c, one, bl = struct.unpack_from('<IIII', d, i)
        if z == 0 and one == 1 and (1 <= c <= 512) and (bl == c * 4) and (i + 16 + bl <= n):
            tag = struct.unpack_from('<I', d, i - 12)[0]
            selfbox = False
            if tag not in TAG_TEXT and i >= 40:
                if struct.unpack_from('<IIII', d, i - 20) == (0, 1, 1, 4) and struct.unpack_from('<I', d, i - 24)[0] == 16 and (struct.unpack_from('<I', d, i - 32)[0] in TAG_TEXT):
                    tag = struct.unpack_from('<I', d, i - 32)[0]
                    selfbox = True
            if tag in TAG_TEXT:
                segs = []
                k = i
                while k + 16 <= n:
                    zz, cc, oo, bb = struct.unpack_from('<IIII', d, k)
                    t = None
                    adv = 0
                    if zz == 0 and oo == 1 and (1 <= cc <= 512) and (bb == cc * 4):
                        try:
                            t = d[k + 16:k + 16 + bb].decode('cp932').rstrip('\x00')
                        except UnicodeDecodeError:
                            t = None
                        adv = 16 + bb
                    elif (zz, cc) == (0, 0) and k + 20 <= n:
                        c3, d3 = struct.unpack_from('<II', d, k + 8)
                        ln = struct.unpack_from('<I', d, k + 16)[0]
                        if c3 and d3 == 1 and (0 < ln <= 2048) and (k + 20 + ln <= n):
                            try:
                                t = d[k + 20:k + 20 + ln].decode('cp932').rstrip('\x00')
                            except UnicodeDecodeError:
                                t = None
                            adv = 20 + ln
                    if t is None:
                        break
                    if not segs and (not JP.search(t)):
                        break
                    if segs:
                        pv = segs[-1]
                        ok = t[:1] in ('\u3000', '、', '。', '（', '『', '「', '【')
                        if not ok and pv[-1:] in ('、', '…', '―', ',') and (len(t) >= 2) and JP.search(t):
                            ok = True
                        if not ok:
                            break
                    segs.append(t)
                    k += adv
                    if k + 16 <= n and struct.unpack_from('<I', d, k + 12)[0] == 16 and (struct.unpack_from('<I', d, k + 4)[0] in TAG_TEXT):
                        break
                stxt = ''.join(segs)
                if '彼女' in stxt:
                    alt = stxt.replace('彼女', '雪奈')
                    try:
                        if alt.encode('cp932') in d[max(0, i - 64):i + 768]:
                            stxt = alt
                    except UnicodeEncodeError:
                        pass
                if stxt and JP.search(stxt) and (not RES.match(stxt)) and (not any((ord(ch) < 32 for ch in stxt))):
                    out.append((i, (k - i - 16) // 4, stxt, tag, selfbox))
                    i = k
                    continue
        i += 4
    return (d, out)

def classify(mid):
    """mid = 上一条记录 end .. 本条 tag 起点。"""
    if not mid:
        return 'adj'
    if len(mid) >= 8:
        v = struct.unpack_from('<II', mid, 0)
        if v[0] == 0 and v[1] == CONT:
            return 'cont'
        if v[0] == 0 and v[1] == NEW:
            return 'new'
        if v[0] == 0 and v[1] == 231:
            return 'opt'
    return 'other:' + mid[:12].hex()

def _shape_ok(s):
    if not s or len(s) > 8:
        return False
    if any((ch in '「」『』（）()、。！？…―・' for ch in s)):
        return False
    return all(('\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or ch == '\u3000' for ch in s))

def is_name(s, nxt, nxt_text=None):
    """名札 = 新框首条 + 人名形态 + 下一条是**以「（『开头的同框续行**（＝台词/心声框首段）。

    实测：`秦` → `「その出雲国も、…` (cont)；反例 `あの時感じた事を` → `\u3000思い出していた。`
    —— 正文框首段同样是「短、无标点、后接续行」，只靠 nxt=='cont' 会把它当名札删掉（曾误删 800+ 条）。
    """
    if not _shape_ok(s) or any((ch in '章編序' for ch in s)):
        return False
    return nxt == 'cont' and bool(nxt_text) and (nxt_text[:1] in '「（『')

def _is_name_cell(t, names):
    return t and len(t) > 1 and (t in names) and _shape_ok(t) and (not any((ch in '章編序' for ch in t)))

def _paired(recs, k, names):
    """相邻的人名记录是否构成「选谁」选项组。

    两组反例都要区分（2026-10-28 实测）：
      · 选项组：`千歳/千耶/千岳/秦` 之后接 **章题或正文**（`四章前編`）⇒ 保留；
      · 名札对：`徳川\u3000家康/本多\u3000正信` 之后紧接 **台词「…」** ⇒ 两条都是名札，删。
    判据＝**人名组之后第一条正文是否以「开头**。
    """
    i, j = (k, k)
    me = recs[k][2]
    while i - 1 >= 0 and recs[i - 1][2] != me and _is_name_cell(recs[i - 1][2], names):
        i -= 1
    while j + 1 < len(recs) and recs[j + 1][2] != me and _is_name_cell(recs[j + 1][2], names):
        j += 1
    if i == j:
        return False
    nxt = recs[j + 1][2] if j + 1 < len(recs) else ''
    return not nxt.startswith('「')

def build_names(files):
    """高置信名札集合：出现在新框首条、形态合格、下一条为 cont。"""
    names = set()
    for p in files:
        d, recs = load(p)
        for k, (off, c, s, tag, _sb) in enumerate(recs):
            if k + 1 >= len(recs):
                continue
            mid = b'' if k == 0 else d[recs[k - 1][0] + 16 + recs[k - 1][1] * 4:off - 16]
            if classify(mid) in ('cont', 'adj'):
                continue
            nxt = classify(d[off + 16 + c * 4:recs[k + 1][0] - 16])
            if is_name(s, nxt, recs[k + 1][2]):
                names.add(s)
    return names

def clean(s):
    s = RE_RUBY.sub(lambda m: m.group(1), s)
    s = RE_COLOR.sub('', s)
    s = RE_NAME0.sub(lambda m: NAME_TAB.get(int(m.group(1)), ''), s)
    s = RE_TAG.sub('', s)
    return s

def walk(files, dump=False, names=frozenset()):
    lines = []
    stats = collections.Counter()
    for p in files:
        d, recs = load(p)
        key = os.path.basename(os.path.dirname(p)) + '/' + os.path.basename(p)
        cur = None
        optmode = False
        for k, (off, c, s, tag, _sb) in enumerate(recs):
            mid = b'' if k == 0 else d[recs[k - 1][0] + 16 + recs[k - 1][1] * 4:off - 16]
            kind = classify(mid)
            nxt = None
            nxt_text = None
            if k + 1 < len(recs):
                nxt = classify(d[off + 16 + c * 4:recs[k + 1][0] - 16])
                nxt_text = recs[k + 1][2]
            if (key, off) in SKIP_REC or RE_CHAP_ID.match(s) or (len(s) <= 14 and RE_FLAG.search(s)):
                stats['skip'] += 1
                if kind not in ('cont', 'adj') and cur is not None:
                    lines.append(''.join(cur))
                    cur = None
                continue
            if kind not in ('cont', 'adj') and cur is not None:
                lines.append(''.join(cur))
                cur = None
            if kind == 'opt':
                optmode = True
            elif kind in ('new', 'cont') or '章' in s or '編' in s:
                optmode = False
            if len(s) == 1 and s not in names:
                stats['single'] += 1
                if kind not in ('cont', 'adj') and cur is not None:
                    lines.append(''.join(cur))
                    cur = None
                continue
            if kind not in ('cont', 'adj') and (is_name(s, nxt, nxt_text) or (not _paired(recs, k, names) and s in names and _shape_ok(s) and (not any((ch in '章編序' for ch in s))))):
                stats['name'] += 1
                continue
            if cur is None and s in names and _shape_ok(s) and (not any((ch in '章編序' for ch in s))) and (not _paired(recs, k, names)):
                stats['name'] += 1
                continue
            if cur is None:
                cur = [clean(s).lstrip('\u3000')]
            else:
                cur.append(clean(s).lstrip('\u3000'))
            stats['rec'] += 1
            stats['k_' + kind.split(':')[0]] += 1
            if dump and stats['rec'] <= 40:
                print('%-6s %s %-8s %r' % (os.path.basename(os.path.dirname(p)) + '/' + os.path.basename(p), hex(off), kind, s[:40]))
        if cur:
            lines.append(''.join(cur))
    out = []
    for x in lines:
        if out and out[-1] == x:
            stats['dup'] += 1
            continue
        out.append(x)
    RE_LEAD = re.compile('^([^\\s「」（）]{1,16})「(.*)$')
    fixed = []
    for x in out:
        m = RE_LEAD.match(x)
        if m:
            lead = m.group(1)
            core = re.sub('^(.{2,8})\\1$', '\\1', lead)
            parts = core.split('＆')
            if all((pt in names for pt in parts)) and (not any((ch in '章編序' for ch in core))):
                stats['inline_name'] += 1
                x = '「' + m.group(2)
        fixed.append(x)
    out = fixed
    res, i = ([], 0)
    while i < len(out):
        if out[i] in names:
            j = i
            while j < len(out) and out[j] in names:
                j += 1
            grp = out[i:j]
            if len(set(grp)) >= 2 and res and res[-1].rstrip().endswith(('？', '?')):
                res.extend(grp)
            else:
                stats['name_iso'] += len(grp)
            i = j
            continue
        res.append(out[i])
        i += 1
    return ([x for x in res if x.strip()], stats)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    files = []
    for vol in ('vol1', 'vol2'):
        dd = os.path.join(SRC, vol)
        if not os.path.isdir(dd):
            continue
        for f in sorted(os.listdir(dd), key=lambda x: (len(x), x)):
            if f.isdigit() and int(f) < 100:
                continue
            files.append(os.path.join(dd, f))
    print('[i] files', len(files))
    names = build_names(files)
    print('[i] 名札白名单', len(names), sorted(names)[:12])
    lines, stats = walk(files, a.dump, names)
    print('[i] stats', dict(stats))
    print('[i] lines', len(lines), 'chars', sum((len(x) for x in lines)))
    longest = sorted(lines, key=len)[-3:]
    for x in longest:
        print('[max] %d %s' % (len(x), x[:80]))
    if a.out:
        with open(a.out, 'w', encoding='utf-8-sig', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        print('[ok]', a.out)
if __name__ == '__main__':
    main()

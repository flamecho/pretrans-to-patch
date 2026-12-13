# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""FD『二世の契り 想い出の先へ』(PSP-JP, Otomate, STCM2L) 全文本提取 —— 泛化版。

容器链: ISO9660 -> PSP_GAME/USRDIR/INSTALL.cpk (明文 CRI CPK) -> script/*
引擎: STCM2L (与本体同引擎，格式已实证)

记录结构 (复用 nisenochigiri_extract.units/recs/clean):
  unit = [u32 size][payload]; payload 内文本记录 = [0][L/4][1][L][cp932] (k=12)
  若干记录为 k=24 (选项)。

显示指令 (k=12) 实证结论:
  TEXT_CONT = {0xd2}              框内续行(合并同一文本框)
  TEXT_END  = {0xd3,0x05,0x9a,0x6e,0x6f,0xd4,0x1,0xe7,0x34,0x12b,0x77,0x13,0x41dc,0x35}
                                    框末点击(结束本文本框)；其中 0x05/0x9a/0x34 等为
                                    与 0xd3 同义的 "A/B 显示变体"，文本完全相同 -> 相邻去重。
  NAME_OP   = {0x7a,0x1dd,0x1d3}  名字窗/名表 op (剔除)
  控制/系统 = 0x33(処理開始) 0x190(立ち絵台本) 0x96(screen) 0x00(sureN) 等 (剔除/非文本)

关键事实 (本 FD 特有):
  * 每个文本框被脚本写了两遍 (0x05 变体 + 0xd3 变体，文本一致) -> prev_clean 相邻去重吸收。
  * 每篇情景 script 开头都带 FD 致谢块 (2 行)，全文重复 -> 仅末尾保留 1 份。
  * 配置/台本档 (script/0,1,2,3,4,5,6,7,18,19,20,21,45,86,99,200,3000,999) 仅含本体致谢块或立ち絵台本，
    不含情景文本 -> 排除 (见 EXCLUDE_FILES)。

用法: python tools/nisenochigiri_fd_extract.py <输出txt>
"""
import io
import os
import re
import sys
sys.path.insert(0, __import__('os').environ.get('PRETRANS_PATH_604CD7317E62', 'input/tools'))
import nisenochigiri_extract as N
import cpk
CPK_PATH = __import__('os').environ.get('PRETRANS_PATH_8F37004C7734', 'input/INSTALL.cpk')
HERO = '真奈'
PET = 'シロ'
SURNAME = '白羽'
RE_JP = N.RE_JP
RE_NAME_NO = N.RE_NAME_NO
NAME_TAIL_NO = N.NAME_TAIL_NO
TEXT_CONT = {210}
TEXT_END = {211, 5, 154, 110, 111, 212, 1, 231, 52, 299, 119, 19, 16860, 53}
NAME_OP = {122, 477, 467}
EXPR_LABELS = {'笑顔'}
DEDUP_FILES = {'script/101', 'script/201', 'script/301', 'script/401', 'script/501', 'script/601', 'script/00701', 'script/00901'}
EXCLUDE_FILES = {'script/0', 'script/1', 'script/2', 'script/3', 'script/4', 'script/5', 'script/6', 'script/7', 'script/18', 'script/19', 'script/20', 'script/21', 'script/45', 'script/86', 'script/99', 'script/200', 'script/3000', 'script/999', 'script/70', 'script/71', 'script/72', 'script/73', 'script/74', 'script/75', 'script/80', 'script/81', 'script/82', 'script/83', 'script/84', 'script/85', 'script/87', 'script/998'} | DEDUP_FILES
BASE_CREDIT = ['ここまで二世の契りを遊んでいただき、', '誠にありがとうございます。', '先程のエンディングを持ちまして、全てのグッドエンドを見ていただいた', '事になります。', 'ただ、通ったルートによっては、見ていないエピソードやエンディングも', 'あるかも知れません。', '中には、クリアした後に通ると追加されるエピソードもありますので、', '良かったら探してみて下さい。', '二世の契りのキャラクターやエピソード等で、気に入っていただけるものがありましたら、', 'とても嬉しく思います。', 'それでは失礼致します。']
FD_CREDIT = ['ここまで『二世の契り\u3000想い出の先へ』を', '遊んでいただき、誠にありがとうございます！']
CREDIT_SET = set(BASE_CREDIT) | set(FD_CREDIT)
DROP_LINES = {'処理開始', '処理開始\n', '処理開始\\n', '\u3000', 'screen', 'syou_0'}
RE_NAME_TOKEN = re.compile('^[\u3040-ヿー・々〆＃#\\s]+$')
NAME_FULL = re.compile('^[\u3040-ヿー・々〆]{1,6}[\\s\\u3000][\u3040-ヿー・々〆]{1,6}$')

def norm(s):
    return s.replace('\u3000', '').replace(' ', '')

def is_name_like(s):
    s = s.strip()
    if not s or len(s) > 8:
        return False
    if RE_NAME_NO.search(s):
        return False
    if len(s) > 2 and s[-1] in NAME_TAIL_NO:
        return False
    return bool(RE_JP.search(s))

def is_credit(txt):
    """(备用) 整框子串判定。"""
    return '遊んでいただき' in txt or ('ここまで' in txt and '二世の契り' in txt) or 'それでは失礼致します' in txt

def is_credit_start(s):
    """致谢块起始锚点（均为致谢专有的短语，避免误触发）：
       FD 致谢(二世の契り+想い出の先へ) / 本体致谢开头(二世の契り+遊んでいただき) /
       本体致谢内部开头(先程のエンディングを持ちまして)。"""
    return '二世の契り' in s and '想い出の先へ' in s or ('二世の契り' in s and '遊んでいただき' in s) or '先程のエンディングを持ちまして' in s

def is_credit_end(s):
    """致谢块结束锚点：FD 致谢结尾(!) 或 本体致谢结尾(それでは失礼致します)。"""
    return '誠にありがとうございます！' in s or 'それでは失礼致します' in s

def clean(t):
    t = t.replace('\\n', '')
    t = N.RE_KANA.sub('', t)
    t = N.RE_COLOR.sub('', t)
    t = N.RE_SCALE.sub('', t)
    t = N.RE_OTHER.sub('', t)
    t = N.RE_PUA.sub('', t)
    t = t.replace('#Name[1]', HERO).replace('#Name[2]', PET).replace('#Name[0]', SURNAME)
    t = t.replace('#n', '')
    t = re.sub('＃+', '', t)
    return t
GALLERY_UI_KW = ('立ち絵を確認', '確認しますか', 'パクパク', '表情説明後', '追加分どっち', '用だからきにすんな', '嬉しく思います', '気に入って', '中には、クリア', '遊んでいただき', '二世の契り', '失礼致', 'エンディング', 'グッドエンド', 'エピソード', '良かったら')

def is_gallery_ui(s):
    if re.match('^(screen|処理開始|sure\\d*|select|てすとめっせーじ)$', s.strip()):
        return True
    if '：' in s or ':' in s:
        return True
    if 'のどれー' in s:
        return True
    if any((k in s for k in GALLERY_UI_KW)):
        return True
    if '・' in s and '「' not in s and ('」' not in s):
        return True
    return False

def _flush_gal(cur, seen, scen_text, out):
    txt = ''.join(cur)
    del cur[:]
    if not re.search('[\u3040-ヿー「」]', txt):
        return
    if txt in seen or txt in scen_text:
        return
    seen.add(txt)
    out.append(txt)

def extract_gallery(c, files, scen_text):
    """ギャラリー各档をボックス結合し、UI/致谢/重複を除いた固有台詞だけ返す。"""
    out = []
    seen = set()
    for fn in files:
        raw = c.raw(c.by_name[fn])
        flat = []
        for u in N.units(raw):
            for k, t, cmd, arg in N.recs(u):
                flat.append((k, t, cmd, arg))
        cur = []
        in_credit = False
        for idx in range(len(flat)):
            k, t, cmd, arg = flat[idx]
            if k == 24:
                if cur:
                    _flush_gal(cur, seen, scen_text, out)
                    cur = []
                continue
            if k != 12:
                if cur:
                    _flush_gal(cur, seen, scen_text, out)
                    cur = []
                continue
            s = clean(t)
            if not s.strip():
                if cur:
                    _flush_gal(cur, seen, scen_text, out)
                    cur = []
                continue
            if in_credit:
                if is_credit_end(s) or k == 24:
                    in_credit = False
                else:
                    continue
            if is_credit_start(s):
                if cur:
                    _flush_gal(cur, seen, scen_text, out)
                    cur = []
                in_credit = True
                continue
            if '_' in s or '＿' in s:
                if cur:
                    _flush_gal(cur, seen, scen_text, out)
                    cur = []
                continue
            if is_gallery_ui(s):
                if cur:
                    _flush_gal(cur, seen, scen_text, out)
                    cur = []
                continue
            if cmd in TEXT_CONT:
                cur.append(s)
                continue
            if cmd in TEXT_END:
                if s.strip():
                    cur.append(s)
                if not cur:
                    continue
                _flush_gal(cur, seen, scen_text, out)
                cur = []
                continue
            if re.search('[\u3040-ヿー]', s) and len(s.strip()) >= 2:
                if s.strip():
                    cur.append(s)
                if not cur:
                    continue
                _flush_gal(cur, seen, scen_text, out)
                cur = []
    return out

def _read_field(raw, pos):
    """从 pos 起，跳过 0xff/0x80 填充后，读到 \x00（或再遇填充）为止；返回 (bytes, 新pos)。
    返回的 bytes 不含终止 \x00。"""
    n = len(raw)
    while pos < n and raw[pos] in (255, 128):
        pos += 1
    if pos >= n:
        return (b'', pos)
    start = pos
    while pos < n and raw[pos] != 0 and (raw[pos] not in (255, 128)):
        pos += 1
    end = pos
    if pos < n and raw[pos] == 0:
        pos += 1
    return (raw[start:end], pos)

def _decode(b):
    return b.decode('cp932', 'ignore').replace('#n', '').strip()

def extract_glossary(raw):
    """script/11 用語辞典：每条目 = [flagname] + 标记 + 見出し語 + 読み + 解説文。
    以 8 字节标记 00 00 00 00 80 00 80 00 锚定每条目，取其 見出し語 与 解説文。"""
    marker = b'\x00\x00\x00\x00\x80\x00\x80\x00'
    out = []
    pos = 0
    n = len(raw)
    while True:
        i = raw.find(marker, pos)
        if i < 0:
            break
        pos = i + len(marker)
        term, pos = _read_field(raw, pos)
        reading, pos = _read_field(raw, pos)
        definition, pos = _read_field(raw, pos)
        ts, ds = (_decode(term), _decode(definition))
        if ts and ds:
            out.append('【%s】%s' % (ts, ds))
        elif ts:
            out.append('【%s】' % ts)
    return out

def extract_synopsis(raw):
    """script/51 あらすじ：按 FF FF FF PP 00 NN 00 记录头分块。

    每条记录 = 一个显示行(NN)，PP 为页码(翻页点击单位)。
    分页首行的头部是 FF FF FF FF PP 00 00 00(比页内行多一个 FF)，页内行是
    FF FF FF PP 00 NN 00(NN=01..05)；两种都用同一判据
    (raw[j+3] 非 FF/00 且 j+4=00 且 j+6=00) 捕获，靠逐字节重扫重叠 FF
    拿到首行那条（否则跳得太远会漏掉每页首行，造成剧情缺口）。页首行 NN=00。

    按页归并：每页(PP)一条行，页内 NN 显示行连续拼合（屏幕上即按 21 字宽
    换行，文本本身连续，无语义断句）。一页 = 一次点击 = 一行
    （本作あらすじ阅读器的翻页单位）。"""
    n = len(raw)
    marker = b'\xff\xff\xff'

    def is_header(j):
        return j + 6 < n and raw[j + 3] not in (255, 0) and (raw[j + 4] == 0) and (raw[j + 6] == 0)
    records = []
    i = 0
    while True:
        j = raw.find(marker, i)
        if j < 0:
            break
        if is_header(j):
            PP = raw[j + 3]
            NN = raw[j + 5]
            q = j + 7
            while q < n and raw[q] != 0:
                q += 1
            text = raw[j + 7:q].decode('cp932', 'ignore')
            records.append((PP, NN, text))
            i = q
        else:
            i = j + 1
    jj = 0
    first_header = n
    while jj < n:
        if is_header(jj):
            first_header = jj
            break
        nxt = raw.find(marker, jj + 1)
        if nxt < 0:
            break
        jj = nxt
    pre = raw[:first_header].replace(b'\xff', b'\x00').replace(b'\x80', b'\x00').decode('cp932', 'ignore')
    first_runs = [s for s in pre.split('\x00') if re.search('[\u3040-ヿ一-龠]', s)]
    pages = {}
    if first_runs:
        pages[1] = [(-1, ''.join(first_runs))]
    for PP, NN, text in records:
        pages.setdefault(PP, []).append((NN, text))
    out = []
    for PP in sorted(pages):
        lines = sorted(pages[PP], key=lambda x: x[0])
        out.append(''.join((t for _, t in lines)))
    return out

def extract_voice_quotes(raw):
    """script/37 ボイス/おみくじ 台詞表：抽取所有 「…」 引用台詞。

    注意：不能用 [「『][^」』]*[」』] —— 一旦文本内嵌 『…』（如『吉』），
    该贪心式会停在内部 』 处，把外层 」 漏掉，导致引号不配对 + 宏未解析。
    正确做法：先抽外层 「[^」]*」（内部可含 『』），再补抽不在任何外层句中的独立 『…』；
    每个候选都过 clean() 解析 #Name/#Kana/#n 等控制码。"""
    txt = raw.replace(b'\xff', b'\x00').replace(b'\x80', b'\x00').decode('cp932', 'ignore')
    outer = re.findall('「[^」]*」', txt)
    outer_text = '\n'.join(outer)
    inner = [q for q in re.findall('『[^』]*』', txt) if q not in outer_text]
    out = []
    seen = set()
    for q in outer + inner:
        q = clean(q).strip()
        if len(q) < 2 or not re.search('[\u3040-ヿ一-龠]', q):
            continue
        if q in seen:
            continue
        seen.add(q)
        out.append(q)
    return out

def extract_short_labels(raw):
    """script/10(地名) / script/35(回想タイトル) 等短标签：抽出含日文的字段，剥前导非日文噪声。"""
    txt = raw.replace(b'\xff', b'\x00').replace(b'\x80', b'\x00').decode('cp932', 'ignore')
    out = []
    for f in txt.split('\x00'):
        f = f.strip()
        m = re.search('[\u3040-ヿ一-龠]', f)
        if not m:
            continue
        f2 = f[m.start():]
        if len(f2) >= 2:
            out.append(f2)
    return out

def load_names(c, files):
    """名札白名单：全 STCM2L 档的 名表 cmd(0x1ae) + 名札 op(NAME_OP: 0x7a/0x1dd/0x1d3) 文本。
    注：0x1dd 既承载名字也承载背景/事件文件名标签(bg95_b/ev8150 等)，
    但后者无日文(RE_JP 不匹配) -> 不会被收入 names，故不会污染说话人判定。"""
    names = set()
    for fn in files:
        raw = c.raw(c.by_name[fn])
        if raw[:5] != b'STCM2':
            continue
        for u in N.units(raw):
            for k, t, cmd, arg in N.recs(u):
                if cmd in NAME_OP or cmd == 430:
                    s = clean(t).strip()
                    if s and len(s) <= 16 and RE_JP.search(s):
                        names.add(s)
    names.add('？？？')
    names.add(HERO)
    names.add(PET)
    names.add(SURNAME)
    return names

def is_name_head(s, nxt, names):
    s2 = s.strip().lstrip('※')
    if not s2:
        return False
    if s2 in names:
        return True
    if NAME_FULL.match(s2):
        return True
    n2 = nxt.strip().lstrip('※')
    if (nxt in ('「', '『', '（') or n2 in names) and len(s2) <= 12:
        if RE_NAME_TOKEN.match(s2):
            return True
        if is_name_like(s2):
            return True
    return False

def _emit(cur, cur_name, out, prev_clean, stat, norm, names):
    """合并当前文本框为一行并输出。

    台词判据(用户要求: 台词加说话人名, 旁白不加):
      框文本**以「/『开头**才视为角色发言(台词) -> 加说话人名;
      否则(首字符非引号, 即便框内嵌『…』引用)视为旁白 -> 不加名。
      理由: 本引擎把发言包在「…」内, 旁白为叙述散文(可能内嵌『引用』);
      且同一发言跨多框续行(0xd2/0xd3)会被并合成一条以「开头的行,
      故"开头判据"在"已并合的行"层面可靠。

    为支持同说话人连续多框发言, 台词后**保留** cur_name;
    旁白(或非台词)后**清空** cur_name, 避免名字泄漏到后续旁白
    (本 FD 名字窗常领先于一段旁白, 如 prologue 真奈名窗后整段叙述)。
    """
    txt = ''.join(cur)
    del cur[:]
    if not txt.strip():
        return (prev_clean, cur_name)
    if txt.strip() in names:
        stat['plate_txt'] += 1
        return (prev_clean, cur_name)
    st = txt.lstrip('\u3000 ')
    is_dialogue = st[:1] in ('「', '『')
    if is_dialogue and cur_name is not None:
        line = cur_name + txt
        new_name = cur_name
    else:
        line = txt
        new_name = None
    if line == prev_clean or norm(line) == norm(prev_clean or ''):
        stat['dup'] += 1
        return (prev_clean, new_name)
    out.append(line)
    stat['frame'] += 1
    return (line, new_name)

def _branch_diff(a, b):
    """判断 a,b 是否为"同一句只差一个替换词"的互斥分支变体。

    判据（代码级、严格，避免误吞真正不同的两句）：
      去掉公共前缀/后缀后, 剩余差异段很短(≤8字), 且公共部分覆盖两串较短者的 ≥80%。
    例: `「っ！ 瑠璃丸、真奈の馬を――！」` vs `「っ！ 瑠璃丸、こいつの馬を――！」
        公共前缀「っ！ 瑠璃丸、(8) + 后缀 馬を――！」(5) =13 ≥ 0.8*16,
        差异段 真奈の/こいつ (3+3=6 ≤8) -> True。
    """
    if not a or not b or a == b:
        return False
    i = 0
    while i < len(a) and i < len(b) and (a[i] == b[i]):
        i += 1
    j = 0
    while j < len(a) - i and j < len(b) - i and (a[len(a) - 1 - j] == b[len(b) - 1 - j]):
        j += 1
    mid1 = a[i:len(a) - j]
    mid2 = b[i:len(b) - j]
    cover = (i + j) / min(len(a), len(b))
    return cover >= 0.8 and len(mid1) + len(mid2) <= 8

def _collect_branch_boxes(flat, start, names):
    """从 start 起收集连续 k=12 文本框(续框 TEXT_CONT 并入), 直到出现非文本框/
    名字窗/控制记录为止。若收集到 ≥2 个且两两近重复(同一句分支变体), 返回它们;
    否则返回 []。每个元素: {start,end,text,has_name}。`has_name`=该框原始含 #Name[ 宏
    (clean 已解析为 真奈 等命名版)。
    """
    boxes = []
    i = start
    n = len(flat)
    while i < n:
        kk, tt, cc, aa = flat[i]
        if kk == 12 and cc in TEXT_END and (not is_name_head(clean(tt), '', names)):
            txt = clean(tt)
            has_name = '#Name[' in tt
            if not RE_JP.search(txt):
                break
            j = i + 1
            while j < n and flat[j][0] == 12 and (flat[j][2] in TEXT_CONT) and (not is_name_head(clean(flat[j][1]), '', names)):
                txt += clean(flat[j][1])
                if '#Name[' in flat[j][1]:
                    has_name = True
                j += 1
            boxes.append({'start': i, 'end': j, 'text': txt, 'has_name': has_name})
            i = j
        else:
            break
    if len(boxes) >= 2 and all((_branch_diff(boxes[0]['text'], b['text']) for b in boxes[1:])):
        return boxes
    return []

def _is_script_comment(s):
    """脚本编辑器注释框（引擎运行时不渲染）: 文本以 */ 或 /* 起首(通常 */ 收尾),
    如 `*/シナリオここまで 202へ*/`(场景跳转标记)。此类框非剧情文本, 不应并入台词行。"""
    s = s.strip()
    if not s:
        return False
    return s.startswith('*/') or s.startswith('/*')

def extract_file(raw, names, stat):
    out = []
    flat = []
    for u in N.units(raw):
        for k, t, cmd, arg in N.recs(u):
            flat.append((k, t, cmd, arg))
    cur = []
    opts = []
    prev_clean = None
    in_credit = False
    framed = False
    cur_name = None
    n = len(flat)
    skip = set()
    for idx in range(n):
        if idx in skip:
            continue
        k, t, cmd, arg = flat[idx]
        nxt = flat[idx + 1][1][:1] if idx + 1 < n else ''
        if k == 24:
            if cmd == 5:
                boxes = _collect_branch_boxes(flat, idx + 1, names)
                if boxes:
                    chosen = next((b for b in boxes if b['has_name']), boxes[0])
                    if cur:
                        prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
                    prev_clean, cur_name = _emit([chosen['text']], cur_name, out, prev_clean, stat, norm, names)
                    stat['branch'] = stat.get('branch', 0) + 1
                    if len(stat.get('branch_samples', [])) < 40:
                        stat.setdefault('branch_samples', []).append((stat.get('_cur_file'), [b['text'] for b in boxes]))
                    for b in boxes:
                        skip.update(range(b['start'], b['end']))
                    continue
            if cmd in (231, 230) or (cmd == 1 and opts):
                s = clean(t).strip()
                if stat.get('skip'):
                    stat['skip'] -= 1
                    continue
                if s and (not re.match('^[A-Za-z_0-9]+$', s)):
                    if s in opts[-4:]:
                        stat['opt_dup'] += 1
                        continue
                    out.append(s)
                    prev_clean = s
                    opts.append(s)
                    stat['opt'] += 1
                else:
                    stat['opt_noise'].append(s)
            continue
        if k != 12:
            continue
        if cmd in NAME_OP:
            nm = clean(t).strip()
            if nm and '_' not in nm and ('＿' not in nm) and (nm in names):
                cur_name = nm
                stat['plate_op'] += 1
                continue
            if cmd != 211:
                stat['plate_op'] += 1
                continue
        s = clean(t)
        if not s:
            if cur:
                prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
                del opts[:]
                framed = True
            continue
        if s in EXPR_LABELS:
            if cur:
                prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
                del opts[:]
                framed = True
            stat['expr'] = stat.get('expr', 0) + 1
            continue
        if _is_script_comment(s):
            if cur:
                prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
                del opts[:]
                framed = True
            inner = s.strip('*/').strip()
            out.append('/* ' + inner + ' */')
            stat['comment'] = stat.get('comment', 0) + 1
            continue
        if in_credit:
            if is_credit_end(s):
                in_credit = False
                stat['credit'] += 1
            continue
        if not framed and is_credit_start(s):
            in_credit = True
            stat['credit'] += 1
            continue
        if not s.strip() or s in DROP_LINES:
            if cur:
                prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
                del opts[:]
                framed = True
            continue
        if '_' in s or '＿' in s:
            stat['cg_label'] += 1
            continue
        if is_name_head(s, nxt, names):
            cur_name = s.strip().lstrip('※')
            stat['plate_txt'] += 1
            if len(stat['plate_samples']) < 120:
                stat['plate_samples'].append((stat['_cur_file'], s))
            continue
        if cmd in TEXT_CONT:
            cur.append(s)
            continue
        if cmd in TEXT_END:
            if s.strip():
                cur.append(s)
            if not cur:
                continue
            prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
            del opts[:]
            framed = True
            continue
        if RE_JP.search(s) and len(s.strip()) >= 2:
            if s.strip():
                cur.append(s)
            if not cur:
                continue
            prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
            del opts[:]
            framed = True
    if cur:
        prev_clean, cur_name = _emit(cur, cur_name, out, prev_clean, stat, norm, names)
    return out

def useful(s):
    return bool(s.strip()) and bool(RE_JP.search(s))

def main():
    dst = sys.argv[1]
    c = cpk.CPK(CPK_PATH)
    c.by_name = {e['name']: e for e in c.entries if e.get('name')}
    all_stcm = [e['name'] for e in c.entries if (e.get('name', '') or '').startswith('script/') and c.raw(e)[:5] == b'STCM2']
    files = [f for f in all_stcm if f not in EXCLUDE_FILES]
    files.sort(key=lambda f: (0, int(f.split('/')[1])) if f.split('/')[1].isdigit() else (1, f))
    GALLERY_FILES = sorted([f for f in all_stcm if f in EXCLUDE_FILES and f.startswith('script/') and (f not in DEDUP_FILES)], key=lambda f: (0, int(f.split('/')[1])) if f.split('/')[1].isdigit() else (1, f))
    names = load_names(c, all_stcm)
    print('STCM2L total:', len(all_stcm), ' extracting:', len(files), ' gallery:', len(GALLERY_FILES), ' names:', len(names))
    stat = {'frame': 0, 'opt': 0, 'plate_op': 0, 'plate_txt': 0, 'dup': 0, 'plate_samples': [], 'opt_noise': [], 'credit': 0, 'skip': 0, 'opt_dup': 0, 'cg_label': 0, '_cur_file': None}
    lines = []
    for f in files:
        stat['_cur_file'] = f
        seg = [s for s in extract_file(c.raw(c.by_name[f]), names, stat) if useful(s)]
        lines += seg
    lines += FD_CREDIT
    scen_text = '\n'.join(lines)
    gal = extract_gallery(c, GALLERY_FILES, scen_text)
    seen = set(gal)
    if 'script/37' in c.by_name:
        for q in extract_voice_quotes(c.raw(c.by_name['script/37'])):
            q = q.strip()
            if len(q) < 2 or not re.search('[\u3040-ヿ一-龠]', q):
                continue
            if q in seen or q in scen_text:
                continue
            seen.add(q)
            gal.append(q)
    if gal:
        lines.append('========== ギャラリー ボイス/回想 サンプル（シナリオ外の固有台詞・重複除外） ==========')
        lines += gal
    sup = []
    if 'script/11' in c.by_name:
        g = extract_glossary(c.raw(c.by_name['script/11']))
        if g:
            sup.append('---- 用語辞典 (script/11) ----')
            sup += g
    if 'script/51' in c.by_name:
        s = extract_synopsis(c.raw(c.by_name['script/51']))
        if s:
            sup.append('---- あらすじ (script/51) ----')
            sup += s
    labels = []
    for fn in ('script/35', 'script/10'):
        if fn in c.by_name:
            labels += extract_short_labels(c.raw(c.by_name[fn]))
    if labels:
        sup.append('---- 回想タイトル・地名 (script/35 / script/10) ----')
        sup += labels
    if sup:
        lines.append('========== 補足：用語辞典・あらすじ・回想タイトル・地名 ==========')
        lines += sup
    with io.open(dst, 'w', encoding='utf-8-sig', newline='\n') as o:
        o.write('\n'.join(lines) + '\n')
    print('frames %d  options %d  plate_op %d  plate_txt %d  dup %d  credit %d  cg_label %d  opt_dup %d' % (stat['frame'], stat['opt'], stat['plate_op'], stat['plate_txt'], stat['dup'], stat['credit'], stat['cg_label'], stat['opt_dup']))
    print('opt_noise:', stat['opt_noise'][:20])
    print('plate_samples:', stat['plate_samples'][:30])
    print('WROTE', dst, len(lines), 'lines')
if __name__ == '__main__':
    main()

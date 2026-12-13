# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[NS-JP] オランピアソワレ（本篇）for Nintendo Switch —— STCM2L 文本提取

## 容器链
  dump/0100F9D00C186000/romfs/CONTENTS/
    STORY.cpk   → SCRIPT/*.DAT ×156（全部同一构建串 `STCM2L Feb 10 2014 16:23:58`）
    SYSTEM.cpk  → DATABASE/dbDictionary.gbin（用語辞典）、dbEntryScript.gbin（脚本顺序表）

## 记录框架（L0，本作自证）
  `[u32 is_call][u32 opcode][u32 nparams][u32 length]` + nparams×12B 参数
  正文记录的 p0 直接指向紧随参数的**内联字符串对象** `[0][len/4][1][len][utf8+pad]`
  （本构建没有 [0x131][0x160] 那段尾巴，`p0 == i+16+12n`）。

## 表（本作定表）
  | 用途 | opcode |
  |---|---|
  | 正文 | `0x10940`（60,929 条含假名）／变体式 `0x44c3c`(n=4)、`0x3469c`(n=4) |
  | 名字窗 | `0x1103c`（= 正文 op + **0x6FC**） |
  | 选项 | `0x11c1c` n=4：param0=文本、**param2=`sureN`**（不在末位，故登记 SURE_ANY_OPS） |
  | 等待点击 / goto / 转移 | `0x1f4` ／ `0x6` ／ `switch`(n=2,p0='switch') |
  | 旗标 / 立绘 / 表情 | `0x8354` `0x817c` `0x8824` `0x8894` `0x31e78` 等（不收） |

## 宏
  `#NAME[1]` ×16,801 → **オランピア**；`#Ruby[基底,读音]` → 只留基底；`#Color[0/8]` → 去标记
"""
import os
import re
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cr_extract as C
BUILD = 'STCM2L Feb 10 2014 16:23:58'
TAG = 'os'
SRC = __import__('os').environ.get('PRETRANS_PATH_0402C69B7408', 'work')
DB = __import__('os').environ.get('PRETRANS_PATH_959282B52C29', 'work')
OUT = __import__('os').environ.get('PRETRANS_PATH_1F589ABC6A29', 'input/[NS-JP]オランピアソワレ.txt')
HERO = 'オランピア'
SKIP = set()
C.TEXT_OPS[BUILD, TAG] = {67904, 281660, 214684}
C.NAME_DELTA[BUILD, TAG] = 1788
C.SURE_ANY_OPS |= {72732}
C.OPT_ALWAYS_OPS |= {72732}
C.OPT_SEEN = set()
C.LABEL_OPS |= {33620, 33148, 34852, 34964, 204408}
C.HERO = HERO
RUBY = re.compile('#Ruby\\[([^,\\]]*),([^\\]]*)\\]')
RUBY2 = re.compile('([\\u4e00-\\u9fff])\\[([\\u3041-\\u309f\\u30a1-\\u30ff\\u30fc]{1,10})\\]')

def clean(t):
    t = RUBY.sub('\\1', t)
    t = RUBY2.sub('\\1', t)
    t = t.replace('#NAME[1]', HERO)
    t = re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', t)
    t = re.sub('</?(?:ruby|color|size|speed)[^>]*>', '', t)
    t = t.replace('\\n', '').replace('\r', '')
    t = t.replace('\u3000', ' ')
    return re.sub('[ \\t]+', ' ', t).strip()
C.clean = clean

def script_order():
    """dbEntryScript.gbin：表 **24B/行 × 156**（表长恰等于串区起点 0xeb0），行 = `[id][名称off][?]`。
    逐行按偏移取串，并校验每个名字都是 `/SCRIPT/…` 且文件确实存在。"""
    d = open(os.path.join(DB, 'dbEntryScript.gbin'), 'rb').read()
    b = d.find(b'/SCRIPT')
    n = b // 24
    assert b > 0 and 0 <= b - n * 24 < 24, '顺序表长度未闭合: 0x%x' % b
    out = []
    for i in range(n):
        rid, noff, _ = struct.unpack_from('<3Q', d, i * 24)
        e = d.find(b'\x00', b + noff)
        nm = d[b + noff:e].decode('utf-8', 'replace')
        assert nm.startswith('/SCRIPT/'), '顺序表第 %d 行不是脚本路径: %r' % (i, nm)
        out.append((rid, os.path.basename(nm)))
    return out

def dictionary():
    """dbDictionary.gbin：表 **32B/行 × 224**（表长恰等于串区起点 0x1c00），
    行 = `[id][名称off][读音off][説明off]`；本作读音字段统一指向同一个空串。
    逐行按偏移取串 ⇒ 不依赖「串序列按 [名][读][说明] 排列」的假设。"""
    d = open(os.path.join(DB, 'dbDictionary.gbin'), 'rb').read()
    m = re.search(b'(?:[\\xe3-\\xe9][\\x80-\\xbf]{2}){3,}', d)
    assert m, '辞典串区起点未定位'
    B = m.start()
    assert B % 32 == 0, '辞典表长与串区起点不闭合: 0x%x' % B
    starts, off = ({}, 0)
    while off < len(d) - B:
        e = d.find(b'\x00', B + off)
        if e < 0:
            break
        starts[off] = d[B + off:e].decode('utf-8', 'replace')
        off = e - B + 1
    rows = []
    for i in range(B // 32):
        _id, noff, _koff, doff = struct.unpack_from('<4Q', d, i * 32)
        name, desc = (starts.get(noff, ''), starts.get(doff, ''))
        name = clean(name).strip()
        desc = desc.replace('#n', '')
        desc = RUBY.sub('\\1', desc)
        desc = re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', desc).replace('\u3000', ' ').strip()
        if name and desc:
            rows.append('【%s】%s' % (name, desc))
    return rows

def main():
    order = script_order()
    rows, stat, missing = ([], {}, [])
    for rid, nm in order:
        if nm in SKIP:
            continue
        p = os.path.join(SRC, nm)
        if not os.path.exists(p):
            missing.append(nm)
            continue
        b, r, nopt = C.parse_file(p, TAG)
        if r is None:
            missing.append(nm + '(起点未定位)')
            continue
        stat[nm] = (len(r), nopt)
        rows.extend(r)
    n_body = len(rows)
    dct = dictionary()
    rows.extend(dct)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(rows) + '\n')
    print('脚本 %d 个（顺序表）／缺 %d：%s' % (len(order), len(missing), missing[:5]))
    print('有正文的脚本 %d 个' % sum((1 for v in stat.values() if v[0])))
    print('其中选项 %d 条' % sum((v[1] for v in stat.values())))
    print('正文 %d 行 + 用語辞典 %d 条 = %d 行 -> %s' % (n_body, len(dct), len(rows), OUT))
if __name__ == '__main__':
    main()

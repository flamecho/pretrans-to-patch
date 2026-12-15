raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
pass
import argparse
import ast
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tokenize
import zipfile
HOME = _ptp_config.value('input_29f12eabd3')
SKILL = os.path.expanduser(_ptp_config.value('input_62dd103060'))
MEM = os.path.join(HOME, _ptp_config.value('input_5f27d99bca'), 'memory')
TOOLS = os.path.join(HOME, 'tools')
DIST = os.path.join(HOME, 'dist')
SHELL = os.path.join(DIST, '_shell')
VERSION = '1.6.0'
OUT = os.path.join(DIST, 'pretrans-extractor-v' + VERSION)
ZIP = os.path.join(DIST, 'pretrans-extractor-v' + VERSION + '.zip')
DIST_FM = '---\nname: pretrans-extractor\ndescription: >\n  从 PC、PS2、PSP、PSV、Switch 日文 VN / AVG 资源提取正文、选项和叙事资料，\n  解析字节码、编码及显示边界，生成 LunaTranslator 预翻译原文与解析报告。\n---'
SKIP_SCRIPTS = {'pfs_game.py', 'build_dist.py', 'fix_source.py', 'gen_script_index.py', 'sync_repo.py', '_mdcheck.py', 'musketeer_NOTES.md'}
EXCL_START = '<!-- dist:exclude:start -->'
EXCL_END = '<!-- dist:exclude:end -->'
PRIVATE_INPUTS = {'handsome_updraw.py': {'BASE_KEY': 'VN_HANDSOME_BASE_KEY_HEX'}, 'handsome_bktr.py': {'Base:2': 'VN_HANDSOME_BASE_KEY_HEX'}, 'mist_romfs.py': {'R.KEY': 'VN_MIST_SECTION_KEY_HEX'}, 'redbell_romfs.py': {'KEY': 'VN_REDBELL_SECTION_KEY_HEX'}, 'senjyushi_extract.py': {'TITLEKEY': 'VN_SENJYUSHI_TITLE_KEY_HEX'}, 'ukronia_kaek.py': {'ka_enc': 'VN_UKRONIA_KEY_AREA_HEX'}}

def private_inputs(text, filename):
    """Replace known private hex parameters without changing working extractors."""
    selectors = PRIVATE_INPUTS.get(filename, {})
    if selectors:
        tree = ast.parse(text)
        lines = text.splitlines(keepends=True)
        starts, offset = ([], 0)
        for line in lines:
            starts.append(offset)
            offset += len(line)

        def position(line, column):
            return starts[line - 1] + len(lines[line - 1].encode('utf-8')[:column].decode('utf-8'))
        replacements, found = ([], set())
        for node in ast.walk(tree):
            values = []
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                values = [(ast.unparse(target), node.value) for target in targets]
            elif isinstance(node, ast.Call):
                values = [(ast.unparse(node.func) + ':' + str(i), arg) for i, arg in enumerate(node.args)]
            for selector, value in values:
                if selector not in selectors:
                    continue
                constants = [n for n in ast.walk(value) if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch('[0-9a-fA-F]{32}', n.value)]
                if len(constants) != 1:
                    raise ValueError('Private input layout changed: ' + filename + ':' + selector)
                item = constants[0]
                replacements.append((position(item.lineno, item.col_offset), position(item.end_lineno, item.end_col_offset), "os.environ['" + selectors[selector] + "']"))
                found.add(selector)
        if found != set(selectors):
            raise ValueError('Missing private input selector: ' + filename)
        for start, end, replacement in sorted(set(replacements), reverse=True):
            text = text[:start] + replacement + text[end:]
        tree = ast.parse(text)
        imported = any((isinstance(n, ast.Import) and any((a.name == 'os' and a.asname in (None, 'os') for a in n.names)) for n in tree.body))
        if not imported:
            insertion = 0
            for node in tree.body:
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) or (isinstance(node, ast.ImportFrom) and node.module == '__future__'):
                    insertion = node.end_lineno
                else:
                    break
            lines = text.splitlines(keepends=True)
            lines.insert(insertion, 'import os\n')
            text = ''.join(lines)
    tokens = []
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        literal = token.string.lstrip('rRuUbBfF')
        if token.type == tokenize.COMMENT or (token.type == tokenize.STRING and literal.startswith(('"""', "'''"))):
            token = token._replace(string=re.sub('(?<![0-9a-fA-F])[0-9a-fA-F]{32,}(?![0-9a-fA-F])', '<hex>', token.string))
        tokens.append(token)
    return tokenize.untokenize(tokens)

def rd(p):
    with io.open(p, encoding='utf-8', errors='replace', newline='') as f:
        return f.read()

def wr(p, s):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s.replace('\r\n', '\n').replace('\r', '\n'))

def strip_excluded(t):
    """删掉 `<!-- dist:exclude:start -->` … `<!-- dist:exclude:end -->` 之间的内容。"""
    out, skip = ([], False)
    for l in t.split('\n'):
        s = l.strip()
        if s == EXCL_START:
            skip = True
            continue
        if s == EXCL_END:
            skip = False
            continue
        if not skip:
            out.append(l)
    return re.sub('\\n{3,}', '\n\n', '\n'.join(out)).rstrip() + '\n'
RE_STR = re.compile('(?P<pfx>[rf]{0,2})(?P<q>[\'\\"])(?P<full>C:[/\\\\]game\\b(?:[/\\\\](?:[_-]trans|project)(?=[/\\\\]|(?P=q)))?|D:[/\\\\]_trans\\b)(?P<rest>[/\\\\](?:(?!(?P=q))[^\\r\\n])*)?(?P=q)', re.I)
RE_ZRIF = re.compile('([\'\\"`]?)project_profile[^\\s\'\\"`]+([\'\\"`]?)')
RE_BARE = re.compile('((?:C:[/' + re.escape(chr(92)) + ']game|D:[/' + re.escape(chr(92)) + ']_trans)\\b(?:[/' + re.escape(chr(92)) + '][^\\s`\\\'"]*)?)', re.I)
DOC_RULES = [('tools/psvdec_tmp/psvdec-main/', '<psvdec>/'), ('tools/psvdec_tmp/', '<psvdec>/'), ('tools/innoextract/innoextract\\.exe', 'innoextract.exe'), ('(?<![A-Za-z0-9_/])tools/', 'scripts/'), (_ptp_config.value('input_1aeaf85462'), 'references/engines/'), (_ptp_config.value('input_8fb2536048'), '`references/`：'), (_ptp_config.value('input_bf22fffab5'), 'references/engines/index.md'), (_ptp_config.value('input_4bf62346be'), 'references/'), ('`ENGINES-(2|3|solo)\\.md`', '`references/engines/index.md`'), ('`ENGINES\\.md`', '`references/engines/index.md`'), ('(?<=\\.\\./)ENGINES\\.md', 'engines/index.md'), ('`MEMORY\\.md`', '`references/index.md`'), ('(?<![A-Za-z0-9_.\\/])\\.\\./MEMORY\\.md', '../index.md'), ('(?<![A-Za-z0-9_.\\/])MEMORY\\.md', 'index.md'), ('`WORKS\\.md`', '`references/engines/index.md`'), ('`TOOLS\\.md`', '`scripts/index.md`'), ('hactool -k keys\\.txt', _ptp_config.value('credentials_bc28e559ce')), ('_sw/prod\\.keys', _ptp_config.value('credentials_da12a9f1a5')), ('zRIF 取自[^\\n]*games\\.json[^\\n]*', 'zRIF 需自备'), (_ptp_config.value('input_6df5573313'), '<游戏 dump 目录>'), (_ptp_config.value('input_8013fe29c3'), '<成品汇总库>'), ('C:[/' + re.escape('\\') + ']Users[/' + re.escape('\\') + ']project_user[^\\s`\\\'"]*', '<本地路径>'), ('[A-Za-z]:[/' + re.escape('\\') + ']proj[/' + re.escape('\\') + '][^\\s`\\\'"]*', '<開発機>/...'), ('\\bproject_user\\b', '(略)')]

def sanitize(t, is_py=False):

    def str_repl(m):
        rest = (m.group('rest') or '').replace('\\', '/').lstrip('/')
        q, fp = (m.group('q'), 'f' if 'f' in m.group('pfx').lower() else '')
        if not rest:
            return 'VNTRANS_HOME'
        return 'os.path.join(VNTRANS_HOME, %s%s%s%s)' % (fp, q, rest, q)
    t = RE_STR.sub(str_repl, t)
    if is_py:
        t = RE_ZRIF.sub("os.environ.get('ZRIF','')", t)
    else:
        t = RE_ZRIF.sub('<zRIF>', t)
        t = RE_BARE.sub('<工作区>', t)
    for pat, rep in DOC_RULES:
        if is_py and 'MEMORY' in pat:
            continue
        t = re.sub(pat, rep, t)
    if is_py:
        tokens = []
        for token in tokenize.generate_tokens(io.StringIO(t).readline):
            literal = token.string.lstrip('rRuUbBfF')
            if token.type == tokenize.COMMENT or (token.type == tokenize.STRING and literal.startswith(('"""', "'''"))) or (token.type == getattr(tokenize, 'FSTRING_MIDDLE', -1) and '\n' in token.string):
                token = token._replace(string=RE_BARE.sub('<工作区>', token.string))
            tokens.append(token)
        t = tokenize.untokenize(tokens)
    else:
        t = RE_BARE.sub('<工作区>', t)
    return t

def ensure_home(t):
    """用到 VNTRANS_HOME 但没定义时补上。"""
    if 'VNTRANS_HOME' not in t:
        return t
    if re.search('^VNTRANS_HOME\\s*=', t, re.M):
        return t
    lines = t.split('\n')
    for i, l in enumerate(lines):
        if re.match('^import os\\b', l) or re.match('^(import|from)\\b.*\\bos\\b', l):
            lines.insert(i + 1, "VNTRANS_HOME = os.environ.get('VNTRANS_HOME', os.getcwd())")
            return '\n'.join(lines)
    for i, l in enumerate(lines):
        if l.startswith(('import ', 'from ')):
            lines.insert(i + 1, "import os\nVNTRANS_HOME = os.environ.get('VNTRANS_HOME', os.getcwd())")
            return '\n'.join(lines)
    return "import os\nVNTRANS_HOME = os.environ.get('VNTRANS_HOME', os.getcwd())\n" + t

def runtime_files(script_root):
    sys.path.insert(0, TOOLS)
    from gen_script_index import load_manifest
    return load_manifest(script_root)

def build(dry=False, no_clean=False):
    plan = []
    REF = os.path.join(SKILL, 'references')
    if os.path.isdir(REF):
        for dp, dn, fn in os.walk(REF):
            for f in sorted(fn):
                if f.endswith('.md'):
                    s = os.path.join(dp, f)
                    plan.append((s, os.path.join(OUT, 'references', os.path.relpath(s, REF)), 'md'))
    script_root = os.path.join(SKILL, 'scripts')
    for relative, item in runtime_files(script_root).items():
        source = os.path.join(script_root, relative)
        kind = 'py' if relative.endswith('.py') else 'js' if relative.endswith(('.js', '.cjs')) else 'data'
        if not os.path.isfile(source):
            raise ValueError('Missing runtime source: ' + relative)
        plan.append((source, os.path.join(OUT, 'scripts', relative), kind))
    plan.append((os.path.join(script_root, 'manifest.json'), os.path.join(OUT, 'scripts', 'manifest.json'), 'data'))
    for relative in ('index.md', 'works.md', 'by-engine.md', '_lib/index.md'):
        plan.append((os.path.join(script_root, relative), os.path.join(OUT, 'scripts', relative), 'md'))
    plan.append((os.path.join(SKILL, 'SKILL.md'), os.path.join(OUT, 'SKILL.md'), 'skill'))
    for dp, dn, fn in os.walk(SHELL):
        for f in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, f), SHELL).replace('\\', '/')
            if 'docs/release-' in rel:
                continue
            s = os.path.join(dp, f)
            plan.append((s, os.path.join(OUT, rel), 'shell'))
    print('== 构建计划：%d 个文件 ==' % len(plan))
    for src, dst, kind in plan[:0]:
        print('  ', kind, os.path.relpath(dst, OUT))
    if dry:
        from collections import Counter
        print('  按类型:', dict(Counter((k for _, _, k in plan))))
        return 0
    if no_clean:
        print('  --no-clean：跳过清空，就地覆盖（收尾核对文件数）')
    elif os.path.exists(OUT):
        raise FileExistsError('Use a new output directory: ' + OUT)
    os.makedirs(OUT, exist_ok=True)
    stats = {'md': 0, 'py': 0, 'js': 0, 'skill': 0, 'shell': 0, 'data': 0}
    for src, dst, kind in plan:
        if not os.path.isfile(src):
            print('  [缺]', src)
            continue
        t = rd(src)
        if kind in ('md', 'skill'):
            t = strip_excluded(t)
            t = sanitize(t, is_py=False)
        elif kind == 'py':
            t = sanitize(t, is_py=True)
            t = ensure_home(t)
            t = private_inputs(t, os.path.basename(src))
        elif kind in ('data', 'js'):
            t = sanitize(t, is_py=False)
        elif kind == 'shell':
            t = t
        if kind == 'skill':
            t = DIST_FM + t[t.index('\n---', 3) + 4:]
            t += '\n发行版工具：[格式与脚本](scripts/by-engine.md)、[作品专用脚本](scripts/works.md)、[第三方依赖](references/third-party.md)。\n'
        wr(dst, t)
        stats[kind] += 1
    print('  写入:', stats)
    expect = {os.path.normcase(os.path.abspath(d)) for _, d, _ in plan}
    for born in ('index.md', 'by-engine.md', 'works.md', '_lib/index.md'):
        expect.add(os.path.normcase(os.path.abspath(os.path.join(OUT, 'scripts', born))))
    extra = []
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            p2 = os.path.normcase(os.path.abspath(os.path.join(dp, f)))
            if p2 not in expect:
                extra.append(os.path.relpath(os.path.join(dp, f), OUT))
    if extra:
        print('  [多余] %d 个不在计划内的文件：' % len(extra))
        for e in extra[:10]:
            print('     ', e)
        print('  ⇒ 先清掉再重建（否则会打进发行包）')
        return 1
    sys.path.insert(0, TOOLS)
    from gen_script_index import generate as gen_idx
    rows, n_scr, n_orph, size = gen_idx(os.path.join(OUT, 'references', 'engines'), os.path.join(OUT, 'scripts'), os.path.join(OUT, 'scripts', 'by-engine.md'), MEM, os.path.join(HOME, '解析报告'))
    print('  INDEX-BY-ENGINE: 引擎 %d 行 ｜ INDEX-BY-SCRIPT: 关联 %d ／ 未关联 %d（共 %d）｜ 合计 %.1f KB' % (rows, n_scr, n_orph, n_scr + n_orph, size / 1024.0))
    return 0

def verify():
    bad = []
    n_py, n_bad_py = (0, 0)
    for dp, dn, fn in os.walk(os.path.join(OUT, 'scripts')):
        for f in sorted(fn):
            if not f.endswith('.py'):
                continue
            n_py += 1
            p = os.path.join(dp, f)
            try:
                compile(rd(p), p, 'exec')
            except SyntaxError as e:
                n_bad_py += 1
                bad.append(('py', os.path.relpath(p, OUT), 'L%s %s' % (e.lineno, e.msg)))
    script_root = os.path.join(OUT, 'scripts')
    allowed = set(runtime_files(script_root)) | {'manifest.json', 'index.md', 'works.md', 'by-engine.md', '_lib/index.md'}
    actual = {os.path.relpath(os.path.join(dp, f), script_root).replace('\\', '/') for dp, dn, fn in os.walk(script_root) for f in fn}
    if allowed != actual:
        bad.append(('runtime', 'scripts', 'Manifest mismatch: missing %d, extra %d' % (len(allowed - actual), len(actual - allowed))))
    FENCE = re.compile('^\\s*`{3,}')
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            if not f.endswith('.md'):
                continue
            p = os.path.join(dp, f)
            ls = rd(p).split('\n')
            k = sum((1 for l in ls if FENCE.match(l)))
            if k % 2:
                bad.append(('fence', os.path.relpath(p, OUT), '%d 个围栏' % k))
            for i, l in enumerate(ls, 1):
                if l.lstrip().startswith('```'):
                    continue
                if l.count('`') % 2:
                    bad.append(('ticks', os.path.relpath(p, OUT), 'L%d 反引号奇数' % i))
    PATS = [_ptp_config.value('input_54e2a25290'), _ptp_config.value('input_60519b78b6'), _ptp_config.value('input_9588526949'), 'project_user', 'project_profile', 'MEMORY.md']
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            if not f.endswith(('.md', '.py', '.js', '.cjs', '.json', '.txt', '.csv')):
                continue
            p = os.path.join(dp, f)
            t = rd(p)
            rel = os.path.relpath(p, OUT)
            hist = rel.startswith('docs' + os.sep) or os.path.basename(p) == 'CHANGELOG.md'
            for pat in PATS:
                if pat == 'MEMORY.md' and (hist or p.endswith('.py')):
                    continue
                if pat in t:
                    bad.append(('leak', rel, pat))
    EXTERNAL = {'self2elf.py', 'rif2zrif.py', 'zzzrif.py', 'w_hese_dasm.py', 'hunex_hlzs_reference.py', 'pkg2zip', 'psvpfsparser'}
    have_py = {f for dp, dn, fn in os.walk(os.path.join(OUT, 'scripts')) for f in fn if f.endswith('.py')}
    dead = {}
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            if not f.endswith('.md'):
                continue
            p2 = os.path.join(dp, f)
            rel = os.path.relpath(p2, OUT)
            if rel.startswith('docs' + os.sep) or os.path.basename(p2) == 'CHANGELOG.md':
                continue
            body = rd(p2)
            for n in set(re.findall('`([A-Za-z0-9_][\\w\\-]*\\.py)`', body)):
                if n in have_py or n in EXTERNAL or n.startswith('xxx'):
                    continue
                dead.setdefault(n, rel)
    crlf = []
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            if f.endswith(('.md', '.py', '.js', '.cjs', '.json', '.txt', '.csv')):
                p2 = os.path.join(dp, f)
                if b'\r' in open(p2, 'rb').read():
                    crlf.append(os.path.relpath(p2, OUT))
    have_md = set()
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            if f.endswith('.md'):
                have_md.add(f)
    PLACEHOLDER = {'xxx.md', 'X.md', 'a.md', 'b.md', 'R.md', 'A.md', 'YYYY-MM-DD.md', 'MEMORY.md', 'WORKS.md', 'TOOLS.md', 'ENGINES.md', 'CONVENTIONS.md', 'NOTES.md', 'engines.md', 'README.md', 'SKILL.md', 'TOOLS-works.md', 'ENGINES-3.md', '日报.md'}
    dead_md = {}
    for dp, dn, fn in os.walk(OUT):
        for f in fn:
            if not f.endswith('.md'):
                continue
            p2 = os.path.join(dp, f)
            rel = os.path.relpath(p2, OUT)
            if rel.startswith('docs' + os.sep) or f == 'CHANGELOG.md':
                continue
            body = rd(p2)
            for m in set(re.findall('([^\\s`（）()\\[\\]，。、；：/\\\\*\\"\']+\\.md)', body)):
                m = m.lstrip('-')
                if not m or any((c in m for c in '*,"\'<>…')):
                    continue
                if m.endswith(('_解析报告.md', '_解析報告.md', '_メモ.md')):
                    continue
                if m in have_md or m in PLACEHOLDER:
                    continue
                dead_md.setdefault(m, rel)
    print('\n== 校验 ==')
    print('  py 文件 %d，语法错误 %d' % (n_py, n_bad_py))
    if dead_md:
        print('  [提示] 文档点名但包里没有的 .md %d 个（改名/拆册后的残留，或工作区文件）：' % len(dead_md))
        for n, r in sorted(dead_md.items())[:10]:
            print('         %-32s ← %s' % (n, r))
    if crlf:
        bad.append(('crlf', '%d 个文件' % len(crlf), '行尾应为 LF：' + ', '.join(crlf[:5])))
    if dead:
        print('  [提示] 文档点名但包内没有的脚本 %d 个（外部工具请加入 EXTERNAL；其余是死指针）：' % len(dead))
        for n, r in sorted(dead.items())[:10]:
            print('         %-28s ← %s' % (n, r))
    print('  问题总数:', len(bad))
    for k, f, d in bad[:15]:
        print('   [%s] %-44s %s' % (k, f, d))
    return 1 if bad else 0

def pack():
    if os.path.exists(ZIP):
        raise FileExistsError('Use a new archive path: ' + ZIP)
    n = 0
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
        for dp, dn, fn in os.walk(OUT):
            dn[:] = [d for d in dn if d != '__pycache__']
            for f in sorted(fn):
                p = os.path.join(dp, f)
                z.write(p, os.path.relpath(p, DIST))
                n += 1
    print('\nzip: %d files, %d B, sha256 %s' % (n, os.path.getsize(ZIP), hashlib.sha256(open(ZIP, 'rb').read()).hexdigest()[:32]))
    return n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-zip', action='store_true')
    ap.add_argument('--no-clean', action='store_true', help='不清空旧产物，就地覆盖（目录被占用时用；事后核对文件数）')
    a = ap.parse_args()
    rc = build(dry=a.dry_run, no_clean=a.no_clean)
    if a.dry_run or rc:
        return rc
    rc = verify()
    if rc:
        return rc
    if not a.no_zip:
        pack()
    for dp, dn, fn in os.walk(OUT):
        if '__pycache__' in dn:
            shutil.rmtree(os.path.join(dp, '__pycache__'), ignore_errors=True)
    return rc
if __name__ == '__main__':
    sys.exit(main())

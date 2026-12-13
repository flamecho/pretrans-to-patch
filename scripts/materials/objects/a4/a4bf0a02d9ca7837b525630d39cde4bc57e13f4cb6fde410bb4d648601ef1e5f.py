# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract PC Asaki Yumemishi from loaded System-NNN SPT display commands.

Game text is read only from SPT scripts. project.xtx supplies ASCII script
identifiers; no character tables, save data, images, movies or dictionaries
are read. The default #名 value reuses the same work's confirmed 沙耶.
"""
from pathlib import Path
import sys
import argparse, collections, hashlib, json, re
from datetime import date
from _lib.system_nnn import read_script
MESSAGE_OPS = {572653569, 572653570, 572653571}
NONSTORY_LOADED = {'sys', 'asa_backscript', '_catch'}
UNLOADED = {'aya', 'chapter4', 'chapter5', 'kiyome', 'omake', 'omake2', 'special01', 'special02', 'system_voice', 'test', '_selectplace'}
RUBY = re.compile('#［[０-９0-9]+[^］]*］')
CONTROLS = {'#心': '', '#猫': '', '#赤': ''}
TITLE = '[PC-JP]あさき、ゆめみし'

def extract(root, output, audit, report, name):
    spt = root / 'spt'
    order = [x.strip() for x in (spt / 'project.xtx').read_bytes().decode('ascii').splitlines() if x.strip()]
    assert len(order) == len(set(order)), 'Duplicate script loading identifiers'
    scripts = {p.stem: read_script(p) for p in spt.glob('*.spt')}
    assert set(order) <= set(scripts), 'Missing loaded scripts'
    assert set(scripts) - set(order) == UNLOADED, 'Unreviewed script loading version'
    for key in NONSTORY_LOADED:
        assert not scripts[key].messages, f'Unreviewed story content in {key}'
    rows = []
    mapping = []
    pages = []
    pending = []
    stats = []
    counts = collections.Counter()
    excluded = []
    macro_count = 0
    ruby_count = 0
    control_counts = collections.Counter()

    def emit(text, source, kind, **fields):
        assert text and '\r' not in text and ('\n' not in text), source
        rows.append(text)
        mapping.append({'line': len(rows), 'source': source, 'kind': kind, **fields})
        counts[kind] += 1
        return len(rows)

    def flush():
        nonlocal pending
        if len(pending) > 1:
            merged = ''.join((rows[i - 1] for i in pending))
            src = '; '.join((mapping[i - 1]['source'] for i in pending))
            n = emit(merged, src, 'merged')
            pages.append({'segments': pending, 'merged': n, 'source': src})
        pending = []

    def clean(raw, question=False):
        nonlocal ruby_count, macro_count
        if question:
            assert raw.startswith('%#黄'), repr(raw)
            raw = raw[3:]
        ruby_count += len(RUBY.findall(raw))
        macro_count += raw.count('#名')
        text = RUBY.sub('', raw).replace('#名', name)
        for control, replacement in CONTROLS.items():
            control_counts[control] += text.count(control)
            text = text.replace(control, replacement)
        assert '#' not in text, f'Unrecognized script control {raw!r}'
        return text.replace('\r\n\u3000', '').replace('\r\n', '')
    for key in order:
        script = scripts[key]
        first = len(rows) + 1
        message_refs = []
        string_refs = []
        opcounts = collections.Counter()
        nvl_rows = 0
        max_nvl_rows = 0
        for c in script.commands:
            if len(c.words) < 3 or c.words[1] != 1717960710:
                continue
            op = c.words[2]
            opcounts[hex(op)] += 1
            if op in MESSAGE_OPS:
                assert len(c.words) == 6 and c.words[5] == 0, (key, c.offset, c.words)
                r = script.messages[c.words[3]]
                message_refs.append(r.index)
                src = f'spt/{key}.spt: command=0x{c.offset:x}; message={r.index}; text=0x{r.offset:x}'
                if op in {572653569, 572653570}:
                    flush()
                    nvl_rows = 0
                if (key, r.index) in {('kagachi', 524), ('syuichi', 880)}:
                    assert r.text == '■スタッフロール'
                    excluded.append({'source': src, 'reason': 'staff-roll label'})
                    continue
                if not r.text:
                    excluded.append({'source': src, 'reason': 'empty display record'})
                    continue
                raw_lines = r.text.split('\r\n')
                assert all(('\r' not in x and '\n' not in x for x in raw_lines)), src
                assert all((len(x.encode('cp932')) <= 254 for x in raw_lines)), src
                n = emit(clean(r.text), src, 'message', opcode=hex(op), script=key, index=r.index)
                if op != 572653569:
                    if op == 572653571:
                        assert pending, f'Append without a page: {src}'
                    pending.append(n)
                    nvl_rows += len(raw_lines)
                    max_nvl_rows = max(max_nvl_rows, nvl_rows)
                    assert nvl_rows <= 12, f'Full-screen page capacity needs review: {src}'
            elif op == 572653574:
                flush()
                nvl_rows = 0
                n = c.words[3]
                flag = c.words[-1]
                assert n in {2, 3} and flag in {0, 1}, (key, c.offset, c.words)
                assert len(c.words) == n + 8 + flag, (key, c.offset, c.words)
                refs = c.words[4:4 + n + flag]
                for j, i in enumerate(refs):
                    r = script.strings[i]
                    string_refs.append(i)
                    question = bool(flag and j == 0)
                    src = f'spt/{key}.spt: command=0x{c.offset:x}; string={i}; text=0x{r.offset:x}'
                    emit(clean(r.text, question), src, 'question' if question else 'choice', script=key, index=i)
            else:
                assert op in {572653572, 572653573}, f'Unknown display command {op:x}'
        flush()
        assert message_refs == list(range(len(script.messages))), f'Message coverage mismatch: {key}'
        stats.append({'script': key, 'messages': len(message_refs), 'choice_string_references': len(string_refs), 'commands': len(script.commands), 'opcodes': dict(opcounts), 'max_fullscreen_raw_rows': max_nvl_rows, 'first_line': first, 'last_line': len(rows), 'sha256': hashlib.sha256(script.path.read_bytes()).hexdigest()})
    audit.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    summary = {'title': TITLE, 'lines': len(rows), 'bytes': output.stat().st_size, 'counts': dict(counts), 'merged_pages': len(pages), 'default_name': name, 'name_macros': macro_count, 'ruby': ruby_count, 'inline_controls': dict(control_counts), 'loaded_scripts': len(order), 'total_spt_scripts': len(scripts), 'unloaded_scripts': sorted(UNLOADED), 'unloaded_message_records': sum((len(scripts[k].messages) for k in UNLOADED)), 'excluded_display_records': excluded, 'scripts': stats, 'sha256': hashlib.sha256(output.read_bytes()).hexdigest()}
    (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    (audit / 'layout.json').write_text(json.dumps({'pages': pages}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    (audit / 'rows.jsonl').write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in mapping)), encoding='utf-8', newline='\n')
    if report:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(f"""---\n作品: "{TITLE}"\n平台: PC-JP\n引擎: System-NNN / NNNLib\n主角: "伊織 沙耶"\n行数: {len(rows)}\n日期: {date.today().isoformat()}\n---\n\n# {TITLE} 解析报告\n\n- **版式**：双版对照\n- 成品：`<caller-supplied output>{output.name}`，UTF-8 BOM、LF、无空行，{len(rows):,} 行，{output.stat().st_size:,} 字节。\n- 范围：仅游戏 `.spt` 脚本文字；收录本篇、路线及调用的共用剧情、剧情问题和选项。未检查图片、影片、辞典、姓名表或存档文字。\n- 源：`{root.as_posix()}`，对应正在运行的 `asaki.exe` 安装目录。\n\n## 解析与显示\n\n整文件 XOR FF 后使用 `SPTHEADER0` 头；地址及长度均按 32 位 word 读取。\n消息池和杂项池直接读取头部指定地址表，严格 CP932 解码；NUL 后的填充不进入文本。\n完整按指令长度推进，全部 {len(scripts)} 本 SPT 成功解析，没有猜测池起点、裁剪乱码前缀或按日文字符过滤正文。\n\n`project.xtx` 仅读取 ASCII 脚本加载标识，共 {len(order)} 本。\n`66660006 / 22220001..03` 的第一个操作数引用消息池；每本加载脚本的全部消息索引被源命令依次覆盖一次。\n`22220006` 根据条数及末尾 question flag 引用杂项池；有问题和无问题的两种载荷分别读取，选项保留源命令位置。\n日期等杂项串属于标签及跳转表，不因其文字形态另加输出；重复剧情原文按不同源位置保留。\n\n同次点击的 CRLF 排版换行合并；紧随 CRLF 的一个全角缩进空格按源排版移除，其他空格保留。\n正文首行的可见姓名连接台词，匿名札及多人札保留；不使用范围外姓名表。\n`#名` 采用本作既有报告确认的名字“{name}”，只替换姓名宏，原文字面姓名不改。\n`#［Nよみ］` 只去注音、保留基底文字；`#心`、`#猫` 为图标控制，`#赤` 为颜色控制。\n保留纯符号台词和原作异常标点，不补写或润色。\n\n## 页界依据\n\n- 运行游戏已验证序章消息 0 的两行属于同次点击，消息 1、2 各次点击替换旧框；截图仅查看正文裁切。\n- PC 原生分发 `VA 455C89–455CA7` 将三种正文 opcode 交给同一消息读取路径 `4566C0`；读取消息表并推进指令后返回显示等待状态。\n- `VA 436A68`：`22220003` 保持上一窗口模式；`436B10–436B56`：`22220001/02` 清零累计行数与缓冲，`22220003` 跳过清零并追加。\n- 数值显示配置：`nameWindowFlag/nameFlag/autoNameWindowFlag = 1`、`nameLengthMax = 5`、`fullMessageNumber = 12`；未读取其余游戏文字值。\n- 每个点击新增段一行，同页多段后紧接完整合并行；等待及效果命令没有新正文时不输出空行。页映射保存在本作工作目录 `layout.json`。\n\n## 覆盖与排除\n\n- 正文段 {counts['message']:,} 行，选择问题 {counts['question']} 行，选项 {counts['choice']} 行，多段页合并 {len(pages)} 行。\n- 最终行数 = 正文段 + 选择问题 + 选项 + 多段页合并 = {len(rows):,}。\n- 已加载 `sys/asa_backscript/_catch` 没有消息池正文，只有系统、演出及等待调用。\n- {len(UNLOADED)} 本未加载脚本：`{', '.join(sorted(UNLOADED))}`，共 {summary['unloaded_message_records']} 个消息记录。其未进入项目加载表，含未编排草稿、制作指示、桌面系统语音或无正文占位；不将这些资源当作已发布剧情收录。\n- 排除加载脚本内 2 个 `■スタッフロール` 制作署名入口标签，源为 `kagachi:524`、`syuichi:880`；均紧接 staff-roll 调用，不含叙事正文。\n- 未决项：品检待执行；字符与原文异常按来源核对后更新。\n\n## 复现\n\n```powershell\n& '{Path(sys.executable).as_posix()}' -B -X utf8 '{Path(__file__).resolve().as_posix()}' '{root.as_posix()}' '<caller-supplied output>{output.name}' --audit '<caller-work-directory>' --report '<caller-supplied output>{report.name}' --name '{name}'\n& '{Path(sys.executable).as_posix()}' -B -X utf8 '{(Path(__file__).resolve().parent / 'check_text.py').as_posix()}' '<caller-supplied output>{output.name}' --dual --expect-dual --layout-map '<caller-work-directory>/layout.json' --report '<caller-supplied output>{report.name}' --name '{name}'\n```\n\n工具入口位于技能 `scripts/asaki_pc_extract.py`，复用 `_lib/system_nnn.py`。\n源摘要、调用映射、覆盖与页映射由一次结构解析生成；正文没有追加媒体转录。\n""", encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'scripts', 'excluded_display_records'}}, ensure_ascii=False, indent=2))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--audit', type=Path, required=True)
    p.add_argument('--report', type=Path)
    p.add_argument('--name', default='沙耶')
    a = p.parse_args()
    extract(a.root, a.output, a.audit, a.report, a.name)
if __name__ == '__main__':
    main()

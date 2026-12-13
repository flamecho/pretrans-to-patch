# あかやあかしやあやかしの

结构卡 `6bb8a7f8f3d1cc` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| tjs | 性质: 引擎/系统脚本（MainWindow.tjs / Config.tjs 等） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 28 |
| 编码 | 全部 270 个剧情 .ks 均为 cp932 | cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 42 |
| UTF | 按 BOM | UTF-16LE | 尚未独立确定 | 历史静态声明；当前输入未复验 | 42 |
| [p] | 处理器: showPageBreak | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 52 |
| [p] | 含义: 清屏 + 等点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 52 |
| [p] | 边界: 页界（一次点击＝一个文本框） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 52 |
| [l] | 处理器: showLineBreak | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 53 |
| [l] | 含义: 等点击但不清屏 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 53 |
| [l] | 边界: 段界（框内再一次点击 ; B 类） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 53 |
| [r] | 处理器: 改行 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 54 |
| [r] | 含义: 行满自动翻页，无点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 54 |
| [r] | 边界: 非边界（排版换行 ; 合并） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 54 |
| [er]/[ct]/[cm] | 处理器: clearMessageLayers | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 55 |
| [er]/[ct]/[cm] | 含义: 清屏 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 55 |
| @resetmsg 宏 | 处理器: 全消息层初始化・非表示 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 56 |
| @resetmsg 宏 | 含义: 清屏 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 56 |
| @endmessage 宏 | 处理器: 体=[p][r][cm] | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 57 |
| @endmessage 宏 | 含义: 页界 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 57 |
| [link …]文本[endlink] | 处理器: 选项 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| [link …]文本[endlink] | 含义: 选项文本（内联） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| 修订后口径（references/S6-lines-dual.md，2026-11-08） | 双版只来自一页 ≥2 次点击（L0 点击等待码） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 66 |
| ④ 段行／整页行紧贴（§3） | 同页先列各次点击段行、紧接整页行，中间无空行/其他行 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 88 |
| ⑤ 屏内多句用户口径（§2.5）不适用 | 本作已有 [l] 引擎点击码，不依赖括号不对称判段界 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; 报告给出显示/等待用途；须匹配当前处理函数 | 89 |
| 名字由 scenario/macro_charaName.ks 的 @【X】 宏上屏 | 体为 [eval exp=%name / f.name='X'] … [nowait] 【[emb exp=f.name]】[endnowait] …，即把 【X】 写进 message0 正文框第一行，非独立名字窗 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 96 |
| macro_charaName.ks | 由】 6,357 次框内名 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 100 |
| 相邻重复 65 处 | 【X】………………… 跨页（不同 @endmessage 块），游戏刻意名字＋长省略号多次点击，非解析重复（已逐页核验） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 145 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Keep display blocks, added text segments and wait/clear events separate; derive reading merges from the matched handlers and preserve native boundaries. Evidence line(s): 163.

## 已记录的结构观察

资源标识：

- `data.xp3` — 来源提及，尚未分类; 来源行 16.
- `**data.xp3` — 来源提及，尚未分类; 来源行 18.
- `macro_charaName.ks` — display, names; 来源行 96, 100, 117.
- `cocco_room.ks` — 来源提及，尚未分类; 来源行 106, 107.
- `momiji_room.ks` — 来源提及，尚未分类; 来源行 106, 107.
- `bg_test.ks` — coverage, verification; 来源行 113.
- `tachie_test.ks` — coverage, verification; 来源行 113.
- `map_test.ks` — coverage, verification; 来源行 113.
- `config.ks` — coverage; 来源行 114.
- `config2.ks` — coverage; 来源行 114.
- `save_load.ks` — coverage; 来源行 115.
- `characters.ks` — 来源提及，尚未分类; 来源行 116.
- `cg_list.ks` — 来源提及，尚未分类; 来源行 116.
- `cg_list02.ks` — 来源提及，尚未分类; 来源行 116.
- `macro.ks` — 来源提及，尚未分类; 来源行 117.
- `set_bg.ks` — coverage, structure; 来源行 118.
- `setmap.ks` — coverage, structure; 来源行 118.
- `setparam.ks` — coverage, structure; 来源行 118.
- `setcolor.ks` — coverage, structure; 来源行 118.
- `rclick.ks` — coverage, structure; 来源行 118.
- `rclick_tjs.ks` — coverage, structure; 来源行 118.
- `kobetsu.ks` — 来源提及，尚未分类; 来源行 119, 128.
- `kobetsu02-06.ks` — 来源提及，尚未分类; 来源行 119.
- `hitobito_prof.ks` — 来源提及，尚未分类; 来源行 119.
- `first.ks` — 来源提及，尚未分类; 来源行 120.
- `title_list.ks` — 来源提及，尚未分类; 来源行 120.
- `ending_list.ks` — 来源提及，尚未分类; 来源行 120.
- `staff_*.ks` — 来源提及，尚未分类; 来源行 120.
- `s0-*-map.ks` — 来源提及，尚未分类; 来源行 120.
- `E_saga3_31c.ks` — 来源提及，尚未分类; 来源行 128.

报告中记载的工具文件名：

- `check_text.py` — verification; 来源行 9.
- `ks_kag_text.py` — display; 来源行 70.

格式与编码词元：

- `XP3` — display, input; 来源行 5, 16, 18, 35.
- `UTF-8` — 来源提及，尚未分类; 来源行 8, 155.
- `NUL` — structure; 来源行 42.
- `CP932` — structure; 来源行 42.
- `UTF-16LE` — structure; 来源行 42.

语法控制线索：

- `@resetmsg` — display; 来源行 56.
- `@endmessage` — coverage, display; 来源行 57, 85, 145.
- `@messagelay` — coverage, display; 来源行 85.
- `@title` — coverage; 来源行 114.
- `@laycount` — coverage; 来源行 114.
- `@layer` — coverage; 来源行 114.
- `@macro` — 来源提及，尚未分类; 来源行 117.
- `@jump` — 来源提及，尚未分类; 来源行 120.
- `@call` — 来源提及，尚未分类; 来源行 120.
- `@if` — 来源提及，尚未分类; 来源行 128.

自动归一的关系候选：

- text-encoding: `cp932`；来源行 42; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-16LE`；来源行 42; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=24, display=23, failure=1, input=6, names=5, structure=4, verification=5.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | 吉里吉里 / KiriKiri | 报告声明 | `section-1` / 5 |
| 剧情子系统 | KAG | 报告声明 | `section-1` / 5 |
| 容器 | XP3 | 报告声明 | `section-1` / 5 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-0c6b6c0b4f7a8cb6-dd2beb6a` | `ks_kag_text.py` | 参数：dir, out, --mode, --only, --macros, --order, --exclude, --macro-text |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[kirikiri-kag.md](../../formats/kirikiri-kag.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。


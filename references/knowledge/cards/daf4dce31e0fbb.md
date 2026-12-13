# Scratch

结构卡 `daf4dce31e0fbb` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 版式 | 双版对照（一框多次点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 5 |
| 53 本 .ks 逐本打开 | 41 本提取、2 本回想载体、10 本 script/ 系统脚本（标题菜单/宏/存档/插件 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 34 |
| .ttc | others/HGRSGU.TTC 字体 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 37 |
| SFX | RAR5，头 offset 298,496 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 386 |
| [l] | 引擎行为（文件:行）: MainWindow.tjs:9507 ; showLineBreak()（8071）：行クリック待ち，只放行待符，不清屏 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 397 |
| [l] | 提取语义: 段边界（一次点击） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 397 |
| [p] | 引擎行为（文件:行）: MainWindow.tjs:9519 ; historyLayer.reline() ＋ showPageBreak()（8165）：ページクリック待ち，不清屏（与 REstart 版不同，勿套用） | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 398 |
| [p] | 提取语义: 段边界，不是框边界 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 398 |
| [waitclick] | 引擎行为（文件:行）: MainWindow.tjs:9905 ; waitClick()：等点击，不清屏 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 399 |
| [waitclick] | 提取语义: 段边界 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 399 |
| [er] | 提取语义: 框（页）边界 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 400 |
| [cm] | 提取语义: 框（页）边界 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 401 |
| [ct] | 提取语义: 框（页）边界 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 402 |
| [pc] | 引擎行为（文件:行）: macro.ks:303 自定义宏 ＝ [label][cm]（[label] 无 handler，KAG 忽略）；macro.ks:297 注释 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 403 |
| [pc] | 提取语义: 框（页）边界 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 403 |
| [r] | 引擎行为（文件:行）: MainWindow.tjs:9265 processReturn() 框内换行（本作 0 处） | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 404 |
| [r] | 提取语义: 并入同行 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 404 |
| [s] | 提取语义: 不作边界 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 405 |
| 物理换行 | 提取语义: 脚本换行＝框内换行 ; 一律并入同行（不拆） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 406 |
| clear2 | 引擎行为（文件:行）: 仅 showPageBreakAndClear()（MainWindow.tjs:8241 起，8257–8301 调 current.clear2()）＝自动溢出换页 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 407 |
| clear2 | 提取语义: 容量判据；只用于解释，不用于切分 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 407 |
| mes_*（5 个） | 引擎行为（文件:行）: macro.ks:427–487：[font …][nowait]【名】[endnowait] 写进 message0 正文框，无独立名字窗 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 408 |
| mes_*（5 个） | 提取语义: 名札保留，接在同行台词前（品检 --inline-name） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 408 |
| [link2]/[endlink2] | 引擎行为（文件:行）: macro.ks:321/337 ＝ [link *]…[endlink]，选项文字上屏 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 409 |
| [link2]/[endlink2] | 提取语义: 叙事选项，一行一条 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 409 |
| [link target=*…] | 提取语义: 选项（不是菜单导航） | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 410 |
| label\ / 表示名 | 引擎行为（文件:行）:  /  后的显示名不进消息层（存档页标签用） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 411 |
| label\ / 表示名 | 提取语义: 整段剥离 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 411 |
| 一次点击多框 | 0（点击只打点等待，不触发 clear | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 417 |
| 用户第三条件 | 含的行 4 行（2 页跨点击开引号：L21/22、L808/809） | 4 行 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 418 |
| 段行只计非空段 | 点击后无文字的空段不产生行，另有段由清框/选项前收尾而无点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 470 |
| 双版结构 | check_text 启发式检出 326 条合并行 | 326 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 477 |
| A | 4 ＝ 2 页跨点击开/闭引号（L21/L808 只开、L22/L809 只闭，段行预期） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 479 |
| C | 6 为合并行内同框（源内两段之间无清框，L0 同框），保留 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 479 |
| 全文本已提取 | 正文 1,184 段（含 344 处同框多点击的合并对照）＋选项 51，合计 1,579 行 | 1,579 行 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 522 |
| 断框判据全部取自 MainWindow.tjs／Config.tjs／macro.ks（L0） | p 在本作不清屏，框只由 er/cm/ct/pc 收尾，故所有合并行按构造同框 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; 报告给出显示/等待用途；须匹配当前处理函数 | 522 |

## 已记录的结构观察

资源标识：

- `scratch.exe` — structure, verification; 来源行 20, 23, 387, 508.
- `data.xp3` — structure, verification; 来源行 20, 27, 387, 508.
- `Setup.exe` — 来源提及，尚未分类; 来源行 22.
- `SETUP.EXE` — 来源提及，尚未分类; 来源行 24.
- `undo.ks` — coverage, input; 来源行 33, 327, 460, 492, 493.
- `album1.ks` — coverage, input; 来源行 33, 286, 493.
- `album2.ks` — coverage, input; 来源行 33, 287, 493.
- `krmovie.dll` — display, fonts; 来源行 37, 261.
- `wuvorbis.dll` — display, fonts; 来源行 37, 380.
- `card.ks` — 来源提及，尚未分类; 来源行 288, 432.
- `card_hit_mako.ks` — coverage; 来源行 289, 436, 498.
- `card_hit_shin.ks` — 来源提及，尚未分类; 来源行 290, 434.
- `card_hit_shuri.ks` — 来源提及，尚未分类; 来源行 291, 435.
- `card_hit_yosi.ks` — 来源提及，尚未分类; 来源行 292, 433.
- `card_mako01.ks` — 来源提及，尚未分类; 来源行 293, 455.
- `card_mako02.ks` — 来源提及，尚未分类; 来源行 294, 456.
- `card_mako03.ks` — 来源提及，尚未分类; 来源行 295, 457.
- `card_mako_easy.ks` — 来源提及，尚未分类; 来源行 296, 458.
- `card_mako_muzu.ks` — 来源提及，尚未分类; 来源行 297, 459.
- `card_shin01.ks` — 来源提及，尚未分类; 来源行 298, 443.
- `card_shin02.ks` — 来源提及，尚未分类; 来源行 299, 444.
- `card_shin03.ks` — 来源提及，尚未分类; 来源行 300, 445.
- `card_shin_easy.ks` — 来源提及，尚未分类; 来源行 301, 446.
- `card_shin_muzu.ks` — 来源提及，尚未分类; 来源行 302, 448.
- `card_shin_normal.ks` — 来源提及，尚未分类; 来源行 303, 447.
- `card_shuri01.ks` — 来源提及，尚未分类; 来源行 304, 449.
- `card_shuri02.ks` — 来源提及，尚未分类; 来源行 305, 450.
- `card_shuri03.ks` — 来源提及，尚未分类; 来源行 306, 451.
- `card_shuri_easy.ks` — 来源提及，尚未分类; 来源行 307, 452.
- `card_shuri_muzu.ks` — 来源提及，尚未分类; 来源行 308, 454.
- `card_shuri_normal.ks` — 来源提及，尚未分类; 来源行 309, 453.
- `card_yosi.ks` — coverage, failure; 来源行 310, 462, 497.
- `card_yosi0.ks` — coverage, failure; 来源行 311, 464, 497.
- `card_yosi01.ks` — 来源提及，尚未分类; 来源行 312, 437.
- `card_yosi02.ks` — 来源提及，尚未分类; 来源行 313, 438.
- `card_yosi03.ks` — 来源提及，尚未分类; 来源行 314, 439.
- `card_yosi2.ks` — coverage, failure; 来源行 315, 463, 497.
- `card_yosi_easy.ks` — 来源提及，尚未分类; 来源行 316, 440.
- `card_yosi_muzu.ks` — 来源提及，尚未分类; 来源行 317, 442.
- `card_yosi_normal.ks` — 来源提及，尚未分类; 来源行 318, 441.
- `card_yosi_old.ks` — coverage, failure; 来源行 319, 465, 497.
- `ending.ks` — 来源提及，尚未分类; 来源行 320, 431.
- `main.ks` — 来源提及，尚未分类; 来源行 321, 425.
- `main0.ks` — coverage, display, failure, verification; 来源行 322, 461, 478, 497.
- `main2.ks` — 来源提及，尚未分类; 来源行 323, 426.
- `mako.ks` — 来源提及，尚未分类; 来源行 324, 430.
- `shin.ks` — 来源提及，尚未分类; 来源行 325, 428.
- `shuri.ks` — 来源提及，尚未分类; 来源行 326, 429.
- `yosi.ks` — coverage, display, verification; 来源行 328, 427, 478.
- `about.ks` — coverage; 来源行 329.
- `autoInsertLabel.ks` — coverage; 来源行 330.
- `bgmmidi.ks` — coverage; 来源行 331.
- `first.ks` — coverage, failure; 来源行 332, 497.
- `gvolume.ks` — coverage; 来源行 333.
- `load.ks` — coverage; 来源行 334.
- `macro.ks` — coverage, display, input, names, verification; 来源行 335, 393, 403, 408, 409, 522.
- `sysbtn.ks` — coverage; 来源行 336.
- `sysbtn2.ks` — coverage; 来源行 337.
- `systembutton3.ks` — coverage; 来源行 338.
- `card_hit_*.ks` — coverage; 来源行 410.
- `card_mako_normal.ks` — coverage; 来源行 498.

报告中记载的工具文件名：

- `check_text.py` — names, verification; 来源行 475, 515.
- `scratch_extract.py` — 来源提及，尚未分类; 来源行 513.

格式与编码词元：

- `UTF-8` — verification; 来源行 4.
- `CP932` — 来源提及，尚未分类; 来源行 8.
- `XP3` — coverage, display, input, structure, verification; 来源行 13, 20, 27, 387, 388, 508, 510, 522.
- `PE` — structure, verification; 来源行 20, 387.
- `zlib` — structure; 来源行 388.

语法控制线索：

- `\r` — structure, verification; 来源行 387.
- `\n` — structure, verification; 来源行 387.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 4; 须与当前源资源及处理函数核对。
- text-encoding: `cp932`；来源行 389; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=54, display=34, failure=2, fonts=168, input=231, names=4, structure=5, verification=14.

历史能力标签： reading-export-reported, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | 吉里吉里 / KiriKiri | 报告声明 | `section-1` / 6 |
| 剧情子系统 | KAG | 报告声明 | `section-1` / 6 |
| 容器 | XP3 | 报告声明 | `section-384` / 387 |
| 剧情子系统 | KAG | 报告声明 | `table-row-403` / 403 |
| 剧情子系统 | KAG | 报告声明 | `table-row-406` / 406 |
| 容器 | XP3 | 结构段提及 | `section-502` / 508 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `MainWindow.tjs` | 字段关系 | 9905 → waitClick()：等点击 | 399 |
| `MainWindow.tjs` | 字段关系 | 9265 processReturn() 框内换行（本作 0 处） | 404 |
| `macro.ks` | 字段关系 | 427–487：[font …][nowait]【名】[endnowait] 写进 message0 正文框 | 408 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-0a6165fab1b7df8c-f70ce921` | `scratch_extract.py` | 参数：--dir, --out |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[kirikiri-kag.md](../../formats/kirikiri-kag.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。


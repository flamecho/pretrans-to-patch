# KiriKiri/KAG 与移植 KS 消费者

KiriKiri 是运行时，KAG 是剧情系统，XP3 是容器，KS/TJS 是资源或脚本载体。主机游戏的 MESSAGE/SELECT/PRINT 标签与 KAG 相似，并不证明它运行 KiriKiri。先按本册前三节确认真正的 KiriKiri/KAG；后半的 QPK/CPK/KS 路线是**独立移植消费者**，仅共用保留源语法、点击和字体验证的方法。

## キンツキヨタケ

根说明指定 yotake-S，FW 为停更旧版。先读说明，再按 XP3 清单只取脚本。空首块须继续读下一索引，音频共享区段与文本校验分开记录。分别核对 AL/END.ks 的 43 项写入、九项解锁条件和 AL/kai.ks 奖励。

CP932 脚本中，名前、白名前 缺 n 时显示？？？。区分ロッテ正文插值、ロッテ2 名札、名前枠到ウィン手写名札及 Battle.ks 独立宏。心の声隐藏姓名。ED/ep 经 p 翻页，nl 经 l 再 r，待ち只计时。页内只在首段加名，页末补对应闭引号。↑ENDタイトル↑ 自带 l 和清屏。定时标题单列。caption 与 link 逐项保留，排除历史摘要和选后复述。战斗数值分清赋值和显示。

检查 image/trans 属性引号残缺导致的标签泄漏。仅对已确认版本中独占一行的异常指令和已核实的孤立残片作例外。用[读取器](../../scripts/extraction/kintsuki_kag.py)的 `--self-test` 验证合成片段。归档采用相对成员名，冻结后按映射流式核验摘要。临时候选与资源集中在一个专用根，回收前核对整树，含顶层一并回收。

## 已核原报告提供的关键反例

《Day's Eye》实际 MainWindow 与宏定义说明 `[l]` 等待但不清屏，`[np]` 宏包含等待与清屏。《THE FOOL》中的裸 `[p]` 则只等待，真正页界在 `plcw` 宏内的 `[er]`；两个作品不能共用按标签名字写死的页界表。

《胡蝶蘭》进一步证明自动清屏还依赖字体、窗口宽高、缩进、边距和已继承状态。拼错的 `maringt` 被引擎忽略，导致相同源段在不同调用路线有不同页界；应保留调用栈/布局状态变体，而不是把原稿“修正”为统一页数。无新增正文的等待不产生空段。


### 赤ずきんと迷いの森（PC 1.01，KAGEX TXT）

先查本机 GARbro 的已登记标题和 `Formats.dat`，包括英文转写 `Akazukin to Mayoi no Mori`。核对本体与补丁插件差异，使用匹配的初始化语义。直接把控制块当原始整数表时仅 26/453 项通过，个别可读样本会误导判断。按成员核对解码长度和 Adler-32，覆盖 `.func` 后为 475/475。按包名和完整逻辑路径保存身份，按运行时查找顺序确认同名覆盖。`.txt` 也有立绘表和调试模板，以 `!scnlist.txt` 对剧情集合做双向核对，查 `.func` 的附赠章节入口和图片底图。

仅对已证 `initscene` 设置 free、craftername、erafterpage 的脚本使用下列规则。核对 MainWindow 的 parseP、showPageBreak 和手动 wait。名札后换行忽略，正文续行补 r，首个非命令空行翻页。`@次` 是跳转，跟踪目标空行，防止把另一条路线的名札并过来。保留分支切断与等待两种不同证据。`選択追加` 取 text，空 select 不生成文字。`【角色/显示名】` 右侧全空白时隐藏。逐次展开姓名宏，保留同行重复，字号标签可能位于行首、行中或单独一行。

[free 方言投影工具](../../scripts/extraction/kagex_free.py) 使用 Python 3.10+ 标准库。`python -B -X utf8 kagex_free.py scene.txt --config kagex_free.example.json` 输出 JSONL 到标准输出。输入为已解码的单场景，配置见[模板](../../scripts/extraction/kagex_free.example.json)，[合成测试](../../scripts/extraction/test_kagex_free.py) 可直接运行。工具只处理本例的正文子集，需另存原生控制流并核对跳转，不模拟自动溢页。遇新宏先核实显示消费者。

### Love chase

先核对完整包名和后缀，给并行任务传已验证的路径。7z 使用 `l -slt -sccUTF-8` 并按 UTF-8 读输出。日文控制台乱码时先检查解码。外层附赠目录也要盘点。本版 HTML 01 的两个链接是剧情选择，02–06 与 07–08 分流。用正文和链接目标区别导航，模板缺结束标签时不要依赖闭合的 td。

[XP3 读取器](../../scripts/extraction/xp3_audit_extract.py) 使用 Python 3.10+ 标准库。`python -B xp3_audit_extract.py INPUT.xp3 --work EMPTY_DIR` 需要已建的独立空目录。本版 0x17 的 0x80 空索引后有八字节指针，0x28 开始存成员。逐块保护索引及后继指针，不能把首块之后一律判为索引。清单含所有成员，校验和仅承诺已读成员。合成样例见[索引测试](../../scripts/extraction/test_xp3_ranges.py)。归档清单用包内逻辑路径，临时读取器适配并入稳定入口后再整根回收。

CP932 的 LC.ks 中 br 展开为 p、label、cm，r 仅排版，hr 记履历。先识别标签行，标题文本中的 br 不执行。单段页只出一次。姓名来自宏或跨行的 font、delay、r 序列，立绘宏不冠名。同一点击内新发言另起行，映射关联原点击，不据此派生拼接行。缺右引号按原样留痕。END8 没有可执行的同名标签，按状态写入、图片调用和路线核对。

### Triangle PC / XP3 + HTML 特典

本案例限定 `[PC-JP]トライアングル - Triangle` 已核版本。其 XP3 成员先按 segm 解压并拼接，再以各成员存储 ADLR32 的低字节逐字节 XOR，随后验证 ADLR32；347/347 成员核验通过。只有当前索引、成员样本和校验均证实这一顺序时，才给[XP3读取器](../../scripts/extraction/xp3_audit_extract.py)显式传 `--adlr-low-byte-xor`。此选项默认关闭，不能作为 ADLR 失败后的自动回退，也不能推广至其他 KiriKiri 作品。

本版 13 个 `scene_01.ks`–`scene_13.ks` 的 `@pcm` 宏展开为 `[p][label][cm]`，每处是翻页边界；累积同页物理行，不凭物理换行切行。名札宏后缀 `2` 涉及履历隐藏/恢复，不能据后缀直接判定新说话人；结合该等待段是否开启新引号区分新发言、续句、旁白与心声。选项取 `@select_on/off` 组中的 `@ch text`，保留链接目标；结局标题取 `@end_on storage`。此版本核得 4,137 页、43 组/102 个选项、14 个结局。

随包的 7 篇 HTML 特典按章节另列。模板可能缺少 `</td>`；先确认对应表格结构，再在表格结束或导航链接处截断正文，按 `<br>` 分行并清除注释/标签；不可要求错误模板必须补齐闭合标签。此版本特典为 248 行、5,105 字，索引与制作名单不计为故事。

### 風の殺意

本作 PC 版用 [wind_disc.py](../../scripts/extraction/wind_disc.py) 读取 MODE2 的 Joliet 清单，每扇区 2352 字节，从 24 取 2048。按 LBA 定位 `/setup` 的 data.xp3 和 patch.xp3，跳过 RitzDEMO。分别为 [XP3 检查器](../../scripts/extraction/xp3_audit_extract.py) 建立独立空目录，比较覆盖成员。本版补丁只改 option.ks 音量。脚本用 [wind_export.py](../../scripts/extraction/wind_export.py)，两项新工具依赖 Python 3.10+ 标准库，输入哈希不符即停止。下列参数模板省略输出时仅核验两个新工具的输入。由原包主名显式传入输出路径，勿依赖解包遗留空目录。

```text
python -B scripts/extraction/wind_disc.py wind.mdf --inventory files.json
python -B scripts/extraction/wind_export.py scenario/text.ks --out reading.txt --map rows.jsonl
```

复核样例可用 `[n]【甲】[cv fn=test]` 接下一行 `「例」[next2]`，应只得 `甲「例」`。本版 next 和 next2 经 p 等待、cm 清框。r 与 cv 中的换行留在同一点击，名札只在发言起点去框紧接。保留独白和朗读说明，裸名札也要检查。mono 追到 tf.mono 赋值与 emb 消费。先排除注释与标签标题，再逐标签计数，`[q][t]` 也要开启选项组。44 组中 41 组同行，整行等值判断会漏组。核对 119 个选项、28 条 mono、2366 处名札和 4443 行。无等待的跳转残字先查目标清页，原文缺引号不推断续句。上述固定行号与宏行为仅适用于此版本，未实机核验自动溢出分页。

### ツキガミ

Windows 版安装清单 1.00.000，KiriKiri 2 core 2.29.2007.113。仅对已核对的 `data.xp3` 使用此阅读策略。先从 ISO 的 `program files/lovedelivery/tsukigami` 取得资源，再用 Python 3.10+ 标准库运行[容器检查器](../../scripts/extraction/xp3_audit_extract.py)和[本作阅读器](../../scripts/extraction/tsukigami_reading.py)。`WORK` 为已建的独立空目录。

```text
python -B scripts/extraction/xp3_audit_extract.py data.xp3 --work WORK
python -B scripts/extraction/tsukigami_reading.py WORK --output reading.txt
```

前者检查独立 XP3 的索引、范围和所选成员的解压长度及 Adler-32，输出 `xp3_inventory.json` 与 `xp3_text_verified/`。后者核对清单内源包摘要和各文本成员摘要，按 `sysscn/title.ks` 的 `*gamestart` 从 `scenario/sa1.ks` 沿字面 `jump/call/seladd` 深度优先，收录分支并集，每成员一次。排除已核实的素材测试 `shaikei.ks`、`stachie.ks`。入口缺失、静态分支未覆盖、资源摘要不匹配或输出冲突时停止。核对 49 个剧情成员和 29 组 65 条选项，单版共 8,996 行，逐行检查 `_records.jsonl`，并保留 `_route_audit.json` 和 `_summary.json`。

`sysscn/macro.ks` 的 `initscene` 使用 `linemode=page`。本版 `MainWindow.tjs` 中 `[l]` 调用 `showLineBreak`，通常等待且不清页，`canIgnoreL()`、自动和跳过设置会改变行为。`[r]` 执行换行，`[p]` 是页等待。阅读稿按指定的整页模式合并页内 `[l]` 分段，保留原字节，`click_segment` 仅为投影序号。不能以该输出推断运行时无等待。`world.ks` 和 `Override.tjs` 的显示名在 `【内部名/显示名】` 中取斜线后部分，首段仅冠名一次，阅读稿去掉名札括号。验证同页三次 `[l]`、真实页界和下一条旁白。未证明 `[i]` 的具体用途、实际运行、其他版本或写回。

## XP3 容器

XP3 可为独立文件或 PE 附加区。内嵌归档先确定 XP3 起点，并区分绝对偏移与相对归档偏移。
索引头随版本变化，按标志及长度解出原始或 zlib 索引，不能把所有版本当作裸 zlib。
索引由 `File` 块及 `info/segm/adlr` 子块组成；info 名称为 UTF-16LE，常见 segm 项为 28 字节，包含标志及 u64 偏移、存储长度和原始长度。
文件可跨多个段；分别还原后按段序拼接，验证长度与来源范围。
更新归档按运行时覆盖顺序处理，同名成员不并存输出。
分层补丁可能把成员路径压平。只在补丁 basename 对应唯一底层成员、且由索引/引用或版本信息佐证时恢复逻辑路径；遇到重名即停止该映射并保留歧义，不能用最后文件名猜覆盖关系。
索引和所读取压缩段须核对 zlib 流结束、精确输入消费及输出长度；不能只用解压成功作闭合证明。

有些版本的有效文本成员带 `FE FE <mode> FF FE` 头。只有当前构建已证明 mode、变换范围和读取器时才执行对应变换；本机确认过的 mode 1 是 UTF-16LE 码元的位对交换。它不是所有 FEFE 文件或所有 KiriKiri 作品的通用解码规则。`TJS21` 编译成员保持字节码分类，不能当 UTF-16 脚本解码。
某些保护告示条目有意让 info 与 segm 长度不符。只在名称、字段和用途均确认时独立归类，不能给普通资源放宽同一检查。

## 过滤与编码

内容过滤可为整文件、分段 XOR 或插件自定义变换。压缩顺序、过滤范围及键来源由匹配索引和插件读取确认。
索引明文不证明成员明文；压缩长度相等也不证明字段无误。
脚本可混用 CP932、UTF-8 和 UTF-16LE，按 BOM、字段与实际读取器区分。
相邻作品的过滤方案仅是候选。自解码插件的种子、位排列、段边界与生成函数须来自当前二进制；若用 CPU 仿真，限制代码地址和指令数，拒绝未证实导入，最后以全部目标成员的长度及原生校验验证，不把初始化整个 DLL 当作解包步骤。

## KAG 扫描与宏

扫描 `[tag ...]`、`@tag`、标签、转义、引号及参数内括号，不以第一个 `]` 或简单正则截断属性。标签名中的单引号不自动开启属性字符串；仅在属性赋值后按成对引号解析。遇到含单引号的标签仍需回到同名宏或引擎处理器确认其显示语义，不能因词法可解析就默认它是普通可见文本。
支持 `@macro/@endmacro` 与 `[macro]/[endmacro]`，按参数、条件和执行顺序展开。
宏、`emb`、ruby 基底和标签属性都可能直接显示文字，不能仅删除标签后取裸行。
从 MainWindow 的 tag 分发表、MessageLayer、Config 和项目宏确定语义；同名宏不跨项目继承定义。
标签保持原始大小写，命令名的归一化规则不能套到标签目标。显式 storage/target、条件跳转和选择后的合流共同决定顺序；不能仅按文件名排列跨文件插入。

## 显示状态

| 状态或命令 | 判据 |
|---|---|
| `r`、物理换行、ignoreCR | 区分排版与脚本换行 |
| `l/p` | 等待和追加；是否清屏由具体 handler 确定 |
| `er/cm/ct`、clear2 | 核对清理的窗口与重置状态 |
| position、frame、current | 跟踪活动字层、最终矩形和前后台状态 |
| link/endlink、按钮宏 | 按显示调用收取选择文字 |

可忽略等待的配置须核对初始值；菜单是否可见不决定默认点击行为。
容量分页使用最终 frame、字形前进量、边距、行距、缩进及禁则，不以字数或引号平衡推断。
名札来自可见字层或宏状态；清页后是否保留姓名沿重置路径确认。
`linemode=free` 的变体可能以首次真正空物理行翻页，而连续文本行只软换行；命令行和仅姓名行的 EOL 可能被忽略。沿匹配版 parseCh/parseR/parseP、crAfterName 和 afterpage 确认，不把标签或任意命令自动当页界。
东京陰阳师 Windows PC 1.0/rev 1180 是一个已验证实例：`scenario/macro.ks` 启用 `linemode=free`；其 `MainWindow.parseR` 在连续非空脚本行间折行，在正文后的首个空物理行生成 `p`，命令行和名札换行另行处理。仅当该游戏的引擎消费方、宏和配置均匹配时使用这一例证，不以此推断实玩路线。
东京陰阳师 Windows PC 版的证据补充了这一判据：`scenario/macro.ks` 启用 `linemode=free`；其对应 `MainWindow.parseR` 在非空脚本行之间折行，正文后的第一个空物理行生成 `p`，命令行和名札内部换行另行处理。仅当消费者、宏和模式与本作品匹配时才适用；不能据此把每段空行都解释成独立页面，也不能把静态阅读顺序说成实玩路线。
`【内部名/显示名】` 的可见结果沿 dispname、别名和项目 onDrawName 回调确认。有的回调将姓名直接写入消息层；隐藏的内部名不能替代显式显示名，也不能由日志出现推断画面可见。
玩家可编辑姓名等动态值须分别追踪字节码标记、显示名回调、名称输入变量与默认初始化路径。阅读视图保留可识别的动态标记，除非已证其默认值且本次范围明确要求展开；不能把某一存档的姓名写成所有用户的固定值。

## 分支与回想投影

阅读稿列全分支时，先保存原生边和条件，再选择明确的串行阅读策略。无环图可按源位置发现分支并用拓扑顺序延后共同后续；有循环时须处理循环语义，不能忽略回边后声称顺序已证。结构可达性不等于条件组合可满足性。

回想不能整目录排除，也不能按最终文本集合去重。场景和序列对齐只用于提出候选，排除仍须对照未归一化源字段、姓名、原生页和语音／分支上下文。保留语音差异等元数据；文字相同不证明所有 原生 identity 相同。
回想可能合并两个原页，或用叙述替代互动选项；逐项说明这种投影关系。实际增删字或专用叙述保留为独立源字段，放在对应主段后；替代选项的回答句放在完整选项组之后、回应之前，避免出现在问题之前。最终顺序与文本均重新回源验证。
对登记了 `insert_after` 的异文，独立检查最终阅读映射中异文行紧跟指定主线页；只核对映射元数据不足以证明交付顺序正确。
若回想以一个较短点击重现主线页内的文字片段，候选匹配不足以排除。需将回想 CP932 字段串与主线页按显示顺序串接的原字段作精确子串核验，保留片段偏移、两端摘要、页/名札/语音信息及序列上下文；仅在该文本已经完整出现在所选阅读主线页中时，才可将该回想点击标为重复投影。若片段带来新字段、名札、语音或次序，按专用记录保留。
多个菜单路线需一次求所有入口的可达节点并形成并集，再做有序阅读投影。共享节点只读一次；分别输出每条路线的全路径会重复公共剧情。先保留各入口和原生边，再按确定的条件/拓扑策略排序，并把条件可满足性与静态可达性分开报告。

## 近期适配差异

需要查近期作品的额外载体、选择通路、遗漏或未完成范围时，再读[近期提取实践](practice/recent-extractions.md)。已证格式合同仍以本页和具体作品来源为准。


## 写回、字体与实际故障

这里收录按实际语法证据归档的KS/TJS和类KAG消费者。文字标签相似不能证明通用Kirikiri解析器、编码或`[br]`兼容。至少分三条线路。

| 已确认路线 | 第一轮要证明 | 作品证据 |
|---|---|---|
| PSP TJS/KS + CPK + PGF/GIM | ShortScenario脚本实际读哪个name-image字段；名牌是图片而非说话人文字；PGF是否另用于正文 | [玩具箱爱丽丝](kirikiri-kag/cases/alice-toybox-psp-20261208.md) |
| PSP KS + AKB + CPK + FNT + PGD缓存 | 原生MESSAGE/SELECT/PRINT/F解析、AKB字段、原生桶查找和连续字体分配容量 | [百鬼夜行](kirikiri-kag/cases/hyakki-psp-memory-layout-20261210.md) |
| PSP KS + AKB + CPK，单消息新页 | 开标签尾随字符、kind0内联、空label指针、AKB未索引脚本和NAME/PRINT实际消费者 | [逢魔時](kirikiri-kag/cases/oumagatoki-psp-20261216.md) |
| PSP KS + AKB + CPK，图页后日谈 | BACKLOG是否唯一叙事、字面NAME与姓名槽初始化、重复属性有序对账 | [死神所業](kirikiri-kag/cases/shinigami-shogyou-psp-20261216.md) |
| PSV KS + QPI/QPK + AKB + GOF | 对应native parser实际处理LF、F/PRINT、输入表和不同窗口；QPI/QPK大小/索引与缓存同步 | [魔法使与主人](kirikiri-kag/cases/mahou-goshujin-psv-20261205.md) |

## 文本结构与“XML长得像”的误用

逐token保留MESSAGE、SELECT、F、PRINT、voice、jump、label与未知属性；只替换已证display attribute/body span，不用通用XML重新序列化引号、空白或编码。重复名字的成员应以archive ID分目录，避免同名覆盖。AKB目录/label/script对应须完整多集核对；同族字段第8槽不能凭另一游戏叫message count。

属性以有序字段对保存，便利字典仅作投影，不能吞掉同标签内重复键。BACKLOG须按调用与内容用途分类：
若它是图页对应的唯一后日谈文字，不能沿用邻作“重复日志”的排除策略；查实际提交/等待消费者后按图页成行。
相似方言的NAME可能是资源键，也可能是直接显示字符串，默认姓名槽也可能改变；分别验证描述表初始化、
resolver/getter/setter和实际名札消费者。固定地址的分析/CPU入口须绑定当前ELF哈希，帮助入口不导入顶层读源模块。

软行先查native scanner：魔法使PSV正文允许内部LF、跳过CR/TAB/首尾padding，却不处理正式BODY里的BR标签；百鬼的KS消费另证。文本框allocated rows不等于visual rows，溢出可能清掉该行并继续吞输入，而不会生成下一页。加入新MESSAGE来躲超框会破坏点击演出。

## 名字与不同显示器

阅读默认名展开是derived view。正式资源中保留PRINT宏、source branch、saved name、UI默认name initializer；旧存档里已有姓名不会被静态默认值自动改写。

文字选项使用独立测量与居中条，常无自动折行。不要用正文框宽高去换行select word。147图形选项与文字select也不是同一范围。菜单提示和签名trophy条目另记覆盖，不能因script全译就宣称OS奖杯也改了。

## 字体完整却某个字被覆盖

百鬼v0.1.2全量FNT文件、桶查找和独立glyph raster通过，用户仍报异常。实际连续加载时旧14px分配819200字节小于新字库836208，下一份21px覆盖尾部；食字位图恰在832345。v0.1.3先复现再只改容量表五值。验证要覆盖manager构造→所有样式依次加载→全索引/glyph尾部→非零PRX base，不能只单独载入一个font文件。

## 图片名牌与GIM

若用户排除图片文字，识别名牌为GIM后报告排除，不擅自绘图。获准后按所有状态/颜色引用定位，如金色/蓝色名牌各资源；保持palette、swizzle、header、padding与mask外像素。PNG预览decoder不等于GIM writer已证。

玩具箱运行画面仍有日文名牌但读取的ISO/CPK/GIM hash与成品相同；记录这种矛盾，不自动归因缓存或texture replacement，也不强停用户正在运行的模拟器。需要重载或运行测试另有明确授权才执行。

## 就近工具

- `gim_native.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `pgf_native.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `hyakki_build_scripts.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `hyakki_font_capacity_v0_1_3.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `hyakki_verify_fonts_cpu.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `hyakki_build_pgd_v0_1_2.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）

上述文件是标题快照，不是直接可复用的cli。魔法使PSV工具关联在案例中指向保留审计脚本及统一工具目录；GOF与FNT是不同codec，不能互换。

## 新输入的验收边界

先按本册结构建立小样本，分别验证目录/区间、解码、指令消费、显示与控制关系，再全量提取。独立准备同源工具及配套模块，检查其输入配置和原有阅读策略；不从历史工具的存在推定写回、安装或游戏运行通过。原报告中的作品常量、阅读去重和界面排除只属于对应来源。

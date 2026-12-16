# Unity 的场景层、文本边界与可编辑合同

查到 Unity 后从此页继续。一个发行商甚至同系列可以换完全不同的剧本层；对任一候选先证明载体/字段、显示消费者和源覆盖，再借读者。此页写的是已证变体，尚未确认的 writer 仍需单独建立。工具路径见[工具检索](tools.md)，更详尽的提取事实见[Unity 提取册](../../unity.md)与[Naninovel 提取册](../../naninovel.md)。

## 速查

| 实物证据 | 入口 | 首要风险 |
|---|---|---|
| `AdvImportBook`、`.book`、chapter/scenarios | Utage | 格内 UTF-16 总量、缓存、originalStrings、PageCtrl 方言 |
| `Script.lines`、`references.RefIds`、CMsg/PrintText | Naninovel | Text 可能是正文，也可能是语音参数；正文可在 parts/map/comment |
| `CSR1.00\0` 与 label/offset 表 | OPERAHOUSE CSR | 同头不同 opcode 宽度；选择初始化串未必显示 |
| `SET_TALK`、STORYFLOW 与 CHOICE/DICT | 文本 DSL | UTF-8 原脚本和 bundle 缓存镜像；调用顺序/有效分支数 |
| TextAsset `scriptdatas` + `scriptpoints` + WAS | 行式 WAS | UTF-8 字节区间、TAB 隐式消息、装载时内联 |
| `UTXT` + TEND 与独立字符表 | 字符索引 | 字符表换行不能先删除；记录长度不自动证明点击 |
| HESL/HESE + `script_dialog_ja.hdlg` | HuneX/UNAS | HESE 无日文不代表无正文；HDLG 多语言键表与尾截断 |
| `SScn` Positions + Buff + Strings | SScn | 逐字节变换在解压前；Positions 是字节边界 |
| `.bytes` 字节码+位置相关 XOR 池 | Konami GS | key 依源 offset，零字节复原及词条/选项消费者 |
| JSON Command/Text、KAG 风文本、@talk、TKG、dbin | 专用层 | 同 Unity 外壳下不能套同一个消息/姓名规则 |

## Utage：表格、模板和页控制一起读

`.book` 已证子集为 4 字节对齐的长度前缀 UTF-8 字符串、sheet/row 数、rowIndex、strings[]、empty/comment 标志，再有 sheet 名、类型、text_length、header_row。按表头找 `Text/Arg1/PageCtrl/Voice`，不能假设 Text 总在第九列。chapter 和 scenarios 可以是另外的类型，原始尾缓存也可能不同。

- 逐格保存来源及全部语言镜像，核对 `text_length` 为**包括表头在内所有单元格 UTF-16 code unit 总和**。UTF-8 字节数、Python `len` 与该字段不是一回事。
- Crown 用 `entityIndexTbl → entityDataList.originalStrings` 保存动态模板。导入器默认求值后的副本会把原宏写死；原行与扩展缓存不同表达式可能同样合法，不应强制相等。
- `.book` 尾部可以是扩展缓存或资源池；Blackish、Handsome、Despera 的尾部形式不同。只因一份书 exact EOF，就不能裁去其他书尾。
- Text 指令可能由 Character 行的额外命令生成；空人物行只改演出。选项、Battle、Endroll、Dic 等自定义命令应沿本版读者扩充，不能只提取 `Command==Text`。
- Crown：`InputBrPage/BrPage` 结束页，`Input` 等点击保留页，`Br/Next` 自动追加，标签/EndPage 也分界。Soukoku 报告的 `InputBr` 累积屏与其他作空 PageCtrl 的单页规则各有本版证据；不能用“Utage 每行一定一页”。
- 配置项看似显示名称，也可能是资源/旗标键。NameText/Localize、Character.NameText、CharaNumConvert 等所有读者都要核对。

操作接口：通用 guarded [utage_book.py](../../../../scripts/_lib/utage_book.py) 负责已支持的格结构和 inverse proof，Crown 专用 [utage_crown.py](../../../../scripts/materials/objects/53/535892d3ec51c11de5887eb34e60fcce4e76b398bea5611e619c621b4ef15a4c.py) 保留固定字段树。选择修复/保存状态另见[显示状态细节](unity-mono-display-and-state.md)。

## Naninovel：先辨三种正文来源

| 子型 | 应读内容 | 不可做的简化 |
|---|---|---|
| 原始 PrintText / textMap | 顺序跟 `Script.lines.rid → references.RefIds`；按 Text.raw.parts 顺序连接 idToText[id] 与 expression | 遍历字典输出；只取第一 part；把所有大括号都直接替成默认名 |
| Voltage CMsg | 检查 hasValue，再取 value/dynamicValue.ValueText/Expressions；Text/AuthorId/ChoiceSummary 按真实参数消费 | 因字段是空/数值/ASCII就自动排除；CMsgVibration 也计正文 |
| CMsg 为 actor/voice 参数 | 本版消费者及连续 CommentScriptLine 中的真正显示文本；对象 CMsg 与内联 `@cMsg` 都可结消息 | 把 `18,@18_0036,@18_0036z` 当正文 key；只靠上一条注释或 Empty 来断框 |

PrintText parts 的动态章节变量可从 managed TextAsset `Script` 表取值；Tips/CharacterNames 和日英 localization document 同名副本分别辨认。Voltage ChapterSummary 有时在 scene resources、不在 catalog，有时 getter 实际返回 StaticChapter 的列，有时保留其他游戏的旧数组；以 getter 终点与当前注册范围决定，不能只看数组非空。

正式范围需关联 StaticScript/StoryList/OpenInfo/启动常量、catalog 与载荷。不同表有不同用途，单一集合差集不够自动删除：共通开场可能未列 OpenInfo，日文可有独占章，合并结局副本只有逐消息/名札精确对账后才排除。Love & Legends 名称虽带 NS-JP，实际资源是英文；BacklogCharaData 曾遗留别作姓名，不用这些残留改当前名札。

普通单页的 AutoReset/AutoWait/AutoLineBreak/AuthoredTemplate 必须连逐命令覆盖一起核对。没有本作 ExeFS 时可报告采用同族显示合同加本作配置的静态依据，不能说做过本作原生显示路径验证。

Neon/Redbell 的回溯注释路径存在未标记舞台注记和内联命令；历史报告还记有部分未重跑/边界争议。不要把其最初计数和过滤词表包装成“已完整通用提取”。完整补丁必须追到真正运行显示路径；CMsg 与语音分离后的补丁合同见[语音与正文](dialogue-voice-key-separation.md)。

## OPERAHOUSE CSR1.00：必须是全流解析器

已证头为 `CSR1.00\0`，+8 为 u32 代码起点；其前是 `{label:u32, offset:u32}`，offset 相对代码起点。指令以两个 u8（组/子码）起头，整数操作数按当前本版小端规则。正文 NUL 结束 UTF-8，`` 是框内软换行。

常见已证族：`06 00` 名札 ID，`06 01/03` 消息/心声，`06 02` 标签，`04 10` 选择初始化，`04 11` 选项，`04 12` 执行。`04 11` 字符串前有 flag，后有 u32 目标；漏读尾目标会使下一条错位。二/三/五字节角色操作数变体不能互套。

解析必须整流闭合、所有 label 指向对应 label 指令、jump/choice 目标存在、未知 opcode 停止。消息名札由 CFG 状态传播确认；向前扫固定字节找姓名会在分支错配。`04 10` 的串在部分版 `getText(false)` 后丢弃，在其他版可能被显示；沿消费者判断题面而非一律收取/丢弃。

写回变长串时重建 header label offsets；语义 target ID 和所有非目标原生命令字节不动，重新解析再逆转预期字段恢复原源。悪役令嬢 case 的严格 reader/writer 与 Vinculum 的只读/flow reader都在[工具册](tools.md)。同 magic 不等于互兼容。

## SET_TALK / SET_NOVEL 与外部表

至少有三种已证布局：

1. Honey Vibes/My9/CRAZY CHA!N/勿ノ怪：`StreamingAssets/Script/*.h`，关联 Setting CSV；普通 `SET_TALK` 五参。框内 `\` 和动态 `%/&/+` 的意思逐作确认。
2. MIX DUNK：`ExternalData/Event/*.h`，关联 bundle 中 JSON `storyFlow/choiceList/dictList/playerName`；`@REWORD` 是改名状态的关联替代值，不是下一次点击；本版原生参数读取按顶层括号后 ASCII 逗号，末引号缺损不必然丢整条。
3. Berezinski Unity6000/metadata39：STORYFLOW 首次出现顺序，SET_TALK 五参/SET_NOVEL 四参；小说段缓冲至 `NEXT_PAGE/NOVEL_END`。外部 `.h` 与 Addressables `SetTalkLineData` 是镜像，补丁须同步；选择受实际非空目标数限制，孤立 CSV 选项不能全部加到剧情。

阅读视图剥 ruby/强调时保留底字；原生记录仍保留标记及动态名。源 DSL 语法残缺与正文日文引号缺损分开判断：只有匹配缓存/加载读者可恢复正文时才派生修复，并保存原行与依据。不可用宽松正则吞掉后续命令。

Berezinski 的路线键/缓存/辞典列回归详见[案例](../cases/berezinski-majo-ns-20261212.md)。

## WAS scriptdatas：场景字节区间与调用位置

Friendly lab/Mr.Giancarlo/Luckydog1+badegg 的 Unity 外壳中，主 data.unity3d 可没有正文；要追包加载器并扫描全部分包。Luckydog 的四 TextAsset 全在 package6，`scriptpoints` 是 UTF-8 **字节半开区间**、不是字符索引。

`@@message{JSON}` 可消费后续连续 TAB 行；没有显式 message 的 TAB 串也可单独成消息。只去一个 TAB、每行追加 LF、非空边界/前瞻回退照本版 nextScript。`clearAfter:false` 在已证版本装载时原位内联，不能当普通 call 图后把子场景放父场景结尾。不同分支保留，同源字段只投影一次；上下文 NOTE 可有有据多投影，分别计 native 字段和阅读行。

全资源分类账要覆盖原文字节的头、注释、控制、正文、空行、忽略行，连续无重叠。选择按调用点列标签再分支遍历，不能用物理场景顺序冒称剧情顺序。保守收条件两臂是源材料覆盖，不是游戏状态全模拟。该族提取-only 没有自动获得 Unity writer，回写另立合同。

## UTXT / HuneX / SScn / Konami 字节资源

冬園サクリフィス NS 版见[三表、名札与选项核对](fuyuzono-uma.md)和[只读解析器](../../../../scripts/extraction/uma_utxt.py)。先确认方言，勿沿用仅拆 talk 的旧稿。

**UTXT**：varint 记录数/字节长闭合到数据区，字符码流还需当前 chartable。`0x00` 为已证软换行；码表本身的 CR/LF 也占索引，不能预清理。单字节和双字节码不是 SJIS。解码零越界仅证明表索引，不证明所有条目都是剧情；短信 key、名札壳、ruby、选项和 UI 分别走各自消费者。BUSTAFELLOWS1 的短信/资料在另两个 MonoBehaviour；S2、Temirana、Mistonia 的 source/missing choice 合同不同。旧报告以字符外形过滤的选择有局限，不提升为普遍可见性规则。

**HuneX HESL/HDLG**：HESE 内没有日文时要找 `script_dialog_ja.hdlg`。HLZS 解成 HDGL，记录 offset 表和 NUL 字符串；日英/简繁表可能只有 TRANS 键。保留所有压缩长度/尾哨兵与截断范围检查。Starry Spring 旧报告有未证第二姓名槽占位与尾部截断，不可把那份结果称完整、也不能借临时名给新作默认名。读取知识参见[HuneX](../../hesl-hdlg.md)（若目标子型未覆盖则以当前源码/报告补证）。

**SScn/7'scarlet**：已证 TextAsset 的先变换字节再 GZIP JSON；ScnData 的 Positions 指向 Buff 的命令字节跨度，Strings 单独取值；按 eCom 及 Arg 类型宽度消费。变换 `(~b+i)&255` 是该版 Coder.Decode 结果，不能由熵或公共头推断所有高熵文件都用此式。同句重绘的折叠只在消费者和中间指令确认无新点击时允许。

**Konami GS**：TextAsset `.bytes` 头/代码区/位置相关 XOR 池组合。已证某些版本 key 由原池内偏移决定，先修改 offset 或删串内零字节都会破坏解码。GS1/2/3/4 仍按各自操作数、正文/选项/网络文章表用途检查；系列共用读音姓名表混有别作角色，不能当本作剧情索引。

## 其他实际在 Unity 下工作的脚本层

- **LegacyGame JSON/KAG**（喧嘩番長）：JSON 的 Command/Text 双语数组与 PSV Mono 明文 TextAsset 是不同变体；显示名取斜杠右侧，后台原名/voice 不覆盖。Battle 表 Name/Mess 均非空不证明都上屏；追最终赋值。源正文、啖呵分阶段与判定值分开，不造笛卡尔组合。
- **AdvRun Lua/CSV**（プリンセスクローゼット、魔界三作）：Lua 外壳里可能是两层 JSON，不是 Lua 字节码。CSV 可为无引号裸逗号 split；`;→,` 再 `/,/→;` 顺序有意义。四列表选择与26列表正文按字段用途；`/goto/` 查外部脚本，不输出为台词。
- **Qoo.Ks**（幻想マネージュ）：PatchDef 排除的 KS 会优先读外部更新 `/ks/`，QPK 中旧副本不重复收。全屏姓名字段写了值但 renderer 不读时不冠名。`CP932`、样例/正式入口、ruby/人名值都要沿源码核定。
- **@talk DSL**（神凪）：脚本物理存储最多三行，EventTalk.SetMessage 用真实换行拼接；换行由文本数组实现，不可假定还靠字体自动断。章节/好感度表关联合同独立。
- **KAG 风 TextAsset**（神々等）：保留各作实际声明编码、控制词和页界。神话独白/辞典可滚动，不能套普通对白三行容量。
- **LTE / TKG / dbin**（TYB/薔薇/ハイリゲン）：分别为 UTF-16脚本+ALR、`int16 cmd,int16 size` 记录、Lua `_talk(id)`+dbin 文本库。共同 Unity 外壳不建立 writer 兼容；Vita managed/AOT 另见[原生配对](unity-psv-mono-aot-and-bitmap-fonts.md)。

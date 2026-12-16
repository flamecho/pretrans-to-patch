# Naninovel剧情子系统与Unity项目自定义命令

Unity是运行时资源层，Naninovel是剧情子系统。Script托管引用、原文映射、标准命令与项目自定义命令分开；不能把任何Unity标题或Voltage自定义对象自动归为Naninovel。

## 标准序列化与项目方言

### 関守神～再演～ PC v1.01 与语音 DLC

[Inno 清单工具](../../scripts/inno642_inventory.py) 使用 Python 标准库，参数为 `--setup 安装器 --stream 已解压成员流 --first-name 42291`，输出 JSON 到标准输出。42291 是本版解码头内首个文件名位置。只支持已核实的 6.4.2 单流、87 字节记录和文件名尾部固定间隔布局。其他版本重新定界。`--help` 和 `--self-test` 无需资源，合成测试只覆盖成员布局和脚本校验。

一次构建 RID 索引，沿 lines 保存命令、标签和来源。解析器在 value.parts 为空时回退非空 raw.parts，按顺序解析 ID 和表达式，不能丢掉动态姓名两侧的文字。日文 CharacterNames 表的少女指向 PlayerName，结合输入预设、空值分支确认默认ゆき。名札仅贴发言起点。匿名问号、心声和无作者内容分别处理。

本作 WaitForInput=0、AppendLineBreak、ResetPrinter=0 且 WaitForInput=1 属同一次点击。空等待不出行。对齐 t_ 和本篇、DLC 标签前后时比较展开后的正文、作者、选项及目标。保留同路线重复点击、互斥独白和解锁提示，记录共用来源。先查 catalog 和设置包，再判断 DLC 是否新增文本。

### Unity RefIds 与动态姓名（深淵のユカラ，NS 1.0.2）

先区分默认脚本与语言覆盖目录。外语独有的脚本不能用来补日文。UnityPy 1.25.4 可通过容器解引用 `.nani` 后调用 `read_typetree()`。用[命令索引工具](../../scripts/naninovel_refids.py)读取一个或多个类型树 JSON，按 `lines` 展开 `command` 或 `inlinedCommands`，优先保留动态 `ValueText`。以脚本、行号、RID、命令类型的多重集对账，含调试、改名等排除项。工具仅依赖 Python 标准库，`--help` 查看参数，`--self-test` 运行内置合成样例。

按 `SetCustomVariable` 和入口状态解析 CharacterNames 与 Script 表。跨章别名需检查分支及回放入口，不能按导出顺序全局继承。名札只贴消息开头，未知角色有显示证据时用 `？？？「……」`，无作者旁白不继承。保留完整广播引号、内心括号和跨消息引文。本作 143 个短答未显式设置等待，独立保留并标明未实机确认。不要根据缺省等待值合并，也不要将每个行内命令都算成一次点击。

校验 tip ID 后仅移除标记。分别检查资料和辞典释义中的字面 `\n`，仅在附录单条记录内折叠。把 PathID、变量赋值和排除理由留在证据中，其他作品重新确认表与字段。

先通过MonoScript/IL2CPP类型和Script对象字段证明子系统，再解析行序、rid引用和文本片段ID。资源按名称排好并不等于脚本行序；对象字典遍历也不能代替Script.lines。

《ネオンクラッシュ》使用自定义CMsg；原稿存在于其前方CommentScriptLine，并非标准PrintText.raw.parts。注释在这一项目中是恢复台词的重要证据，但其他注释仍可能是舞台说明、录音备注或旧稿。必须从CMsg消费者和引用关系决定哪些字段实际显示。

## 注释恢复的边界

原报告把CMsg前连续注释连接，再逐轮修复姓名、状态备注和台本注记粘连。多轮用户反馈说明，仅以“日文注释、含句号、形似名札”做过滤不可靠；保存原注释跨度、CMsg身份、语音键和所有修订依据，不让修订后的阅读文本覆盖源记录。

CMsg无前置原文的记录不能凭语音名补译。没有标准Choice命令也不能推出游戏没有选项，实际选择文案可能在其他UI或表对象；CSelectSet的参数用途需要另查。

## 完整汉化需查独立显示表

本地化sidecar、变量初值、词条和章节梗概分别定位。Addressables catalog没有列出的对象可能仍在场景共享assets；反过来，序列化UpdateDummy空对象也不能证明程序没有静态表。

同捆更新可能更换全部bundle身份，因此先建立有效版本和引用集，再写回。本节中的每一条自定义映射必须绑定匹配项目，不能跨到标准Naninovel所有标题。

## 字段、算法与显示参考

### Script 与托管引用

Script.lines 的 rid 数组给出行序，references.RefIds 通过 rid、type 和 data 关联 ScriptLine 与命令对象。
textMap.idToText 是 keys/values 映射，按文本片段 ID 还原，不能按字典遍历顺序输出。
PrintText 的 playbackSpot、Text.raw.parts 和 AuthorId 参与正文定位，AddChoice 承载选项。
rid 起值及对象名偏移不固定；无 typetree 时用匹配序列化结构或 get_raw_data，不盲调用不兼容的对象读取器。

### 本地化与配置

同名 TextAsset 可为变量、词条、姓名或本地化 sidecar，按语言头、类型和引用区别。
原文及翻译工作稿通过片段 ID 或 hash 对账；注释中的原文不能混入再次输出。
CustomVariablesConfiguration 提供初值，姓名及标题变量按当前引用展开。

补丁回填也要核对生效版本的 catalog 和脚本：Switch 同捆更新可能更换所有 Addressables bundle 文件名。
用应用与更新 CNMT 核对 Program NCA，再从合成后的 BKTR/IVFC 资源读取实际文件；旧本体能够正常解析不代表它在更新下生效。
正文命令若仅引用 `Script` 的标题变量，须另核对相应 TextAsset 值。词条 ID、条目三栏和英文本地化副本独立保留。

Voltage 的参数可同时含 value、hasValue、dynamicValue.ValueText 和 Expressions：先检查 hasValue，
再读取动态文本或字面值；仅按已登记表达式展开姓名，不把正文中的数字方括号一律当作姓名槽。
ChapterSummary 的 summariesJa/summariesEn 是独立叙事简介数组，按语言与显示用途收取；
只有 UpdateDummy 的 Static 表对象不能据此推定其静态运行时查表不存在。

ChapterSummary 可以仅存于场景共用资源，未列入 Addressables。索引缺项时按 MonoScript 类型核对
`sharedassets*.assets`，不要据 catalog 的空结果排除梗概。已证 StaticChapterSummary 仅有
summariesJa、summariesEn 两个字符串数组字段；场景 typetree 被剥除时，按匹配元数据的字段顺序，
从 MonoBehaviour 名称后的四字节对齐位置读取数组及长度前缀 UTF-8 字符串，并核对整对象消费。
含 typetree 的配置仍正常读取，不能将整个场景字符串扫描当作正文。

Voltage 也有以 C# 静态 numList/stringList 保存故事表的构建，序列化对象只保留 UpdateDummy。
元数据中的故事 ID 字面串可与 catalog 和实际脚当前已验证构建集合交叉核对，但不能代替逐表构造器或开放调用。
结合角色登记、逐脚本准确名札及实际载荷判断作品归属；日英剧本数可不同，不按总数平分语言，
也不借用英文填补日文。选择组按实际 AddChoice 与 Stop 序列区分，局部标签的共用前缀不定义选择组。

英文剧本也可以没有 `en` 后缀；包名的语言标记与 SourceLocale / DefaultLocale 不能代替正文语言核对。
StaticChapterSummary 的日文数组全空、英文数组有文案时，再结合消息载荷和章节调用确认实际语言。
BacklogCharaData 的日英姓名可分别残留不同作品；以当前 Script、StoryList、CharaName 的原生登记、
启动常量和逐脚本人物声明交叉确认范围，不用残留名表覆盖真实名札。

Switch IL2CPP v31 的已证原生表构造器可通过 ADRP、GOT 指针和 LDR 读取元数据字符串 token。
本变体低位为 1，`token >> 29 == 5`，字面量索引为 `(token & 0x1fffffff) >> 1`；
按实际寄存器写入及调用破坏集合跟踪地址，不能让对象字段沿用先前的页地址。
按 dataIDs、构造器的数组写入顺序和声明长度校验字段；完整登记集合与目录、脚本再次对账。
对应。

这些表也可在实例 `.ctor` 中初始化，字段为 readonly 而非 static；按匹配 NSO 方法及重定位后的元数据字面量引用核对实际 ID。OpenInfo 可只登记播放后的衔接，不包含已登记的共通开场；StoryList 也可能不列某个仍有 Script、OpenInfo 和实际正文的成员。按表用途、启动或续播调用交叉确认，不用单一差集删除剧情。

StaticChapter 的简介字段与 StaticChapterSummary 数组可以是同一资料的不同排版稿，存在标点、空格或符号差异。核对 GetChapterSummary 的最终读取字段：chapter 表可能只用于定位行号，实际返回场景中的 summariesJa / summariesEn。只收显示版本，不为小幅源差异重复追加旧表文案。对应。

另一构建的 GetChapterSummary 直接选择 chapterJa/chapterEn 并返回表中简介列，未读取 StaticChapterSummary；后者的原生构造器仍可能完整保留其他游戏的叙事简介。此时按实际 getter 收取当前 chapter 表，不能因为旧数组非空就追加。结合 Script、StoryList、OpenInfo 的登记集合、角色身份和正文分别核对；角色未发言的章节可由源码身份说明与路线连续性确认。

静态表的另一变体连 UpdateDummy 都未序列化，资源对象只含 MonoBehaviour 基础字段。
ChapterSummary 可同时存在于 Addressables 与场景共用资源；按字段数组完整比较，确认同一资料后只收录一次。
场景对象的 MonoScript 外部引用可指向 globalgamemanagers.assets，最小解包须包含实际依赖。
同包影片菜单可能留有其他作品的角色标签，不能据菜单残留推定混装剧本；逐 Script 核对登记、角色别名与正文。
BacklogCharaData.NamesJa 可同时登记姓、名、读音和昵称，名札允许使用其中不同别名。
路线主角在个别章没有发言时，核对源正文的身份说明、相邻章节及登记，不凭名札零命中丢弃该章。
对应读取。

### 显示

按 PrintText 的等待、追加与清页参数维护段和页，选择按命令次序读取。
模板、宏脚本及未注册资源核对有效调用和独有内容，不能按文件名或同文率直接排除。

Voltage CMsg 的 Text 可以直接含正文，AuthorId 为名札，AddChoice.ChoiceSummary 为选项；
也存在 CMsg.Text 只承载演出参数、正文来自 Comment 的变体，须逐作辨别。
已确认同族消息语义时，Dialogue 的 AutoReset、AutoWait、AutoLineBreak 和 AuthoredTemplate
结合逐命令覆盖参数确定成行；CWaitKeyOrTime、隐藏和纯演出命令不凭空增加文本段。
本族带 typetree 的。

正文与选项按已确认的参数用途收取，不按假名或汉字命中筛选；纯符号、ASCII 医学用语等也可能是完整显示记录。
故事 ID 的位数按本版登记核对，同一构建可混用九位和十位 ID，固定九位正则会漏掉已登记脚本。
本族的日英集合、角色名札、选择目标和显示参数核对。

CMsg 可指定 AuthorId 而 Text.hasValue 为 0、字面与动态载荷均为空；按无新增正文计数，不单独输出姓名。
CMsgVibration 等相近类名须按参数用途核对，不能因名称含 CMsg 自动计作第二条正文。
字符串中的字面字符实体与真实控制字符分别登记，不能无条件 HTML 反转义；源异常按实际参数和来源保留。

### PC IL2CPP v29 与登记副本

PC v29 的方法、类型、字段记录按本版 32/88/12 字节布局读取。只用匹配程序集的 CodeGenModule 方法指针与 token 对应；函数末尾取模块中下一更大的方法地址，不能在筛选后的类型方法集合中取邻项。RIP 相对引用可指向元数据字符串 token，也可只是初始化地址；仅跟踪真正载入的值，并按调用破坏集合清除寄存器。实例表的字符串数组须同时核对直接 store、后段数组写入调用及全部下标。

剧本目录可以保留登记外的合并结局及拼错名副本。纯控制 branch 须验证没有正文或选项；合并结局须逐条对比消息类型、完整正文参数和名札参数，确认等于已登记两结局的拼接后再排除。含空消息的副本可另比较全部非空原文与名札，但必须说明空项差额。未满足精确对账的差集仍须调查，不能按文件后缀批量删除。

同构建可以同时残留其他作品的语言配置、Backlog 名表及原生简介数组。用当前登记和实际载荷确认范围，再沿 GetChapterSummary 的最终字段选择场景数组或原生表。姓名输入场景可存于 `level*`，不是 `sharedassets*.assets`；配置初值为空且输入栏无默认姓名时，按[动态策略](../extraction/names-and-macros.md#动态策略)取得指定值。源码也可能遗留字面姓名占位或缺损占位，须逐项登记原文与位置，按用户指定值替换确切形状，不能把未知方括号都当姓名宏。

CMsg 中的操作提示按显示用途排除，正文的 `<i>` 样式仅剥标签。PrintText 若真实 Text 参数误含控制参数文字，应按源异常保留；不能从文本外形反推参数并删文。英文以 `if` 起头的普通句子可能触发日文品检的脚本探针，回源后只登记确切行例外，不扩大全局豁免。

### PC IL2CPP 变宽索引与原生表

IL2CPP v38 起的 section 头增加 Count，需按 Offset / Size / Count 三个字段读取；v39 的 Type、TypeDefinition、GenericContainer 与 Parameter 索引按实际计数确定宽度。匹配构建的 TypeDefinition / MethodDefinition / FieldDefinition 记录可分别为 76 / 30 / 10 字节，不能套用 v29 的固定记录宽度。v35 起字符串字面量表仅存偏移，长度由相邻偏移及末尾哨兵求出。

实例构造器可直接建立二维数值数组和扁平字符串数组，dataIDs 中的 s / i 给出逻辑列用途。通过代码生成模块、方法 token 与 RIP 相对字面量引用恢复实际赋值，跳过元数据初始化地址引用。数组前半可能直接写入，后半调用数组写入函数；两种写法都须消费到声明长度，不能只读取直接 store。不同构建须重新核对调用地址和槽布局。

ChapterJa 的原生表可以直接承载简介；按 GetChapterSummary 的最终列号取显示内容。Letter 可同时保存日文和英文题目、正文，按对应读取函数的语言列收取，复合剧本 ID 用实际分隔语法核对所属入口。BacklogCharaData 与 StoryList 可能整体遗留其他作品的数据；以当前剧情、章节和续播登记交叉核对，不将这些遗留表当作唯一归属依据。

原生表解析依赖在 scripts/extraction/_lib；构建参数及单作来源异常保存在作品报告。

## 资料与工具定位

通过[材料检索](../../scripts/materials/index.md)查下列证据编号或工具名，打开命中的结构卡与输入说明；选择来源后在新目录准备源码及同源依赖。

| 证据编号 | 作品或记录 |
|---|---|
| `knowledge-aae648f65e07f4` | ネオンクラッシュ -Echoes of the Lost- |
| `knowledge-2916d7fb1548c5` | レッドベルの慟哭 |

工具检索词：`neon_dialog.py`、`redbell_dialog.py`。工具归档、帮助检查、原资源提取、原生写回和游戏运行是不同验证层级；以选定来源的当前状态为准。

原报告的历史阅读排除项不缩减本次完整汉化范围；文字、姓名、选择、系统及资料载体按当前任务分别检查。

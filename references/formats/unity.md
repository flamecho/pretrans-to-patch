# Unity：资源身份、剧情子系统与原生补丁

## BEAST Darling! Switch v0 的 Story 和 GAO Talk

按 `storyjson`、`gaojson` 的 TextAsset 与共享资源 StoryList、GaoTalkList 核对。用 [story_talk.py](../../scripts/extraction/story_talk.py) 检查已解码的单表，`--template` 输出本方言配置，`--self-test` 验证合成样例。仅对已核定的空占位启用 `--empty`。保留原值和定位信息。目录按 EpisodeLine 查表，special0 在目录尾。合辑须与分篇所有字段顺序一致且核实目录引用后才可折叠，独立聊天共用前缀但呼叫不同，保留各分支。

本版 LineUpdata 取整条 message，MessageReading 逐字更新，PushedButton 先补全再推进。W-LEFT、W-RIGHT、W-NORMAL 同样收录。只在 SELECT 读两个按钮及目标，普通行可能残留 undefined。名札私取默认名，正文仅替换五种已证姓名标签，保留【2章】等标题。MessagePush 的零号发送人用自己的气泡，其他人按 CharacterNames[id−1]，定时气泡单列。核实 called、贴图、图片分流后排除。原生半角颜文字用逐行例外核验。

## Studio51 AdvScripts 与 MasterDatabase（はめふら海賊，Switch v0）

识别 `advscripts-*.bundle` 内的 `AdvScripts/*.bytes` 及默认组 `MasterDatabase.bytes`。UnityPy 的 TextAsset 字符串用 UTF-8 `surrogateescape` 还原字节。MessagePack 数组首项扩展 98 存放连续编码的块原长，后续每块按对应长度解 LZ4，拼合后再解 MessagePack。数据库首对象是目录，偏移相对目录末尾。用 `advScript.Id` 对齐文件，`memoryScenario.ScriptId` 排回忆顺序。此版 212 份含 33 份回忆。

使用 [AdvScripts 检查器](../../scripts/extraction/adv_batches.py) 的 `--help`、`--template`、`--self-test`。`--input` 接收单份已解码 JSON 或原始 TextAsset 字节。二进制另需 msgpack、lz4。`--test-codec` 验证合成分块。输出保留指令号、嵌套路径和原参数，供复核。`Functions` 下递归遍历 `Elements`，仅扫顶层会漏本作 3178 个 message。验证每条分支路径和 change_file 目标，防止跨分支继承角色。

本版 61380 个 message 在 batch 处合为 30242 组。表情、语音、音效和 clear_reader 可夹在片段间，后者控制立绘。另查 clear_message。第二参数 130 不入正文。Pro_00_02 两封信有 26 个 novel_text，按 3 和 7 批呈现，签名只去排版缩进。batch 是静态提交证据，未实测输入等待或同页追加。普通 choices 原文逐项列，choices_brainmeeting 用数据库 brainmeetingChoice.Id 对 Text，核对全部 24 键。

change_speaker 取最后设置的首参数，hide_speaker 清空。保留年龄、身份及多人限定，区分颜色参数和名札。跨批未重设者复核分支、说话人、语音与上下文，本版沿用 66 行，另 15 处按无名叙述处理。无名回忆不从语音猜名。Com_01_10 第 784 批原有右引号多一处，保留并登记。历史判定与源码见 `assets/cases/hame-ns-20261215`。

## AdvRun 与 CSR1.00（日英分文件）

《にゃんらぶ～私の恋の見つけ方～》Switch v262144 在 `StreamingAssets/csr` 以 `advNNN.CSR` 和 `advNNN_en.CSR` 配对。`.jp` 是界面资源包。通用更新读取器在重定位表失败时，按 CNMT 的 Program 类型配对，使用分层校验的合成视图，勿把差分片段当作另一条剧情。末章可含两段结局，按标签表覆盖全部分支。

用 [CSR 记录检查器](../../scripts/extraction/csr100.py) 的 `--self-test` 运行合成样例。`--input 文件.CSR` 输出 JSON，`--template` 给出名札配置，按实物核对后以 `--config 文件.json` 传入。脚本只读，依赖 Python 标准库，按签名扫描已知字段，不解释全部指令。核实标签命中、语音与名札、选项跳转、未覆盖字节和语言配对后再导出。

文件偏移 8 是代码基址，12 起为小端标签号与相对偏移，目标为 `06 02` 和同号。`06 00 ID` 后可接 `01 1E` 及四字节语音号，再接 `06 01` 普通文本或 `06 03` 内心独白。字段为零结尾 UTF-8。字段内 `01` 是软换行，紧接的一个全角缩进可去，本作有一处无缩进。`04 10` 提问和 `04 11 00` 选项逐项保留，后者附四字节目标。单条文本指令作一次推进的静态近似，未实测时注明。无同页追加证据时用单版。

本版 IL2CPP 字面量 60、62 是默认姓、名，77–80 为显示标点。0 无名札，1–5 对应 104–112 偶数项，10–71 对应 4087 起每隔两项。90 取默认名，91 结合 4211 推定为默认名加亲属后缀，99 取 4213 的未知名。保留正文直写姓名与名札变量的区别。上述索引限本版，显示标点与名札长度属静态推断。

### 妖かし恋戯曲 Switch v131072

只匹配带 `06 00` 的字段会少一行。检查器的 `review_offsets` 仅提示未覆盖且带三字节字符的候选，另查全体残余可读串。核对脚本身份、标签、分支、前后名札和语音后，单文件配置可设 `"standalone":{"6674":0}`，并在 `names` 中登记 `"0":""`。只适用于该版 adv309.CSR 的独立 `06 01`，对应第 8160 行。工具检查偏移、重叠及前一正文角色，不能证明控制流继承。勿跨文件复用偏移或自动填入上一发言人。

名札 1–5 用 4090 起偶数项，10–73 用 4100 起偶数项。90 取 62，91、92 分别追加 4224、4226（卡片、相似女性），99 取 4228。保留直写姓名。先按模式判独白，再判是否加名札，1401 条模式 03 中有 3 条无名、44 条为其他角色。字段内 12392 处软换行中 11 处无缩进，包括词内断行。单条正文按一次推进静态计，选项单列，未发现同页追加。日文 76 份，正文 16133、提问 83、选项 242。报告将 `版式：单版` 独立成行，日期另列。

## coly StoryEngine / MasterData.coly 与 s1script

《ドラッグ王子とマトリ姫》Switch 0100B2B019310000 实例。已提供 RomFS 时直接查看 `Data/StreamingAssets` 的目录和脚本计数。导出中途文件数会增长，先比对扫描前后清单，限制终端样本数量。原包读取失败或外层未见明文不代表图片正文。输入未变时避免重复相同的失败操作。

使用 [coly 解析器](../../scripts/extraction/coly_s1.py) 和[参数样例](../../scripts/extraction/coly_s1.json)。Python 3.10+、lz4.block（本例 4.4.5）、msgpack（也可用 pip._vendor.msgpack）。`python -B coly_s1.py --self-test` 只用内存样例。`python -B coly_s1.py STREAMING_ASSETS --config coly_s1.json --out NEW_DIR` 只写新目录的逐行 JSONL 和覆盖表。先根据新作证据调整配置，勿将中间导出直接交付。

- MasterData 起始 MessagePack 索引的偏移以索引末尾为基准。扩展 99 的 D2 后跟大端原长，解 LZ4 原始块后再读 MessagePack。先按 mst_scenario[5] 和末列话数排列，再接 mst_extra_scenario[4]，跳过空套餐。282 次引用仅共用序章重复五次。六份 extra_shinkon 已在本体导出内，不能由 DLC 包大小推断有无剧情。
- 从脚本入口遍历所有分支，按存储顺序输出可达消息，汇合点收一次。79,063 条 Chat/Show 的 pageCtrl 全空，17 个字段内 LF 合并。Chat/Off、Other/Touch 不产生文本。非空 pageCtrl 先重判点击。保留跨消息『』和原括号，空札不继承，名札仅贴发言起点，检查续句。匿名札已有「」不重复包。
- 用序章全名顺序、婚后收件人和元数据交叉确认 first_name=泉、last_name=玲，名札玲。Selection/Show 依 message 槽位匹配同 paramName 的 Condition/Param。序章 1216 的六个角色码以角色表查全名，允许该特例的 -1，普通选项核对真实目标。静态覆盖不代表解锁验证。

资料层级：宿主运行时，必须继续判剧情格式。

## Nightshade／百花百狼 Switch 日文 TextAsset

已导出 RomFS 时优先读取 Data/resources.assets。包工具即使退出为零也要检查错误流和实际目录，禁止记录敏感值。目录 ID 不能证明更新版本。Unity 2017.4.4f1、无类型树的 v17 对象表、UTF-8 脚本及本作命令同时匹配时用 [解析入口](../../scripts/extraction/nightshade/render.py)。Python 3.10+ 标准库，参数模板 `render.py INPUT_ASSETS [--export NEW_DIRECTORY]`。默认只统计，输出目录必须新建。运行 `render.py --self-test` 检查[合成样例](../../scripts/extraction/nightshade/sample.py)。独立回算可另用 UnityPy 1.25.4。

- 按对象 ID、偏移、长度和摘要建表。日文无语言后缀，英繁以 `_eng`、`_chn` 配对，DLC 大小写有差异。按 storage 依赖排序并核对独立 EX、DLC，回放表覆盖不全。
- 先归一 CR CR LF，再按空行、命令与名札分块。保留行首注音基字、姓名宏及指令同行的名札。别名取斜线右侧，空札不补名。默认姓名分支看有效跳转，入口被注释时仍检查出口是否跳过差分。不同声源同显示名可重复。`seladd` 取 text 并核对目标。点击结论限静态脚本。
- 仅本作适用的 name21 死分支、回想结束伪名札与默认名不可照搬。归档保留工具、原始行映射与分支证据。临时安装依赖和失败探查的大文件也算入整根回收，先核实 Shell 可回收标志，再核对原路径与回执。不要从用户移走的输入重建证据。

## 路由：Unity不是统一剧情格式

先确认Unity版本、Mono/IL2CPP、序列化资产/UnityFS及有效更新；然后选择Utage、Naninovel、LTE、Orange ADV、CSR或当前自研消费者。TextAsset、MonoBehaviour和Addressables是载体/加载机制，不能据类型名就决定文本语法。

| 已观察层 | 应确认的证据 | 后续处理 |
|---|---|---|
| Utage | AdvImportBook/ScenarioSheet、chapter/scenarios与命令处理器 | 表头、rowIndex、实体串、PageCtrl、设置表 |
| Naninovel | ScriptLine、managed reference RID、PrintText.parts与textMap | 按RID解析并顺序组装动态片段 |
| LTE | LTE原生插件、BOM标签文本与读取函数 | 标签/名字/点击，二进制UI另解析 |
| Orange ADV | AdvGame读取原语与moji.tbl | 严格指令消费、字表和等待 |
| CSR或自研VM | 实际record、指令分派及字符串引用 | 独立方言与受限读取/写回 |
| 未确认剧情层 | 只有UnityFS、MonoBehaviour或可读日文 | 继续追字段/消费者，不按池序宣布全量 |

## 资源身份与一次盘点

稳定键至少含资源相对路径、assets文件身份、pathID、类型、字段/记录身份。相同pathID在不同文件可重复；m_FileID按所属文件externals解，不能全局匹配。保留原对象摘要、程序/metadata或Mono/AOT配对、选择器、文本来源、镜像和缓存关系。

本体/更新需先归属有效文件。魔女と亡霊更新替换metadata及全部脚本bundle并新增序章；不用更新会漏内容。旧metadata偶然能解新bundle只在完整字段/消费已证时作为限定兼容，不变成跨版本默认。UnityPy零对象也可能是区间、损坏头、缺依赖或剥除字段树，不自动等于加密。

## 读取结构与显示模型

### 愛の花だより（Unity Mono，宴）

从已确认的 Unity 对象范围读取整本书。此格式的表名位于行数组之后，检查对象尾、各表 UTF-16 总长和缓存，按 Selection 目标核对语言分支。本版 Sheet1 为英文，Start 中 *Japan 至 *douga 为日文。语言选择单记，勿当成剧情分支。

用[只读字段清单](../../scripts/extraction/utage_text_audit.py)检查 Text 非空且 Command 非空的行。Python 3.10+ 标准库，依赖同技能的 [utage_book](../../scripts/_lib/utage_book.py)。从技能根运行 `python -B scripts/extraction/utage_text_audit.py ASSET --offset 4385960 --size 32868`，参数是本版对象 99 的示例。`--self-test` 使用合成数据。输出只含定位信息，不能直接当可见文本。

先核对 ParseCommandID 和 AddExtraCommand，再决定导出。此版 Bgm 只播放音乐，继承的 GetExtraCommandIdArray 返回空。Start 索引 27 的 31 字留在排除记录，Arg1 的音轨名不作名札。Character 可附加 Text，不可一律过滤显式指令。空名清除前名，语音用来交叉核对。保留正文内引号，姓名直接接整句外引号。空 PageCtrl 在本版为 InputBrPage，单段页仅列一次。117 个日文候选中 116 条显示，验收归档沿用筛选后摘要。临时导出器有顶层读源和写入操作，收尾时只用独立合成测试，不导入该脚本。

TextAsset先存m_Script原字节，UTF-16LE数据不走默认UTF-8写回。MonoBehaviour缺字段树时从匹配程序恢复，对齐、array/vector及原字节完整消费验证后才使用，不全局修改依赖库。

快速读取器回退纯读取器或修复字段对齐，必须有实际字节证据，限定到所观察字段／类型；解析错误保留，一处标志修复不能推广到全部 Unity 构建。AdvImportBook 还须核对网格维度、单元字符串编码／对齐、UTF-16 单元总数、逐表缓存长度和模板展开；原始与展开缓存可以合法采用不同宏语法，各自保留，活动本地化镜像及命令设置也在覆盖范围内。

Crown的book/scenarios含entityIndexTbl与entityDataList，显示实体优先originalStrings，避免导入阶段求值覆盖动态模板。Utage空Command/Character带Text也可生成正文；Input、InputBrPage、BrPage、Next/Br、标签与选择结束分开建事件。同一Text字段和一次点击不是恒等。

Naninovel的RID分ScriptLine与Command，正文parts按id查textMap或保留expression，按顺序组装。AuthorId、GotoPath、角色/语音/回看资格键可在显示前参与查找；不能将一处日文姓名的所有用途一起翻译。LTE和Orange另依自身等待/字表合同，不套Utage规则。

Naninovel 衍生参数还可能共用正文查找、演员及语音 ID，包含按原参数数量选择的分支和异步／回看查询。沿播放及日志插入检查真实语义，不能只验证稍后的已存语音加载；另设显示通道前须分别证明其合同。原生代码也可能显式连接多条物理脚本行，不能预设由组件自动折行。

## 可见文案与内部键

### 嘘つきな王様の騙し方★リマスター版（Switch，Utage）

本次交付记录：`Data/sharedassets1.assets` 的 #352 `Boot.chapter` 提供设置，
#353–355 是三本剧情 book，17 张表、13,939 行。`7J`、`7R` 的 UTF-16 汇总值
分别为 47,771/41,268，实际单元累计为 47,776/41,273，其他 15 表一致。
遇到这种差异，按对齐的长度前缀 UTF-8 单元消费并检查对象 EOF，不能按旧汇总值截断。
用 [字段审计器](../../scripts/extraction/utage_text_audit.py) 的 `--diagnose-lengths`
显式进入只读诊断，stderr 留存逐表 declared/measured/delta，stdout 仅列源位置。
依赖 Python 标准库及同技能 `utage_book`；`--help`、`--self-test` 不读游戏。
`utage_book.diagnose()` 仍拒绝坏编码、填充、尺寸、缓存关系和对象尾；
`parse()` 与 `patch_cells()` 继续拒绝长度失配，诊断通过不证明写回兼容。

名札按 Character.NameText → Localize.Japanese 解析，48 个使用中的非空键均有值。
正文 `<param=regina>` 与 `<param=reginacaps>` 在本版按初始化默认值展开为レジナ；
原表达式与源字段留映射。姓名直接接原台词或心声，保留原 `「」`、`『』`、括号；
源 size 标签只在阅读投影移除，包含未配平标签的原文仍保留。

85 个带文本的 `Next` 中，75 个接后续文本，10 个被中间空 `BrPage`/`InputBrPage`
结束。空行命令必须进入状态机；不能只遍历非空 Text。`4R` 的 `InputBr` 单独成界，
`6J` 的条件 `WaitInput` 属于非日语跳过路径。140 组默认名/自定义名条件分支
按源位置分别保留，同文不去重；覆盖所有源位置不等于一条游玩轨迹。
以上为静态脚本结论，未验证当前原生处理器或实机运行，不提升证据等级。

UI 取 Localize 的 Japanese 列，可能含英文标签、曲名和职员表；专用姓名块单列。
#123 SystemText 的四项有非调试 UI 引用，但与本地化表的实际覆盖优先级未证，
保留两类来源。用户提供 RomFS 后分别登记 NSP 与实际资产身份；两者版本关系未独立证明。

表、正文、菜单、名字输入、默认名、辞典、章节/曲名、提示、日志和额外组件分别盘点。旧阅读排除UI不构成完整汉化范围。

Crown的空target/av曾回退到翻译后的选项文案，破坏跳转和变量；固定原SelectTbl身份。Berezinski路线字面量参与原生哈希；神凪关联姓名跨两表；Blackish NameText可能是本地化key。先列所有消费者，再决定显示别名与稳定键分离。

选择回退按稳定行键保存原身份，并包含动态姓名上下文、重复标签的先后次序和原禁用选项；显式 target／value 保持，未知生成行回到原路径，不借修复翻译恢复原本缺失的路线。仅用于显示的自称注释不得进入存储身份。内部角色名、表键、标志及资源标识即使与可见文案同文，也只改已证显示列／调用，采用明确白名单与精确别名；文字 getter 的布尔参数可能控制遮罩等状态，不能猜作“允许翻译”。

资源默认值可能被个人资料遮住，姓名面板激活、Default、确认及持久化分别追踪。可定点转换已证旧默认回退，不改任意自定义名，也不全局迁移存档；显示自称、存储身份与正文展开各自保留。界面暂时消失时先比原脚本同场景时序，源命令可能有意隐藏后恢复，截图差异不授权新建菜单显示时序。

Mono 修改须锁定程序集与 AOT 配对，静态检查保存后的 IL、非目标方法、栈合流、异常流和引用；不为检查而执行游戏程序集。补丁器源码编译成功不能证明保存的 IL 及配对原生代码正确，外部检查／编辑工具从[依赖说明](../dependencies.md)取得。

## 写回与无修改重建

先完整读者与原文无修改重建/逆向恢复，批量合并同一对象的修改后只保存一次。输出重开比较对象集合与无关raw字节，不用“typetree等价”掩盖归一化。set_raw_data后get_raw_data可能仍读原backing data，编辑计划须基于当前obj.data，最终以重开为准。

Utage text_length可按UTF-16单元累计全部格，CSR label是代码相对偏移，LTE有索引镜像；不是同一种写回公式。变长字符串、引用和缓存逐层检查；未解字段留明示未知，不静默丢弃。

少数固定浮点字段变化，只有在原始字节范围和逆向恢复均带断言时才可定点处理，不能因此接受广泛序列化归一化。bytes 与整数数组仅在对应字节等价已证明处转换，FontData 的字节比较也不能放宽其他字段相等要求。

严格 JSON 失败可能来自字符串内未转义 CR／LF，不能据此称为“没有文本”。明确记录严格失败，仅为该缺陷启用有边界回退，保留精确段落和标记归属，仍拒绝重复键及非有限数。空原生占位另计，纯汉字及拉丁可见标签也需分类；使用稳定类型／字段选择器，不靠日文原串搜索定位。[Utage 构件](../../scripts/_lib/utage_book.py)和[JSON 读入构件](../../scripts/_lib/json_text_intake.py)均不是统一 Unity 解析器或可见性分类器。

## IL2CPP 字面量池与真实初始化

先建立完整 metadata 头、区段结构、表数量、原生字面量加载器及源版本身份；版本号不能独自选择双字段／三字段行或偏移基准。真实读取器允许时，优先保持字面量 ID，追加对齐字符串池，仅修改所选记录和池字段，非字面量区原样保留；逆向／截断后恢复原字节。显示文案与标志／资源／语音键分别分类。

必须增加 ID 时，追 metadata 初始化、token 分派／缓存、实际加载点、对象分配及 GC 写屏障。检查冷／热调用、拥有者／重入／等待状态及多个重定位基址，并以返回未解析 token 为负例确认测试确实失败。代码洞归属与内存权限分别证明，零填充不证明可作为可执行空间或空闲载荷区。

未知或未标记值保持原行为，每个最终加载消费者单独核对；回看及异步续程可能在已测播放函数前再次覆盖值。启动、文字／语音路由、metadata 和 IPS 绑定同一最终包身份，资源同时变化时只更新 IPS 可能无效。[字面量构件](../../scripts/_lib/il2cpp_literals.py)与[同索引追加构件](../../scripts/_lib/il2cpp_pair_pool_append.py)仅接受显式受限结构，不自动发现 schema、修复可执行文件加载点或保证各调用者初始化。

## 字体定位、预览和版面

从场景/Prefab的Text/TMP走PPtr到Font/FontAsset、glyph/character、atlas、stream和material/shader。正文、名札、设置、辞典、输入及日志可有不同face与字号；仅改FontInfoData或FontData不保证重绑。

盘点内嵌 FontData、旧版 CharacterRects、TMP 字符／字形表、材质、回退数组及内联／外部图集。语言映射已翻译不代表设置组件的直接字体 PPtr 已重绑；同时追运行时语言、预制体实例化、自动字号和逐消息覆盖。旧版 UGUI horizontal overflow 与 TMP 换行／溢出分别确认；滚动面板检查 preferred-height 和 content-size，固定对白框按实际激活配置量测。

轮廓源、烘焙字号、padding、FaceInfo、bearing、advance、组件size与运行期scale分别记录。纹理Format数字不证明GPU排布，核对上下方向、mip、linear/block-linear和外部流extent。十字预览取实际原图集与保存重开的候选，说明全部必需字覆盖；源cmap与成品图集是两项检查。

TMP 另记 SDF 烘焙格、padding、图集极性、四边形／边距、point size 和运行期缩放。纹理未改时，扩大 quad 也可能让句号扁平或中点移位；按已证 alpha 轮廓及同字体墨迹对齐标点，仅改墨迹时保留前进量，不能猜轮廓阈值或纹理上下方向。流读取标志、预处理、尺寸、mip 和原生解码共同决定线性、由下至上或块线性布局；外部流范围与无关纹理字节保持，受限 Alpha8 编码器不支持任意布局。

TMP 稀疏增补保留旧表前缀、图集尺寸、字形度量及声明 padding 矩形外全部像素，重开保存对象并核对最终资源归属。烘焙覆盖与运行阴影分别验证，动态轮廓可能依赖 shader，不能把批准描边重复叠加。后加显示注释引入新字符时，重算最终字集，仅按批准字体合同增补，再回读最终包。

软行按真实窗口、tracking、行距、自动缩放、overflow、动态姓名和富文本量宽。先句号/逗号，再其它合适标点，必要时自然短语，不为均衡字数拆句。15字是特定用户评估阈值，不是Unity固定宽度。冻结措辞后只改已证软行，宏/分支/真实页不动。

对应受限工具为 [PPtr 清单](../../scripts/trace_unity_level_font_refs.py)、[内嵌字体验证](../../scripts/verify_unity_embedded_fonts.py)、[TMP 度量](../../scripts/_lib/tmp_sdf_metrics.py)及[稀疏增补验证](../../scripts/verify_tmp_sparse_append.py)；其断言不能证明字体在实际运行中活跃绘制。

## 封包与按需细节

最终ZIP重开核对对象选择器、程序/metadata配对、font/atlas/stream、全部改动成员和加载索引。Addressables的CRC、Hash128及sidecar语义从原catalog证明；不是所有bundle改完统一算MD5，也不向原本无sidecar的游戏发明一个。

Addressables 的 bundle、catalog、CRC／size 元数据及已有 hash 文件属于同一发布集合，只改相应类型的 catalog 项并保留语音／资源键，独立核对本作哈希格式。未改 bundle 字节一致时可复用该项验证，最终正文变化仍须重新闭合字集及版面。

需要细节再读：[剧情合同](unity/details/scenario-contracts.md)、[故障诊断](unity/details/troubleshooting.md)、[工具说明](unity/details/tools.md)、[Utage/TMP](unity/details/utage-unity-tmp-workflow.md)、[SDF度量](unity/details/unity-tmp-sdf-metrics.md)、[Mono状态](unity/details/unity-mono-display-and-state.md)、[IL2CPP字面量](unity/details/il2cpp-native-literal-initialization.md)。历史CPU/静态检查、用户反馈与代理实际启动分别报告，不能把原文窗口观察升级为汉化运行成功。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `crownbearer_unpack.py`：在技能目录运行 `python -B scripts/materials/find.py crownbearer_unpack.py --kind source`。

- `crownbearer_extract.py`：在技能目录运行 `python -B scripts/materials/find.py crownbearer_extract.py --kind source`。

- `naninovel_extract.py`：在技能目录运行 `python -B scripts/materials/find.py naninovel_extract.py --kind source`。

- `dd_utage.py`：在技能目录运行 `python -B scripts/materials/find.py dd_utage.py --kind source`。

- `unity_textasset_dump.py`：在技能目录运行 `python -B scripts/materials/find.py unity_textasset_dump.py --kind source`。

- 冠を持つ神の手 Unity版：结构知识卡。

- ハンサムロンダリング -the mystic lover-：结构知识卡。

- 魔女と亡霊のヴォロンテ：结构知识卡。

- TOKYOヤマノテBOYS for V MAIN DISC：结构知识卡。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

## 资源清单与按症状直达

不要每轮重新扫描几千个 bundle。第一次输出以下索引，后续以输入哈希判断是否可复用：

| 记录 | 至少保存什么 | 能解决的问题 |
|---|---|---|
| 有效版本 | 本体/更新身份、源哈希、当前实际加载文件清单；静态解析与运行观察分列 | 旧本体能够解析，但更新把全部脚本 bundle 换名了 |
| 资源对象 | 相对路径、序列化文件名、path ID、类型、m_Name、原始对象 SHA256 | 同一 path ID 在不同文件里重用，不能全局匹配 |
| 程序配对 | Mono DLL 与 AOT 模块，或 IL2CPP 主程序与 global-metadata 的哈希/版本 | 旧 typetree、旧 token 表、旧 AOT 地址混入新包 |
| 文本来源 | 稳定 selector、原始字段、字节/行区间、读者/显示用途、缓存/本地化镜像关系 | 同文不同分支被误去重；只改文本副本而运行仍读缓存 |
| 页面合同 | 消息提交、追加、输入等待、清页、模式切换和选择结束 | 一行字段能放下，但累计一页超框 |
| 字体消费者 | 组件/字体/材质/图集/stream 的完整 PPtr 链、字号、运行时覆盖 | 正文正常而设置小字缺字；只改 FontData 未改真实引用 |
| 当前恢复点 | 已完成步骤、输入/输出哈希、批准字体与冻结译文、已知失败与下一步 | 防止把未执行的计划或历史草稿当成最新成品 |

最低身份键建议为 `(资源相对路径, assets_file.name, path_id, 类型, 字段路径/原生记录号)`。目录 basename、对象名、日文内容都只能辅助定位。映射写成机器可读 JSON；保留人可读摘要说明未解析项。

### 外层和字段树核对

1. 用当前目录和加载索引确认有效资源。Addressables 的路径、依赖包、语言和正式注册范围分别列出；不要认为 catalog 中所有资源都是本版可游玩内容。
2. 解包失败先保留错误。`UnityPy.load()` 零对象可能是错误区间、缺依赖、被破坏的文件头、剥除字段树或不支持的序列化，不自动等于加密/无文本。
3. `DesperaDrops` 更新资源曾仅前 0x20 字节损坏；当时比较同名本体、验证其后大小/块结构并全量解块后才采用有据修复。这个数值只属于那份资源，不能见乱码就复制其他游戏的 UnityFS 头。
4. TextAsset 优先保存 `m_Script` 原始字节；按确证编码解码。`.kaiso`、LTE 曾为 UTF-16LE，不能拿 UnityPy 的 UTF-8 字符串接口直接写回。
5. 缺 typetree：用匹配版本/程序集生成，再验证完整消费。Crown 的 `m_Enabled` 对齐与 string-array/vector 修正只是已证字段树补丁；对新游戏不能全局修改 UnityPy。

原生解包与平台证据参见[Switch 来源](../extraction/platforms/switch-nca.md)、[BKTR](../extraction/platforms/switch-bktr.md)和[Vita PFS](../extraction/platforms/psv-pfs.md)。加密材料留在用户输入，不进入技能脚本或报告。

| 当前疑点 | 按需阅读 |
|---|---|
| 设置页仍缺字、正文已正常 | [专题](unity/details/unity-settings-font-binding.md) |
| 内嵌 FontData 与保存后原字节不符 | [专题](unity/details/unity-embedded-font-readback.md) |
| 兄弟作品的字体和资源版本差异 | [专题](unity/details/unity-sibling-font-revisions-and-eden.md) |
| Vita Alpha8、动态描边与生命周期 | [专题](unity/details/unity-alpha8-runtime-effects.md) |
| Switch 图集、stream extent 与局部标签消失 | [专题](unity/details/unity-switch-localization.md) |
| 魔界三作的具体版本、配对与受限实现 | [专题](unity/cases/makai-three-ns-20261207.md) |
| 对话显示文本与声音资源键分离 | [专题](unity/details/dialogue-voice-key-separation.md) |
| IL2CPP字面量重定向与启动失败 | [专题](unity/details/il2cpp-native-literal-initialization.md) |
| Unity 的场景层、文本边界与可编辑合同 | [专题](unity/details/scenario-contracts.md) |
| Unity 工具与游戏适配器怎么选 | [专题](unity/details/tools.md) |
| Unity 故障册：症状 → 可验证的分流 | [专题](unity/details/troubleshooting.md) |
| Unity后期补译、字体闭合与发布冻结 | [专题](unity/details/unity-late-text-and-release-freeze.md) |
| Unity旧位图字体、物理剧情行与既有字面量ID | [专题](unity/details/unity-legacy-fonts-and-literal-pools.md) |
| Unity Mono：显示文字、保存身份与静态修复 | [专题](unity/details/unity-mono-display-and-state.md) |
| Unity PSV：Mono AOT配对字符串、原生逐行读取与位图颜色 | [专题](unity/details/unity-psv-mono-aot-and-bitmap-fonts.md) |
| Unity TMP/SDF标点度量与软换行修订 | [专题](unity/details/unity-tmp-sdf-metrics.md) |
| Utage/Unity/TMP：按实证制作补丁 | [专题](unity/details/utage-unity-tmp-workflow.md) |

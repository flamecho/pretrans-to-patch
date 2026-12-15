# Macromedia Director：资源图、Lingo 与 Text Xtra

资料层级：运行时引擎；Afterburner为资源包装。

## Director 10.1 / Afterburner / FGDM / FGDC

仅当实际资源显示 Director 10.1、RIFX/FGDM 电影和 FGDC Cast 时，参考此变体；“Director”或 `.dir/.cst` 后缀本身不够。

- 在展开成员的 `mmap` 中读取大端 `KEY*`、`CAS*`、`CASt`、`XMED` 和 `STXT`；沿 KEY* 的 child/parent 关系将 XMED 关联回 CASt，再按 CAS* 槽位序列排列。保留电影、Cast、槽位、XMED 编号和同一 Cast 中未被场景调用的成员，不以物理块偏移或压缩流发现顺序替代显示顺序。
- 对 `0002` 记录同时验证外层 8 位十六进制长度、逻辑累计偏移、逗号前十六进制正文**字节数**以及 `03` 记录终止符。该字段是正文长度，不是记录 ID；合成夹具应按原始正文的字节长度生成该十六进制字段，再计算外层长度，避免用字符数或任意标识替代。记录偏移以展开 XMED 正文为准，并保留原字段字节；CP932 解码不得静默删除替换字符、私用区或不完整字节。已确认 Apple 日文表映射时，特殊字节变换只写入派生视图，不能改源映射。
- 正文覆盖不能要求字段必须以日文字符起始：无名旁白可能以 CR/LF 开头。先按结构解析全部有效记录，再独立分类旁白、带名发言、选项、系统文本、转场/制作备注及空项。多段说话、角色姓名后有尾码、开场独白和同一槽位内的选项，都须按有效类型/槽位及用户格式分别检查。
- 阅读稿按用户约定生成；名札放句首并紧贴台词，不添加 `【】`、冒号或空格（除非用户要求）。同一 XMED 或字段不自动等于一次点击；点击与翻页要由实际 Lingo 消费者、Score 时序和运行样本共同证明。无法证实时报告为字段顺序，不宣称点击稿。
- zlib 发现偏移、`mmap` 目录索引、解压块偏移和 CAS 槽位是不同坐标系；映射分别保存、回源抽样，不可通过“按压缩流出现顺序”推算脚本顺序。使用 `scripts/extraction/director_10_mmap.py` 可检查此变体的展开 Cast/CastLib；它是结构读取器，不判定显示、分支可达或完整剧情覆盖；合成样例与工具行为验证分开记录。

《流寓街夢》有多个 CAS* 表，槽号须与表索引配对。先按块摘要比对原压缩流，重复摘要逐次消费，再按表和槽投影。`0P` 先排表 2449 的非首槽，其余按表号、槽号排列。只在本版姓名行紧接引号时去姓名尾 `**`。STXT 的三个大端整数为正文偏移、长度、尾长，三者和等于块长，另作界面映射。[结构读取器](../../scripts/extraction/director_10_mmap.py) 输出按块排列，未关联项保留空槽信息，调用方另做排序、STXT 分类与压缩源复核。归档使用逻辑成员名，避免把展开目录写入映射。

## 引擎与文本载体分别判型

XFIR MV93 的外部文字 cast 可试用 [cast_text](../../scripts/extraction/director_xmed_runs.py)。按 CAS*、KEY*、CASt 连接 XMED，校验每条 0002 的长度及累计字节偏移，拼完再严格解码 CP932。返回槽位、名称、XMED 编号、正文偏移长度及文本。先对照有效成员与 run 数，不能只取首段或直接将一个成员当一屏。脚本型成员另查入口和控制流，分别核实消息提交、输入等待、定时显示与清屏。

RIFX/XFIR、电影/外置cast、Score和Lingo共同支持Director判型。Afterburner是压缩包装；XMED可能是Text Xtra、序列化脚本或SWF载荷，不能按资源类型名承诺正文覆盖。

## 资源读取与引用链

1. 读端序、RIFF长度和form；FGDM/FGDC走Afterburner，MV93检查imap/mmap。
2. 从Fver/Fcdr确定版本及压缩器MoaID，不能把音频SWA也按zlib解。
3. 解ABMP的varint资源ID、offset、存储/原始长、类型及FourCC。
4. offset=0xFFFFFFFF表示ILS；从FGEI载荷基址按资源ID与声明长度取块。
5. 用KEY*、CASt/CAS*、Score及Lingo解释用途和显示序，资源编号邻近不等于执行关系。

核对每块边界、解压消费、资源引用和外置cast。Mac/PC混装盘、BIN/CUE两侧或外置cast不能因主电影可读就遗漏。

## 作品差异与历史启发式的边界

《one》XMED有FFFF＝与FF00＝两种起始字段，内部十六进制说话人ID与可见名字不同。该适配器利用噪声标记与块布局提取CP932，不应把“间隔超过100字节”“含日文”升级成Director字段规则。END.dcr里的FWS/SWF、demo不同的ILS/ediM载体在原报告仍未交付，不能写成没有文本。

《WH Heaven Hell》整框文字是位图，按用户当时范围只交报告；《D.Zone》要处理自制Text Xtra。《Photogenic》CASt中的Pascal串可能只是成员名或标签，不能与另一族pasc节点混为引擎。

## 交付与写回

分别交代容器可解、文本成员可读、显示引用可证、图片/未知子系统范围。电影命名推定顺序应标推定；需要准确分支继续追Score/Lingo。变长写回还需重建资源映射与Xtra内部结构，导出器本身不证明游戏加载成功。

## RIFX / Afterburner

RIFX 类型 FGDM 为电影、FGDC 为外置 cast；MV93 可为未保护电影的 imap/mmap 布局。
Fver 由 varint 长度和版本字段组成。Fcdr 解出压缩器 MoaID 与描述，按类型选择实现。
ABMP 的 varint 表包含资源 ID、偏移、压缩/原始大小、类型与 FourCC；FGEI 后为 ILS 载荷基址。
ILS 中的资源按 `resId + 声明长度` 读取，外置块按相对基址定位；ziplib 与 SWA 等类型分别处理。

## 文本使用

KEY*、CASt、CAS*、Score 与 Lingo 引用决定文本成员如何显示。
文本池、字段成员和注释不等于有效剧情；按实际脚本与帧引用读取显示序列。

### XFIR / MV93 的 XMED 尖括号剧本

先在原始 CXT 的 `mmap` 内试读 XMED。一个场景可能分成多段 CP932 文本，中间夹有样式数据。按字段长度和偏移依次拼接，包括短尾段，核对场景名、首尾和跨段指令。原件可读时直接建立成员映射。需要查显示行为时，优先查看 EXE 内嵌电影的 Lingo，按动作名定位消费者，限制搜索到对应的 `.ls` 文件。若另生成 DIR，按成员比对脚本文字，分别保存两套偏移。

《ボクの彼氏はジュリエット》的行首 `//` 注释含示例指令。按 CR 行先跳过注释，保留正文空格。动作分派及脚本用例支持将 `<W>`、`<w>` 都解释为等待玩家推进，将 `<P>`、`<p>` 都解释为清文本、名札和语音。`TALK` 设名，`BR` 换行，`WAIT_FRAME` 计时。满行时缓冲区移除首行并追加新行。`TITLE` 仅供存档和调试。按[点击与分支](../extraction/layout.md)核对同一名札下的连续等待及清页后的旁白。其他作品先查各自的动作分派和文本框管理器再选用这些规则。

### XFIR / MV93 的星号剧本与显示等待

《蒼黒の月》的 XMED 保存含 CR 的整段脚本。`cast_text(data)` 按 CAS* 槽顺序返回 `(slot, name, xmed, runs, text)`，`runs` 是文件绝对字节偏移和长度对。完整消费迭代器才能发现未列入 CAS* 的引用。合并所有 run 的字节后解码，保留跨段字符和短尾段。记录各成员的槽位、资源号、段范围、入口可达性和未收原因。读取器只用 Python 标准库，运行[合成测试](../../scripts/extraction/test_director_xmed.py)无需游戏文件。

该作 Lingo 的 `puttext` 累积普通行，`@` 和 `@n` 都提交消息，只有 `@` 置 `key_wait`，再由输入解除。以提交为界拼接 CR 软换行，分别统计手动与自动。另查 `*SELECT` 的选项缓冲、`*TEXTONE` 到 `*TEXTCLEAR2` 的同屏累积，以及提交前被 `*CLEARBASE` 丢弃的行。多段同屏才做整页对照。不要将此方言套在尖括号剧本上。

`*NAME` 在此仅为章节元数据。独立的姓名行可跨演出指令关联到同一消息，提交或清框后清空待用名札。仅去已证姓名外框，保留正文开头的 `【`、混用引号和原文缺口。用[名札规则](../extraction/names-and-macros.md)复核异常，语境推断只写报告。按 `START` 和场景跳转查可达成员，再单独检查条件跳转、标签和选项。成员顺序、分支覆盖、单次游玩顺序分别说明。

### 外传的电影返回、跨周目状态与小游戏

《蒼黒の月外伝～幻夜の書～》直接从自解包文件进入外置 cast。按层识别，勿假定含本篇的 LZH 安装器。`*MOVIE` 的第二参数给出返回场景，开场和三条结局都要跟踪。先从 Lingo 确认 `*SETFLAG` 赋值、`*ADDFLAG` 累加和 `*GOTOFLAG` 三目标的小于、等于、大于顺序。该作 `*` 表示继续，`#` 为缺省选项。按场景、指令位置、动态标志及结局日志联合遍历。新周目清动态标志，保留日志 70–72。全图 5601 个候选等待中，酒宴两支同值赋旗使 19 条未触发。排除前须核实额外入口及跨周目状态。

`*NAME` 写场景名。保留跨声音、立绘指令的独立名札以及姓名数字的原宽度。分开计数 `@`、`@N`、`*SELECT`、`*TEXTONE` 和小游戏的成员切换。连写的 `*WAIT30` 未匹配 `*WAIT`，本作在提交前由 `*DISPBASE` 清空，须核实实际缓冲后才能排除。回想从独立菜单进入，按[显示和回想边界](../extraction/layout.md)逐条关联。

小游戏 `janken7.dxr` 的部分 CASt 无名称，不能强读紧邻字段。使用 CAS* 槽位与 KEY* 子资源号，对照 Lingo 动态赋值及 VWSC 帧差分。调用 [channel_spans](../../scripts/extraction/director_score_v13.py) 时传入完整 VWSC 载荷和从 1 开始的通道号。仅适用已确认版本 13、步长 48、六个保留记录的布局。输出起止帧、库号与槽号，含空槽。相同成员连续驻留只算一段，离开后重现另计。帧区间本身不能证明等待点击或实际可见，需查遮挡、动态赋值和帧行为。运行[内存测试](../../scripts/extraction/test_director_xmed.py)可检查局部更新、换库、清空、重现和越界。

本作第 17 通道含开场及四个结局共 184 个成员，脚本另调用 49 个成员，其中 5 个呼喊无名札。504 帧、150 通道和成员编号仅作此版本证据。项目工具 `flow_probe.py`、`genya_extra.py`、`extract.py` 分别保存本作的状态遍历、动态调用和阅读稿投影，复用时先核对源身份及参数。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `director_ab.py`：在技能目录运行 `python -B scripts/materials/find.py director_ab.py --kind source`。

- `director_xmed_dsl.py` 可检索 `mmap_le` 和 `text_runs` 的历史实现。先核对原始块与短片段覆盖，按本作重建显示和名札处理。

- `extract_one.py`：在技能目录运行 `python -B scripts/materials/find.py extract_one.py --kind source`。

- `extract_all.py`：在技能目录运行 `python -B scripts/materials/find.py extract_all.py --kind source`。

- [one ～世界でただひとり ぼくのきみはひとりだけ～：材料检索](../../scripts/materials/index.md)。

- [WH Heaven Hell：材料检索](../../scripts/materials/index.md)。

- [D.Zone：材料检索](../../scripts/materials/index.md)。

- [Photogenic：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

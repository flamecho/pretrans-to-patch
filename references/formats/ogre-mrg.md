# Ogre 系脚本：MRG、MZX0 与命令显示状态

资料层级：脚本/容器家族；HuneX不是格式证明。

## 容器、编码和消息语义分别匹配

mrgd00是目录结构，MZX0是压缩包装；Ogre系命令才是剧情语法。PC/PSP/Vita/Switch可分别使用CP932、UTF-8、文本表索引或双字节字形索引，不能按厂商统一解码。

## 自包含与外置索引的区别

《マジきゅん》自包含MRG用成员0作32字节脚本名表、成员1作地址表，后续成员才是本体，没有兄弟作的allscr.hed。该作四u16描述可重建位置和长度；逐成员核对后再解MZX0，不把名表当脚本。

《スチームプリズン》指令和script_text.mrg多语言文本分离；_ZM/_MSAD参数可为表索引，更新只改文本表也会改变译文。按当前版本/语言绑定表与指令，不能仅重跑旧allscr得到更新内容。

## 点击、同框与追加的历史纠错

《大正メビウスライン 大全》NS 1.0.1 的两个有效 allscr 包从成员 3 开始存 MZX0。用相邻起点与长度低 16 位求 FF 尾填充，并验证解压实际消耗量。勿复用旧 upper 长度公式。存在 script_text 仍须核对索引调用与作品身份，本例为内嵌 CP932，外表是他作遗留。

本版静态样例支持 `_MTLK` 跨演出绑定下一 `_ZM`，脚本末孤立名札丢弃。`^` 软换行，前段 `@n` 且无 `_WTKY` 才拼接 `_MSAD`，定时 `_WTFT` 不切开，`_FNVM` 同框可有多次等待。勿推广为全系列实机结论。按分支目标保留同文选项，仅对回想做带名札的局部顺序匹配。见[本版工具和合成回归](../../scripts/extraction/taisho/usage.md)。

| 现象 | 必须核对 | 不能采用的捷径 |
|---|---|---|
| _ZM后接_MSAD | 两命令是否分别等待、是否清框、名札是否改变 | 无_MTLK就把所有句子合成一个点击 |
| @n | 当前handler和后续追加路径 | 因兄弟作是翻页就套用 |
| 很长的整框文字 | 逐次提交与输入等待、滚动/替换机制 | 按引号数、句长拆页 |
| 邮件/短场景 | _PRAM/_PSSM等额外显示调用 | 只提主打印_ZM |

《マジきゅん》@n与_MSAD有配对续接，但这仍需区分同框与同点击。《Steam Prison》报告多次修订：最初全合并、后以引号判续接，均不能当全引擎确定语法。新适配必须追真实等待消费者，保留未证部分；不要把历史修复数字当最终运行证明。

## 名字、字形与覆盖

文本里的姓名宏和名札槽分别保留。默认值无本地证据时原样留宏，不靠名库猜写；报告后加的外部回填须标其来源，不能倒写为原生初始化证据。自定义EC4C分隔码与半角中点修复仅属于证实作品，不跨题材转码。

记录每个脚本、语言表、选项、邮件、短场景和UI通道的来源。正文字符串去样式只能发生在阅读派生层，原始字段与控制有序保留。写回另证文本表索引、脚本引用、压缩和容器重建。

## MRG 与 MZX0

`mrgd00` 头为六字节签名与 u16 count，目录常见四个 u16 字段 `(sector_off,offset,ssize_upper,size)`。
该布局的 `data_offset=8+count*8+sector_off*0x800+offset`，长度由高位与低位字段联合计算。
外置 HED/NAM 表和自包含 MRG 均有变体，核对表字段及成员映射后读取。
MZX0 为 magic、解压长度与 LZ77 数据；字面量可做 XOR FF，环形缓冲及重置周期按匹配解码器处理。

## 脚本与显示

常见脚本为 CP932 的 `_CMD(args)` 流；分隔、括号、引号和转义按实际语法消费。
`_ZM`、`_MSAD`、`_SELR`、`_MTLK` 分别定位文本、追加、选择和名札候选，仍须核对具体调用语义。
`@n` 可为页内暂停或换页，不能跨变体固定定义；结合追加命令、清屏及等待路径维护段与页。
守卫块可能只更新条件，也可能显示正文；空守卫、制作命令与资源变换不自动终止消息。
邮件、短场景和标题可由独立命令发射，文本范围不限于主打印命令。

## 字形码变体

部分平台的文本为双字节字形索引，而非直接 CP932；从对应字体表、索引计算与已知明文确定映射。
插入宏、姓/名分隔符及样式按字段消费；固定槽表和姓名值不跨作品继承。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `majikyun_extract.py`：在技能目录运行 `python -B scripts/materials/find.py majikyun_extract.py --kind source`。

- `kaleido_extract.py`：在技能目录运行 `python -B scripts/materials/find.py kaleido_extract.py --kind source`。

- `W3_steam_extract.py`：在技能目录运行 `python -B scripts/materials/find.py W3_steam_extract.py --kind source`。

- `steam_rebuild.py`：在技能目录运行 `python -B scripts/materials/find.py steam_rebuild.py --kind source`。

- [マジきゅんっ！ルネッサンス：材料检索](../../scripts/materials/index.md)。

- [スチームプリズン：材料检索](../../scripts/materials/index.md)。

- [新テニスの王子様 LET’S GO!! 〜Daily Life〜 from RisingBeat：材料检索](../../scripts/materials/index.md)。

- [円環のメモーリア：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

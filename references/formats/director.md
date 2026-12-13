# Macromedia Director：资源图、Lingo 与 Text Xtra

资料层级：运行时引擎；Afterburner为资源包装。

## 引擎与文本载体分别判型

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

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `director_ab.py`：在技能目录运行 `python -B scripts/materials/find.py director_ab.py --kind source`。

- `extract_one.py`：在技能目录运行 `python -B scripts/materials/find.py extract_one.py --kind source`。

- `extract_all.py`：在技能目录运行 `python -B scripts/materials/find.py extract_all.py --kind source`。

- [one ～世界でただひとり ぼくのきみはひとりだけ～：材料检索](../../scripts/materials/index.md)。

- [WH Heaven Hell：材料检索](../../scripts/materials/index.md)。

- [D.Zone：材料检索](../../scripts/materials/index.md)。

- [Photogenic：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

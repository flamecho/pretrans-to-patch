# GsWin：DataPack5 与 SCW 编译脚本

资料层级：运行时、归档及脚本格式。

## 判型与有效修订

DataPack5归档、Scw5.x脚本与GsWin读取链一起确认；同游戏PSP版可能不同。多碟SCR包先比较同名脚本，确认修订归属，不把较早/较晚稿混在一份文本里。

## 解包与三表闭合

归档头提供块数、数据起点、TOC位置。TOC解压项可为0x68字节，含0x40字节名称；SCW块从0x1C8头与align4存储长推进，末块恰到TOC。TOC可仅LZSS，不做脚本成员XOR。

SCW数据先按i&FF异或，压缩标志-1时再用匹配LZSS：4096窗口、初始0xFEE、LSB标志、12位offset、长度低4位+3。三张(off,len)表与三数据区满足raw_len=8×Σcount+Σlen，再检查每一引用。

## Garnet PC的指令与顺序

参数块为u16 FF00、u16 count、count组(u32 type,u32 value)，0x10才是串。1A8正文；1A9第一串正文、第二串语音ID；1CE选项、1CD结束组；1C4跨脚本调用。MainRoot调用序比按名排序TOC更接近剧情顺序。

同流名字行在该作没有独立名札参数/窗口，阅读时保留可见名字；其它构建另核对。#N1默认值从初始化写入调用取值，语音ID与RESULT标签按类型过滤，不能删所有ASCII。

## 回归与写回

选择Scr02而非Scr01的修订依据应保存。系统、名字输入、开发路线选择分别分类；阅读排除不裁剪全汉化。正文软行合并必须先核对等待/追加路径。写回需重建表长、引用、压缩与TOC，并做原资源无修改重建。

## DataPack5 / SCW

DataPack5 为归档签名，GsSYMBOL5BINDATA 为符号库；Scw5.x 为脚本。
SCW 头中 14h 为 i32 compressed，18h/1Ch 为原始/存储长度，24h 起为指令、字符串、标签的 count 与 len。
匹配布局数据自 1C8h 起，先按位置 i&FF XOR；compressed=-1 时再 LZSS。
解出的体为三张 `(u32 off,u32 len)` 表及三个数据区。
校验 `raw_len=8×Σcount+Σlen`、各表范围及指令引用，不能只检查解码出日文。

## 分类

按指令消费者区分正文、选择、名称、标签和资源。归档名称可辅助核对语音与图像引用。
纯 ASCII、符号开头、小节号或 Sys/TEST 文件名只作筛查线索，不能直接排除显示文字或整本脚本。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `garnet_pc_pak.py`：在技能目录运行 `python -B scripts/materials/find.py garnet_pc_pak.py --kind source`。

- `garnet_pc_extract.py`：在技能目录运行 `python -B scripts/materials/find.py garnet_pc_extract.py --kind source`。

- [GARNET CRADLE：材料检索](../../scripts/materials/index.md)。

- [メサイア～パラノイア・パラドックス～：材料检索](../../scripts/materials/index.md)。

- [メサイア：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

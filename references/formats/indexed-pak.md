# Solomon’s Ring PSP：匿名索引PAK与原生字库

资料层级：四部作品的索引归档/原生适配器；不是通用PAK引擎。

## 身份与目录

本页只涵盖已核验的Solomon四部PSP资源。data.dat无魔数，用首offset指向目录末端、(offset,size)范围和有效项验证。地/水旧报告14592槽全满，緋10752槽仅10723有效，其后CDCD填充；这些是本版值，不固定成系列常数。

逐成员保存ID、extent、摘要、签名和候选路径。名字表排序与存储序不同；地之章通过全部音频魔数对应证明局部Δ，水版前18项又需独立映射，緋则无可读路径表。不能以一个成员命中推全表平移。

水版曾在 index 8 以后观察到 `+10` 映射，但前 18 项仍须单独追踪；风版还有经过过滤的路径表，緋版采用匿名目录。路径表选择器、有效范围和空尾项逐作证明，上述局部关系不能替代全表对应核验。

同extent同字节可为合法别名，部分重叠须另查。空slot与合法alias身份保留，不为“无重叠”盲移资源。索引越界、填充和尾部数据分别记录，不能静默截断到能用的位置。

## 文本池、脚本与证据等级

pct_mess池为数量、偏移数组与CP932载荷，段内LF和缩进是阅读排版。旧提取报告未还原VM，以编译池序导出，不能据通读连贯宣布已恢复互斥分支或全部点击。

后续原生补丁工具应按typed字段恢复文本ID和引用；原始池段、重复脚本副本和阅读去重关系分开保留。緋版序章两份仅一字不同，不能因高相似度删除一份。开发测试索引逐作变化，旧地/水的固定范围不能用到緋。

重复文本 ID、终端空记录和动态姓名的出现次数均保留，不能因输出文字相同合并原生记录。

## 字形查找与度量

追程序如何消费glyph列表：地/风/水可每28字LF再NUL，緋是连续串，不能给緋擅加LF或把LF当glyph。CP932传输、signed-byte查找、Unicode与glyph索引逐层验证。

字体palette、可变字宽、墨迹、advance和基线分别恢复；半角Latin保留自然步进。中文覆盖不等于姓名输入域完整，所需字符数、全角格数、lookup次数分别报告。批准十字后全量重烘仍需回读原生字库确认像素和度量。

半角拉丁字母的自然前进量与全角拉丁字母的基线也分别核对；源 cmap 同样支持某字符，不证明四部作品的字库布局相同。

## PSP内存与重定位

PT_LOAD的文件初始化区和BSS分开；memsz大不说明可写空闲，风版612字节初始化数据曾有覆盖风险。扩buffer要查全部分配、copy和上限，保留容量余量。

PRX relocation按类型、源segment和目标segment处理。HI16/LO16考虑有符号低位及+8000进位，使用多个非零基址验证原生lookup，并用错误target segment做反例。仅base0反汇编正确不构成可加载证明，无关重定位逐条保持。

## 成品回读与工具

先按本作结构无修改重建，再改文本/字库、原生缓冲、ISO。最终ISO重新抽取目标文件检查目录、别名、字库和全部引用；补丁器用当前模板，不将旧系列安装逻辑连数据搬给新游戏。

四作差异及专用工具见[Solomon系列案例](indexed-pak/cases/solomon-ring-psp-series-20261207.md)。CPU单函数、包回读、用户反馈与代理实际运行分开，历史验收不升级为本轮实机重测。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `solomon_extract.py`：在技能目录运行 `python -B scripts/materials/find.py solomon_extract.py --kind source`。

- `parse_typed.py`：在技能目录运行 `python -B scripts/materials/find.py parse_typed.py --kind source`。

- `native_scalar.py`：在技能目录运行 `python -B scripts/materials/find.py native_scalar.py --kind source`。

- `font_codec.py`：在技能目录运行 `python -B scripts/materials/find.py font_codec.py --kind source`。

- [水版原生重定位验证](../../scripts/materials/objects/2e/2ed248fee2a5aad7a08f4381024ab7e5fbc808a7fc39f03e01206b08e7d37bc5.py)：验证目标段与非零装载基址，不能由基址 0 的反汇编代替。
- [緋版原生写回](../../scripts/materials/objects/90/9073bdeb1f9f759bed89fd93259d7104c85fbe10f0e8d9dd9c9fd8ce621aea71.py)：本作快照，须先核对目录、字库及调用边界。
- [水版最终 ISO 回读](../../scripts/materials/objects/a2/a2cefbf0b692345118061b65ebfb0a58064b59ded914120d9d478f7a887d5347.py)：从成品检查实际成员，而非复用构建器内存。

- Solomon's Ring ～地の章～：结构知识卡。

- Solomon's Ring ～緋の章～：结构知识卡。

- Solomon's Ring ～風の章～：结构知识卡。

- Solomon's Ring ～水の章～：结构知识卡。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

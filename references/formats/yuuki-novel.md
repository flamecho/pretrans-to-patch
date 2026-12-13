# Yuuki! Novel：PackageFile2/20与YNE WorkFile

资料层级：运行时、包格式及脚本方言。

## 版本与同名作品辨别

Yuuki! Novel Runtime、YuukiNovel WorkFile、PackageFile2/20与实际加载链共同识别。alto与ALTOR是不同作品/引擎，名称相近不复用；素材sample路径也不自动等于体验版。

## 264字节目录与头槽错位

VISUKIO旧PackageFile2将autorun.yne放在头槽，pair[0]对应头槽，pair[i+1]才对应name[i]，末项可为内嵌PE。目录里的资源名和(off,size)不能直接同索引配对。base=dir_end-1是本作证实值，靠全部资源魔数/范围核对，不作所有包常数。

资源可明文而仅YNE加密。LCG使用32位溢出state=state×6C078965+1，取高8位异或，seed与起点按当前加载函数；不要对png/wav也套变换。

## WorkFile与混合记录

头后参数/场景名/资源表决定正文起点，VISUKIO和alto不同。正文CRLF文本、.命令、空行与00/01等二进制分支块混合；二进制块尾可直接接下一脚本行，不能全载体splitlines。

00 01选择项为u32长度+显示串、u32长度+目标标签，再消费填充/可选分隔；01 01和02 01是分支入口，不作正文。每块完整消费并验证目标，不以“日文串”代替结构。

## 显示和原文保留

文本行尾@在已证消费者中等待，无@可续行；CP932尾字节40不是单独@。WindowSet/Hide、NextPage和演出命令按版本维护页状态，不能以无WindowSet断言所有程序无名札。

历史VISUKIO器删除句中@属源缺陷处理决定，不能推广成所有YNE正文清洗；未证字面符号保持原字节。保留源行/块身份、点击和整页关系。写回需重建WorkFile及包目录、LCG和引用，读取成功不代表已验证。

## PackageFile2 / PackageFile20

资源可位于PE附加区，签名与YuukiNovel WorkFile、yne/ynb等特征辅助识别。
匹配目录为264字节项，名称前含offset/size及u8 nameLen；头槽与后续名称可能错开一项。
按版本验证映射、绝对基址和范围，不固化目录起点或资源是否加密。
加密成员可含u32 seed，逐字节LCG：state=state×6C078965+1，取高八位XOR；使用32位溢出。

## YNE脚本

CP932裸文本的@可等待点击，物理行跨至提交点累积。
先按字符单元解码，CP932双字节尾40h不是单独@，不能按原始末字节剥除。
二进制块可含00/01选择、01/01分支、02/01入口，参数带显示文本和跳转标签长度。
变长零填充及可选01按完整结构消费；脚本尾可紧接下一文本行，不能简单按CRLF切整个载体。
选择和正文按实际等待与清页确认，脚本目录含sample不自动判体验版。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `visukio_extract.py`：在技能目录运行 `python -B scripts/materials/find.py visukio_extract.py --kind source`。

- `yuuki_pkg.py`：在技能目录运行 `python -B scripts/materials/find.py yuuki_pkg.py --kind source`。

- `yuuki_yne.py`：在技能目录运行 `python -B scripts/materials/find.py yuuki_yne.py --kind source`。

- `alto_extract.py`：在技能目录运行 `python -B scripts/materials/find.py alto_extract.py --kind source`。

- [VISUKIO：材料检索](../../scripts/materials/index.md)。

- [alto -アルト-：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

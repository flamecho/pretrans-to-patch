# MEMFS / RSON与文本TAT、编译TATC的分型

资料层级：容器及脚本格式；Vridge是厂商线索。

## 不把MEMFS容器当成统一脚本

script.memfs索引关联script.membody，RZ可解出明文TAT或编译C0DEABC1/KUV流。RSON标签、容器名和SltAdd命令同名都不能证明参数语法相同。先辨内层文本/编译体，再进入对应方言。

## 文本TAT的词法与等待

ビルシャナ两作先去行/块注释，再识别KW或#KW。注释内部也含KW，先切再去注释会造假正文与错误点击。WinClear清框与KW待键分开；演出、选择停止、标签和跳转保留状态。

#R基字/读音、#C颜色和#T默认名/改名差分分别解析。#T1/#T2是互斥文本而非可顺接两行；阅读可按明确策略展开一个，结构记录保留两支和共同段。不能全局删除#T2后当可写回底稿。

## 编译体的参数栈

マツリカ两作C0DEABC1/KUV中GuideMess/NameMess和SltAdd调用由参数栈确定。一个选择组首项可先压(标签,文案)，SltAdd出现在项间，末项以SltRun收尾；“SltAdd后第二串”会漏首项并错位。应按实际dispatcher和参数消费建立调用事件。

## 版本与历史启发式

本体/更新会替换membody与memfs，必须成对绑定。新增条目可能只是同名重存，保留来源关系而非只按数量宣称追加剧情。

《アブナイ恋》旧报告曾以第二条Voice补作者漏KW，这是作品级启发式，语音数不是通用点击证据；迁移时追等待和显示函数。系统、独有支线、字幕和辞典分别审计，不用脚本名猜。

## MEMFS / TAT

script.memfs索引和script.membody通过偏移、长度关联，RZ包装可解出zlib后的UTF-8 BOM文本。
索引、压缩与脚本类型分别确认，TATC编译体使用[TATC](tatc-rson.md)。

## 文本显示

先扫描标签、行/块注释、命令和引号，再处理正文中的KW边界。
KW为等待，WinClear为清屏；同页多个KW保留新增点击段，物理换行按排版处理。
SltAdd通过参数取选项显示文案；姓名可有独立行或模板，按实际窗口确认。
#R基底/读音、#C颜色、#T条件模板及姓名变量均按完整语法展开。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `abukoi2_extract.py`：在技能目录运行 `python -B scripts/materials/find.py abukoi2_extract.py --kind source`。

- `bktr_romfs.py`：在技能目录运行 `python -B scripts/materials/find.py bktr_romfs.py --kind source`。

- [ビルシャナ戦姫 ～源平飛花夢想～：材料检索](../../scripts/materials/index.md)。

- [ビルシャナ戦姫 ～一樹の風～：材料检索](../../scripts/materials/index.md)。

- [マツリカの炯 -kEi- 天命胤異伝：材料检索](../../scripts/materials/index.md)。

- [マツリカの炯-kEi- 天命華燭伝：材料检索](../../scripts/materials/index.md)。

- [アブナイ恋の捜査室 ~Eternal Happiness~：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

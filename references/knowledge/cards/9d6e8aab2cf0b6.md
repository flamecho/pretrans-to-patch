# 放課後colorful＊step～うんどうぶ！～

结构卡 `9d6e8aab2cf0b6` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PSP.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| L0（引擎命令级） | [message …] / [/message] 是引擎的开框＋等待点击配对标，属性里携带本次点击的 voice / name（名字窗图形）/ nametxt / WINDOW | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 27 |
| 一个块 | 一次点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 27 |
| 交叉验证 | 22,596 框里 voice= 出现次数上限为 1（无任何块含两条语音） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 28 |
| 语音文件与点击 1 | 1 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 28 |
| [BR] | 是框内软换行（不是分页等待）：全篇 [BR] 数分布 0 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported; 报告给出显示/等待用途；须匹配当前处理函数 | 29 |
| [BR] 是框内软换行（不是分页等待） | 全篇 [BR] 数分布 0 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported; 报告给出显示/等待用途；须匹配当前处理函数 | 29 |
| 合并后最长行 78 宽 | 3×26，与三行框一字不差 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 29 |
| 无双指令歧义 | 块内标签全集只有 BR/FAMILYNAME/FIRSTNAME，没有清框、翻页、框内等待第二指令（[NEXT FILE=…] 是剧本文件跳转，非分页） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 30 |
| SELECT | 由独立 [SELECT WORD=…] 指令给出，不混在文本框内 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 31 |

## 已记录的结构观察

资源标识：

- `BOOT.BIN` — 来源提及，尚未分类; 来源行 12.
- `EBOOT.BIN` — coverage; 来源行 12, 50.
- `SCRIPT.cpk` — input; 来源行 13, 18.
- `BGM.cpk` — 来源提及，尚未分类; 来源行 17.
- `SE.cpk` — 来源提及，尚未分类; 来源行 17.
- `VOICE.cpk` — 来源提及，尚未分类; 来源行 17.
- `CG.cpk` — coverage; 来源行 17, 50.
- `OTHER.cpk` — coverage, input; 来源行 17, 18, 50.
- `first.ks` — display, names; 来源行 23, 29.
- `houkago_1_088_3_1.ks` — display, names, verification; 来源行 23, 67.
- `Name_00.gim` — fonts, names; 来源行 52.
- `houkago_1_089_5.ks` — display; 来源行 61.
- `houkago_1_086_5.ks` — display; 来源行 62.
- `houkago_omake_2.ks` — display; 来源行 63.
- `houkago_omake_0.ks` — display; 来源行 64.
- `*_0N_01.ks` — input; 来源行 106.

报告中记载的工具文件名：

- `check_text.py` — verification; 来源行 5, 98.
- `colorful_undo_extract.py` — verification; 来源行 6, 96.
- `cpk.py` — input; 来源行 13, 94.
- `iso9660.py` — 来源提及，尚未分类; 来源行 92.

格式与编码词元：

- `UTF-8` — 来源提及，尚未分类; 来源行 4.
- `ISO9660` — 来源提及，尚未分类; 来源行 12.
- `CPK` — coverage, input; 来源行 13, 17, 18, 50.
- `ABC` — display, names, structure; 来源行 30.
- `GIM` — fonts, names; 来源行 52.

语法控制线索：

- `@UTF` — input; 来源行 13.
- `@no` — 来源提及，尚未分类; 来源行 71.
- `@open` — 来源提及，尚未分类; 来源行 72.

自动归一的关系候选：

- text-encoding: `cp932`；来源行 14; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=12, display=19, failure=2, fonts=2, input=6, names=7, structure=5, verification=11.

历史能力标签： reading-export-reported, full-instruction-consumption-claimed. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 容器 | CRI CPK | 报告声明 | `table-row-13` / 13 |
| 容器 | CRI CPK | 报告声明 | `section-8` / 18 |
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-88` / 92 |
| 容器 | CRI CPK | 结构段提及 | `section-88` / 93 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-54920a820646035e-8335c699` | `extraction/iso9660.py` | 参数：image, --extract, --output |
| `source-extraction-history-1196f4c3878a1904-d668558e` | `iso9660.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-282f8b21eb9fcee0-f92b599a` | `colorful_undo_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-437095d5d0ebfb61-39489e37` | `cpk.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-30212a263b09dd77` | `sources/adapters/cpk.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[cri-archives.md](../../formats/cri-archives.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。


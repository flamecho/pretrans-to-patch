# Hunks Workshop!

结构卡 `ea3def4d173eb2` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PC.
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： 1.12, 2005.1.26.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 0x04 | schema: u32 index_off # 数据区起点（= 0x10 + 32×count）; tuple: 0x04 u32 index_off # 数据区起点（= 0x10 + 32×count） | u32 | 0x04, 0x10 | 历史静态声明；当前输入未复验 | 38 |
| 0x08 | schema: u32 count # 条目数; tuple: 0x08 u32 count # 条目数 | u32 | 0x08 | 历史静态声明；当前输入未复验 | 39 |
| 0x0C | schema: u32 0; tuple: 0x0C u32 0 | u32 | 0x0C | 历史静态声明；当前输入未复验 | 40 |
| +0x10 | schema: u32 0xFFFFFFFF（目录标志，文件恒为此值）; tuple: +0x10 u32 0xFFFFFFFF（目录标志，文件恒为此值） | u32 | +0x10, 0xFFFFFFFF | 历史静态声明；当前输入未复验 | 43 |
| +0x14 | schema: u32 0; tuple: +0x14 u32 0 | u32 | +0x14 | 历史静态声明；当前输入未复验 | 44 |
| +0x18 | schema: u32 offset（相对 index_off）; tuple: +0x18 u32 offset（相对 index_off） | u32 | +0x18 | 历史静态声明；当前输入未复验 | 45 |
| +0x1C | schema: u32 size; tuple: +0x1C u32 size | u32 | +0x1C | 历史静态声明；当前输入未复验 | 46 |
| 各容器职责 | HWS0＝剧本/系统 txt（JP 原文）、HWS3＝同 277 个 txt 的英文补丁版 ＋ start.ax（78,101 B，HSP2 字节码＝引擎逻辑）＋ order2.txt | 78,101 B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 52 |
| cp932 | 是 cp932 纯文本、\r\n 分行 | cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 63 |
| L1 | schema: 断框判据：L1（指令语义 ＋ 交叉验证；非按行/按字数） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 67 |
| 双版不适用（判单版的依据） | 本引擎的一次点击就是 K，脚本里没有页/清屏指令（wipe＝画面转场、L"＝换图、chr＝立绘，均非文本清屏） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 79 |
| 故 | 一帧，页内恒为 1 次点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 80 |
| 引擎 | vndb/mirailist 记 Hot Soup Processor，与 start.ax 的 HSP2 魔数、hwsup112.exe 的 HSP Error 串一致 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 122 |
| @0/@1（35 行） | 主角名是玩家输入（引擎on-screen keyboard），数据里没有默认值 | 35 行 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 138 |
| 可一键替换 | 告知名字（或允许用外部默认，表记未证）即替换为字面名 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 139 |

## 已记录的结构观察

资源标识：

- `setup.exe` — display; 来源行 25.
- `HWS.exe` — input; 来源行 26.
- `HWS0.dat` — input, verification; 来源行 26, 56, 59.
- `HWS1.dat` — input; 来源行 26.
- `HWS2.dat` — input; 来源行 26.
- `HWS2a.dat` — input; 来源行 26.
- `HWS3.dat` — coverage, input; 来源行 26, 57.
- `HWSzip112.exe` — input; 来源行 28, 29.
- `hwsup112.exe` — input; 来源行 29, 122.

报告中记载的工具文件名：

- `hws_dpmx.py` — 来源提及，尚未分类; 来源行 50, 130.
- `check_text.py` — verification; 来源行 92, 132.
- `extract_hws.py` — 来源提及，尚未分类; 来源行 131.

格式与编码词元：

- `NUL` — structure; 来源行 42.
- `CP932` — structure; 来源行 42, 63.
- `UTF-8` — structure, verification; 来源行 88.

语法控制线索：

- `\r` — structure; 来源行 63.
- `\n` — structure; 来源行 63.
- `$d` — names; 来源行 99.

自动归一的关系候选：

- 源姓名/宏标签线索: `店長`；来源行 5; 须与当前源资源及处理函数核对。
- text-encoding: `cp932`；来源行 42, 63; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 88; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=10, display=8, failure=1, input=12, names=6, structure=18, verification=11.

历史能力标签： reading-export-reported, runtime-explicitly-unverified. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Hot Soup Processor / HSP | 报告声明 | `document` / 4 |
| 运行引擎/宿主 | Hot Soup Processor / HSP | 报告声明 | `section-34` / 52 |
| 运行引擎/宿主 | Hot Soup Processor / HSP | 报告声明 | `table-row-103` / 103 |
| 运行引擎/宿主 | Hot Soup Processor / HSP | 报告声明 | `section-119` / 122 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-35494bfd02b588da-cfd44d93` | `extraction/hws_dpmx.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-64c825b290c91d07-6bc3a32e` | `hws_dpmx.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[other-runtimes.md](../../formats/other-runtimes.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。


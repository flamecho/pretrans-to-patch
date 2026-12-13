# 誓いのキスは突然に

结构卡 `637fe0a25becdf` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 主角默认姓名 | 立花 なつみ | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 16 |
| 格式 | UTF-8 BOM、LF、无空行，保留原文标点、空格和独立点击的重复 | UTF-8 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 17 |
| sssis | 为 sssis 列存变体，411 条记录对应四列字符串和一列 u16 角色枚举，奇数记录末尾 0xFFFF 对齐 | 411 条, u16 | 0xFFFF | 历史静态声明；当前输入未复验 | 26 |
| summary | 为 BNTX 贴图，其 text 载荷是 texture\*.bntx 路径映射 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 54 |
| SCNE | 按 SCNE 节点指针表读取 48 字节 ASST0 记录，核对成员路径、压缩范围、解压长度和重复资源名，按物理数据顺序输出 | 48 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| 0x0B | 用途: 名札 | 来源未说明 | 0x0B | 历史静态声明；当前输入未复验 | 64 |
| 0x0C | 用途: 正文 | 来源未说明 | 0x0C | 历史静态声明；当前输入未复验 | 65 |
| 0x11 | 用途: 点击等待 | 来源未说明 | 0x11 | 报告给出显示/等待用途；须匹配当前处理函数 | 66 |
| 0x13 | 用途: 8 槽选择表，每槽为文本、局部标签、数值旗标 | 来源未说明 | 0x13 | 历史静态声明；当前输入未复验 | 67 |
| 0x13 | 数量: 639：非空选项 1,478 | 来源未说明 | 0x13 | 历史静态声明；当前输入未复验 | 67 |
| 0x12 | 用途: 本脚本局部跳转 | 来源未说明 | 0x12 | 历史静态声明；当前输入未复验 | 68 |
| count | 为 u32 count＋count × (字符串索引 u32, 代码字偏移 u32) | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 72 |
| 姓名默认值来自本版 static~localize | 以两条名字输入提示及对应键推导日文列偏移 450，姓索引 487 为 立花，名索引 488 为 なつみ | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 76 |
| 正文 111,928＋选项 1,478 | 113,406，整页追加行 0 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 82 |
| Long | 用于 Long Island、LI、英文法文台词、设备缩写、拟声词及数学表达式 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 86 |
| 保留已核实警告 | 69 个半角标点为源作者混排 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 114 |

## 已记录的结构观察

报告中记载的工具文件名：

- `bezel_voltage.py` — coverage, input, structure, verification; 来源行 58, 123.
- `check_text.py` — display, failure, structure, verification; 来源行 84, 136.
- `chikai_extract.py` — verification; 来源行 123, 135.
- `lua52.py` — verification; 来源行 123.
- `struct_probe.py` — 来源提及，尚未分类; 来源行 137.

格式与编码词元：

- `UTF-8` — coverage, display, failure, fonts, names, structure, verification; 来源行 17, 60, 84, 86.
- `NUL` — structure, verification; 来源行 60.
- `Zstandard` — verification; 来源行 123.
- `RomFS` — input; 来源行 130.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 17, 60, 84, 86; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=12, display=8, failure=1, fonts=3, input=14, names=9, structure=18, verification=15.

历史能力标签： reading-export-reported, full-instruction-consumption-claimed, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 脚本/字库/数据格式 | SCNE | 报告声明 | `document` / 4 |
| 容器 | BEA / ASST0 | 报告声明 | `document` / 4 |
| 报告族名（层级需另证） | Bezel（框架名，脚本 VM 另判） | 报告声明 | `document` / 4 |
| 脚本/字库/数据格式 | Lua 字节码/源代码 | 报告声明 | `section-19` / 22 |
| 报告族名（层级需另证） | Bezel（框架名，脚本 VM 另判） | 报告声明 | `section-19` / 22 |
| 平台封装 | Switch NCA / RomFS / BKTR | 结构段提及 | `section-121` / 130 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `localize` | 字段关系 | 以两条名字输入提示及对应键推导日文列偏移 450 | 76 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-ac2912e048bfaab9-c7b893d8` | `struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-bac648ff0f1df0cd-b78294cc` | `extraction/struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-c7dae547ff665d6a-1e958274` | `chikai_extract.py` | 参数：romfs, --out, --audit |
| `source-extraction-history-44a5e153113a62d3-37e3f0d1` | `extraction/_lib/bezel_voltage.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-5fe465a0b61baeda-f096fefc` | `extraction/_lib/lua52.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-69f2e5612f6f3e00-4d0df3c7` | `_lib/lua52.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-ef50e897aa526ceb-ee098075` | `_lib/bezel_voltage.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-23fb45a36b3bd4f1` | `_lib/lua52.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-381ecc1a5ccf2a3d` | `_lib/bezel_voltage.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-4d2a016418b9a30c` | `_lib/lua52.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-b732d626a002db3c` | `_lib/bezel_voltage.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[bezel.md](../../formats/bezel.md)、[lua-pndr.md](../../formats/lua-pndr.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

